"""Deterministic rendered states used by screenshot regression tests."""

from __future__ import annotations

import math
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gtk

from docking.core.items import FOLDER_KIND, DockItem
from docking.core.position import Position
from docking.core.theme import Theme
from docking.platform.backends.base import PreviewImage, Rect, WindowId, WindowSnapshot
from docking.platform.backends.reduced.services import ReducedSurfaceService
from docking.search.coordinator import SearchSnapshot
from docking.search.types import (
    SearchAction,
    SearchIdentity,
    SearchPreview,
    SearchQuery,
    SearchResult,
)
from docking.search.ui.window import SearchWindow
from docking.ui.autohide import HideState
from docking.ui.folder.browser import FolderRow
from docking.ui.folder.stack import FolderStackController
from docking.ui.geometry import build_geometry_frame, compute_dock_cross_metrics
from docking.ui.menu import MenuHandler
from docking.ui.preview import THUMB_H, THUMB_W, PreviewPopup
from docking.ui.renderer import DockRenderer, RenderState
from docking.ui.stack import StackContent, StackEntry
from docking.ui.tooltip import TooltipManager
from tests.ui.preview_support import PreviewHarness, settle_gtk

DOCK_CASES = (
    "dock-bottom-idle",
    "dock-bottom-hovered",
    "dock-bottom-hidden",
    "dock-bottom-item-inserting",
    "dock-bottom-drag-insert-gap",
    "dock-bottom-click-frame",
    "dock-bottom-launch-frame",
    "dock-bottom-urgent-bounce-frame",
    "dock-bottom-combined-bounce-frame",
    "dock-bottom-urgent-hidden",
)
POSITION_CHANGE_CASES = ("dock-position-change-right-to-top",)
ALIGNMENT_CASES = ("dock-bottom-left-zoomed", "dock-right-bottom-aligned")
FOLDER_STACK_CASES = (
    "folder-stack-open-bottom",
    "folder-stack-hover-item-bottom",
)
SHORT_STACK_CASES = (
    "item-stack-two-items-bottom",
    "item-stack-three-items-bottom",
)
RECENTFILES_STACK_CASES = ("recentfiles-stack-images-bottom",)
POPUP_CASES = (
    "tooltip-open-bottom",
    "preview-popup-open-bottom",
    "preview-popup-transparent-checkerboard",
    "preview-popup-overflow-bottom",
    "preview-popup-overflow-left",
    "preview-popup-reused-one",
)
SEARCH_CASES = (
    "search-palette-results",
    "search-palette-actions",
    "search-palette-preview",
    "search-palette-image-preview",
)
VISUAL_CASES = (
    DOCK_CASES
    + POSITION_CHANGE_CASES
    + ALIGNMENT_CASES
    + FOLDER_STACK_CASES
    + SHORT_STACK_CASES
    + RECENTFILES_STACK_CASES
    + POPUP_CASES
    + SEARCH_CASES
)

DOCK_WIDTH = 420
DOCK_HEIGHT = 90
STACK_WIDTH = 360
STACK_HEIGHT = 540
ICON_SIZE = 48


class _WidgetAllocation:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height


class _FakeWidget:
    def __init__(self, width: int, height: int) -> None:
        self._allocation = _WidgetAllocation(width=width, height=height)

    def get_allocation(self) -> _WidgetAllocation:
        return self._allocation


def _rgba_fill(red: int, green: int, blue: int) -> int:
    return (red & 0xFF) << 24 | (green & 0xFF) << 16 | (blue & 0xFF) << 8 | 0xFF


def _pixbuf(size: int, *, red: int, green: int, blue: int) -> GdkPixbuf.Pixbuf:
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, size, size)
    pixbuf.fill(_rgba_fill(red, green, blue))
    return pixbuf


def _renderer_config() -> SimpleNamespace:
    return SimpleNamespace(
        pos=Position.BOTTOM,
        icon_size=ICON_SIZE,
        zoom_percent=2.0,
        zoom_enabled=True,
        additional_distance_from_edge=0,
        show_window_count_numbers=False,
        show_launcher_badges=True,
        show_launcher_progress=True,
        applet_prefs={},
    )


