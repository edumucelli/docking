"""Calibrated timings against a Docking checkout, with display-free fixtures."""

from __future__ import annotations

import sys
import tempfile
from dataclasses import replace
from importlib import import_module
from itertools import cycle
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pyperf

from tools.benchmarks.search_fixture import FixtureSearchProvider


def select_checkout(path: Path) -> None:
    import_module("tests")  # Keep fixture code on the harness revision.
    sys.path.insert(0, str(path.resolve()))
    import docking

    if not Path(docking.__file__).resolve().is_relative_to(path.resolve()):
        raise RuntimeError("Docking was imported from outside the benchmark checkout")


def register_search(runner: pyperf.Runner, size: int) -> None:
    from docking.search.coordinator import SearchCoordinator
    from docking.search.matcher import match_text
    from docking.search.types import SearchBatch, SearchIdentity, SearchResult

    names = tuple(f"Fixture Image Editor {index:04d}" for index in range(size))
    queries = ("Fixture Image Editor 0001", "fie", "missing")

    def match():
        return [match_text(query, name) for query in queries for name in names]

    assert match_text(queries[0], names[1]) is not None
    assert match_text(queries[1], names[1]) is not None
    assert match_text(queries[2], names[1]) is None

    coordinator = SearchCoordinator(
        (FixtureSearchProvider(provider) for provider in ("apps", "files")),
        rank_adjuster=lambda _result, _query: 0,
    )
    batches = {
        provider: tuple(
            SearchResult(identity=SearchIdentity(provider, str(index)), title=name)
            for index, name in enumerate(names)
        )
        for provider in ("apps", "files")
    }

    def merge():
        request = coordinator.begin("fixture")
        for provider, results in batches.items():
            coordinator.apply_batch(
                SearchBatch.replace(provider, request.generation, results)
            )
        return coordinator.snapshot().results

    assert merge()
    runner.bench_func(f"search.match.{size}", match)
    runner.bench_func(f"search.merge.{size}", merge)


def register_rendering(runner: pyperf.Runner, count: int, scale: int) -> None:
    import cairo
    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf

    from docking.core.config import Config
    from docking.core.items import DockItem
    from docking.core.theme import Theme
    from docking.ui.autohide import HideState
    from docking.ui.geometry import build_geometry_frame
    from docking.ui.renderer import DockRenderer, RenderState

    icon_size = 48
    width, height = 1280, 112
    config = Config(icon_size=icon_size, zoom_enabled=True, zoom_percent=1.5)
    theme = Theme.load("default", icon_size)
    items = []
    for index in range(count):
        size = icon_size * scale
        icon = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, size, size)
        assert icon is not None
        icon.fill((0x3030A0FF + index * 0x05050000) & 0xFFFFFFFF)
        items.append(
            DockItem(
                desktop_id=f"fixture-{index}.desktop",
                icon=icon,
                is_running=index % 2 == 0,
            )
        )
    cursor_positions = range(width // 2 - 60, width // 2 + 61, 12)

    def geometry():
        return tuple(
            build_geometry_frame(
                items, config, theme, width, height, cursor, HideState.VISIBLE
            )
            for cursor in cursor_positions
        )

    frames = geometry()
    assert all(len(frame.item_geometries) == count for frame in frames)
    states = [RenderState(cursor_main=cursor) for cursor in cursor_positions]
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * scale, height * scale)
    surface.set_device_scale(scale, scale)
    context = cairo.Context(surface)
    widget = SimpleNamespace(
        get_allocation=lambda: SimpleNamespace(width=width, height=height)
    )

    def draw(renderer):
        for frame, state in zip(frames, states, strict=True):
            renderer.draw(
                cr=context,
                widget=widget,
                frame=frame,
                config=config,
                theme=theme,
                state=state,
            )
        surface.flush()

    renderer = DockRenderer()
    draw(renderer)
    assert any(surface.get_data())
    label = f"{count}items.{scale}x"
    runner.bench_func(f"geometry.hover_sweep.{label}", geometry)
    runner.bench_func(f"cairo.warm_hover_sweep.{label}", draw, renderer)
    runner.bench_func(
        f"cairo.rebuild_hover_sweep.{label}", lambda: draw(DockRenderer())
    )


