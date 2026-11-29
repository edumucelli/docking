"""Sample the private X11 desktop using XTest and in-memory root pixels."""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import itertools
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Generator
from contextlib import ExitStack, contextmanager, suppress
from pathlib import Path
from typing import Any

import numpy as np
import psutil

from tests.visual.backends.x11 import run as x11
from tools.benchmarks.motion import (
    RATE_HZ,
    SETTLE_NS,
    SWEEP_STEPS,
    TRACKED_RGB,
    motion_metrics,
)

POLL_SECONDS = 0.008
TIMEOUT_SECONDS = 4.0
HOVER_GAP_BUDGET_MS = 33.0
SHELF = (0, x11.HEIGHT - 78, x11.WIDTH, 78)
POPUP = (0, x11.HEIGHT - 325, x11.WIDTH, 247)
THUMBNAIL_COLOR = (204, 53, 154)
CLOCK_ID = "applet://clock"


@contextmanager
def damage_events(pointer: x11.Pointer, drawable: int) -> Generator[Callable[[], int]]:
    """Count drawable damage events, including redraws with unchanged pixels."""
    protocol = ctypes.CDLL(ctypes.util.find_library("Xdamage") or "libXdamage.so.1")
    display = pointer.display
    event_base, error_base = ctypes.c_int(), ctypes.c_int()
    number = ctypes.POINTER(ctypes.c_int)
    protocol.XDamageQueryExtension.argtypes = [ctypes.c_void_p, number, number]
    if not protocol.XDamageQueryExtension(display, event_base, error_base):
        raise RuntimeError("Xvfb does not advertise the XDamage extension")
    protocol.XDamageCreate.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int]
    protocol.XDamageCreate.restype = ctypes.c_ulong
    protocol.XDamageDestroy.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    pointer.xlib.XPending.argtypes = [ctypes.c_void_p]
    pointer.xlib.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    pointer.xlib.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
    damage = protocol.XDamageCreate(display, drawable, 0)  # RawRectangles
    event = (ctypes.c_long * 24)()  # XEvent's padded storage.
    event_type = ctypes.c_int.from_buffer(event)

    def drain() -> int:
        pointer.xlib.XSync(display, 0)
        count = 0
        while pointer.xlib.XPending(display):
            pointer.xlib.XNextEvent(display, event)
            count += event_type.value == event_base.value
        return count

    try:
        drain()  # Drop initial drawable contents.
        yield drain
    finally:
        protocol.XDamageDestroy(display, damage)