def _renderer_items() -> list[DockItem]:
    return [
        DockItem(
            desktop_id="firefox.desktop",
            name="Firefox",
            icon=_pixbuf(ICON_SIZE, red=235, green=94, blue=55),
            is_running=True,
            is_active=True,
            instance_count=2,
        ),
        DockItem(
            desktop_id="code.desktop",
            name="Code",
            icon=_pixbuf(ICON_SIZE, red=60, green=132, blue=241),
            is_running=True,
            instance_count=1,
        ),
        DockItem(
            desktop_id="music.desktop",
            name="Music",
            icon=_pixbuf(ICON_SIZE, red=60, green=187, blue=96),
        ),
    ]


def _draw_renderer_case(case_name: str) -> cairo.ImageSurface:
    theme = Theme.load("default", ICON_SIZE)
    config = _renderer_config()
    items = _renderer_items()
    dock_height = DOCK_HEIGHT
    hovered_id = ""
    hide_state: HideState | None = None
    hide_offset = 0.0
    zoom_progress = 1.0
    drop_insert_index = -1
    frame_count = 2
    now_us = 1_000_000
    click_duration_us = theme.click_time_ms * 1000
    launch_duration_us = theme.launch_bounce_time_ms * 1000
    urgent_duration_us = theme.urgent_bounce_time_ms * 1000

    if case_name == "dock-bottom-hovered":
        hovered_id = "code.desktop"
        frame_count = 8
    elif case_name == "dock-bottom-hidden":
        hide_state = HideState.HIDDEN
        hide_offset = 1.0
        zoom_progress = 0.0
    elif case_name == "dock-bottom-item-inserting":
        items[2].insert_factor = 0.5
    elif case_name == "dock-bottom-drag-insert-gap":
        drop_insert_index = 1
    elif case_name == "dock-bottom-click-frame":
        items[1].last_clicked = now_us - click_duration_us // 2
    elif case_name == "dock-bottom-launch-frame":
        items[1].last_launched = now_us - launch_duration_us // 4
    elif case_name == "dock-bottom-urgent-bounce-frame":
        items[0].is_urgent = True
        items[0].last_urgent = now_us - urgent_duration_us // 2
        dock_height = compute_dock_cross_metrics(
            icon_size=ICON_SIZE,
            zoom=config.zoom_percent,
            theme=theme,
        ).surface_extent
    elif case_name == "dock-bottom-combined-bounce-frame":
        hovered_id = "code.desktop"
        items[1].is_urgent = True
        items[1].last_launched = now_us - launch_duration_us // 4
        items[1].last_urgent = now_us - urgent_duration_us // 2
        dock_height = compute_dock_cross_metrics(
            icon_size=ICON_SIZE,
            zoom=config.zoom_percent,
            theme=theme,
        ).surface_extent
    elif case_name == "dock-bottom-urgent-hidden":
        hide_state = HideState.HIDDEN
        hide_offset = 1.0
        zoom_progress = 0.0
        items[0].last_urgent = 95_000
    else:
        assert case_name == "dock-bottom-idle"

    cursor_main = 210.0 if hovered_id else -1_000_000.0
    render_state = RenderState(
        hide_offset=hide_offset,
        drop_insert_index=drop_insert_index,
        hovered_id=hovered_id,
        cursor_main=cursor_main,
    )
    frame = build_geometry_frame(
        items=items,
        config=config,
        theme=theme,
        window_w=DOCK_WIDTH,
        window_h=dock_height,
        cursor_main=cursor_main,
        autohide_state=hide_state,
        zoom_progress=zoom_progress,
        hide_offset=hide_offset,
        drop_insert_index=drop_insert_index,
    )
    renderer = DockRenderer()
    widget = _FakeWidget(width=DOCK_WIDTH, height=dock_height)

    def _paint_frame() -> cairo.ImageSurface:
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, DOCK_WIDTH, dock_height)
        cr = cairo.Context(surface)
        renderer.draw(
            cr=cr,
            widget=widget,
            frame=frame,
            config=config,
            theme=theme,
            state=render_state,
        )
        return surface

    with patch("docking.ui.renderer.GLib.get_monotonic_time", return_value=now_us):
        surface = _paint_frame()
        for _ in range(frame_count - 1):
            surface = _paint_frame()
    return surface


