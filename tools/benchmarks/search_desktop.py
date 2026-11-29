"""Observe first Global Search activation through a real X11 shortcut."""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING

from tests.visual.backends.x11 import run as x11

if TYPE_CHECKING:
    from tools.benchmarks.native import Desktop

QUERY = "benchfixture"
SHORTCUT = ("Control_L", "Alt_L", "space")
RESULT_RGB = (151, 230, 31)


def seed(desktop: Desktop) -> None:
    import cairo

    applications = Path(desktop.env["XDG_DATA_HOME"]) / "applications"
    icon = applications / "benchmark-search.png"
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 64, 64)
    context = cairo.Context(surface)
    context.set_source_rgb(*(channel / 255 for channel in RESULT_RGB))
    context.rectangle(4, 4, 56, 56)
    context.fill()
    surface.write_to_png(str(icon))
    fixture = (
        (applications / "bsd-alpha.desktop")
        .read_text()
        .replace("Name=BSD alpha", "Name=Benchfixture")
    )
    fixture = fixture.replace(f"Icon={applications / 'fixture.png'}", f"Icon={icon}")
    (applications / "docking-bench-search.desktop").write_text(fixture)


def shortcut_ready(desktop: Desktop):
    from docking.search.config import DEFAULT_GLOBAL_SEARCH_SHORTCUT
    from docking.search.services.implementations.unix.x11_shortcuts import (
        _grab_keys,
        _load_library,
        parse_xdg_shortcut,
    )

    display = desktop.observer.pointer.display
    xlib = _load_library()
    root = xlib.XDefaultRootWindow(display)
    modifiers, name = parse_xdg_shortcut(DEFAULT_GLOBAL_SEARCH_SHORTCUT)
    keycode = xlib.XKeysymToKeycode(display, xlib.XStringToKeysym(name.encode()))
    assert keycode

    def grabbed() -> bool:
        try:
            _grab_keys(
                library=xlib,
                display=display,
                keycode=keycode,
                modifiers=(modifiers,),
                root=root,
            )
        except RuntimeError:
            return True
        xlib.XUngrabKey(display, keycode, modifiers, root)
        xlib.XSync(display, False)
        return False

    return grabbed


def first_use(desktop: Desktop) -> None:
    observer = desktop.observer
    pointer = observer.pointer
    screen = observer.screen
    assert screen is not None
    x11.wait_for(shortcut_ready(desktop), "Global Search shortcut was not registered")
    start = time.perf_counter_ns()
    pointer.key_chord(*SHORTCUT)

    def focused_palette() -> bool:
        observer.windows()
        active = screen.get_active_window()
        return bool(active is not None and active.get_name() == "Docking Search")

    if not desktop.observe(
        "search.first_use", start, {"palette_focused": focused_palette}
    ):
        return
    x, y, width, height = screen.get_active_window().get_geometry()
    region = (x, y, min(width, x11.WIDTH - x), min(height, x11.HEIGHT - y))

    def fixture_visible() -> bool:
        return desktop.has_color(desktop.capture(region), RESULT_RGB, minimum=20)

    if fixture_visible():
        raise RuntimeError("The query fixture was visible before text entry")

    measured_query = time.perf_counter_ns()
    for key in QUERY:
        pointer.key_chord(key)
    result_seen = 0

    def results_painted() -> bool:
        nonlocal result_seen
        if not fixture_visible():
            return False
        result_seen = time.perf_counter_ns()
        return True

    if desktop.observe(
        "search.first_use", measured_query, {"query_to_results_pixels": results_painted}
    ):
        desktop.record(
            "search.first_use",
            "shortcut_to_results_pixels",
            "ms",
            (result_seen - start) / 1e6,
        )
