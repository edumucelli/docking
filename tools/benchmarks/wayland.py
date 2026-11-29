"""Measure startup, hover and idle on a private headless Sway output."""

from __future__ import annotations

import argparse
import io
import json
import os
import platform
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import suppress
from pathlib import Path

import numpy as np
import psutil
from PIL import Image

from tests.visual.backends.x11 import run as fixtures
from tests.visual.shared.linux.probes.input_probe import connect_pointer
from tools.benchmarks.report import native_complete
from tools.benchmarks.runner import ROOT, revision


def session_environment(scratch: Path) -> dict[str, str]:
    env = fixtures.private_environment(scratch, "xfce")
    env.update(
        GDK_BACKEND="wayland",
        DOCKING_BACKEND="sway",
        XDG_SESSION_TYPE="wayland",
        XDG_CURRENT_DESKTOP="sway",
        WLR_BACKENDS="headless",
        WLR_RENDERER="pixman",
        WLR_LIBINPUT_NO_DEVICES="1",
        WLR_HEADLESS_OUTPUTS="1",
        DOCKING_LOG_LEVEL="INFO",
    )
    data = scratch / "system-data"
    data.mkdir()
    for name in ("icons", "mime", "glycin-loaders"):
        source = Path("/usr/share") / name
        if source.is_dir():
            (data / name).symlink_to(source, target_is_directory=True)
    env["XDG_DATA_DIRS"] = str(data)
    return env