def _draw_position_change_case() -> cairo.ImageSurface:
    theme = Theme.load("default", ICON_SIZE)
    config = _renderer_config()
    items = _renderer_items()
    renderer = DockRenderer()
    cross_extent = compute_dock_cross_metrics(
        icon_size=ICON_SIZE,
        zoom=config.zoom_percent,
        theme=theme,
    ).surface_extent

    def paint(pos: Position, width: int, height: int) -> cairo.ImageSurface:
        config.pos = pos
        frame = build_geometry_frame(
            items=items,
            config=config,
            theme=theme,
            window_w=width,
            window_h=height,
            cursor_main=-1_000_000.0,
            autohide_state=None,
        )
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        renderer.draw(
            cr=cairo.Context(surface),
            widget=_FakeWidget(width=width, height=height),
            frame=frame,
            config=config,
            theme=theme,
            state=RenderState(cursor_main=-1_000_000.0),
        )
        return surface

    with patch("docking.ui.renderer.GLib.get_monotonic_time", return_value=1_000_000):
        paint(Position.RIGHT, cross_extent, 800)
        paint(Position.TOP, cross_extent, 800)
        return paint(Position.TOP, 1280, cross_extent)


def _draw_alignment_case(case_name: str) -> cairo.ImageSurface:
    config = _renderer_config()
    theme = Theme.load("default", ICON_SIZE)
    items = _renderer_items()
    horizontal = case_name == "dock-bottom-left-zoomed"
    config.pos = Position.BOTTOM if horizontal else Position.RIGHT
    config.dock_alignment = 0.0 if horizontal else 1.0
    width, height = (420, 187) if horizontal else (187, 420)
    cursor = -1.0
    if horizontal:
        resting = build_geometry_frame(
            items=items,
            config=config,
            theme=theme,
            window_w=width,
            window_h=height,
            cursor_main=-1.0,
            autohide_state=None,
        )
        first = resting.item_geometries[0].draw_rect
        cursor = first.x + first.w / 2
    frame = build_geometry_frame(
        items=items,
        config=config,
        theme=theme,
        window_w=width,
        window_h=height,
        cursor_main=cursor,
        autohide_state=None,
    )
    state = RenderState(
        hovered_id=items[0].desktop_id if horizontal else "", cursor_main=cursor
    )
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    renderer = DockRenderer()
    with patch("docking.ui.renderer.GLib.get_monotonic_time", return_value=1_000_000):
        for _ in range(8):
            renderer.draw(
                cr=cairo.Context(surface),
                widget=_FakeWidget(width, height),
                frame=frame,
                config=config,
                theme=theme,
                state=state,
            )
    return surface


def _folder_stack_handler() -> MenuHandler:
    config = SimpleNamespace(
        lock_icons=False,
        hide_mode="autohide",
        window_preview_thumbnails_enabled=True,
        tooltips_enabled=True,
        monitor_index=-1,
        active_display=False,
        current_workspace_only=False,
        anchor_applets=False,
        anchor_files=False,
        theme="default",
        icon_size=ICON_SIZE,
        pos=Position.BOTTOM,
        position=Position.BOTTOM,
        item_prefs={},
        save=MagicMock(),
    )
    target_service = MagicMock()
    target_service.default_directory_app_name.return_value = "Caja"
    runtime = MagicMock()
    folder_stack = FolderStackController(
        config=config,
        runtime=runtime,
        dock_window=runtime.window,
        target_service=target_service,
    )
    handler = MenuHandler(
        about=MagicMock(),
        settings=MagicMock(),
        runtime=runtime,
        model=MagicMock(),
        config=config,
        window_tracker=MagicMock(),
        preview_service=MagicMock(),
        folder_stack=folder_stack,
        diagnostics=MagicMock(),
        dock_window=MagicMock(),
        search=MagicMock(),
        application_registry=MagicMock(),
        application_launcher=MagicMock(),
        target_service=target_service,
        file_actions=MagicMock(),
        edit_launcher_shortcut=MagicMock(),
    )
    handler._folder_stack._folder_stack_position_value = "bottom"
    handler._folder_stack._browser.target_state = lambda _target: "ok"
    return handler


