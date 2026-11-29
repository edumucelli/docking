"""Tests for dock placement, monitor selection, and X11 edge integration."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import docking.ui.placement as placement_mod
from docking.core.config import Config
from docking.core.items import DockItem
from docking.core.position import Position
from docking.core.theme import Theme
from tests.platform_factories import make_windows_surface


class FakeDisplay(SimpleNamespace):
    def get_default_screen(self):
        return SimpleNamespace(
            get_monitor_plug_name=lambda index: self.connectors.get(index)
        )

    def __init__(self, *, connectors=None, **kwargs):
        super().__init__(**kwargs)
        self.connectors = connectors or {}


def _make_window(**overrides):
    surface_service = MagicMock()
    window = SimpleNamespace(
        config=SimpleNamespace(
            icon_size=48,
            zoom_enabled=True,
            zoom_percent=1.2,
            pos=Position.BOTTOM,
            active_display=False,
            hide_mode="none",
            monitor_index=-1,
            monitor_connector=None,
            dock_alignment=0.5,
            additional_distance_from_edge=0,
            pressure_reveal_enabled=False,
            pressure_threshold=50,
        ),
        theme=SimpleNamespace(
            top_padding=4,
            bottom_padding=8,
            urgent_bounce_height=0.5,
            launch_bounce_height=0.25,
            distance_from_edge=0,
            horizontal_padding=12,
            item_padding=6,
            stroke_width=0,
        ),
        model=SimpleNamespace(visible_items=list),
        autohide=SimpleNamespace(shortcut_only=False),
        get_display=MagicMock(),
        get_screen=MagicMock(),
        get_window=MagicMock(),
        get_scale_factor=MagicMock(return_value=1),
        get_realized=MagicMock(return_value=True),
        set_size_request=MagicMock(),
        resize=MagicMock(),
        move=MagicMock(),
        drawing_area=SimpleNamespace(queue_draw=MagicMock()),
        invalidate_current_geometry_frame=MagicMock(),
        update_input_region=MagicMock(),
        dodge_monitor=None,
        surface_service=surface_service,
    )
    for key, value in overrides.items():
        setattr(window, key, value)

    def _position_or_anchor(request):
        window.set_size_request(request.size.width, request.size.height)
        window.resize(request.size.width, request.size.height)
        window.move(request.x, request.y)

    surface_service.position_or_anchor.side_effect = _position_or_anchor
    return window


def _make_controller(window):
    return placement_mod.DockPlacementController(
        window,
        surface_service=window.surface_service,
    )


@pytest.mark.parametrize(
    ("additional_gap", "invalid_default"), [(8, False), (9, False), (9, True)]
)
def test_position_dock_checks_the_whole_surface_at_the_native_limit(
    monkeypatch, additional_gap, invalid_default
):
    max_dimension = (1 << 31) - 1
    config = Config(
        icon_size=32,
        zoom_percent=1.5,
        theme="near-limit",
        additional_distance_from_edge=additional_gap,
        transparency=0.65,
    )
    item = DockItem("applet://separator", main_size=48)
    theme = Theme(
        bottom_padding=3.2,
        distance_from_edge=7,
        # 72 px zoomed item, 3.2 px padding and 15 px effective edge gap.
        launch_bounce_height=(max_dimension - 76 - 15) / config.icon_size,
        urgent_bounce_height=0,
    )
    if invalid_default:
        monkeypatch.setattr(Theme, "load", lambda **_kwargs: theme)
    geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
    monitor = _fake_monitor(geometry=geom, workarea=geom)
    display = FakeDisplay(
        get_n_monitors=lambda: 1,
        get_primary_monitor=lambda: monitor,
        get_monitor=lambda _index: monitor,
    )
    window = _make_window(
        config=config,
        theme=theme,
        model=SimpleNamespace(visible_items=lambda: [item]),
        get_display=lambda: display,
        set_theme=MagicMock(),
    )

    _make_controller(window).position_dock()

    request = window.surface_service.position_or_anchor.call_args.args[0]
    if additional_gap == 8:
        assert request.size.height == max_dimension
        window.set_theme.assert_not_called()
    else:
        assert 0 < request.size.height < max_dimension
        assert request.gap == additional_gap
        expected = (
            Theme() if invalid_default else Theme.load("default", config.icon_size)
        )
        window.set_theme.assert_called_once_with(
            expected.with_opacity(config.transparency)
        )
    assert config.theme == "near-limit"


@pytest.mark.parametrize("position", list(Position))
def test_always_behind_placement_clears_reservations_and_barriers_and_restores_top(
    position,
):
    geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
    monitor = _fake_monitor(geometry=geom, workarea=geom)
    display = FakeDisplay(
        get_n_monitors=lambda: 1,
        get_primary_monitor=lambda: monitor,
        get_monitor=lambda _index: monitor,
    )
    window = _make_window(get_display=lambda: display)
    window.config.pos = position
    controller = _make_controller(window)
    controller.set_struts()
    window.config.hide_mode = "always-behind"
    controller.position_dock()
    controller.update_struts()
    request = window.surface_service.position_or_anchor.call_args.args[0]
    assert not request.keep_above
    window.surface_service.clear_reservation.assert_called_once_with()
    assert not window.surface_service.update_pointer_barrier.call_args.kwargs["enabled"]
    window.config.hide_mode = "none"
    controller.position_dock()
    controller.update_struts()
    assert window.surface_service.position_or_anchor.call_args.args[0].keep_above
    assert window.surface_service.set_reservation.call_count == 2


def _fake_monitor(
    *,
    geometry,
    workarea=None,
    model: str | None = None,
):
    kwargs = {
        "get_geometry": lambda: geometry,
        "get_model": lambda: model,
    }
    if workarea is not None:
        kwargs["get_workarea"] = lambda: workarea
    return SimpleNamespace(**kwargs)


class TestPlacementControllerLifecycle:
    def test_registers_and_removes_external_workarea_handler(self):
        window = _make_window()
        controller = _make_controller(window)

        callback = (
            window.surface_service.set_external_workarea_changed_handler.call_args.args[
                0
            ]
        )
        assert callback == controller.schedule_reposition

        controller.on_destroy()

        window.surface_service.set_external_workarea_changed_handler.assert_called_with(
            None
        )

    def test_on_realize_initializes_surface_and_active_display(self):
        screen = SimpleNamespace(connect=MagicMock(side_effect=[51, 52]))
        window = _make_window(
            get_display=lambda: object(),
            get_screen=lambda: screen,
            config=SimpleNamespace(
                active_display=True,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
            ),
        )
        controller = _make_controller(window)
        controller.position_dock = MagicMock()
        controller.set_struts = MagicMock()
        controller.start_active_display = MagicMock()

        controller.on_realize()

        window.surface_service.on_realize.assert_called_once_with(window)
        controller.start_active_display.assert_called_once()

    def test_on_realize_calls_position_struts_and_input_update(self):
        screen = SimpleNamespace(
            connect=MagicMock(side_effect=[21, 22]), disconnect=MagicMock()
        )
        window = _make_window(get_display=lambda: None, get_screen=lambda: screen)
        controller = _make_controller(window)
        controller.position_dock = MagicMock()
        controller.set_struts = MagicMock()
        controller.start_active_display = MagicMock()

        controller.on_realize()

        controller.position_dock.assert_called_once()
        controller.set_struts.assert_called_once()
        window.update_input_region.assert_called_once()
        assert len(controller._screen_signal_handlers) == 2
        controller.start_active_display.assert_not_called()

    def test_on_screen_changed_reattaches_and_schedules_reposition(self):
        screen = SimpleNamespace(
            connect=MagicMock(side_effect=[31, 32]), disconnect=MagicMock()
        )
        window = _make_window(get_screen=lambda: screen)
        controller = _make_controller(window)
        controller.schedule_reposition = MagicMock()

        controller.on_screen_changed(MagicMock(), None)

        assert len(controller._screen_signal_handlers) == 2
        controller.schedule_reposition.assert_called_once()

    def test_on_scale_factor_changed_schedules_reposition(self):
        window = _make_window()
        controller = _make_controller(window)
        controller.schedule_reposition = MagicMock()

        controller.on_scale_factor_changed()

        controller.schedule_reposition.assert_called_once()

    def test_screen_metrics_refresh_external_snapshot_before_reposition(self):
        window = _make_window()
        controller = _make_controller(window)
        controller.schedule_reposition = MagicMock()

        controller.on_screen_metrics_changed()

        window.surface_service.refresh_external_workarea.assert_called_once_with()
        controller.schedule_reposition.assert_called_once_with()

    def test_schedule_reposition_coalesces_until_idle_runs(self, monkeypatch):
        window = _make_window()
        controller = _make_controller(window)
        controller.reposition = MagicMock()
        idle_calls: list[object] = []
        monkeypatch.setattr(
            placement_mod.GLib,
            "idle_add",
            lambda cb: idle_calls.append(cb) or 88,
        )

        controller.schedule_reposition()
        controller.schedule_reposition()

        assert controller._geometry_refresh_source == 88
        assert len(idle_calls) == 1

        result = controller.apply_scheduled_reposition()

        assert result is False
        assert controller._geometry_refresh_source == 0
        controller.reposition.assert_called_once()

    def test_apply_scheduled_reposition_uses_latest_monitor_metrics(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work = SimpleNamespace(x=0, y=24, width=1920, height=1056)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        window = _make_window(get_display=lambda: display)
        controller = _make_controller(window)
        controller.update_barrier = MagicMock()
        controller._geometry_refresh_source = 88

        # Simulate a metrics change that happens after scheduling but before apply.
        geom.width = 2560
        work.width = 2560

        controller.apply_scheduled_reposition()

        window.resize.assert_called_with(2560, 102)
        window.move.assert_called_with(0, 978)

    def test_on_destroy_cleans_geometry_refresh_and_screen_handlers(self, monkeypatch):
        screen = SimpleNamespace(disconnect=MagicMock())
        window = _make_window()
        controller = _make_controller(window)
        controller._geometry_refresh_source = 91
        controller._active_display_timer = 92
        controller._screen_signal_handlers = [(screen, 4), (screen, 5)]
        removed: list[int] = []
        monkeypatch.setattr(
            placement_mod.GLib, "source_remove", lambda source: removed.append(source)
        )

        controller.on_destroy()

        assert removed == [91, 92]
        assert controller._geometry_refresh_source == 0
        assert controller._active_display_timer == 0
        assert controller._screen_signal_handlers == []
        screen.disconnect.assert_any_call(4)
        screen.disconnect.assert_any_call(5)


class TestPlacementControllerGeometry:
    @pytest.mark.parametrize("position", list(Position))
    @pytest.mark.parametrize("icon_size", [48, 64])
    def test_windows_resize_stays_above_explorer_taskbar(self, position, icon_size):

        geometry = SimpleNamespace(x=0, y=0, width=1280, height=800)
        workarea = SimpleNamespace(x=0, y=0, width=1280, height=752)
        monitor = _fake_monitor(geometry=geometry, workarea=workarea)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        window = _make_window(get_display=lambda: display)
        window.config.pos = position
        window.config.icon_size = icon_size
        window.surface_service.external_workarea.side_effect = (
            make_windows_surface().external_workarea
        )
        controller = _make_controller(window)
        controller.update_barrier = MagicMock()

        controller.position_dock()

        request = window.surface_service.position_or_anchor.call_args.args[0]
        assert request.x >= workarea.x
        assert request.y >= workarea.y
        assert request.x + request.size.width <= workarea.x + workarea.width
        assert request.y + request.size.height <= workarea.y + workarea.height

    @pytest.mark.parametrize(
        ("position", "expected_move", "expected_size"),
        [
            (Position.TOP, (10, 20), (900, 102)),
            (Position.BOTTOM, (10, 518), (900, 102)),
            (Position.LEFT, (10, 20), (102, 600)),
            (Position.RIGHT, (808, 20), (102, 600)),
        ],
    )
    def test_external_panels_bound_placement_on_every_edge(
        self, position, expected_move, expected_size
    ):
        geom = SimpleNamespace(x=0, y=0, width=1000, height=700)
        monitor = _fake_monitor(geometry=geom, workarea=geom)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        config = SimpleNamespace(
            icon_size=48,
            zoom_enabled=True,
            zoom_percent=1.2,
            pos=position,
            active_display=False,
            hide_mode="none",
            monitor_index=-1,
            monitor_connector=None,
            dock_alignment=0.5,
            additional_distance_from_edge=0,
            pressure_reveal_enabled=False,
            pressure_threshold=50,
        )
        window = _make_window(config=config, get_display=lambda: display)
        window.surface_service.external_workarea.return_value = placement_mod.Rect(
            10, 20, 900, 600
        )
        controller = _make_controller(window)
        controller.update_barrier = MagicMock()

        controller.position_dock()

        window.move.assert_called_once_with(*expected_move)
        window.resize.assert_called_once_with(*expected_size)

    def test_available_x11_monitor_without_panel_uses_full_geometry(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        own_strut_workarea = SimpleNamespace(x=0, y=53, width=1920, height=1027)
        monitor = _fake_monitor(geometry=geom, workarea=own_strut_workarea)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        config = SimpleNamespace(
            icon_size=48,
            zoom_enabled=False,
            zoom_percent=1.0,
            pos=Position.TOP,
            active_display=False,
            hide_mode="none",
            monitor_index=-1,
            monitor_connector=None,
            dock_alignment=0.5,
            additional_distance_from_edge=0,
            pressure_reveal_enabled=False,
            pressure_threshold=50,
        )
        window = _make_window(config=config, get_display=lambda: display)
        window.surface_service.external_workarea.return_value = placement_mod.Rect(
            0, 0, 1920, 1080
        )
        controller = _make_controller(window)
        controller.update_barrier = MagicMock()

        controller.position_dock()

        window.move.assert_called_once_with(0, 0)

    def test_current_monitor_choice_handles_missing_and_invalid_monitors(self):
        window = _make_window(get_display=lambda: None)
        controller = _make_controller(window)
        assert controller.current_monitor_choice() == -1

        zero_display = FakeDisplay(get_n_monitors=lambda: 0)
        window = _make_window(
            get_display=lambda: zero_display,
            config=SimpleNamespace(
                monitor_index=-1,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            ),
        )
        controller = _make_controller(window)
        assert controller.current_monitor_choice() == -1

        display = FakeDisplay(
            get_n_monitors=lambda: 2,
            get_primary_monitor=lambda: "primary",
            get_monitor=lambda idx: "primary" if idx == 0 else "secondary",
        )
        window = _make_window(
            get_display=lambda: display,
            config=SimpleNamespace(
                monitor_index=99,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            ),
        )
        controller = _make_controller(window)
        assert controller.current_monitor_choice() == 0

    def test_current_monitor_choice_returns_selected_monitor(self):
        display = FakeDisplay(
            get_n_monitors=lambda: 3,
            get_primary_monitor=lambda: "primary",
            get_monitor=lambda idx: f"monitor-{idx}",
        )
        window = _make_window(
            get_display=lambda: display,
            config=SimpleNamespace(
                monitor_index=2,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            ),
        )
        controller = _make_controller(window)

        assert controller.current_monitor_choice() == 2

    def test_current_monitor_choice_prefers_configured_connector(self):
        primary = object()
        selected = object()
        display = FakeDisplay(
            connectors={0: "eDP-1", 1: "DP-1"},
            get_n_monitors=lambda: 2,
            get_primary_monitor=lambda: primary,
            get_monitor=lambda idx: selected if idx == 1 else primary,
        )
        window = _make_window(
            get_display=lambda: display,
            config=SimpleNamespace(
                active_display=False,
                monitor_index=0,
                monitor_connector="DP-1",
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                dock_alignment=0.5,
            ),
        )
        controller = _make_controller(window)

        assert controller.current_monitor_choice() == 1

    def test_primary_monitor_index_falls_back_to_zero(self):
        controller = _make_controller(_make_window(get_display=lambda: None))
        assert controller.primary_monitor_index() == 0

        zero_display = FakeDisplay(get_n_monitors=lambda: 0)
        controller = _make_controller(_make_window(get_display=lambda: zero_display))
        assert controller.primary_monitor_index() == 0

    def test_primary_monitor_index_uses_primary_fallbacks(self):
        primary = object()
        display = FakeDisplay(
            get_n_monitors=lambda: 2,
            get_primary_monitor=lambda: None,
            get_monitor=lambda idx: primary if idx == 0 else object(),
        )
        controller = _make_controller(_make_window(get_display=lambda: display))
        assert controller.primary_monitor_index() == 0

        fallback_display = FakeDisplay(
            get_n_monitors=lambda: 2,
            get_primary_monitor=lambda: object(),
            get_monitor=lambda _idx: object(),
        )
        controller = _make_controller(
            _make_window(get_display=lambda: fallback_display)
        )
        assert controller.primary_monitor_index() == 0

    def test_get_monitor_choices_skips_missing_monitors(self):
        geom1 = SimpleNamespace(width=1920, height=1080)
        mon1 = _fake_monitor(geometry=geom1)
        display = FakeDisplay(
            get_n_monitors=lambda: 2,
            get_primary_monitor=lambda: mon1,
            get_monitor=lambda idx: mon1 if idx == 0 else None,
        )
        controller = _make_controller(_make_window(get_display=lambda: display))

        assert controller.get_monitor_choices() == [
            placement_mod.MonitorChoice(
                label="Display 1: 1920x1080 (Primary)", index=0, connector=None
            )
        ]

    def test_position_dock_horizontal_bottom(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work = SimpleNamespace(x=0, y=24, width=1920, height=1056)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        window = _make_window(get_display=lambda: display)
        controller = _make_controller(window)
        controller.update_barrier = MagicMock()

        controller.position_dock()

        window.set_size_request.assert_called_once()
        window.resize.assert_called_once()
        window.move.assert_called_once()
        controller.update_barrier.assert_called_once()

    @pytest.mark.parametrize(("main_size", "surface_extent"), [(0, 71), (96, 128)])
    def test_position_dock_bottom_keeps_window_on_screen_edge_with_theme_gap(
        self, main_size, surface_extent
    ):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work = SimpleNamespace(x=0, y=24, width=1920, height=1056)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        window = _make_window(
            get_display=lambda: display,
            config=SimpleNamespace(
                icon_size=48,
                zoom_enabled=False,
                zoom_percent=1.0,
                pos=Position.BOTTOM,
                active_display=False,
                hide_mode="none",
                monitor_index=-1,
                additional_distance_from_edge=0,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            ),
            theme=SimpleNamespace(
                top_padding=4,
                bottom_padding=8,
                urgent_bounce_height=0.0,
                launch_bounce_height=0.0,
                distance_from_edge=6,
            ),
        )
        window.model.visible_items = lambda: [
            DockItem(desktop_id="wide.desktop", main_size=main_size)
        ]
        controller = _make_controller(window)
        controller.update_barrier = MagicMock()

        controller.position_dock()

        # Reserve pulse headroom even when the theme disables bounce, while
        # keeping the full drawing surface flush with the bottom screen edge.
        window.resize.assert_called_once_with(1920, surface_extent)
        window.move.assert_called_once_with(0, 1080 - surface_extent)

    @pytest.mark.parametrize(("main_size", "surface_extent"), [(0, 71), (96, 128)])
    def test_position_dock_right_keeps_window_on_screen_edge_with_theme_gap(
        self, main_size, surface_extent
    ):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work = SimpleNamespace(x=0, y=24, width=1920, height=1000)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        window = _make_window(
            get_display=lambda: display,
            config=SimpleNamespace(
                icon_size=48,
                zoom_enabled=False,
                zoom_percent=1.0,
                pos=Position.RIGHT,
                active_display=False,
                hide_mode="none",
                monitor_index=-1,
                additional_distance_from_edge=0,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            ),
            theme=SimpleNamespace(
                top_padding=4,
                bottom_padding=8,
                urgent_bounce_height=0.0,
                launch_bounce_height=0.0,
                distance_from_edge=6,
            ),
        )
        window.model.visible_items = lambda: [
            DockItem(desktop_id="wide.desktop", main_size=main_size)
        ]
        controller = _make_controller(window)
        controller.update_barrier = MagicMock()

        controller.position_dock()

        # The extra pulse headroom must stay inside the right screen edge.
        window.resize.assert_called_once_with(surface_extent, 1000)
        window.move.assert_called_once_with(1920 - surface_extent, 24)

    def test_position_dock_uses_selected_monitor_index(self):
        geom_primary = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work_primary = SimpleNamespace(x=0, y=24, width=1920, height=1056)
        geom_secondary = SimpleNamespace(x=1920, y=0, width=1280, height=1024)
        work_secondary = SimpleNamespace(x=1920, y=24, width=1280, height=1000)
        primary = _fake_monitor(geometry=geom_primary, workarea=work_primary)
        secondary = _fake_monitor(geometry=geom_secondary, workarea=work_secondary)
        display = FakeDisplay(
            get_n_monitors=lambda: 2,
            get_primary_monitor=lambda: primary,
            get_monitor=lambda idx: secondary if idx == 1 else primary,
        )
        window = _make_window(
            get_display=lambda: display,
            config=SimpleNamespace(
                icon_size=48,
                zoom_enabled=True,
                zoom_percent=1.2,
                pos=Position.BOTTOM,
                active_display=False,
                hide_mode="none",
                monitor_index=1,
                additional_distance_from_edge=0,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            ),
        )
        controller = _make_controller(window)
        controller.update_barrier = MagicMock()

        controller.position_dock()

        assert window.move.call_args[0][0] >= 1920

    def test_position_dock_returns_when_no_monitor_is_resolved(self):
        window = _make_window(get_display=lambda: MagicMock())
        controller = _make_controller(window)
        controller._resolve_target_monitor = MagicMock(return_value=None)

        controller.position_dock()

        window.move.assert_not_called()
        window.resize.assert_not_called()

    def test_get_monitor_choices_includes_single_primary_monitor(self):
        geom = SimpleNamespace(width=1920, height=1080)
        primary = _fake_monitor(geometry=geom)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: primary,
            get_monitor=lambda _idx: primary,
        )
        controller = _make_controller(_make_window(get_display=lambda: display))

        assert controller.get_monitor_choices() == [
            placement_mod.MonitorChoice(
                label="Display 1: 1920x1080 (Primary)", index=0, connector=None
            )
        ]

    def test_get_monitor_choices_does_not_duplicate_primary(self):
        geom1 = SimpleNamespace(width=1920, height=1080)
        geom2 = SimpleNamespace(width=2560, height=1440)
        mon1 = _fake_monitor(geometry=geom1)
        mon2 = _fake_monitor(geometry=geom2)
        display = FakeDisplay(
            get_n_monitors=lambda: 2,
            get_primary_monitor=lambda: mon1,
            get_monitor=lambda idx: mon1 if idx == 0 else mon2,
        )
        controller = _make_controller(_make_window(get_display=lambda: display))

        choices = controller.get_monitor_choices()

        labels = [choice.label for choice in choices]
        assert labels == ["Display 1: 1920x1080 (Primary)", "Display 2: 2560x1440"]

    def test_get_monitor_choices_includes_connector_when_available(self):
        geom1 = SimpleNamespace(width=1920, height=1080)
        geom2 = SimpleNamespace(width=2560, height=1440)
        mon1 = _fake_monitor(geometry=geom1, model="Built-in")
        mon2 = _fake_monitor(geometry=geom2, model="Dell")
        display = FakeDisplay(
            connectors={0: "eDP-1", 1: "DP-1"},
            get_n_monitors=lambda: 2,
            get_primary_monitor=lambda: mon1,
            get_monitor=lambda idx: mon1 if idx == 0 else mon2,
        )
        controller = _make_controller(_make_window(get_display=lambda: display))

        choices = controller.get_monitor_choices()

        assert choices == [
            placement_mod.MonitorChoice(
                label="Display 1: 1920x1080 - eDP-1 (Primary)",
                index=0,
                connector="eDP-1",
            ),
            placement_mod.MonitorChoice(
                label="Display 2: 2560x1440 - DP-1",
                index=1,
                connector="DP-1",
            ),
        ]


class TestPlacementControllerStruts:
    @pytest.mark.parametrize("position", list(Position))
    @pytest.mark.parametrize("alignment", [0, 0.25, 0.5, 0.75, 1])
    def test_reservation_span_tracks_alignment_with_panel_insets(
        self, position, alignment
    ):
        window = _make_window()
        window.config.dock_alignment = alignment
        window.model.visible_items = lambda: [SimpleNamespace(main_size=48)] * 2
        controller = _make_controller(window)
        external = placement_mod.Rect(1960, 28, 1880, 1052)
        start, end = controller._reservation_span(
            external=external,
            position=position,
            extent=controller._resting_reservation_extent(),
        )
        horizontal = position in (Position.TOP, Position.BOTTOM)
        available_start = external.x if horizontal else external.y
        available_extent = external.width if horizontal else external.height
        assert end - start == 132
        free_space = available_extent - 132
        expected = available_start + free_space * alignment
        assert start == int(expected)
        assert available_start <= start < end <= available_start + available_extent

    def test_set_struts_waits_until_window_is_realized(self):
        window = _make_window(get_realized=lambda: False)
        controller = _make_controller(window)

        controller.set_struts()

        window.surface_service.set_reservation.assert_not_called()

    def test_external_panel_offset_and_final_shelf_span_are_reserved(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=geom)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        config = SimpleNamespace(
            hide_mode="none",
            icon_size=48,
            pos=Position.TOP,
            active_display=False,
            monitor_index=-1,
            monitor_connector=None,
            dock_alignment=0.5,
            additional_distance_from_edge=0,
            pressure_reveal_enabled=False,
            pressure_threshold=50,
        )
        theme = SimpleNamespace(
            bottom_padding=8,
            distance_from_edge=0,
            horizontal_padding=12,
            item_padding=6,
            stroke_width=0,
        )
        model = SimpleNamespace(
            visible_items=lambda: [
                SimpleNamespace(main_size=0),
                SimpleNamespace(main_size=0),
            ]
        )
        window = _make_window(
            config=config,
            theme=theme,
            model=model,
            get_display=lambda: display,
        )
        window.surface_service.external_workarea.return_value = placement_mod.Rect(
            0, 28, 1920, 1052
        )
        controller = _make_controller(window)

        controller.set_struts()

        request = window.surface_service.set_reservation.call_args.args[0]
        assert request.thickness == 56
        assert request.edge_offset == 28
        assert (request.span_start, request.span_end) == (894, 1026)

    def test_identical_reservation_is_not_republished(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=geom)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        window = _make_window(get_display=lambda: display)
        controller = _make_controller(window)

        controller.set_struts()
        controller.set_struts()

        window.surface_service.set_reservation.assert_called_once()

    def test_model_refresh_queries_workarea_when_reserved_extent_changes(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom)
        monitor.get_workarea = MagicMock(return_value=geom)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        applet = DockItem("applet://hydration", main_size=48)
        window = _make_window(get_display=lambda: display)
        window.model.visible_items = lambda: [applet]
        window.surface_service.external_workarea.return_value = placement_mod.Rect(
            0, 0, 1920, 1080
        )
        controller = _make_controller(window)

        controller.set_struts(only_if_extent_changed=True)
        controller.set_struts(only_if_extent_changed=True)

        monitor.get_workarea.assert_called_once()
        window.surface_service.set_reservation.assert_called_once()

        applet.main_size = 72
        controller.set_struts(only_if_extent_changed=True)
        assert monitor.get_workarea.call_count == 2
        assert window.surface_service.set_reservation.call_count == 2

        window.config.dock_alignment = 0
        controller.set_struts()
        assert monitor.get_workarea.call_count == 3
        assert window.surface_service.set_reservation.call_args.args[0].span_start == 0

    def test_own_workarea_change_does_not_republish_same_reservation(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        workarea = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=workarea)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        window = _make_window(get_display=lambda: display)
        controller = _make_controller(window)

        controller.set_struts()
        workarea.y = 53
        workarea.height = 1027
        controller.set_struts()

        window.surface_service.set_reservation.assert_called_once()

    def test_set_struts_clears_when_autohide_enabled(self):
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="autohide",
                pressure_reveal_enabled=False,
                pressure_threshold=50,
            )
        )
        controller = _make_controller(window)
        controller.clear_struts = MagicMock()

        controller.set_struts()

        controller.clear_struts.assert_called_once()

    def test_set_struts_returns_when_target_monitor_is_missing(self):
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="none",
                icon_size=48,
                pos=Position.BOTTOM,
                active_display=False,
                monitor_index=-1,
                additional_distance_from_edge=0,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            )
        )
        controller = _make_controller(window)
        controller._resolve_target_monitor = MagicMock(return_value=None)

        controller.set_struts()

        window.surface_service.set_reservation.assert_not_called()

    def test_set_struts_calls_surface_reservation(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="none",
                icon_size=48,
                pos=Position.BOTTOM,
                active_display=False,
                monitor_index=-1,
                additional_distance_from_edge=0,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            ),
            theme=Theme(bottom_padding=8, distance_from_edge=0, stroke_width=0),
            get_display=lambda: display,
        )
        controller = _make_controller(window)

        controller.set_struts()

        request = window.surface_service.set_reservation.call_args.args[0]
        assert request.position == Position.BOTTOM
        assert request.thickness == 56
        assert request.monitor.geometry == placement_mod.Rect(
            x=0,
            y=0,
            width=1920,
            height=1080,
        )

    def test_set_struts_rounds_visible_fractional_extent_up(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=geom)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: monitor,
            get_monitor=lambda _idx: monitor,
        )
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="none",
                icon_size=48,
                pos=Position.BOTTOM,
                active_display=False,
                monitor_index=-1,
                additional_distance_from_edge=0,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            ),
            theme=Theme(bottom_padding=4.8, distance_from_edge=0, stroke_width=0),
            get_display=lambda: display,
        )
        controller = _make_controller(window)

        controller.set_struts()

        request = window.surface_service.set_reservation.call_args.args[0]
        assert request.thickness == 53

    def test_set_struts_uses_active_display_monitor_when_enabled(self):
        primary_geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        active_geom = SimpleNamespace(x=1920, y=0, width=2560, height=1440)
        primary_work = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        active_work = SimpleNamespace(x=1920, y=0, width=2560, height=1440)
        primary = _fake_monitor(geometry=primary_geom, workarea=primary_work)
        active = _fake_monitor(geometry=active_geom, workarea=active_work)
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: primary,
            get_monitor=lambda _idx: primary,
        )
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="none",
                icon_size=48,
                pos=Position.BOTTOM,
                active_display=True,
                monitor_index=-1,
                additional_distance_from_edge=0,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
                monitor_connector=None,
                dock_alignment=0.5,
            ),
            theme=Theme(bottom_padding=8, distance_from_edge=0, stroke_width=0),
            get_display=lambda: display,
        )
        controller = _make_controller(window)
        controller._active_monitor = active

        controller.set_struts()

        request = window.surface_service.set_reservation.call_args.args[0]
        assert request.monitor.geometry == placement_mod.Rect(
            x=1920,
            y=0,
            width=2560,
            height=1440,
        )

    def test_clear_struts_calls_surface_service(self):
        window = _make_window()
        controller = _make_controller(window)

        controller.clear_struts()

        window.surface_service.clear_reservation.assert_called_once_with()

    def test_update_barrier_handles_supported_states(self):
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="none",
                pos=Position.BOTTOM,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
            )
        )
        controller = _make_controller(window)

        controller.update_barrier()

        window.surface_service.update_pointer_barrier.assert_called_once_with(
            monitor=None,
            position=Position.BOTTOM,
            enabled=False,
        )

    def test_update_barrier_destroys_when_monitor_missing(self):
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="autohide",
                pos=Position.BOTTOM,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
            )
        )
        controller = _make_controller(window)
        controller._resolve_target_monitor = MagicMock(return_value=None)

        controller.update_barrier()

        window.surface_service.update_pointer_barrier.assert_called_once_with(
            monitor=None,
            position=Position.BOTTOM,
            enabled=False,
        )

    def test_update_barrier_updates_monitor_geometry(self):
        geom = SimpleNamespace(x=100, y=50, width=1280, height=720)
        work = SimpleNamespace(x=100, y=50, width=1280, height=720)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="autohide",
                pos=Position.RIGHT,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
            ),
            get_scale_factor=lambda: 1,
        )
        controller = _make_controller(window)
        controller._resolve_target_monitor = MagicMock(return_value=monitor)

        controller.update_barrier()

        kwargs = window.surface_service.update_pointer_barrier.call_args.kwargs
        assert kwargs["position"] == Position.RIGHT
        assert kwargs["enabled"] is True
        assert kwargs["monitor"].geometry == placement_mod.Rect(
            x=100,
            y=50,
            width=1280,
            height=720,
        )
        assert kwargs["monitor"].scale == 1

    def test_update_barrier_delivers_scale_to_surface_service(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="autohide",
                pos=Position.BOTTOM,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
            ),
            get_scale_factor=lambda: 2,
        )
        controller = _make_controller(window)
        controller._resolve_target_monitor = MagicMock(return_value=monitor)

        controller.update_barrier()

        kwargs = window.surface_service.update_pointer_barrier.call_args.kwargs
        assert kwargs["monitor"].scale == 2

    def test_external_panel_does_not_move_barrier_from_physical_edge(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=geom)
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="autohide",
                pos=Position.TOP,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
            ),
            get_scale_factor=lambda: 1,
        )
        window.surface_service.external_workarea.return_value = placement_mod.Rect(
            0, 28, 1920, 1052
        )
        controller = _make_controller(window)
        controller._resolve_target_monitor = MagicMock(return_value=monitor)

        controller.update_barrier()

        request = window.surface_service.update_pointer_barrier.call_args.kwargs
        assert request["monitor"].geometry == placement_mod.Rect(0, 0, 1920, 1080)

    @pytest.mark.parametrize(
        "scale",
        [1, 2, 3],
    )
    def test_update_barrier_forwards_display_scale_factor(self, scale):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="autohide",
                pos=Position.BOTTOM,
                pressure_reveal_enabled=False,
                pressure_threshold=50,
            ),
            get_scale_factor=lambda: scale,
        )
        controller = _make_controller(window)
        controller._resolve_target_monitor = MagicMock(return_value=monitor)

        controller.update_barrier()

        kwargs = window.surface_service.update_pointer_barrier.call_args.kwargs
        assert kwargs["monitor"].scale == scale

    def test_update_barrier_enables_pressure_callback_when_configured(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="autohide",
                pos=Position.BOTTOM,
                pressure_reveal_enabled=True,
                pressure_threshold=25,
            ),
            autohide=SimpleNamespace(on_mouse_enter=MagicMock(), shortcut_only=False),
        )
        controller = _make_controller(window)
        controller._resolve_target_monitor = MagicMock(return_value=monitor)

        controller.update_barrier()

        kwargs = window.surface_service.update_pointer_barrier.call_args.kwargs
        assert callable(kwargs["pressure_callback"])
        kwargs["pressure_callback"]()
        window.autohide.on_mouse_enter.assert_called_once_with()
        assert kwargs["pressure_threshold"] == 25

    def test_update_barrier_disables_pressure_callback_when_not_configured(self):
        geom = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        work = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        monitor = _fake_monitor(geometry=geom, workarea=work)
        window = _make_window(
            config=SimpleNamespace(
                hide_mode="autohide",
                pos=Position.BOTTOM,
                pressure_reveal_enabled=False,
                pressure_threshold=25,
            )
        )
        controller = _make_controller(window)
        controller._resolve_target_monitor = MagicMock(return_value=monitor)

        controller.update_barrier()

        kwargs = window.surface_service.update_pointer_barrier.call_args.kwargs
        assert kwargs["pressure_callback"] is None
        assert kwargs["pressure_threshold"] == 25

    def test_barrier_pressure_reveals_autohide(self):
        controller = _make_controller(
            _make_window(autohide=SimpleNamespace(on_mouse_enter=MagicMock()))
        )

        controller._on_barrier_pressure()

        controller._window.autohide.on_mouse_enter.assert_called_once_with()

    def test_barrier_pressure_noops_without_autohide(self):
        controller = _make_controller(_make_window(autohide=None))

        controller._on_barrier_pressure()

    def test_update_struts_refreshes_barrier_and_struts(self):
        controller = _make_controller(_make_window())
        controller.set_struts = MagicMock()
        controller.update_barrier = MagicMock()

        controller.update_struts()

        controller.set_struts.assert_called_once()
        controller.update_barrier.assert_called_once()

    def test_refresh_pressure_handler_updates_barrier(self):
        controller = _make_controller(_make_window())
        controller.update_barrier = MagicMock()

        controller.refresh_pressure_handler()

        controller.update_barrier.assert_called_once_with()

    def test_start_and_stop_active_display_manage_timer(self, monkeypatch):
        added: list[tuple[int, object]] = []
        removed: list[int] = []
        monkeypatch.setattr(
            placement_mod.GLib,
            "timeout_add_seconds",
            lambda delay, callback: added.append((delay, callback)) or 77,
        )
        monkeypatch.setattr(
            placement_mod.GLib, "source_remove", lambda source: removed.append(source)
        )
        controller = _make_controller(_make_window())

        controller.start_active_display()
        controller.start_active_display()
        controller.stop_active_display()

        assert added == [(2, controller._poll_active_display)]
        assert removed == [77]
        assert controller._active_display_timer == 0

    def test_poll_active_display_handles_missing_cursor_services(self):
        controller = _make_controller(_make_window(get_display=lambda: None))
        assert controller._poll_active_display() is True

        display = FakeDisplay(get_default_seat=lambda: None, get_n_monitors=lambda: 0)
        controller = _make_controller(_make_window(get_display=lambda: display))
        assert controller._poll_active_display() is True

        seat = SimpleNamespace(get_pointer=lambda: None)
        display = FakeDisplay(get_default_seat=lambda: seat, get_n_monitors=lambda: 0)
        controller = _make_controller(_make_window(get_display=lambda: display))
        assert controller._poll_active_display() is True

    def test_poll_active_display_repositions_when_monitor_changes(self):
        pointer = SimpleNamespace(get_position=lambda: (None, 400, 100))
        seat = SimpleNamespace(get_pointer=lambda: pointer)
        monitor = SimpleNamespace(
            get_geometry=lambda: SimpleNamespace(x=0, y=0, width=1920, height=1080)
        )
        display = FakeDisplay(
            get_n_monitors=lambda: 1,
            get_monitor=lambda idx: monitor if idx == 0 else None,
            get_default_seat=lambda: seat,
            get_monitor_at_point=lambda x, y: monitor,
        )
        controller = _make_controller(_make_window(get_display=lambda: display))
        controller.reposition = MagicMock()

        assert controller._poll_active_display() is True

        assert controller._active_monitor is monitor
        controller.reposition.assert_called_once()

    def test_resolve_target_monitor_uses_active_display_and_fallbacks(self):
        controller = _make_controller(
            _make_window(
                config=SimpleNamespace(
                    active_display=True,
                    monitor_index=-1,
                    pressure_reveal_enabled=False,
                    pressure_threshold=50,
                    monitor_connector=None,
                    dock_alignment=0.5,
                )
            )
        )
        active_monitor = object()
        controller._active_monitor = active_monitor
        assert controller._resolve_target_monitor(display=MagicMock()) is active_monitor

        primary = object()
        no_get_n = SimpleNamespace(
            get_n_monitors=lambda: 1,
            get_primary_monitor=lambda: None,
            get_monitor=lambda idx: primary if idx == 0 else None,
        )
        controller = _make_controller(
            _make_window(
                config=SimpleNamespace(
                    active_display=False,
                    monitor_index=-1,
                    pressure_reveal_enabled=False,
                    pressure_threshold=50,
                    monitor_connector=None,
                    dock_alignment=0.5,
                )
            )
        )
        assert controller._resolve_target_monitor(display=no_get_n) is primary

        empty_display = FakeDisplay(get_n_monitors=lambda: 0)
        assert controller._resolve_target_monitor(display=empty_display) is None

        selected = object()
        display = FakeDisplay(
            get_n_monitors=lambda: 2,
            get_monitor=lambda idx: selected if idx == 1 else None,
            get_primary_monitor=lambda: None,
        )
        controller = _make_controller(
            _make_window(
                config=SimpleNamespace(
                    active_display=False,
                    monitor_index=1,
                    pressure_reveal_enabled=False,
                    pressure_threshold=50,
                    monitor_connector=None,
                    dock_alignment=0.5,
                )
            )
        )
        assert controller._resolve_target_monitor(display=display) is selected

        fallback = object()
        display = FakeDisplay(
            get_n_monitors=lambda: 2,
            get_monitor=lambda idx: fallback if idx == 0 else None,
            get_primary_monitor=lambda: None,
        )
        controller = _make_controller(
            _make_window(
                config=SimpleNamespace(
                    active_display=False,
                    monitor_index=9,
                    pressure_reveal_enabled=False,
                    pressure_threshold=50,
                    monitor_connector=None,
                    dock_alignment=0.5,
                )
            )
        )
        assert controller._resolve_target_monitor(display=display) is fallback

    def test_resolve_target_monitor_prefers_connector_over_index(self):
        indexed = object()
        connected = object()
        display = FakeDisplay(
            connectors={0: "eDP-1", 1: "DP-1"},
            get_n_monitors=lambda: 2,
            get_monitor=lambda idx: connected if idx == 1 else indexed,
            get_primary_monitor=lambda: indexed,
        )
        controller = _make_controller(
            _make_window(
                config=SimpleNamespace(
                    active_display=False,
                    monitor_index=0,
                    monitor_connector="DP-1",
                    pressure_reveal_enabled=False,
                    pressure_threshold=50,
                    dock_alignment=0.5,
                )
            )
        )

        assert controller._resolve_target_monitor(display=display) is connected

    def test_resolve_target_monitor_falls_back_to_index_when_connector_missing(self):
        primary = object()
        indexed = object()
        display = FakeDisplay(
            connectors={0: "HDMI-A-1", 1: "eDP-1"},
            get_n_monitors=lambda: 2,
            get_monitor=lambda idx: indexed if idx == 1 else primary,
            get_primary_monitor=lambda: primary,
        )
        controller = _make_controller(
            _make_window(
                config=SimpleNamespace(
                    active_display=False,
                    monitor_index=1,
                    monitor_connector="DP-1",
                    pressure_reveal_enabled=False,
                    pressure_threshold=50,
                    dock_alignment=0.5,
                )
            )
        )

        assert controller._resolve_target_monitor(display=display) is indexed

    def test_reposition_updates_input_region_and_redraw(self):
        window = _make_window(dodge_monitor=MagicMock())
        controller = _make_controller(window)
        controller.position_dock = MagicMock()
        controller.set_struts = MagicMock()

        controller.reposition()

        window.invalidate_current_geometry_frame.assert_called_once()
        controller.position_dock.assert_called_once()
        controller.set_struts.assert_called_once()
        window.update_input_region.assert_called_once()
        window.drawing_area.queue_draw.assert_called_once()
        window.dodge_monitor.evaluate_now.assert_called_once()
