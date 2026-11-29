"""GTK stage timings for deterministic tooltip, stack, preview and search cases."""

from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, patch

from gi.repository import Gtk

from tools.benchmarks.search_fixture import FixtureSearchProvider

if TYPE_CHECKING:
    from tools.benchmarks.native import Desktop


def draws_on(widget, check=lambda: True):
    drawn = []

    def draw(*_args):
        if check():
            drawn.append(True)
        return False

    handler = widget.connect_after("draw", draw)
    return drawn, handler


def gtk_until(check):
    # Process a bounded batch so an active animation cannot starve the observer.
    for _ in range(16):
        if not Gtk.events_pending():
            break
        Gtk.main_iteration_do(False)
    return bool(check())


def search(desktop: Desktop, count: int) -> None:
    from docking.platform.backends.reduced.services import ReducedSurfaceService
    from docking.search.coordinator import SearchCoordinator
    from docking.search.icons import SearchResultIcons
    from docking.search.matcher import match_text
    from docking.search.types import SearchBatch, SearchIdentity, SearchResult
    from docking.search.ui.window import SearchWindow

    results = tuple(
        SearchResult(identity=SearchIdentity("fixture", str(i)), title=f"Fixture {i}")
        for i in range(count)
    )

    def search_provider(request):
        matched = (
            replace(row, score=match.score)
            for row in results
            if (match := match_text(request.query, row.title)) is not None
        )
        return (SearchBatch.replace("fixture", request.generation, matched),)

    provider = FixtureSearchProvider("fixture", search_provider)
    coordinator = SearchCoordinator([provider], rank_adjuster=lambda _result, _query: 0)

    def update(query):
        window.update(coordinator.run(query))

    def noop(*_args):
        return None

    icons = cast(
        SearchResultIcons, SimpleNamespace(load=noop, subscribe=lambda _: noop)
    )
    window = SearchWindow(
        result_icons=icons,
        on_query_changed=update,
        on_result_selected=noop,
        on_result_activated=noop,
        on_action_activated=noop,
        on_hidden=noop,
        on_refine_requested=noop,
        dynamic_preview_loader=noop,
        preview_resolver=noop,
        surface_service=ReducedSurfaceService(),
    )
    try:
        window.present()
        update("")
        gtk_until(lambda: True)
        drawn, handler = draws_on(
            window.results_list,
            lambda: len(window.results_list.get_children()) == count,
        )
        start = time.perf_counter_ns()
        window.search_entry.set_text("Fixture")
        desktop.observe(
            "search.query",
            start,
            {"gtk_results_drawn": lambda: gtk_until(lambda: drawn)},
        )
        window.results_list.disconnect(handler)
    finally:
        window.destroy()


def tooltip(desktop: Desktop) -> None:
    from docking.applets.todayinhistory.applet import TodayInHistoryApplet
    from docking.core.config import Config
    from docking.core.position import Position
    from docking.core.theme import Theme
    from docking.platform.model import DockModel
    from docking.ui.geometry import DockGeometryFrame
    from docking.ui.tooltip import TooltipManager

    config = Config(icon_size=48)
    with patch.object(TodayInHistoryApplet, "_current_date", return_value=(1, 1)):
        applet = TodayInHistoryApplet(48, config=config)
    builder = applet.item.tooltip_builder
    assert builder is not None
    parent = Gtk.Window()
    manager = TooltipManager(
        parent, config, MagicMock(spec=DockModel), Theme.load("default", 48)
    )
    try:
        started = time.perf_counter_ns()
        manager._show_tooltip(applet.item.name, Position.BOTTOM, 520, 740, builder())
        popup = manager._tooltip_window
        assert popup is not None
        drawn, handler = draws_on(popup)
        desktop.observe(
            "tooltip.rich_applet.open",
            started,
            {"gtk_first_draw": lambda: gtk_until(lambda: drawn)},
        )
        popup.disconnect(handler)
        content = popup.get_child()
        position = popup.get_position()
        started = time.perf_counter_ns()
        manager._show_tooltip(
            applet.item.name, Position.BOTTOM, 710, 740, content_changed=False
        )
        desktop.observe(
            "tooltip.reposition",
            started,
            {"gtk_moved": lambda: gtk_until(lambda: popup.get_position() != position)},
        )
        assert popup.get_child() is content

        builds = 0

        def build_tooltip():
            nonlocal builds
            builds += 1
            return builder()

        count = 8 if desktop.profile == "busy" else 3
        items = [
            replace(
                applet.item, name=f"Rich tooltip {index}", tooltip_builder=build_tooltip
            )
            for index in range(count)
        ]
        frame = cast(
            DockGeometryFrame,
            SimpleNamespace(
                geometry_for_item=lambda _item: SimpleNamespace(
                    anchor_x=520, anchor_y=740
                )
            ),
        )
        drawn, handler = draws_on(popup, lambda: manager._last_item is items[-1])
        workload = "tooltip.rich_applet.burst"
        started = time.perf_counter_ns()
        for item in items:
            manager.update(item, frame)
        desktop.record(
            workload, "gtk_dispatch", "ms", (time.perf_counter_ns() - started) / 1e6
        )
        desktop.observe(
            workload,
            started,
            {"gtk_last_tooltip_drawn": lambda: gtk_until(lambda: drawn)},
        )
        desktop.record(workload, "tooltip_builds", "count", builds)
        popup.disconnect(handler)
    finally:
        if manager._tooltip_window is not None:
            manager._tooltip_window.destroy()
        parent.destroy()