def _folder_stack_rows() -> list[FolderRow]:
    names = [
        ("Documents", (235, 94, 55)),
        ("Design", (60, 132, 241)),
        ("Notes", (60, 187, 96)),
        ("Invoices", (201, 162, 39)),
        ("Sketches", (168, 85, 247)),
        ("Trips", (36, 153, 170)),
        ("Ideas", (237, 100, 166)),
        ("Photos", (244, 114, 182)),
        ("doc", (89, 89, 233)),
        ("Archive", (90, 90, 90)),
        ("Exports", (240, 150, 60)),
    ]
    rows: list[FolderRow] = []
    for name, (red, green, blue) in names:
        rows.append(
            FolderRow(
                target=f"file:///tmp/docs/{name.lower()}",
                name=name,
                kind="directory",
                is_dir=True,
                has_children=True,
                size=0,
                created=0,
                modified=0,
                icon=_pixbuf(ICON_SIZE, red=red, green=green, blue=blue),
            )
        )
    return rows


def _recentfiles_stack_entries() -> tuple[StackEntry, ...]:
    """Mixed image and document fixtures, independent of the installed icon theme."""
    entries = []
    for name in ("Holiday.jpeg", "Screenshot.png", "Report.txt", "Transparent.png"):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, ICON_SIZE, ICON_SIZE)
        cr = cairo.Context(surface)
        if name == "Report.txt":
            cr.set_source_rgb(0.96, 0.96, 0.96)
            cr.rectangle(8, 2, 32, 44)
            cr.fill()
            cr.set_source_rgb(0.55, 0.55, 0.55)
            for y in range(12, 38, 5):
                cr.rectangle(13, y, 22, 1)
                cr.fill()
        elif name == "Screenshot.png":
            cr.set_source_rgb(0.08, 0.12, 0.16)
            cr.paint()
            for y in range(7, 42, 5):
                cr.set_source_rgb(0.3, 0.55, 0.8)
                cr.rectangle(5, y, 24 + y % 12, 2)
                cr.fill()
        else:
            sky = cairo.LinearGradient(0, 0, 0, ICON_SIZE)
            sky.add_color_stop_rgb(0, 0.25, 0.6, 0.9)
            sky.add_color_stop_rgb(1, 0.8, 0.92, 1)
            cr.set_source(sky)
            cr.paint()
            cr.set_source_rgb(0.23, 0.5, 0.26)
            cr.move_to(0, 35)
            cr.line_to(16, 20)
            cr.line_to(35, 38)
            cr.line_to(48, 29)
            cr.line_to(48, 48)
            cr.line_to(0, 48)
            cr.fill()
            if name == "Transparent.png":
                cr.set_operator(cairo.OPERATOR_CLEAR)
                cr.arc(24, 24, 8, 0, math.tau)
                cr.fill()
        entries.append(
            StackEntry(
                key=name,
                label=name,
                icon=Gdk.pixbuf_get_from_surface(surface, 0, 0, ICON_SIZE, ICON_SIZE),
                activate=lambda: None,
                thumbnail_style=name != "Report.txt",
            )
        )
    return tuple(entries)