def register_files(runner: pyperf.Runner, root: Path, count: int) -> None:
    from gi.repository import Gtk

    from docking.core.config import Config, PinnedEntry
    from docking.search.services.recent_files import RecentFilesCatalog
    from docking.ui.folder.browser import FolderBrowser, FolderPrefs
    from tests.platform_factories import make_target_service
    from tests.search.services.test_recent_files import _FakeRecentItem

    folder = root / f"files-{count}"
    folder.mkdir()
    for index in range(count):
        (folder / f"fixture-{index:04d}.txt").write_text("Docking benchmark")

    loader = SimpleNamespace(resolve_file_icon=lambda **_kwargs: None)
    targets = make_target_service(icon_loader=loader)
    browser = FolderBrowser(target_service=targets)
    prefs = FolderPrefs()

    def folder_rows():
        return browser.list_directory(target=str(folder), prefs=prefs, icon_limit=0)

    def enumerate_folder():
        browser.invalidate_target(str(folder))
        return folder_rows()

    assert len(enumerate_folder()) == count
    runner.bench_func(f"folder.enumerate.{count}", enumerate_folder)
    runner.bench_func(f"folder.cached_listing.{count}", folder_rows)

    recent_items = [
        _FakeRecentItem(path.name, path.as_uri(), index, exists=index % 5 != 0)
        for index, path in enumerate(sorted(folder.iterdir()))
    ]
    recent = RecentFilesCatalog(target_service=targets)
    manager = cast(Gtk.RecentManager, SimpleNamespace(get_items=lambda: recent_items))
    recent._manager_factory = lambda: manager
    recent.refresh()
    assert recent.snapshot()
    runner.bench_func(f"recent_files.filter.{count}", recent.refresh)

    path = root / f"dock-{count}.json"
    config = Config(
        pinned=[
            PinnedEntry("app", f"fixture-{index}.desktop") for index in range(count)
        ]
    )
    config.save(path)
    assert len(Config.load(path).pinned) == count
    runner.bench_func(f"config.load.{count}", Config.load, path)
    runner.bench_func(f"config.save.{count}", config.save, path)