def stacks(desktop: Desktop, folder: Path) -> None:
    from docking.applets.popup import PopupAnchor
    from docking.applets.recentfiles.applet import RecentFilesApplet
    from docking.applets.recentfiles.state import RecentEntry
    from docking.core.config import Config
    from docking.core.position import Position
    from docking.platform.icons import IconLoader
    from docking.platform.targets import TargetService
    from tests.ui.stack_support import StackHarness

    fixture = StackHarness()
    files = sorted(folder.glob("*.png"))
    try:
        targets = cast(
            TargetService,
            SimpleNamespace(
                resolve_file=lambda *_, **_options: SimpleNamespace(
                    icon=fixture.icon, is_thumbnail=True
                )
            ),
        )
        applet = RecentFilesApplet(
            96,
            config=Config(),
            icon_loader=cast(IconLoader, SimpleNamespace()),
            target_service=targets,
        )
        applet._entries = [RecentEntry(file.name, file.as_uri()) for file in files]
        endpoint = PopupAnchor(x=640, y=725, position=Position.BOTTOM)
        controller = fixture.stack
        for mode in ("first_open", "repeat_open", "prewarmed_open"):
            if mode == "prewarmed_open":
                start = time.perf_counter_ns()
                controller.prewarm(
                    owner_id="recent-files", provider=applet.stack_content
                )
                desktop.record(
                    "applet_stack.prewarm",
                    "gtk_layout",
                    "ms",
                    (time.perf_counter_ns() - start) / 1e6,
                )
            start = time.perf_counter_ns()
            if not controller.show_stack(
                owner_id="recent-files", provider=applet.stack_content, anchor=endpoint
            ):
                raise RuntimeError("Recent Files stack content was empty")
            popup = fixture.popup
            drawn, handler = draws_on(
                popup, lambda: bool(controller._folder_stack_cards)
            )
            desktop.observe(
                f"applet_stack.{mode}",
                start,
                {
                    "gtk_selectable_entry_drawn": lambda drawn=drawn, popup=popup: (
                        gtk_until(lambda: drawn and popup.get_mapped())
                    )
                },
            )
            popup.disconnect(handler)
            controller.close()
            gtk_until(lambda: True)

        # A constrained workarea exercises overflow independently of content loading.
        fixture.bounds = replace(fixture.bounds, height=245)
        controller.show_stack(
            owner_id="recent-files",
            provider=applet.stack_content,
            anchor=PopupAnchor(x=640, y=235, position=Position.BOTTOM),
        )
        gtk_until(lambda: True)
        scroller = fixture.scroller
        if desktop.profile == "busy":
            if scroller is None:
                raise RuntimeError("Busy stack did not overflow")
            adjustment = scroller.get_vadjustment()
            drawn, handler = draws_on(fixture.popup, lambda: adjustment.get_value() > 0)
            start = time.perf_counter_ns()
            adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())
            desktop.observe(
                "applet_stack.scroll",
                start,
                {"gtk_scrolled_draw": lambda: gtk_until(lambda: drawn)},
            )
            fixture.popup.disconnect(handler)
        applet._entries.pop(0)
        start = time.perf_counter_ns()
        assert controller.refresh()
        desktop.record(
            "applet_stack.refresh",
            "gtk_reconcile",
            "ms",
            (time.perf_counter_ns() - start) / 1e6,
        )
    finally:
        fixture.close()


def preview_updates(desktop: Desktop) -> None:
    from docking.core.position import Position
    from docking.platform.backends.base import WindowId, WindowSnapshot
    from tests.ui.preview_support import PreviewHarness

    fixture = PreviewHarness()
    windows = [
        WindowSnapshot(
            id=WindowId.x11(i + 1),
            desktop_id="fixture.desktop",
            title=f"Fixture window {i + 1}",
            can_activate=True,
            can_preview=True,
        )
        for i in range(8 if desktop.profile == "busy" else 2)
    ]
    try:
        fixture.tracker.list_preview_windows.return_value = windows
        start = time.perf_counter_ns()
        fixture.popup.show_for_item("fixture.desktop", 616, 48, 740, Position.BOTTOM)
        desktop.record(
            "window_preview.build",
            "gtk_cards",
            "ms",
            (time.perf_counter_ns() - start) / 1e6,
        )
        assert len(fixture.cards) == len(windows)
        fixture.popup.hide()
        start = time.perf_counter_ns()
        fixture.popup.show_for_item("fixture.desktop", 616, 48, 740, Position.BOTTOM)
        desktop.record(
            "window_preview.reopen",
            "gtk_cards",
            "ms",
            (time.perf_counter_ns() - start) / 1e6,
        )
        fixture.tracker.list_preview_windows.return_value = windows[:1]
        start = time.perf_counter_ns()
        fixture.popup.reconcile_windows()
        desktop.record(
            "window_preview.update",
            "gtk_cards",
            "ms",
            (time.perf_counter_ns() - start) / 1e6,
        )
        assert len(fixture.cards) == 1
        fixture.popup.hide()
        with patch.object(fixture.popup._preview_service, "capture", return_value=None):
            start = time.perf_counter_ns()
            fixture.popup.show_for_item(
                "fixture.desktop", 616, 48, 740, Position.BOTTOM
            )
            desktop.record(
                "window_preview.fallback",
                "gtk_cards",
                "ms",
                (time.perf_counter_ns() - start) / 1e6,
            )
        assert windows[0].id in fixture.popup._fallback_icons
    finally:
        fixture.close()


def legacy_tray(desktop: Desktop) -> None:
    from docking.platform.tray.implementations.unix.status_notifier import (
        legacy_tray_owner_name,
    )

    owner = legacy_tray_owner_name()
    started = time.perf_counter_ns()
    owners = [legacy_tray_owner_name() for _ in range(20)]
    elapsed = time.perf_counter_ns() - started
    assert all(value == owner for value in owners)
    desktop.record("tray.x11_legacy_owner", "mean_lookup", "ms", elapsed / (20 * 1e6))