def _draw_folder_stack_case(case_name: str) -> cairo.ImageSurface:
    handler = _folder_stack_handler()
    folder_item = DockItem(
        desktop_id="file:///tmp/docs",
        kind=FOLDER_KIND,
        target="file:///tmp/docs",
    )
    rows = _folder_stack_rows()
    if case_name in RECENTFILES_STACK_CASES:
        cards, popup_w, popup_h = handler._folder_stack._stack_cards_for_content(
            StackContent(entries=_recentfiles_stack_entries())
        )
    elif case_name in SHORT_STACK_CASES:
        count = 2 if case_name == "item-stack-two-items-bottom" else 3
        content = StackContent(
            entries=tuple(
                StackEntry(
                    key=row.target,
                    label=row.name,
                    icon=row.icon,
                    activate=lambda: None,
                )
                for row in rows[:count]
            )
        )
        cards, popup_w, popup_h = handler._folder_stack._stack_cards_for_content(
            content
        )
    else:
        handler._folder_stack._list_directory_rows = lambda **_kwargs: rows
        cards, popup_w, popup_h = handler._folder_stack._folder_stack_cards_for_item(
            folder_item
        )
    handler._folder_stack._folder_stack_cards = cards
    if case_name == "folder-stack-hover-item-bottom":
        hover_target = next(
            card.target for card in cards if card.target and card.label == "Notes"
        )
        handler._folder_stack._folder_stack_hover_values[hover_target] = 1.0
    elif case_name not in (
        "folder-stack-open-bottom",
        *SHORT_STACK_CASES,
        *RECENTFILES_STACK_CASES,
    ):
        raise AssertionError(f"Unknown folder stack case {case_name}")

    surface = cairo.ImageSurface(
        cairo.FORMAT_ARGB32,
        max(popup_w, STACK_WIDTH),
        max(
            popup_h,
            180
            if case_name in (*SHORT_STACK_CASES, *RECENTFILES_STACK_CASES)
            else STACK_HEIGHT,
        ),
    )
    cr = cairo.Context(surface)
    cr.set_operator(cairo.OPERATOR_CLEAR)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)
    now_us = 500_000
    total_cards = len(cards)
    for draw_index, card in enumerate(cards):
        handler._folder_stack._draw_stack_card(
            cr=cr,
            card=card,
            sequence_index=total_cards - 1 - draw_index,
            now_us=now_us,
        )
    return surface


def _flush_gtk() -> None:
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)


def _pixbuf_surface(pixbuf: GdkPixbuf.Pixbuf) -> cairo.ImageSurface:
    surface = cairo.ImageSurface(
        cairo.FORMAT_ARGB32,
        pixbuf.get_width(),
        pixbuf.get_height(),
    )
    cr = cairo.Context(surface)
    Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
    cr.paint()
    return surface


def _capture_window_surface(window: Gtk.Window) -> cairo.ImageSurface:
    _flush_gtk()
    allocation = window.get_allocation()
    width = max(allocation.width, 1)
    height = max(allocation.height, 1)
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    cr = cairo.Context(surface)
    window.draw(cr)
    return surface


def _draw_tooltip_case() -> cairo.ImageSurface:
    manager = TooltipManager(
        window=SimpleNamespace(
            get_position=lambda: (100, 200),
            get_window=lambda: None,
        ),
        config=SimpleNamespace(
            tooltips_enabled=True,
            pos=Position.BOTTOM,
            icon_size=ICON_SIZE,
        ),
        model=MagicMock(),
        theme=SimpleNamespace(launch_bounce_height=0.5),
    )
    try:
        manager._show_tooltip(
            text="Firefox Developer Edition",
            pos=Position.BOTTOM,
            anchor_x=180.0,
            anchor_y=220.0,
            content_changed=True,
        )
        assert manager._tooltip_window is not None
        return _capture_window_surface(manager._tooltip_window)
    finally:
        if manager._tooltip_window is not None:
            manager._tooltip_window.destroy()
            _flush_gtk()