def register_catalog(runner: pyperf.Runner, root: Path, count: int) -> None:
    from docking.applets.services import AppletServices
    from docking.core.config import Config, PinnedEntry
    from docking.platform.applications.recents import (
        RecentApplications,
        RecentApplicationsPersistence,
    )
    from docking.platform.applications.running import RunningAppInfo
    from tests.platform_factories import (
        make_application_registry,
        make_dock_model,
        make_target_service,
    )

    directory = root / f"catalog-{count}"
    directory.mkdir()
    desktop_ids = tuple(f"fixture-{index:04d}.desktop" for index in range(count))
    for index, desktop_id in enumerate(desktop_ids):
        (directory / desktop_id).write_text(
            f"[Desktop Entry]\nType=Application\nName=Fixture {index}\nExec=/bin/true\n"
        )
    registry = make_application_registry(
        application_source=lambda: (), desktop_directories_source=lambda: (directory,)
    )
    registry.refresh()
    assert len(registry.snapshot()) == count
    runner.bench_func(f"applications.discover.{count}", registry.refresh)

    config = Config(
        pinned=[PinnedEntry("app", desktop_id) for desktop_id in desktop_ids[:4]],
        show_recent_apps=False,
    )
    loader = SimpleNamespace(
        load_desktop_icon=lambda **_kwargs: None,
        load_icon=lambda **_kwargs: None,
        load_icon_file=lambda **_kwargs: None,
    )
    model = make_dock_model(
        config=config,
        applet_services=AppletServices(),
        application_registry=registry,
        application_launcher=None,
        icon_loader=loader,
        target_service=make_target_service(
            icon_loader=loader, application_registry=registry
        ),
        recent_applications=RecentApplications(
            registry, RecentApplicationsPersistence(config)
        ),
    )
    running = {
        desktop_id: RunningAppInfo(count=2, active=index == 2, urgent=index == 3)
        for index, desktop_id in enumerate(desktop_ids[: min(24, count // 4)])
    }
    focused = {
        desktop_id: replace(state, active=index == 3)
        for index, (desktop_id, state) in enumerate(running.items())
    }

    def update():
        model.update_running(running)
        model.update_running(focused)
        model.update_running({})

    update()
    assert len(model.pinned_items) == 4
    runner.bench_func(f"window_model.open_focus_close_batch.{len(running)}", update)


def register_applets(runner: pyperf.Runner) -> None:
    from gi.repository import Gio, GLib

    from docking.applets.platform import AppletBackendFactories
    from docking.applets.systemmonitor.applet import SystemMonitorApplet
    from docking.applets.systemmonitor.state import (
        parse_proc_meminfo,
        parse_proc_stat,
    )
    from docking.core.config import Config
    from docking.platform.tray.implementations.unix.status_notifier import (
        StatusNotifierBackend,
    )
    from tests.applets.systemmonitor_support import DeferredSensors
    from tests.platform_factories import make_applet_platform

    loads = cycle((10, 90))
    temperatures = cycle((40.0, 60.0))
    active = 100
    idle = 100

    def cpu_sample():
        nonlocal active, idle
        load = next(loads)
        active += load
        idle += 100 - load
        return parse_proc_stat(f"cpu {active} 0 0 {idle} 0 0 0\n")

    backend = SimpleNamespace(
        cpu_sample=cpu_sample,
        memory_fraction=lambda: parse_proc_meminfo(
            "MemTotal: 1000 kB\nMemAvailable: 750 kB\n"
        ),
        temperature_reader=lambda: SimpleNamespace(read=lambda: next(temperatures)),
    )
    factories = cast(
        AppletBackendFactories,
        SimpleNamespace(
            systemmonitor=lambda: backend,
            gpu=lambda: SimpleNamespace(read=lambda: None),
        ),
    )
    applet = SystemMonitorApplet(
        48,
        Config(applet_prefs={"systemmonitor": {"show_disk": False}}),
        platform_services=make_applet_platform(backends=factories),
    )
    sensors = DeferredSensors()
    applet._worker = sensors.worker

    def update_monitor():
        applet._tick()
        sensors.read()
        sensors.publish()

    applet.start(lambda: None)
    try:
        update_monitor()
        assert applet.item.icon is not None and "40" in applet.item.name
        runner.bench_func("applet.system_monitor.update", update_monitor)
    finally:
        applet.stop()

    addresses = [f"org.fixture.Icon{index}/StatusNotifierItem" for index in range(16)]
    registration = GLib.Variant("(v)", (GLib.Variant("as", addresses),))
    owner = GLib.Variant("(b)", (True,))
    pixmaps = cycle(
        GLib.Variant(
            "(a{sv})",
            ({"IconPixmap": GLib.Variant("a(iiay)", [(32, 32, bytes(rgb) * 1024)])},),
        )
        for rgb in ((255, 40, 80, 120), (255, 150, 120, 50))
    )
    current_pixmaps = next(pixmaps)

    def call_sync(_service, _path, _interface, method, *_args):
        nonlocal current_pixmaps
        if method == "GetAll":
            return current_pixmaps
        if method == "Get":
            current_pixmaps = next(pixmaps)
            return registration
        return {"NameHasOwner": owner, "RegisterStatusNotifierHost": None}[method]

    tray = StatusNotifierBackend()
    tray._bus = cast(
        Gio.DBusConnection,
        SimpleNamespace(call_sync=call_sync, get_unique_name=lambda: ":1.1"),
    )
    state = tray.get_state()
    assert len(state.items) == len(addresses)
    assert all(item.icon_pixmap is not None for item in state.items)
    runner.bench_func("tray.status_notifier.icon_burst", tray.get_state)


def main() -> None:
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")

    def worker_args(command: list[str], args) -> None:
        command.extend(("--target", str(args.target), "--topic", args.topic))

    runner = pyperf.Runner(
        program_args=("-m", "tools.benchmarks.components"), add_cmdline_args=worker_args
    )
    runner.argparser.add_argument("--target", type=Path, required=True)
    runner.argparser.add_argument("--topic", default="all")
    args = runner.parse_args()
    select_checkout(args.target)
    with tempfile.TemporaryDirectory(prefix="docking-component-bench-") as directory:
        root = Path(directory)
        for count in (32, 256):
            if args.topic in {"all", "search"}:
                register_search(runner, count)
            if args.topic in {"all", "files"}:
                register_files(runner, root, count)
            if args.topic in {"all", "catalog"}:
                register_catalog(runner, root, count)
        if args.topic in {"all", "hover"}:
            for count, scale in ((6, 1), (20, 2)):
                register_rendering(runner, count, scale)
        if args.topic in {"all", "applets"}:
            register_applets(runner)


if __name__ == "__main__":
    main()