class Desktop:
    def __init__(self, observer: x11.Observer, target: Path, scratch: Path) -> None:
        self.observer = observer
        self.target = target
        self.scratch = scratch
        self.rows: list[dict[str, Any]] = []
        self.motion_traces: list[dict[str, Any]] = []
        self.profile = "small"
        self.trial = 0
        self.env = dict(
            os.environ, DOCKING_LOG_LEVEL="INFO", PYTHONDONTWRITEBYTECODE="1"
        )
        system_data = scratch / "system-data"
        system_data.mkdir()
        for name in ("icons", "mime", "glycin-loaders"):
            source = Path("/usr/share") / name
            if source.is_dir():
                (system_data / name).symlink_to(source, target_is_directory=True)
        self.env["XDG_DATA_DIRS"] = str(system_data)

    def capture(self, rect=SHELF):
        pixbuf = self.observer.capture_pixels(rect)
        width, height = rect[2:]
        channels = pixbuf.get_n_channels()
        stride = pixbuf.get_rowstride()
        pixels = np.ndarray(
            (height, width, channels),
            dtype=np.uint8,
            buffer=pixbuf.get_pixels(),
            strides=(stride, channels, 1),
        )
        return pixels[:, :, :3]

    @staticmethod
    def changed(previous, current, minimum: int = 80) -> bool:
        return bool(np.count_nonzero(np.any(previous != current, axis=2)) > minimum)

    @staticmethod
    def has_color(pixels, rgb: tuple[int, int, int], minimum: int = 100) -> bool:
        return bool(np.count_nonzero(np.all(pixels == rgb, axis=2)) >= minimum)

    @staticmethod
    def new_color(previous, current, rgb: tuple[int, int, int], minimum: int) -> bool:
        changed = np.any(previous != current, axis=2)
        matches = np.all(np.abs(current.astype(np.int16) - rgb) <= 12, axis=2)
        return bool(np.count_nonzero(changed & matches) >= minimum)

    def record(
        self, workload: str, metric: str, unit: str, value: float | None
    ) -> None:
        self.rows.append(
            {
                "workload": workload,
                "profile": self.profile,
                "trial": self.trial,
                "metric": metric,
                "unit": unit,
                "status": "timeout" if value is None else "ok",
                "value": value,
            }
        )

    def observe(
        self,
        workload: str,
        start: int,
        checks: dict[str, Callable[[], bool]],
        *,
        before_poll: Callable[[], int] | None = None,
    ) -> bool:
        pending = dict(checks)
        deadline = start + int(TIMEOUT_SECONDS * 1e9)
        while pending and time.perf_counter_ns() < deadline:
            sample_at = before_poll() if before_poll else None
            for metric, check in tuple(pending.items()):
                if check():
                    completed = (
                        time.perf_counter_ns() if sample_at is None else sample_at
                    )
                    self.record(workload, metric, "ms", (completed - start) / 1e6)
                    del pending[metric]
            if pending:
                time.sleep(POLL_SECONDS)
        for metric in pending:
            self.record(workload, metric, "ms", None)
        return not pending

    def move_away(self) -> None:
        self.observer.pointer.move(x11.WIDTH // 2, x11.HEIGHT // 2)
        time.sleep(0.35)

    @contextmanager
    def dock(
        self, name: str, overrides: dict[str, Any]
    ) -> Generator[tuple[Any, int, int]]:
        config = x11.dock_config(overrides)
        x11.write_dock_config(self.env, config)
        command = [
            sys.executable,
            "-c",
            (
                "import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); "
                "runpy.run_module('docking.launcher', run_name='__main__')"
            ),
            str(self.target),
        ]
        started = time.perf_counter_ns()
        log = self.scratch / f"{name}.log"
        with x11.process(command, log, self.env) as child:
            yield child, started, len(config["pinned"])
            stop_at = time.perf_counter_ns()
            child.send_signal(signal.SIGTERM)
            child.wait(timeout=10)
            if child.returncode != 0:
                raise RuntimeError(f"Docking exited with status {child.returncode}")
            log_text = log.read_text(errors="replace")
            if "Selected session backend: x11 (" not in log_text:
                raise RuntimeError("Docking's X11 backend was not verified")
            if "Traceback (most recent call last):" in log_text:
                raise RuntimeError(
                    "Docking logged a Python traceback during the benchmark"
                )
            if name == "visible":
                self.record(
                    "lifecycle.shutdown",
                    "process_exit",
                    "ms",
                    (time.perf_counter_ns() - stop_at) / 1e6,
                )

    def startup(
        self,
        child,
        started: int,
        count: int,
        *,
        record: bool = True,
        workload: str = "lifecycle.startup",
    ) -> bool:
        def ready() -> bool:
            if child.poll() is not None:
                raise RuntimeError("Docking exited before it became ready")
            with suppress(self.observer.GLib.Error):
                return bool(self.observer.remote("GetCount") == (count,))
            return False

        if record:
            return self.observe(
                workload,
                started,
                {
                    "first_dock_pixels": lambda: self.has_color(
                        self.capture(), x11.FIXTURE_ICON_RGB
                    ),
                    "functional_readiness": ready,
                },
            )
        x11.wait_for(ready, "Docking did not become ready")
        return True

    def idle(self, child, label: str, seconds: float) -> None:
        process = psutil.Process(child.pid)
        dock = next(
            window.get_xid()
            for window in self.observer.windows()
            if window.get_window_type() == self.observer.Wnck.WindowType.DOCK
        )
        with damage_events(self.observer.pointer, dock) as drain_damage:
            cpu = process.cpu_times()
            start = time.perf_counter()
            previous = self.capture()
            changes = 0
            while time.perf_counter() - start < seconds:
                time.sleep(0.05)
                current = self.capture()
                changes += self.changed(previous, current)
                previous = current
            elapsed = time.perf_counter() - start
            end = process.cpu_times()
            damages = drain_damage()
        self.record(
            label,
            "dock_cpu_per_second",
            "ms/s",
            ((end.user + end.system) - (cpu.user + cpu.system)) * 1000 / elapsed,
        )
        self.record(label, "resident_memory", "MiB", process.memory_info().rss / 2**20)
        self.record(label, "visible_changes_per_second", "changes/s", changes / elapsed)
        self.record(label, "drawable_damage_per_second", "events/s", damages / elapsed)

    def hover_and_visibility(
        self, pinned: list[str], *, idle_seconds: float | None, hover: bool
    ) -> None:
        self.move_away()
        with self.dock(
            "autohide",
            {
                "pinned": pinned,
                "hide_mode": "autohide",
                "zoom_enabled": True,
                "tooltips_enabled": False,
                "window_preview_thumbnails_enabled": False,
            },
        ) as (child, started, count):
            self.startup(child, started, count, record=False)
            x11.wait_for(
                lambda: not self.has_color(self.capture(), x11.FIXTURE_ICON_RGB),
                "Dock did not hide",
            )
            time.sleep(0.35)
            if idle_seconds is not None:
                self.idle(child, "idle.hidden", idle_seconds)
            if not hover:
                return
            start = time.perf_counter_ns()
            self.observer.pointer.move(x11.WIDTH // 2, x11.HEIGHT - 1)
            if not self.observe(
                "autohide.reveal",
                start,
                {
                    "first_dock_pixels": lambda: self.has_color(
                        self.capture(), x11.FIXTURE_ICON_RGB
                    )
                },
            ):
                return
            time.sleep(0.35)
            coords = [
                self.observer.item_center(name)
                for name in (
                    "bsd-alpha.desktop",
                    "bsd-beta.desktop",
                    "bsd-gamma.desktop",
                )
            ]
            first = self.capture()
            start = time.perf_counter_ns()
            self.observer.pointer.move(*coords[0])
            self.observe(
                "hover.zoom",
                start,
                {"first_change": lambda: self.changed(first, self.capture())},
            )
            changes = []
            samples = []
            previous = self.capture()
            for x, y in coords * 3:
                self.observer.pointer.move(x, y)
                deadline = time.perf_counter() + 0.06
                while time.perf_counter() < deadline:
                    current = self.capture()
                    sampled = time.perf_counter_ns()
                    samples.append(sampled)
                    if self.changed(previous, current):
                        changes.append(sampled)
                        previous = current
                    time.sleep(POLL_SECONDS)
            workload = "hover.sweep"
            self.record(workload, "visible_changes", "count", len(changes))
            gaps = [
                (after - before) / 1e6 for before, after in itertools.pairwise(changes)
            ]
            for gap in gaps:
                self.record(workload, "visible_gap", "ms", gap)
            for before, after in itertools.pairwise(samples):
                self.record(workload, "capture_interval", "ms", (after - before) / 1e6)
            self.record(
                workload,
                "longest_visible_gap",
                "ms",
                max(gaps) if gaps else None,
            )
            self.record(
                workload,
                "gaps_over_budget",
                "count",
                sum(gap > HOVER_GAP_BUDGET_MS for gap in gaps),
            )
            self.continuous_hover(coords[0], coords[-1])

    def continuous_hover(self, first: tuple[int, int], last: tuple[int, int]) -> None:
        left, y = first
        right, _ = last
        self.observer.pointer.move(left, y)
        time.sleep(0.35)
        command = [
            sys.executable,
            "-m",
            "tools.benchmarks.motion",
            str(left),
            str(right),
            str(y),
        ]
        with subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        ) as sender:
            assert sender.stdin is not None and sender.stdout is not None
            try:
                if sender.stdout.readline().strip() != "ready":
                    raise RuntimeError("The XTest sweep did not start")
                start = time.perf_counter_ns() + 60_000_000
                sender.stdin.write(f"{start}\n")
                sender.stdin.flush()
                frames = []
                end = start + SWEEP_STEPS * 1_000_000_000 // RATE_HZ + SETTLE_NS
                while time.perf_counter_ns() < end:
                    pixels = self.capture()
                    captured = time.perf_counter_ns()
                    red, green, blue = pixels.transpose(2, 0, 1)
                    # Hover lightening increases all three channels additively.
                    mask = (red >= 192) & (green <= 49) & (blue >= 158)
                    rows, columns = np.nonzero(mask)
                    box = (
                        (
                            int(columns.min()),
                            int(rows.min()),
                            int(columns.max()),
                            int(rows.max()),
                        )
                        if columns.size >= 100
                        else None
                    )
                    frames.append((captured, box))
                    time.sleep(POLL_SECONDS)
                output, _ = sender.communicate(timeout=3)
                if sender.returncode != 0:
                    raise RuntimeError(
                        f"XTest sweep exited with status {sender.returncode}"
                    )
            finally:
                if sender.poll() is None:
                    sender.kill()
        inputs = json.loads(output)
        if len(inputs) != SWEEP_STEPS or not frames:
            raise RuntimeError("The sweep did not observe the expected input and icon")
        self.motion_traces.append(
            {
                "profile": self.profile,
                "trial": self.trial,
                "rate_hz": RATE_HZ,
                "input": [[stamp - start, x, y] for stamp, x, y in inputs],
                "visible_icon_bounds": [[stamp - start, box] for stamp, box in frames],
            }
        )
        workload = "hover.continuous"
        valid_frames = [(stamp, box) for stamp, box in frames if box is not None]
        self.record(
            workload, "missed_icon_detections", "count", len(frames) - len(valid_frames)
        )
        if not valid_frames:
            raise RuntimeError("The tracked icon was missing for the entire sweep")
        for metric, value in motion_metrics(inputs, valid_frames).items():
            self.record(
                workload,
                metric,
                "ms",
                value if len(valid_frames) == len(frames) else None,
            )
        for before, after in itertools.pairwise(inputs):
            self.record(workload, "input_interval", "ms", (after[0] - before[0]) / 1e6)
        for before, after in itertools.pairwise(frames):
            self.record(
                workload, "capture_interval", "ms", (after[0] - before[0]) / 1e6
            )

    def popup_change(
        self, workload: str, action: Callable[[], None], *, color=None, expected=None
    ) -> bool:
        baseline = self.capture(POPUP)
        current = baseline

        def capture():
            nonlocal current
            current = self.capture(POPUP)
            return time.perf_counter_ns()

        start = time.perf_counter_ns()
        action()
        checks = {"first_visible_change": lambda: self.changed(baseline, current)}
        if color is not None:
            metric, rgb, minimum = color
            checks[metric] = lambda: self.new_color(baseline, current, rgb, minimum)
        if expected is not None:
            checks["expected_content"] = lambda: not self.changed(expected, current, 25)
        return self.observe(workload, start, checks, before_poll=capture)

    def tooltips(self) -> None:
        pointer = self.observer.pointer
        for name, target in (("launcher", "bsd-beta.desktop"), ("applet", CLOCK_ID)):
            self.move_away()
            zone = self.observer.item_center(target)
            self.popup_change(
                f"tooltip.{name}.open", lambda zone=zone: pointer.move(*zone)
            )
        alpha, beta, gamma = (
            self.observer.item_center(f"bsd-{name}.desktop")
            for name in ("alpha", "beta", "gamma")
        )
        self.move_away()
        self.popup_change("tooltip.sweep.reference", lambda: pointer.move(*gamma))
        time.sleep(0.15)
        expected = self.capture(POPUP)
        self.move_away()
        self.popup_change("tooltip.sweep.initial", lambda: pointer.move(*alpha))

        def sweep():
            pointer.move(*beta)
            pointer.move(*gamma)

        self.popup_change("tooltip.sweep.replacement", sweep, expected=expected)
        self.move_away()

    def windows(self, count: int) -> None:
        pointer = self.observer.pointer
        zone = self.observer.item_center("bsd-beta.desktop")
        pointer.move(*zone)
        time.sleep(0.15)
        self.popup_change("menu.context", lambda: pointer.click(3))
        pointer.escape()
        time.sleep(0.15)

        def client_state(predicate):
            client = self.observer.client()
            return client is not None and predicate(client)

        for workload, predicate in (
            ("window.launch", lambda client: client.is_active()),
            ("window.minimize", lambda client: client.is_minimized()),
            (
                "window.restore",
                lambda client: client.is_active() and not client.is_minimized(),
            ),
        ):
            started = time.perf_counter_ns()
            pointer.click()
            if not self.observe(
                workload,
                started,
                {"window_state": lambda predicate=predicate: client_state(predicate)},
            ):
                return
            time.sleep(0.2)

        self.move_away()
        with self.clients(count - 1):
            self.popup_change(
                f"window_preview.{count}_windows",
                lambda: pointer.move(*zone),
                color=("captured_thumbnail", x11.FIXTURE_WINDOW_RGB, 100),
            )
            self.move_away()
        client = self.observer.client()
        if client is not None:
            client.close(0)
            del client
        x11.wait_for(lambda: self.observer.client() is None, "Fixture did not close")

    @contextmanager
    def clients(self, count: int):
        with ExitStack() as stack:
            for index in range(count):
                stack.enter_context(
                    x11.process(
                        [
                            sys.executable,
                            "-m",
                            "tests.visual.backends.x11.run",
                            "--client",
                        ],
                        self.scratch / f"extra-client-{index}.log",
                        self.env,
                    )
                )
            if count:
                x11.wait_for(
                    lambda: (
                        sum(
                            w.get_name() == "BSD visual beta"
                            for w in self.observer.windows()
                        )
                        == count + 1
                    ),
                    "Additional fixture windows did not map",
                )
                time.sleep(0.3)
            yield

    def folder_stack(self, target: str) -> None:
        pointer = self.observer.pointer
        for label in ("first_open", "repeat_open"):
            self.move_away()
            zone = self.observer.item_center(target)
            pointer.move(*zone)
            time.sleep(0.15)
            self.popup_change(
                f"folder_stack.{label}",
                pointer.click,
                color=("visible_thumbnail", THUMBNAIL_COLOR, 12),
            )
            pointer.move(*self.observer.item_center("bsd-alpha.desktop"))
            x11.wait_for(
                lambda: not self.has_color(self.capture(POPUP), THUMBNAIL_COLOR, 12),
                "Folder stack did not close on moving to another dock item",
            )

    def seed(self, busy: bool) -> tuple[list[str], Path]:
        import cairo

        applications = Path(self.env["XDG_DATA_HOME"]) / "applications"
        base = (applications / "bsd-alpha.desktop").read_text()
        marker = applications / "tracked-icon.png"
        if not marker.exists():
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 64, 64)
            context = cairo.Context(surface)
            context.set_source_rgb(*(channel / 255 for channel in TRACKED_RGB))
            context.rectangle(4, 4, 56, 56)
            context.fill()
            surface.write_to_png(str(marker))
            desktop_file = applications / "bsd-beta.desktop"
            desktop_file.write_text(
                desktop_file.read_text().replace(
                    f"Icon={applications / 'fixture.png'}", f"Icon={marker}"
                )
            )
        extra_ids = (
            [f"benchmark-{index:02d}.desktop" for index in range(8)] if busy else []
        )
        for desktop_id in extra_ids:
            (applications / desktop_id).write_text(
                base.replace("BSD alpha", desktop_id.removesuffix(".desktop"))
            )
        folder = self.scratch / ("busy-folder" if busy else "small-folder")
        if not folder.exists():
            folder.mkdir()
            surface = cairo.ImageSurface(cairo.FORMAT_RGB24, 96, 96)
            context = cairo.Context(surface)
            context.set_source_rgb(*(channel / 255 for channel in THUMBNAIL_COLOR))
            context.paint()
            image = folder / "thumbnail-000.png"
            surface.write_to_png(str(image))
            for index in range(1, 32 if busy else 4):
                shutil.copyfile(image, folder / f"thumbnail-{index:03d}.png")
        pinned = [
            "bsd-alpha.desktop",
            "bsd-beta.desktop",
            "bsd-gamma.desktop",
            folder.as_uri(),
            CLOCK_ID,
            *extra_ids,
        ]
        if busy:
            pinned.extend(("applet://calculator", "applet://clippy"))
        return pinned, folder

    def run(self, trials: int, idle_seconds: float, topic: str) -> None:
        from tools.benchmarks import search_desktop, widgets

        startup = topic in {"all", "startup"}
        idle = topic in {"all", "idle"}
        popups = topic in {"all", "popups"}
        hover = topic in {"all", "hover"}
        search = topic in {"all", "search", "startup"}
        for busy in (False, True):
            self.profile = "busy" if busy else "small"
            pinned, folder = self.seed(busy)
            if search:
                search_desktop.seed(self)
            for trial in range(trials):
                self.trial = trial
                if startup or idle or popups:
                    self.move_away()
                    with self.dock(
                        "visible" if startup else topic,
                        {
                            "pinned": pinned,
                            "stack_unfold": "click",
                            "window_preview_thumbnails_enabled": True,
                        },
                    ) as (child, started, count):
                        if not self.startup(child, started, count, record=startup):
                            continue
                        if idle:
                            time.sleep(0.25)
                            self.idle(child, "idle.visible", idle_seconds)
                        if popups:
                            self.tooltips()
                if idle:
                    without_applets = [
                        item for item in pinned if not item.startswith("applet://")
                    ]
                    with self.dock("idle-control", {"pinned": without_applets}) as (
                        child,
                        started,
                        count,
                    ):
                        self.startup(child, started, count, record=False)
                        time.sleep(0.25)
                        self.idle(child, "idle.without_applets", idle_seconds)
                if popups:
                    self.move_away()
                    with self.dock(
                        "windows",
                        {
                            "pinned": pinned,
                            "tooltips_enabled": False,
                            "window_preview_thumbnails_enabled": True,
                        },
                    ) as (child, started, count):
                        self.startup(child, started, count, record=False)
                        self.folder_stack(folder.as_uri())
                        self.windows(2 if busy else 1)
                    widgets.tooltip(self)
                    widgets.stacks(self, folder)
                    widgets.preview_updates(self)
                if hover or idle:
                    self.hover_and_visibility(
                        pinned, idle_seconds=idle_seconds if idle else None, hover=hover
                    )
                if search:
                    self.move_away()
                    with self.dock(
                        "search",
                        {"pinned": pinned, "global_search_enabled": True},
                    ) as (child, started, count):
                        if not self.startup(
                            child,
                            started,
                            count,
                            workload="lifecycle.startup_search_enabled",
                        ):
                            continue
                        search_desktop.first_use(self)
                    if topic in {"all", "search"}:
                        widgets.search(self, 40 if busy else 8)
                if topic in {"all", "applets"}:
                    widgets.legacy_tray(self)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--host", required=True)
    parser.add_argument("--topic", default="all")
    parser.add_argument("--trials", required=True, type=int)
    parser.add_argument("--idle-seconds", required=True, type=float)
    args = parser.parse_args()
    observer = x11.Observer(args.scratch, None)
    desktop = Desktop(observer, args.target, args.scratch)
    environment = {
        "host": args.host,
        "os": platform.platform(),
        "python": platform.python_version(),
        "architecture": platform.machine(),
        "memory_bytes": psutil.virtual_memory().total,
        "logical_cpus": os.cpu_count(),
        "backend": "x11",
        "display": [x11.WIDTH, x11.HEIGHT],
        "capture": "X11 root pixels",
        "topic": args.topic,
        "poll_interval_ms": POLL_SECONDS * 1000,
        "hover_gap_budget_ms": HOVER_GAP_BUDGET_MS,
        "continuous_input_hz": RATE_HZ,
        "idle_seconds": args.idle_seconds,
        **observer.versions,
    }
    complete = False
    try:
        x11.wait_for(observer.composited, "Metacity compositing did not become ready")
        environment["window_manager"] = observer.window_manager()
        desktop.run(args.trials, args.idle_seconds, args.topic)
        complete = bool(desktop.rows) and all(
            row["status"] == "ok" for row in desktop.rows
        )
    finally:
        observer.close()
        args.result.write_text(
            json.dumps(
                {
                    "environment": environment,
                    "complete": complete,
                    "observations": desktop.rows,
                    "motion_traces": desktop.motion_traces,
                },
                indent=2,
            )
            + "\n"
        )
    return int(not complete)


if __name__ == "__main__":
    raise SystemExit(main())