def _draw_preview_case() -> cairo.ImageSurface:
    tracker = MagicMock()
    tracker.list_preview_windows.return_value = [
        WindowSnapshot(
            id=WindowId.x11(101),
            desktop_id="firefox.desktop",
            title="Firefox - Docking Visual Regression",
            can_activate=True,
            can_preview=True,
        ),
        WindowSnapshot(
            id=WindowId.x11(102),
            desktop_id="firefox.desktop",
            title="Docs - Feature Review",
            can_activate=True,
            can_preview=True,
        ),
    ]
    tracker.icon_name_for_desktop.return_value = "firefox"
    preview_service = MagicMock()
    preview_service.capture.side_effect = [
        PreviewImage(
            image=_pixbuf(max(THUMB_W, THUMB_H), red=235, green=94, blue=55),
            width=THUMB_W,
            height=THUMB_H,
        ),
        PreviewImage(
            image=_pixbuf(max(THUMB_W, THUMB_H), red=60, green=132, blue=241),
            width=THUMB_W,
            height=THUMB_H,
        ),
    ]
    popup = PreviewPopup(window_tracker=tracker, preview_service=preview_service)
    try:
        popup.show_for_item(
            desktop_id="firefox.desktop",
            anchor_x=140.0,
            icon_w=48.0,
            anchor_y=320.0,
            position=Position.BOTTOM,
        )
        settle_gtk()
        return _capture_window_surface(popup)
    finally:
        popup.destroy()
        _flush_gtk()