def observe(
    args: argparse.Namespace,
    scratch: Path,
    environment: dict[str, object],
    observations: list[dict[str, object]],
) -> None:
    from gi.repository import Gio, GLib

    env = session_environment(scratch)
    fixtures.seed(env)
    config = fixtures.dock_config({"zoom_enabled": True, "tooltips_enabled": False})
    fixtures.write_dock_config(env, config)
    sway_config = scratch / "sway.conf"
    sway_config.write_text(
        f"output HEADLESS-1 resolution {fixtures.WIDTH}x{fixtures.HEIGHT}"
        " position 0,0\n"
        "xwayland disable\n"
    )
    with fixtures.process(
        ["sway", "--config", str(sway_config)], scratch / "sway.log", env
    ) as sway:
        runtime = Path(env["XDG_RUNTIME_DIR"])

        def compositor_socket(pattern: str):
            if sway.poll() is not None:
                raise RuntimeError((scratch / "sway.log").read_text(errors="replace"))
            return next(
                (path for path in runtime.glob(pattern) if path.is_socket()), None
            )

        display_path = fixtures.wait_for(
            lambda: compositor_socket("wayland-*"), "Sway display socket did not appear"
        )
        env["WAYLAND_DISPLAY"] = display_path.name
        env["SWAYSOCK"] = str(
            fixtures.wait_for(
                lambda: compositor_socket("sway-ipc.*.sock"),
                "Sway IPC socket did not appear",
            )
        )
        subprocess.run(
            ["swaymsg", "-t", "get_outputs"],
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
            timeout=4,
        )
        os.environ.update(
            XDG_RUNTIME_DIR=env["XDG_RUNTIME_DIR"], WAYLAND_DISPLAY=display_path.name
        )
        display, pointer = connect_pointer()
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

            def item_count():
                return bus.call_sync(
                    "org.docking.Docking",
                    "/org/docking/Docking",
                    "org.docking.Docking.Items1",
                    "GetCount",
                    GLib.Variant("()", ()),
                    None,
                    Gio.DBusCallFlags.NO_AUTO_START,
                    100,
                    None,
                ).unpack()

            def move(x: int, y: int) -> None:
                pointer.motion_absolute(
                    int(time.monotonic() * 1000) & 0xFFFFFFFF,
                    x,
                    y,
                    fixtures.WIDTH,
                    fixtures.HEIGHT,
                )
                pointer.frame()
                display.roundtrip()

            def capture():
                area = f"0,{fixtures.HEIGHT - 90} {fixtures.WIDTH}x90"
                data = subprocess.check_output(
                    ["grim", "-g", area, "-t", "ppm", "-"], env=env, timeout=4
                )
                with Image.open(io.BytesIO(data)) as image:
                    return np.array(image.convert("RGB"))

            def record(trial, workload, metric, value, unit="ms"):
                observations.append(
                    {
                        "profile": "small",
                        "trial": trial,
                        "workload": workload,
                        "metric": metric,
                        "value": value,
                        "unit": unit,
                        "status": "ok" if value is not None else "timeout",
                    }
                )

            capture()
            environment["compositor"] = subprocess.check_output(
                ["sway", "--version"], text=True
            ).strip()
            for trial in range(args.trials):
                move(fixtures.WIDTH // 2, fixtures.HEIGHT // 2)
                log = scratch / "dock.log"
                launch = [
                    sys.executable,
                    "-c",
                    (
                        "import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); "
                        "runpy.run_module('docking.launcher', run_name='__main__')"
                    ),
                    str(args.target),
                ]
                started = time.perf_counter_ns()
                with fixtures.process(launch, log, env, cwd=args.target) as child:
                    pixels = ready = None
                    while time.perf_counter_ns() - started < 10_000_000_000:
                        if child.poll() is not None:
                            raise RuntimeError(log.read_text(errors="replace"))
                        if pixels is None and np.any(
                            np.all(capture() == fixtures.FIXTURE_ICON_RGB, axis=2)
                        ):
                            pixels = (time.perf_counter_ns() - started) / 1e6
                        if ready is None:
                            with suppress(GLib.Error):
                                if item_count() == (len(config["pinned"]),):
                                    ready = (time.perf_counter_ns() - started) / 1e6
                        if pixels is not None and ready is not None:
                            break
                        time.sleep(0.008)
                    record(trial, "lifecycle.startup", "first_dock_pixels", pixels)
                    record(trial, "lifecycle.startup", "functional_readiness", ready)
                    if pixels is None or ready is None:
                        raise RuntimeError(log.read_text(errors="replace"))
                    before = capture()
                    rows, columns = np.nonzero(
                        np.all(before == fixtures.FIXTURE_ICON_RGB, axis=2)
                    )
                    if not columns.size:
                        raise RuntimeError(
                            "Dock fixture icons disappeared before hover"
                        )
                    x = int(np.median(columns))
                    y = fixtures.HEIGHT - 90 + int(np.median(rows))
                    started = time.perf_counter_ns()
                    move(x, y)
                    latency = None
                    while time.perf_counter_ns() - started < 2_000_000_000:
                        changed = np.count_nonzero(np.any(before != capture(), axis=2))
                        if changed >= 80:
                            latency = (time.perf_counter_ns() - started) / 1e6
                            break
                        time.sleep(0.008)
                    record(trial, "hover.zoom", "first_change", latency)

                    move(fixtures.WIDTH // 2, fixtures.HEIGHT // 2)
                    time.sleep(0.5)
                    process = psutil.Process(child.pid)
                    start_cpu = process.cpu_times()
                    began = time.perf_counter()
                    time.sleep(args.idle_seconds)
                    stop_cpu = process.cpu_times()
                    elapsed = time.perf_counter() - began
                    cpu = (
                        stop_cpu.user
                        + stop_cpu.system
                        - start_cpu.user
                        - start_cpu.system
                    )
                    record(
                        trial,
                        "idle.visible",
                        "dock_cpu_per_second",
                        1000 * cpu / elapsed,
                        "ms/s",
                    )
                    record(
                        trial,
                        "idle.visible",
                        "resident_memory",
                        process.memory_info().rss / 2**20,
                        "MiB",
                    )
                    child.send_signal(signal.SIGTERM)
                    if child.wait(timeout=10) != 0:
                        raise RuntimeError(log.read_text(errors="replace"))
                    if "Selected session backend: sway (" not in log.read_text(
                        errors="replace"
                    ):
                        raise RuntimeError(
                            "The requested Sway desktop backend was not active"
                        )
        finally:
            display.disconnect()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--host", choices=("primary", "secondary", "ci"), required=True)
    parser.add_argument("--trials", type=int, default=6)
    parser.add_argument("--idle-seconds", type=float, default=2.0)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.worker:
        return subprocess.call(
            [
                "dbus-run-session",
                "--",
                sys.executable,
                "-m",
                "tools.benchmarks.wayland",
                *sys.argv[1:],
                "--worker",
            ]
        )
    args.target = args.target.resolve()
    if not (args.target / "docking" / "launcher.py").is_file():
        parser.error("--target must point to a Docking checkout")
    if args.trials < 1 or not 0 < args.idle_seconds < float("inf"):
        parser.error("Use a positive number of trials and idle seconds")
    args.output.mkdir(parents=True, exist_ok=True)
    if any(args.output.iterdir()):
        parser.error("--output must be empty")
    metadata = {
        "docking_commit": revision(args.target),
        "harness_commit": revision(ROOT),
        "host": args.host,
        "architecture": platform.machine(),
        "os": platform.platform(),
        "python": platform.python_version(),
        "native_trials": args.trials,
    }
    (args.output / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
    environment = {
        "host": args.host,
        "backend": "sway",
        "renderer": "pixman",
        "capture": "Grim output pixels",
        "idle_seconds": args.idle_seconds,
        "display": [fixtures.WIDTH, fixtures.HEIGHT],
    }
    observations: list[dict[str, object]] = []
    result = {
        "environment": environment,
        "observations": observations,
        "complete": False,
    }
    try:
        with tempfile.TemporaryDirectory(prefix="docking-benchmark-sway-") as directory:
            observe(args, Path(directory), environment, observations)
        result["complete"] = native_complete({"observations": observations})
    finally:
        (args.output / "native.json").write_text(json.dumps(result, indent=2) + "\n")
    return int(not result["complete"])


if __name__ == "__main__":
    raise SystemExit(main())