def _draw_preview_layout_case(case_name: str) -> cairo.ImageSurface:
    preview = PreviewHarness(bounds=Rect(0, 28, 700, 560))
    try:
        position = Position.LEFT if case_name.endswith("left") else Position.BOTTOM
        if case_name.endswith("reused-one"):
            preview.show(8, position)
            preview.scroll_to(last=True, position=position)
        preview.show(8 if "overflow" in case_name else 1, position)
        # A checkerboard protects the original transparent space around the
        # cards, independent of the X server's compositor.
        width, height = preview.popup.get_size()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width + 16, height + 16)
        cr = cairo.Context(surface)
        for x in range(0, width + 16, 16):
            for y in range(0, height + 16, 16):
                shade = 0.95 if (x // 16 + y // 16) % 2 else 0.70
                cr.set_source_rgb(shade, shade, shade)
                cr.rectangle(x, y, 16, 16)
                cr.fill()
        cr.translate(8, 8)
        preview.popup.draw(cr)
        return surface
    finally:
        preview.close()


def _draw_search_case(*, panel: str | None) -> cairo.ImageSurface:
    class _ResultIcons:
        @staticmethod
        def load(result: SearchResult, size: int) -> GdkPixbuf.Pixbuf:
            colors = {
                "firefox": (235, 94, 55),
                "org.gnome.Terminal": (70, 74, 86),
                "document-open-recent": (60, 132, 241),
            }
            red, green, blue = colors.get(result.icon_name, (120, 120, 120))
            return _pixbuf(size, red=red, green=green, blue=blue)

        @staticmethod
        def subscribe(_changed):
            return lambda: None

    firefox = SearchIdentity("applications", "firefox.desktop")
    terminal = SearchIdentity("windows", "terminal-window")
    recent = SearchIdentity("recent-files", "file:///tmp/Proposal.pdf")
    image_path: Path | None = None
    firefox_preview = SearchPreview(
        title="Firefox",
        body=(
            "Browse the Web\n\nDesktop entry: firefox.desktop\nState: Running · Pinned"
        ),
    )
    if panel == "image":
        image_path = Path(tempfile.gettempdir()) / "docking-search-visual-preview.png"
        image = GdkPixbuf.Pixbuf.new(
            GdkPixbuf.Colorspace.RGB,
            False,
            8,
            400,
            220,
        )
        image.fill(_rgba_fill(58, 112, 202))
        image.savev(str(image_path), "png", [], [])
        firefox_preview = SearchPreview(
            title="Screenshot.png",
            body=str(image_path),
            kind="image",
            target=str(image_path),
        )
    snapshot = SearchSnapshot(
        generation=1,
        query=SearchQuery("fi"),
        results=(
            SearchResult(
                identity=firefox,
                title="Firefox",
                description="Browse the Web",
                score=750,
                icon_name="firefox",
                source="Applications",
                state="Running · Pinned",
                actions=(
                    SearchAction(
                        SearchIdentity(
                            "applications",
                            "firefox.desktop\x1ffocus",
                        ),
                        "Focus",
                    ),
                    SearchAction(
                        SearchIdentity(
                            "applications",
                            "firefox.desktop\x1fnew-window",
                        ),
                        "Open New Window",
                    ),
                    SearchAction(
                        SearchIdentity(
                            "applications",
                            "firefox.desktop\x1funpin",
                        ),
                        "Remove from Dock",
                        verb="remove",
                    ),
                ),
                preview=firefox_preview,
            ),
            SearchResult(
                identity=terminal,
                title="Project — Terminal",
                description="org.gnome.Terminal.desktop",
                score=520,
                icon_name="org.gnome.Terminal",
                source="Windows",
                actions=(
                    SearchAction(
                        SearchIdentity("windows", "terminal-window\x1factivate"),
                        "Activate Window",
                    ),
                ),
            ),
            SearchResult(
                identity=recent,
                title="Proposal.pdf",
                description="file:///tmp/Proposal.pdf",
                score=320,
                icon_name="document-open-recent",
                source="Recent Files",
                state="Recent",
                actions=(
                    SearchAction(
                        SearchIdentity(
                            "recent-files",
                            "file:///tmp/Proposal.pdf\x1fopen",
                        ),
                        "Open",
                    ),
                ),
            ),
        ),
        selected_identity=firefox,
        pending_provider_ids=(),
        errors=(),
    )
    window = SearchWindow(
        surface_service=ReducedSurfaceService(),
        result_icons=_ResultIcons(),
        on_query_changed=lambda _query: None,
        on_result_selected=lambda _identity: None,
        on_result_activated=lambda _result: None,
        on_action_activated=lambda _result, _action: None,
        on_hidden=lambda: None,
        on_refine_requested=lambda _result: None,
        dynamic_preview_loader=lambda _preview, _width, _height: None,
        preview_resolver=lambda _result: None,
    )
    root = window.window.get_child()
    window.window.remove(root)
    window.window.destroy()
    offscreen = Gtk.OffscreenWindow()
    offscreen.set_default_size(680, 470)
    root.set_size_request(680, 470)
    offscreen.add(root)
    window.window = offscreen
    try:
        window.set_query("fi")
        window.update(snapshot)
        window.window.show_all()
        window.action_frame.hide()
        window.preview_frame.hide()
        if panel == "actions":
            window.toggle_actions()
        elif panel in {"preview", "image"}:
            window.toggle_preview()
        else:
            window.window.set_focus(None)
        if panel == "image":
            for _ in range(20):
                _flush_gtk()
                time.sleep(0.01)
        return _capture_window_surface(window.window)
    finally:
        window.destroy()
        _flush_gtk()
        if image_path is not None:
            image_path.unlink(missing_ok=True)


def render_case(case_name: str) -> cairo.ImageSurface:
    """Render one deterministic visual regression case."""
    if case_name in DOCK_CASES:
        return _draw_renderer_case(case_name=case_name)
    if case_name in ALIGNMENT_CASES:
        return _draw_alignment_case(case_name)
    if case_name == "dock-position-change-right-to-top":
        return _draw_position_change_case()
    if case_name in (*FOLDER_STACK_CASES, *SHORT_STACK_CASES, *RECENTFILES_STACK_CASES):
        return _draw_folder_stack_case(case_name=case_name)
    if case_name == "tooltip-open-bottom":
        return _draw_tooltip_case()
    if case_name == "preview-popup-open-bottom":
        return _draw_preview_case()
    if case_name.startswith("preview-popup-"):
        return _draw_preview_layout_case(case_name)
    if case_name == "search-palette-results":
        return _draw_search_case(panel=None)
    if case_name == "search-palette-actions":
        return _draw_search_case(panel="actions")
    if case_name == "search-palette-preview":
        return _draw_search_case(panel="preview")
    if case_name == "search-palette-image-preview":
        return _draw_search_case(panel="image")
    raise AssertionError(f"Unknown visual case {case_name}")
