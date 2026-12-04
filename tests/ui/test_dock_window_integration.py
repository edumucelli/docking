"""Integration-style tests for DockWindow event handlers."""

from __future__ import annotations

from types import MethodType, SimpleNamespace
from unittest.mock import MagicMock

import pytest

import docking.ui.dock_window as dock_window_mod
import docking.ui.input_controller as input_controller_mod
import docking.ui.renderer as renderer_mod
from docking.core.config import Config
from docking.core.items import FILE_KIND, FOLDER_KIND
from docking.core.position import Position
from docking.core.theme import Theme
from docking.platform.model import AnimationTickResult, DockItem
from docking.ui.autohide import HideState
from docking.ui.geometry import Rect, build_geometry_frame
from docking.ui.interaction import DockInteractionCoordinator


def _autohide(*, enabled: bool = False, state: HideState = HideState.VISIBLE):
    return SimpleNamespace(
        enabled=enabled,
        pointer_reveal_enabled=True,
        state=state,
        hide_offset=0.0,
        zoom_progress=1.0 if enabled else 0.0,
        on_mouse_leave=MagicMock(),
        on_mouse_enter=MagicMock(),
        reconcile=MagicMock(),
        set_hovered=MagicMock(),
        set_disabled=MagicMock(),
        reset=MagicMock(),
    )


@pytest.mark.parametrize("subscribed", [False, True])
def test_final_allocation_refreshes_overlap_after_geometry_is_available(subscribed):
    monitor = MagicMock() if subscribed else None
    window = SimpleNamespace(
        dodge_monitor=monitor, invalidate_current_geometry_frame=MagicMock()
    )
    dock_window_mod.DockWindow._on_size_allocate(window, None, None)
    window.invalidate_current_geometry_frame.assert_called_once()
    if subscribed:
        monitor.evaluate_now.assert_called_once()


def _model_mock(
    tick: AnimationTickResult | None = None,
) -> MagicMock:
    model = MagicMock()
    model.tick_animations.return_value = tick or AnimationTickResult(
        changed=False,
        active=False,
    )
    return model


def _window_cache(
    *,
    current_geometry_frame=None,
    current_geometry_frame_signature=None,
    applied_input_frame=None,
    last_blur_region=None,
):
    cache = dock_window_mod._DockWindowCache()
    if current_geometry_frame is not None:
        cache.geometry_frame = dock_window_mod._GeometryFrameCacheEntry(
            frame=current_geometry_frame,
            signature=current_geometry_frame_signature,
        )
    cache.applied_input_frame = applied_input_frame
    cache.last_blur_region = last_blur_region
    return cache


def _bind_geometry_signature(stub):
    stub._geometry_signature = MethodType(
        dock_window_mod.DockWindow._geometry_signature, stub
    )
    stub.build_and_store_geometry_frame = MethodType(
        dock_window_mod.DockWindow.build_and_store_geometry_frame, stub
    )
    stub.current_or_build_geometry_frame = MethodType(
        dock_window_mod.DockWindow.current_or_build_geometry_frame, stub
    )
    stub.clear_scheduled_redraw = MethodType(
        dock_window_mod.DockWindow.clear_scheduled_redraw, stub
    )
    stub._flush_scheduled_redraw = MethodType(
        dock_window_mod.DockWindow._flush_scheduled_redraw, stub
    )
    stub.schedule_redraw = MethodType(dock_window_mod.DockWindow.schedule_redraw, stub)
    stub.invalidate_current_geometry_frame = MethodType(
        dock_window_mod.DockWindow.invalidate_current_geometry_frame, stub
    )
    stub.popup_anchor_for_item = MethodType(
        dock_window_mod.DockWindow.popup_anchor_for_item, stub
    )
    return stub


def _controller(stub):
    if not hasattr(stub, "surface_service"):
        stub.surface_service = SimpleNamespace(input_region_alpha=0.0)
    if not hasattr(stub, "interaction"):
        stub.interaction = MagicMock()
    interactions = getattr(stub, "_interactions", MagicMock())
    interactions.show_applet_stack.return_value = False
    controller = SimpleNamespace(
        _window=stub,
        _interactions=interactions,
        _application_launcher=getattr(stub, "_application_launcher", MagicMock()),
        _target_service=getattr(stub, "_target_service", MagicMock()),
        _click_x=getattr(stub, "_click_x", -1.0),
        _click_y=getattr(stub, "_click_y", -1.0),
        _click_button=getattr(stub, "_click_button", 0),
        _last_pointer_motion_us=None,
        dnd=getattr(
            stub,
            "dnd",
            SimpleNamespace(
                drag_index=-1,
                drop_insert_index=-1,
                drop_target_id="",
            ),
        ),
    )
    controller.activate_item = MethodType(
        input_controller_mod.DockInputController.activate_item, controller
    )
    controller._show_folder_stack_for_item = MethodType(
        input_controller_mod.DockInputController._show_folder_stack_for_item,
        controller,
    )
    controller._show_hover_stack_for_item = MethodType(
        input_controller_mod.DockInputController._show_hover_stack_for_item,
        controller,
    )
    controller._stack_anchor_for_item = MethodType(
        input_controller_mod.DockInputController._stack_anchor_for_item,
        controller,
    )
    return controller


def _make_stub(item: DockItem | None = None):
    item = item or DockItem(desktop_id="firefox.desktop")
    frame = SimpleNamespace(
        cursor_rect=Rect(0, 0, 100, 100),
        item_at_point=MagicMock(return_value=item),
        geometry_for_item=MagicMock(return_value=None),
    )
    stub = SimpleNamespace()
    stub.config = SimpleNamespace(
        pos=Position.BOTTOM,
        left_click_action="toggle",
        middle_click_action="new-window",
        dock_item_click_effects_enabled=True,
        dock_item_click_effect="bounce",
        stack_unfold="click",
        icon_size=48,
        additional_distance_from_edge=0,
    )
    stub.model = MagicMock()
    stub.model.visible_items.return_value = [item]
    stub.model.get_applet = MagicMock()
    stub.theme = SimpleNamespace(
        item_padding=8,
        horizontal_padding=10,
        urgent_glow_time_ms=500,
        launch_bounce_time_ms=600,
    )
    stub.window_tracker = MagicMock()
    stub._interactions = MagicMock()
    stub.tooltip = MagicMock()
    stub.hover = MagicMock()
    stub.hover.hovered_item = item
    stub.hover.cancel = MagicMock()
    stub.preview = None
    stub.autohide = _autohide(enabled=False)
    stub.cursor_x = 12.0
    stub.cursor_y = 6.0
    stub._click_x = 12.0
    stub._click_y = 6.0
    stub.local_cursor_main = MagicMock(return_value=-1e6)
    stub.hit_test = MagicMock(return_value=item)
    stub.update_input_region = MagicMock()
    stub.drawing_area = MagicMock()
    stub.get_position = MagicMock(return_value=(100, 200))
    stub.get_display = MagicMock(
        return_value=SimpleNamespace(get_xdisplay=lambda: None)
    )
    stub.get_size = MagicMock(return_value=(1920, 122))
    stub._test_geometry_frame = frame
    stub._cache = _window_cache(
        current_geometry_frame=frame,
        applied_input_frame=frame,
    )
    stub._redraw_source_id = None
    stub.geometry = SimpleNamespace(build_frame=lambda **_kwargs: frame)
    stub.dock_hovered = True
    stub.zoom_animator = SimpleNamespace(progress=1.0)
    stub.placement = SimpleNamespace(set_struts=MagicMock())
    stub.interaction = MagicMock()
    stub.interaction.is_pointer_inside_dock.return_value = False
    stub.interaction.on_effective_enter = MagicMock()
    stub.interaction.on_effective_leave = MagicMock()
    _bind_geometry_signature(stub)
    return stub, item


class TestButtonReleaseFlow:
    def test_right_click_opens_context_menu(self):
        # Given
        stub, _item = _make_stub()
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_RIGHT, state=0
        )

        # When
        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is True
        stub._interactions.show_context_menu.assert_called_once_with(
            event=event,
            cursor_main=12.0,
            frame=stub._test_geometry_frame,
            force_background=False,
        )

    def test_ctrl_right_click_opens_background_context_menu(self):
        # Given
        stub, _item = _make_stub()
        event = SimpleNamespace(
            x=12.0,
            y=6.0,
            button=dock_window_mod.MOUSE_RIGHT,
            state=dock_window_mod.Gdk.ModifierType.CONTROL_MASK,
        )

        # When
        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is True
        stub._interactions.show_context_menu.assert_called_once_with(
            event=event,
            cursor_main=12.0,
            frame=stub._test_geometry_frame,
            force_background=True,
        )

    def test_left_click_on_applet_updates_tooltip_immediately(self, monkeypatch):
        # Given
        item = DockItem(desktop_id="applet://quote")
        stub, _ = _make_stub(item=item)
        stub._test_geometry_frame.geometry_for_item.return_value = SimpleNamespace(
            draw_rect=SimpleNamespace(x=4, y=5, w=48, h=48),
            anchor_point=lambda *, win_x, win_y, position: (win_x + 4, win_y + 5),
        )
        applet = MagicMock()
        stub.model.get_applet.return_value = applet
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        monkeypatch.setattr(
            input_controller_mod,
            "is_applet",
            lambda desktop_id: desktop_id.startswith("applet://"),
        )
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 999
        )

        # When
        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is True
        anchor = applet.set_popup_anchor.call_args.args[0]
        assert anchor.x == 128
        assert anchor.y == 205
        assert anchor.position == Position.BOTTOM
        assert anchor.parent is stub
        applet.on_clicked.assert_called_once()
        stub.tooltip.update.assert_called_once_with(item, stub._test_geometry_frame)
        stub.hover.start_anim_pump.assert_called_once_with(350)

    def test_left_click_opens_declarative_applet_stack(self, monkeypatch):
        item = DockItem(desktop_id="applet://devices")
        stub, _ = _make_stub(item=item)
        stub._test_geometry_frame.geometry_for_item.return_value = SimpleNamespace(
            draw_rect=SimpleNamespace(x=4, y=5, w=48, h=48),
            anchor_point=lambda *, win_x, win_y, position: (win_x + 4, win_y + 5),
        )
        applet = MagicMock()
        stub.model.get_applet.return_value = applet
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        monkeypatch.setattr(
            input_controller_mod,
            "is_applet",
            lambda desktop_id: desktop_id.startswith("applet://"),
        )
        controller = _controller(stub)
        controller._interactions.show_applet_stack.return_value = True

        handled = input_controller_mod.DockInputController._on_button_release(
            controller, MagicMock(), event
        )

        assert handled is True
        controller._interactions.show_applet_stack.assert_called_once_with(
            applet=applet,
            anchor=input_controller_mod.StackAnchor(
                x=104,
                y=205,
                icon_w=48,
                position=Position.BOTTOM,
            ),
            parent=stub,
        )
        applet.on_clicked.assert_not_called()
        stub.tooltip.hide.assert_called_once()
        stub.tooltip.update.assert_not_called()

    def test_middle_click_on_applet_skips_declarative_stack(self, monkeypatch):
        item = DockItem(desktop_id="applet://devices")
        stub, _ = _make_stub(item=item)
        applet = MagicMock()
        stub.model.get_applet.return_value = applet
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_MIDDLE, state=0
        )
        monkeypatch.setattr(
            input_controller_mod,
            "is_applet",
            lambda desktop_id: desktop_id.startswith("applet://"),
        )
        controller = _controller(stub)
        controller._interactions.show_applet_stack.return_value = True

        handled = input_controller_mod.DockInputController._on_button_release(
            controller, MagicMock(), event
        )

        assert handled is True
        controller._interactions.show_applet_stack.assert_not_called()
        applet.on_clicked.assert_called_once()

    def test_left_click_running_app_toggles_focus(self, monkeypatch):
        # Given
        item = DockItem(desktop_id="firefox.desktop", is_running=True)
        stub, _ = _make_stub(item=item)
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 1010
        )

        # When
        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is True
        stub.window_tracker.toggle_focus.assert_called_once_with("firefox.desktop")
        stub.hover.start_anim_pump.assert_called_once_with(350)
        assert item.last_clicked == 1010
        assert item.last_launched == 0

    @pytest.mark.parametrize("target", ["portable", "missing", "replaced", "shortcut"])
    def test_windows_middle_click_uses_exact_runtime_or_catalog_target(
        self, monkeypatch, tmp_path, target
    ):
        from dataclasses import replace

        from docking.platform.applications.backend import LaunchOutcome
        from docking.platform.applications.implementations.windows import (
            launch as windows_launch,
        )
        from docking.platform.applications.launcher import ApplicationLauncher
        from docking.platform.applications.types import ApplicationOrigin
        from docking.platform.native.windows import launching
        from tests.platform.application_fakes import (
            ApplicationRegistryStub,
            application,
        )

        path = tmp_path / "Portable résumé tool.exe"
        if target == "portable":
            path.write_bytes(b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0")
        elif target == "replaced":
            path.write_text("ordinary file", encoding="utf-8")
        process = SimpleNamespace(pid=42, poll=lambda: None)
        popen = MagicMock(return_value=process)
        launch_shortcut = MagicMock(return_value=LaunchOutcome(True))
        monkeypatch.setattr(launching, "launch_shortcut", launch_shortcut)
        import subprocess

        monkeypatch.setattr(subprocess, "Popen", popen)

        installed = replace(
            application("installed"), launch_target=r"C:\Pins\Installed.lnk"
        )
        runtime = replace(
            application("portable"),
            origin=ApplicationOrigin.RUNTIME,
            executable_path=path,
        )
        registry = ApplicationRegistryStub((installed,))
        info = installed if target == "shortcut" else runtime
        item = DockItem(
            info.desktop_id,
            is_running=True,
            application_info=info,
            runtime_executable="" if target == "shortcut" else str(path),
        )
        stub, _ = _make_stub(item)
        provenance = MagicMock()
        stub._application_launcher = ApplicationLauncher(
            registry,
            provenance,
            backend=windows_launch.WindowsApplicationLaunchBackend(),
        )
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_MIDDLE, state=0
        )

        assert input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )
        if target == "portable":
            popen.assert_called_once_with(
                [str(path)], executable=str(path), shell=False
            )
            provenance.record_launch.assert_called_once_with(
                process=process, desktop_id=runtime.desktop_id, executable_path=path
            )
        else:
            popen.assert_not_called()
        if target == "shortcut":
            launch_shortcut.assert_called_once_with(installed.launch_target)
        else:
            launch_shortcut.assert_not_called()

    @pytest.mark.parametrize("effect", ["bounce", "pulse", "wobble"])
    @pytest.mark.parametrize(
        ("launch_ms", "pump_ms"),
        [(600, 600), (800, 800), (805, 805), (0, 350), (100, 350)],
    )
    def test_left_click_stopped_app_uses_application_launcher(
        self, monkeypatch, effect, launch_ms, pump_ms
    ):
        item = DockItem(desktop_id="firefox.desktop", is_running=False)
        stub, _ = _make_stub(item=item)
        stub.config.dock_item_click_effect = effect
        stub.theme.launch_bounce_time_ms = launch_ms
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 1515
        )
        controller = _controller(stub)

        handled = input_controller_mod.DockInputController._on_button_release(
            controller, MagicMock(), event
        )

        assert handled is True
        controller._application_launcher.launch.assert_called_once_with(
            "firefox.desktop"
        )
        assert item.last_clicked == 1515
        assert item.last_launched == 1515
        stub.hover.start_anim_pump.assert_called_once_with(pump_ms)

    def test_click_refreshes_running_state_before_launching(self, monkeypatch):
        item = DockItem(desktop_id="firefox.desktop", is_running=False)
        stub, _ = _make_stub(item=item)
        stub.window_tracker.refresh.side_effect = lambda: setattr(
            item, "is_running", True
        )
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        controller = _controller(stub)

        assert input_controller_mod.DockInputController._on_button_release(
            controller, MagicMock(), event
        )

        stub.window_tracker.refresh.assert_called_once_with()
        stub.window_tracker.toggle_focus.assert_called_once_with("firefox.desktop")
        controller._application_launcher.launch.assert_not_called()
        controller._application_launcher.launch_new_window.assert_not_called()
        assert item.last_launched == 0

    @pytest.mark.parametrize("effect", ["bounce", "pulse", "wobble"])
    @pytest.mark.parametrize(
        ("launch_ms", "pump_ms"),
        [(600, 600), (800, 800), (805, 805), (0, 350), (100, 350)],
    )
    def test_middle_click_new_window_launches_running_app(
        self, monkeypatch, effect, launch_ms, pump_ms
    ):
        item = DockItem(desktop_id="firefox.desktop", is_running=True)
        stub, _ = _make_stub(item=item)
        stub.config.dock_item_click_effect = effect
        stub.theme.launch_bounce_time_ms = launch_ms
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_MIDDLE, state=0
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 2020
        )
        controller = _controller(stub)

        handled = input_controller_mod.DockInputController._on_button_release(
            controller, MagicMock(), event
        )

        assert handled is True
        controller._application_launcher.launch_new_window.assert_called_once_with(
            "firefox.desktop", runtime_app=None
        )
        assert item.last_launched == 2020
        stub.hover.start_anim_pump.assert_called_once_with(pump_ms)

    @pytest.mark.parametrize("button", [1, 2])
    @pytest.mark.parametrize("effect", ["bounce", "pulse", "wobble"])
    @pytest.mark.parametrize("launch_ms", [100, 800])
    def test_launch_without_click_effect_keeps_short_click_feedback(
        self, monkeypatch, button, effect, launch_ms
    ):
        item = DockItem(desktop_id="firefox.desktop", is_running=button == 2)
        stub, _ = _make_stub(item=item)
        stub.config.dock_item_click_effects_enabled = False
        stub.config.dock_item_click_effect = effect
        stub.theme.launch_bounce_time_ms = launch_ms
        event = SimpleNamespace(x=12.0, y=6.0, button=button, state=0)
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 2020
        )
        controller = _controller(stub)

        assert input_controller_mod.DockInputController._on_button_release(
            controller, MagicMock(), event
        )

        launcher = controller._application_launcher
        if button == 1:
            launcher.launch.assert_called_once_with("firefox.desktop")
        else:
            launcher.launch_new_window.assert_called_once_with(
                "firefox.desktop", runtime_app=None
            )
        assert item.last_clicked == 2020
        assert item.last_launched == 0
        stub.hover.start_anim_pump.assert_called_once_with(350)

    def test_left_click_cycle_dispatches_cycle_action(self, monkeypatch):
        item = DockItem(desktop_id="firefox.desktop", is_running=True)
        stub, _ = _make_stub(item=item)
        stub.config.left_click_action = "cycle"
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 1111
        )

        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )

        assert handled is True
        stub.window_tracker.cycle.assert_called_once_with("firefox.desktop")
        stub.window_tracker.toggle_focus.assert_not_called()
        assert item.last_clicked == 1111
        assert item.last_launched == 0

    def test_left_click_most_recent_dispatches_mru_action(self, monkeypatch):
        item = DockItem(desktop_id="firefox.desktop", is_running=True)
        stub, _ = _make_stub(item=item)
        stub.config.left_click_action = "most-recent"
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 1313
        )

        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )

        assert handled is True
        stub.window_tracker.activate_most_recent.assert_called_once_with(
            "firefox.desktop"
        )
        stub.window_tracker.toggle_focus.assert_not_called()
        assert item.last_launched == 0

    def test_left_click_most_recent_minimizes_the_active_app(self):
        item = DockItem(desktop_id="firefox.desktop", is_running=True)
        stub, _ = _make_stub(item=item)
        stub.config.left_click_action = "most-recent"
        stub.window_tracker.list_windows.return_value = [
            SimpleNamespace(active=True, can_minimize=True)
        ]
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )

        assert input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )
        stub.window_tracker.minimize_all.assert_called_once_with("firefox.desktop")
        stub.window_tracker.activate_most_recent.assert_not_called()

    def test_middle_click_minimizes_when_configured(self, monkeypatch):
        item = DockItem(desktop_id="firefox.desktop", is_running=True)
        stub, _ = _make_stub(item=item)
        stub.config.middle_click_action = "minimize"
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_MIDDLE, state=0
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 2121
        )

        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )

        assert handled is True
        stub.window_tracker.minimize_all.assert_called_once_with("firefox.desktop")
        stub.window_tracker.toggle_focus.assert_not_called()
        assert item.last_launched == 0

    def test_middle_click_close_focused_when_configured(self, monkeypatch):
        item = DockItem(desktop_id="firefox.desktop", is_running=True)
        stub, _ = _make_stub(item=item)
        stub.config.middle_click_action = "close-focused"
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_MIDDLE, state=0
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 2222
        )

        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )

        assert handled is True
        stub.window_tracker.close_focused.assert_called_once_with("firefox.desktop")
        stub.window_tracker.toggle_focus.assert_not_called()
        assert item.last_launched == 0

    def test_ctrl_click_still_force_launches(self, monkeypatch):
        item = DockItem(desktop_id="firefox.desktop", is_running=True)
        stub, _ = _make_stub(item=item)
        stub.config.left_click_action = "cycle"
        event = SimpleNamespace(
            x=12.0,
            y=6.0,
            button=dock_window_mod.MOUSE_LEFT,
            state=dock_window_mod.Gdk.ModifierType.CONTROL_MASK,
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 2323
        )
        controller = _controller(stub)

        handled = input_controller_mod.DockInputController._on_button_release(
            controller, MagicMock(), event
        )

        assert handled is True
        controller._application_launcher.launch_new_window.assert_called_once_with(
            "firefox.desktop", runtime_app=None
        )
        stub.window_tracker.cycle.assert_not_called()
        assert item.last_launched == 2323

    def test_left_click_file_item_opens_target(self, monkeypatch):
        item = DockItem(
            desktop_id="file:///tmp/notes.txt",
            kind=FILE_KIND,
            target="file:///tmp/notes.txt",
        )
        stub, _ = _make_stub(item=item)
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 3030
        )
        controller = _controller(stub)

        handled = input_controller_mod.DockInputController._on_button_release(
            controller, MagicMock(), event
        )

        assert handled is True
        controller._target_service.open_target.assert_called_once_with(
            "file:///tmp/notes.txt"
        )
        assert item.last_launched == 0

    def test_left_click_folder_item_opens_folder_stack(self, monkeypatch):
        item = DockItem(
            desktop_id="file:///tmp/docs",
            kind=FOLDER_KIND,
            target="file:///tmp/docs",
        )
        stub, _ = _make_stub(item=item)
        stub._test_geometry_frame.geometry_for_item.return_value = SimpleNamespace(
            draw_rect=SimpleNamespace(x=4, y=5, w=48, h=48),
            anchor_point=lambda *, win_x, win_y, position: (win_x + 4, win_y + 5),
        )
        event = SimpleNamespace(
            x=12.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", lambda: 4040
        )

        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )

        assert handled is True
        stub._interactions.show_folder_stack.assert_called_once()
        kwargs = stub._interactions.show_folder_stack.call_args.kwargs
        assert kwargs["item"] is item
        assert kwargs["anchor"] == input_controller_mod.StackAnchor(
            x=104,
            y=205,
            icon_w=48,
            position=Position.BOTTOM,
        )
        assert kwargs["toggle_if_same_item"] is True

    def test_hover_folder_item_opens_folder_stack_when_enabled(self):
        item = DockItem(
            desktop_id="file:///tmp/docs",
            kind=FOLDER_KIND,
            target="file:///tmp/docs",
        )
        stub, _ = _make_stub(item=item)
        stub.config.stack_unfold = "hover"
        widget = MagicMock()
        event = SimpleNamespace(x=12.0, y=9.0)

        handled = input_controller_mod.DockInputController._on_motion(
            _controller(stub), widget, event
        )

        assert handled is False
        stub._interactions.prewarm_folder_stack.assert_called_once_with(item)
        stub._interactions.show_folder_stack.assert_called_once()
        kwargs = stub._interactions.show_folder_stack.call_args.kwargs
        assert kwargs["item"] is item
        assert kwargs["toggle_if_same_item"] is False

    def test_hover_folder_item_waits_for_autohide_visible_state(self):
        item = DockItem(
            desktop_id="file:///tmp/docs",
            kind=FOLDER_KIND,
            target="file:///tmp/docs",
        )
        stub, _ = _make_stub(item=item)
        stub.config.stack_unfold = "hover"
        stub.autohide = _autohide(enabled=True, state=HideState.SHOWING)
        widget = MagicMock()
        event = SimpleNamespace(x=12.0, y=9.0)

        handled = input_controller_mod.DockInputController._on_motion(
            _controller(stub), widget, event
        )

        assert handled is False
        stub._interactions.prewarm_folder_stack.assert_called_once_with(item)
        stub._interactions.show_folder_stack.assert_not_called()

    def test_hover_devices_applet_opens_shared_stack_when_enabled(self, monkeypatch):
        item = DockItem(desktop_id="applet://devices")
        stub, _ = _make_stub(item=item)
        stub.config.stack_unfold = "hover"
        stub._test_geometry_frame.geometry_for_item.return_value = SimpleNamespace(
            draw_rect=SimpleNamespace(x=4, y=5, w=48, h=48),
            anchor_point=lambda *, win_x, win_y, position: (win_x + 4, win_y + 5),
        )
        applet = MagicMock()
        stub.model.get_applet.return_value = applet
        monkeypatch.setattr(
            input_controller_mod,
            "is_applet",
            lambda desktop_id: desktop_id.startswith("applet://"),
        )
        controller = _controller(stub)

        handled = input_controller_mod.DockInputController._on_motion(
            controller, MagicMock(), SimpleNamespace(x=12.0, y=9.0)
        )

        assert handled is False
        controller._interactions.show_applet_stack.assert_called_once_with(
            applet=applet,
            anchor=input_controller_mod.StackAnchor(
                x=104,
                y=205,
                icon_w=48,
                position=Position.BOTTOM,
            ),
            parent=stub,
            toggle_if_same_owner=False,
            opened_by_hover=True,
        )

    def test_click_mode_does_not_open_devices_stack_on_hover(self, monkeypatch):
        item = DockItem(desktop_id="applet://devices")
        stub, _ = _make_stub(item=item)
        monkeypatch.setattr(
            input_controller_mod,
            "is_applet",
            lambda desktop_id: desktop_id.startswith("applet://"),
        )
        controller = _controller(stub)

        handled = input_controller_mod.DockInputController._on_motion(
            controller, MagicMock(), SimpleNamespace(x=12.0, y=9.0)
        )

        assert handled is False
        controller._interactions.show_applet_stack.assert_not_called()

    def test_motion_prewarms_hovered_folder_item_in_click_mode(self):
        item = DockItem(
            desktop_id="file:///tmp/docs",
            kind=FOLDER_KIND,
            target="file:///tmp/docs",
        )
        stub, _ = _make_stub(item=item)
        widget = MagicMock()
        event = SimpleNamespace(x=12.0, y=9.0)

        handled = input_controller_mod.DockInputController._on_motion(
            _controller(stub), widget, event
        )

        assert handled is False
        stub._interactions.prewarm_folder_stack.assert_called_once_with(item)
        stub._interactions.show_folder_stack.assert_not_called()

    def test_drag_delta_above_threshold_is_ignored(self):
        # Given
        stub, _item = _make_stub()
        stub._click_x = 0.0
        event = SimpleNamespace(
            x=40.0, y=6.0, button=dock_window_mod.MOUSE_LEFT, state=0
        )
        # When
        handled = input_controller_mod.DockInputController._on_button_release(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is False
        stub._interactions.show_context_menu.assert_not_called()


class TestScrollAndHoverFlow:
    def test_scroll_on_applet_updates_tooltip(self, monkeypatch):
        # Given
        item = DockItem(desktop_id="applet://volume")
        stub, _ = _make_stub(item=item)
        applet = MagicMock()
        stub.model.get_applet.return_value = applet
        event = SimpleNamespace(
            x=10.0,
            y=5.0,
            direction=dock_window_mod.Gdk.ScrollDirection.UP,
        )
        monkeypatch.setattr(
            input_controller_mod,
            "is_applet",
            lambda desktop_id: desktop_id.startswith("applet://"),
        )

        # When
        handled = input_controller_mod.DockInputController._on_scroll(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is True
        applet.on_scroll.assert_called_once_with(True)
        stub.tooltip.update.assert_called_once_with(item, stub._test_geometry_frame)

    def test_smooth_scroll_on_applet_uses_delta_direction(self, monkeypatch):
        item = DockItem(desktop_id="applet://separator")
        stub, _ = _make_stub(item=item)
        applet = MagicMock()
        stub.model.get_applet.return_value = applet
        event = SimpleNamespace(
            x=10.0,
            y=5.0,
            direction=dock_window_mod.Gdk.ScrollDirection.SMOOTH,
            get_scroll_deltas=lambda: (True, 0.0, -1.0),
        )
        monkeypatch.setattr(
            input_controller_mod,
            "is_applet",
            lambda desktop_id: desktop_id.startswith("applet://"),
        )

        handled = input_controller_mod.DockInputController._on_scroll(
            _controller(stub), MagicMock(), event
        )

        assert handled is True
        applet.on_scroll.assert_called_once_with(True)
        stub.tooltip.update.assert_called_once_with(item, stub._test_geometry_frame)

    def test_smooth_scroll_without_vertical_delta_is_ignored(self, monkeypatch):
        item = DockItem(desktop_id="applet://separator")
        stub, _ = _make_stub(item=item)
        applet = MagicMock()
        stub.model.get_applet.return_value = applet
        event = SimpleNamespace(
            x=10.0,
            y=5.0,
            direction=dock_window_mod.Gdk.ScrollDirection.SMOOTH,
            get_scroll_deltas=lambda: (True, 1.0, 0.0),
        )
        monkeypatch.setattr(
            input_controller_mod,
            "is_applet",
            lambda desktop_id: desktop_id.startswith("applet://"),
        )

        handled = input_controller_mod.DockInputController._on_scroll(
            _controller(stub), MagicMock(), event
        )

        assert handled is False
        applet.on_scroll.assert_not_called()
        stub.tooltip.update.assert_not_called()

    def test_scroll_on_non_applet_returns_false(self, monkeypatch):
        # Given
        stub, _item = _make_stub()
        event = SimpleNamespace(
            x=10.0,
            y=5.0,
            direction=dock_window_mod.Gdk.ScrollDirection.DOWN,
        )
        monkeypatch.setattr(input_controller_mod, "is_applet", lambda desktop_id: False)

        # When
        handled = input_controller_mod.DockInputController._on_scroll(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is False


class TestLeaveEnterFlow:
    @pytest.mark.parametrize("mode", ["NORMAL", "GRAB", "UNGRAB"])
    @pytest.mark.parametrize("detail", ["ANCESTOR", "NONLINEAR"])
    def test_wayland_leave_does_not_query_stale_pointer(self, mode, detail):
        stub, _item = _make_stub()
        stub.get_display.return_value = SimpleNamespace()
        stub.interaction.is_pointer_inside_dock.return_value = True
        widget = MagicMock()
        event = SimpleNamespace(
            detail=getattr(dock_window_mod.Gdk.NotifyType, detail),
            mode=getattr(dock_window_mod.Gdk.CrossingMode, mode),
            x=20.0,
            y=20.0,
        )

        handled = input_controller_mod.DockInputController._on_leave(
            _controller(stub), widget, event
        )

        assert handled is True
        stub.interaction.is_pointer_inside_dock.assert_not_called()
        stub.interaction.on_effective_leave.assert_called_once_with(widget)

    def test_wayland_duplicate_leave_is_ignored(self):
        stub, _item = _make_stub()
        stub.get_display.return_value = SimpleNamespace()
        stub.dock_hovered = False
        event = SimpleNamespace(
            detail=dock_window_mod.Gdk.NotifyType.NONLINEAR,
            mode=dock_window_mod.Gdk.CrossingMode.NORMAL,
            x=20.0,
            y=20.0,
        )

        handled = input_controller_mod.DockInputController._on_leave(
            _controller(stub), MagicMock(), event
        )

        assert handled is False
        stub.interaction.is_pointer_inside_dock.assert_not_called()
        stub.interaction.on_effective_leave.assert_not_called()

    def test_leave_ignores_inferior_notify(self):
        # Given
        stub, _item = _make_stub()
        event = SimpleNamespace(
            detail=dock_window_mod.Gdk.NotifyType.INFERIOR,
            mode=dock_window_mod.Gdk.CrossingMode.NORMAL,
            x=2.0,
            y=2.0,
        )
        # When
        handled = input_controller_mod.DockInputController._on_leave(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is False

    def test_leave_with_live_pointer_inside_input_rect_is_ignored(self):
        # Given
        stub, _item = _make_stub()
        stub._cache.geometry_frame.frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 100, 100)
        )
        event = SimpleNamespace(
            detail=dock_window_mod.Gdk.NotifyType.NONLINEAR,
            mode=dock_window_mod.Gdk.CrossingMode.NORMAL,
            x=20.0,
            y=20.0,
        )
        stub.interaction.is_pointer_inside_dock.return_value = True

        # When
        handled = input_controller_mod.DockInputController._on_leave(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is False
        stub.interaction.is_pointer_inside_dock.assert_called_once()
        stub.hover.cancel.assert_not_called()

    @pytest.mark.parametrize("session_type", ["x11", "wayland"])
    def test_shape_leave_at_left_edge_uses_live_pointer_position(
        self, monkeypatch, session_type
    ):
        # An XWayland dock still needs the X11 input-shape guard.
        monkeypatch.setenv("XDG_SESSION_TYPE", session_type)
        stub, _item = _make_stub()
        stub._cache.geometry_frame.frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 100, 100)
        )
        stub.interaction.point_inside_event_frame.return_value = False
        stub.interaction.is_pointer_inside_dock.return_value = True
        event = SimpleNamespace(
            detail=dock_window_mod.Gdk.NotifyType.ANCESTOR,
            mode=dock_window_mod.Gdk.CrossingMode.NORMAL,
            x=-1.0,
            y=44.0,
        )

        handled = input_controller_mod.DockInputController._on_leave(
            _controller(stub), MagicMock(), event
        )

        assert handled is False
        stub.interaction.is_pointer_inside_dock.assert_called_once()
        stub.interaction.on_effective_leave.assert_not_called()

    def test_stale_inside_crossing_with_live_pointer_outside_releases_hover(self):
        stub, _item = _make_stub()
        widget = MagicMock()
        stub.interaction.is_pointer_inside_dock.return_value = False
        event = SimpleNamespace(
            detail=dock_window_mod.Gdk.NotifyType.NONLINEAR,
            mode=dock_window_mod.Gdk.CrossingMode.NORMAL,
            x=20.0,
            y=20.0,
        )

        handled = input_controller_mod.DockInputController._on_leave(
            _controller(stub), widget, event
        )

        assert handled is True
        stub.interaction.on_effective_leave.assert_called_once_with(widget)

    def test_leave_clears_hover_and_resets_cursor_without_preview_or_autohide(self):
        # Given
        stub, _item = _make_stub()
        widget = MagicMock()
        stub._cache.geometry_frame.frame = None
        stub._cache.applied_input_frame = None
        stub.preview = MagicMock()
        stub.preview.get_visible.return_value = False
        event = SimpleNamespace(
            detail=dock_window_mod.Gdk.NotifyType.NONLINEAR,
            mode=dock_window_mod.Gdk.CrossingMode.NORMAL,
            x=200.0,
            y=200.0,
        )

        # When
        handled = input_controller_mod.DockInputController._on_leave(
            _controller(stub), widget, event
        )
        # Then
        assert handled is True
        stub.interaction.on_effective_leave.assert_called_once_with(widget)

    def test_leave_with_visible_preview_defers_autohide_until_preview_hides(self):
        stub, _item = _make_stub()
        widget = MagicMock()
        stub._cache.geometry_frame.frame = None
        stub._cache.applied_input_frame = None
        stub.preview = MagicMock()
        stub.preview.get_visible.return_value = True
        stub.autohide = _autohide(enabled=True)
        event = SimpleNamespace(
            detail=dock_window_mod.Gdk.NotifyType.NONLINEAR,
            mode=dock_window_mod.Gdk.CrossingMode.NORMAL,
            x=200.0,
            y=200.0,
        )

        handled = input_controller_mod.DockInputController._on_leave(
            _controller(stub), widget, event
        )

        assert handled is True
        stub.interaction.on_effective_leave.assert_called_once_with(widget)

    def test_leave_with_autohide_keeps_hover_identity_until_hidden(self):
        stub, _item = _make_stub()
        widget = MagicMock()
        stub._cache.geometry_frame.frame = None
        stub._cache.applied_input_frame = None
        stub.autohide = _autohide(enabled=True)
        event = SimpleNamespace(
            detail=dock_window_mod.Gdk.NotifyType.NONLINEAR,
            mode=dock_window_mod.Gdk.CrossingMode.NORMAL,
            x=200.0,
            y=200.0,
        )

        handled = input_controller_mod.DockInputController._on_leave(
            _controller(stub), widget, event
        )

        assert handled is True
        stub.interaction.on_effective_leave.assert_called_once_with(widget)

    def test_enter_sets_cursor_and_notifies_autohide(self):
        # Given
        stub, _item = _make_stub()
        stub.autohide = _autohide(enabled=True)
        stub.dock_hovered = False
        event = SimpleNamespace(x=44.0, y=11.0)
        # When
        handled = input_controller_mod.DockInputController._on_enter(
            _controller(stub), MagicMock(), event
        )
        # Then
        assert handled is True
        assert stub.cursor_x == 44.0
        assert stub.cursor_y == 11.0
        stub.interaction.on_effective_enter.assert_called_once()

    def test_enter_does_not_trigger_effective_enter_when_outside_cursor_rect(self):
        stub, _item = _make_stub()
        stub.autohide = _autohide(enabled=True)
        stub.dock_hovered = False
        outside_frame = SimpleNamespace(cursor_rect=Rect(292, 70, 1335, 148))
        stub._test_geometry_frame = outside_frame
        event = SimpleNamespace(x=556.0, y=3.0)

        handled = input_controller_mod.DockInputController._on_enter(
            _controller(stub), MagicMock(), event
        )

        assert handled is True
        assert stub.cursor_x == 556.0
        assert stub.cursor_y == 3.0
        stub.interaction.on_effective_enter.assert_not_called()
        assert stub.dock_hovered is False

    def test_enter_treats_hidden_gap_trigger_as_inside_with_real_geometry(self):
        theme = SimpleNamespace(
            distance_from_edge=6,
            item_padding=8,
            horizontal_padding=12,
            top_padding=0,
            bottom_padding=4,
            shelf_height=21,
            stroke_width=1.0,
        )
        frame = build_geometry_frame(
            items=[DockItem(desktop_id="firefox.desktop")],
            config=SimpleNamespace(
                pos=Position.BOTTOM,
                icon_size=48,
                zoom_percent=1.5,
                zoom_enabled=True,
                additional_distance_from_edge=0,
            ),
            theme=theme,
            window_w=420,
            window_h=90,
            cursor_main=-1.0,
            autohide_state=HideState.HIDDEN,
            hide_offset=1.0,
        )
        stub, _item = _make_stub()
        stub._test_geometry_frame = frame
        stub.geometry = SimpleNamespace(build_frame=lambda **_kwargs: frame)
        stub.interaction = MagicMock()
        event = SimpleNamespace(
            x=float(frame.cursor_rect.x + frame.cursor_rect.w / 2),
            y=float(frame.cursor_rect.y + 1),
        )

        handled = input_controller_mod.DockInputController._on_enter(
            _controller(stub), MagicMock(), event
        )

        assert handled is True
        stub.interaction.on_effective_enter.assert_called_once()


class TestUrgentGlow:
    def test_has_active_urgent_glow_only_when_hidden_and_recent(self, monkeypatch):
        # Given
        stub, _item = _make_stub()
        urgent = DockItem(desktop_id="urgent.desktop", last_urgent=1500)
        old = DockItem(desktop_id="old.desktop", last_urgent=1)
        stub.model.visible_items.return_value = [urgent, old]
        state = HideState.HIDDEN
        stub.theme = SimpleNamespace(urgent_glow_time_ms=2)
        assert (
            renderer_mod.has_active_urgent_glow(
                model=stub.model, theme=stub.theme, autohide_state=state, now_us=3000
            )
            is True
        )

        assert (
            renderer_mod.has_active_urgent_glow(
                model=stub.model,
                theme=stub.theme,
                autohide_state=HideState.VISIBLE,
                now_us=3000,
            )
            is False
        )

    def test_flush_scheduled_redraw_requests_widget_draw_once(self):
        # Given
        drawing_area = MagicMock()
        stub = SimpleNamespace(drawing_area=drawing_area, _redraw_source_id=123)

        # When / Then
        assert dock_window_mod.DockWindow._flush_scheduled_redraw(stub) is False
        assert stub._redraw_source_id is None
        drawing_area.queue_draw.assert_called_once()


class TestModelChangedFlow:
    def test_model_changed_refresheshover_and_redraw(self, monkeypatch):
        # Given
        stub, _item = _make_stub()
        timeout_add = MagicMock(return_value=55)
        monkeypatch.setattr(input_controller_mod.GLib, "timeout_add", timeout_add)

        # When
        input_controller_mod.DockInputController._on_model_changed(_controller(stub))

        # Then
        stub.update_input_region.assert_called_once()
        stub.hover.on_model_changed.assert_called_once()
        stub._interactions.prewarm_visible_folder_stacks.assert_called_once_with(
            stub.model.visible_items.return_value
        )
        stub.hover.update.assert_called_once_with(12.0)
        assert stub._redraw_source_id == 55
        timeout_add.assert_called_once()

    def test_model_changed_skipshover_refresh_when_nothovering(self, monkeypatch):
        # Given
        stub, _item = _make_stub()
        stub.hover.hovered_item = None
        timeout_add = MagicMock(return_value=66)
        monkeypatch.setattr(input_controller_mod.GLib, "timeout_add", timeout_add)

        # When
        input_controller_mod.DockInputController._on_model_changed(_controller(stub))

        # Then
        stub.update_input_region.assert_called_once()
        stub.hover.on_model_changed.assert_called_once()
        stub._interactions.prewarm_visible_folder_stacks.assert_called_once_with(
            stub.model.visible_items.return_value
        )
        stub.hover.update.assert_not_called()
        assert stub._redraw_source_id == 66
        timeout_add.assert_called_once()


class TestDockWindowSetupAndGeometry:
    @pytest.mark.parametrize("mode", ["none", "always-behind"])
    def test_setup_window_applies_hints_and_connects(self, mode):
        # Given
        screen = SimpleNamespace(
            get_rgba_visual=lambda: None,
            get_system_visual=lambda: "sys-visual",
            connect=MagicMock(side_effect=[11, 12]),
            disconnect=MagicMock(),
        )
        stub = SimpleNamespace(
            set_title=MagicMock(),
            set_wmclass=MagicMock(),
            set_decorated=MagicMock(),
            set_skip_taskbar_hint=MagicMock(),
            set_skip_pager_hint=MagicMock(),
            stick=MagicMock(),
            set_keep_above=MagicMock(),
            set_type_hint=MagicMock(),
            set_app_paintable=MagicMock(),
            set_resizable=MagicMock(),
            get_screen=MagicMock(return_value=screen),
            get_display=MagicMock(return_value=SimpleNamespace()),
            set_visual=MagicMock(),
            connect=MagicMock(),
            _on_destroy=MagicMock(),
            _on_size_allocate=MagicMock(),
            config=SimpleNamespace(current_workspace_only=True, hide_mode=mode),
            surface_service=MagicMock(),
            placement=SimpleNamespace(
                attach_screen_signals=MagicMock(),
                on_realize=MagicMock(),
                on_screen_changed=MagicMock(),
                on_scale_factor_changed=MagicMock(),
                on_destroy=MagicMock(),
            ),
        )

        # When
        dock_window_mod.DockWindow._setup_window(stub)

        # Then
        stub.set_title.assert_called_once_with("Docking")
        stub.set_visual.assert_called_once_with("sys-visual")
        stub.surface_service.configure_before_realize.assert_called_once_with(
            stub, keep_above=mode != "always-behind"
        )
        stub.surface_service.set_workspace_scope.assert_called_once_with(
            current_workspace_only=True
        )
        assert stub.connect.call_count == 7
        stub.connect.assert_any_call("size-allocate", stub._on_size_allocate)
        stub.placement.attach_screen_signals.assert_called_once_with(screen)

    def test_setup_drawing_area_initializes_events(self, monkeypatch):
        # Given
        class FakeDrawingArea:
            def __init__(self):
                self.double_buffered = None
                self.events = None
                self.connected: list[str] = []

            def set_double_buffered(self, value: bool):
                self.double_buffered = value

            def set_events(self, events: int):
                self.events = events

            def connect(self, signal: str, _callback):
                self.connected.append(signal)

        monkeypatch.setattr(
            dock_window_mod.Gtk,
            "DrawingArea",
            FakeDrawingArea,
            raising=False,
        )
        stub = SimpleNamespace(
            add=MagicMock(),
            _cache=_window_cache(
                current_geometry_frame="sentinel-current",
                applied_input_frame="sentinel-applied",
            ),
        )

        # When
        dock_window_mod.DockWindow._setup_drawing_area(stub)

        # Then
        assert isinstance(stub.drawing_area, FakeDrawingArea)
        assert stub.drawing_area.double_buffered is False
        assert (
            stub.drawing_area.events & dock_window_mod.Gdk.EventMask.SMOOTH_SCROLL_MASK
        )
        assert stub.drawing_area.connected == []
        assert stub._cache.geometry_frame.frame == "sentinel-current"
        assert stub._cache.applied_input_frame == "sentinel-applied"

    def test_on_destroy_stops_dodge_monitor(self):
        dodge_monitor = MagicMock()
        stub = SimpleNamespace(
            dodge_monitor=dodge_monitor,
            interaction=MagicMock(),
        )

        dock_window_mod.DockWindow._on_destroy(stub, MagicMock())

        dodge_monitor.stop.assert_called_once_with()
        stub.interaction.hover_actions.close.assert_called_once_with(reconcile=False)
        assert stub.dodge_monitor is None

    @pytest.mark.parametrize("bounce_ratio", [0.625, 44739241.5])
    def test_set_theme_propagates_to_theme_holders_and_invalidates_geometry(
        self, bounce_ratio
    ):
        old_theme = object()
        new_theme = Theme(
            bottom_padding=4.8,
            launch_bounce_height=bounce_ratio,
            urgent_bounce_height=0,
        )
        config = Config(
            icon_size=48, zoom_percent=1.5, theme="custom", transparency=0.5
        )
        frame = SimpleNamespace()
        stub = SimpleNamespace(
            config=config,
            model=SimpleNamespace(visible_items=list),
            theme=old_theme,
            tooltip=SimpleNamespace(set_theme=MagicMock()),
            hover=SimpleNamespace(set_theme=MagicMock()),
            dnd=SimpleNamespace(set_theme=MagicMock()),
            _cache=_window_cache(
                current_geometry_frame=frame,
                current_geometry_frame_signature=(),
            ),
        )
        stub.invalidate_current_geometry_frame = MethodType(
            dock_window_mod.DockWindow.invalidate_current_geometry_frame,
            stub,
        )

        dock_window_mod.DockWindow.set_theme(stub, new_theme)

        expected = (
            new_theme
            if bounce_ratio == 0.625
            else Theme.load("default", config.icon_size).with_opacity(
                config.transparency
            )
        )
        assert stub.theme == expected
        stub.tooltip.set_theme.assert_called_once_with(expected)
        stub.hover.set_theme.assert_called_once_with(expected)
        assert stub._cache.geometry_frame is None


class TestDockWindowStrutsAndRegion:
    def test_alignment_changes_rebuild_cached_input_geometry(self):
        stub, _ = _make_stub()
        frame = stub._test_geometry_frame
        stub.geometry.build_frame = MagicMock(return_value=frame)
        stub.current_or_build_geometry_frame()
        stub.current_or_build_geometry_frame()
        assert stub.geometry.build_frame.call_count == 1
        stub.config.dock_alignment = 0.0
        stub.current_or_build_geometry_frame()
        stub.config.dock_alignment = 0.75
        stub.current_or_build_geometry_frame()
        assert stub.geometry.build_frame.call_count == 3

    def testupdate_input_region_applies_shape_and_caches_rect(self, monkeypatch):
        # Given
        surface_service = MagicMock()
        frame = SimpleNamespace(cursor_rect=Rect(140, 36, 120, 54))
        stub = _bind_geometry_signature(
            SimpleNamespace(
                get_size=MagicMock(return_value=(1920, 122)),
                cursor_x=-1.0,
                cursor_y=-1.0,
                autohide=_autohide(enabled=False),
                zoom_animator=SimpleNamespace(progress=1.0),
                _test_geometry_frame=frame,
                _cache=_window_cache(),
                geometry=SimpleNamespace(build_frame=lambda **_kwargs: frame),
                surface_service=surface_service,
            )
        )

        # When
        dock_window_mod.DockWindow.update_input_region(stub)
        first_rect = stub._cache.geometry_frame.frame.cursor_rect
        dock_window_mod.DockWindow.update_input_region(stub)

        # Then
        assert first_rect is not None
        assert stub._cache.applied_input_frame.cursor_rect == first_rect
        surface_service.update_input_region.assert_called_once_with(
            dock_window_mod.Rect(x=140, y=36, width=120, height=54)
        )

    def test_update_input_region_uses_hidden_gap_trigger_from_real_geometry(self):
        theme = SimpleNamespace(
            distance_from_edge=6,
            item_padding=8,
            horizontal_padding=12,
            top_padding=0,
            bottom_padding=4,
            shelf_height=21,
            stroke_width=1.0,
        )
        config = SimpleNamespace(
            pos=Position.BOTTOM,
            icon_size=48,
            zoom_percent=1.5,
            zoom_enabled=True,
            additional_distance_from_edge=0,
        )
        frame = build_geometry_frame(
            items=[DockItem(desktop_id="firefox.desktop")],
            config=config,
            theme=theme,
            window_w=420,
            window_h=90,
            cursor_main=-1.0,
            autohide_state=HideState.HIDDEN,
            hide_offset=1.0,
        )
        surface_service = MagicMock()
        stub = _bind_geometry_signature(
            SimpleNamespace(
                get_size=MagicMock(return_value=(420, 90)),
                cursor_x=-1.0,
                cursor_y=-1.0,
                autohide=_autohide(enabled=True, state=HideState.HIDDEN),
                zoom_animator=SimpleNamespace(progress=1.0),
                _test_geometry_frame=frame,
                _cache=_window_cache(),
                geometry=SimpleNamespace(build_frame=lambda **_kwargs: frame),
                surface_service=surface_service,
            )
        )

        dock_window_mod.DockWindow.update_input_region(stub)

        rect = surface_service.update_input_region.call_args.args[0]
        assert rect.height == frame.cursor_rect.h
        assert rect.y == frame.cursor_rect.y
        assert stub._cache.applied_input_frame.cursor_rect == frame.cursor_rect


class TestDockWindowDrawAndHelpers:
    def test_on_hide_mode_changed_resets_autohide_when_disabled(self):
        stub = SimpleNamespace(
            autohide=_autohide(enabled=False),
            placement=SimpleNamespace(
                update_struts=MagicMock(), position_dock=MagicMock()
            ),
            update_input_region=MagicMock(),
            queue_redraw=MagicMock(),
            dodge_monitor=MagicMock(),
            is_pointer_inside_dock=MagicMock(return_value=False),
        )

        dock_window_mod.DockWindow.on_hide_mode_changed(stub)

        stub.autohide.reset.assert_called_once_with()
        stub.autohide.set_hovered.assert_not_called()
        stub.placement.update_struts.assert_called_once_with()
        stub.placement.position_dock.assert_called_once_with()
        stub.update_input_region.assert_called_once_with()
        stub.queue_redraw.assert_called_once_with()
        stub.dodge_monitor.evaluate_now.assert_called_once_with()

    def test_on_hide_mode_changed_reconciles_pointer_inside_when_enabled(self):
        stub = SimpleNamespace(
            autohide=_autohide(enabled=True),
            placement=SimpleNamespace(
                update_struts=MagicMock(), position_dock=MagicMock()
            ),
            update_input_region=MagicMock(),
            queue_redraw=MagicMock(),
            dodge_monitor=MagicMock(),
            is_pointer_inside_dock=MagicMock(return_value=True),
        )

        dock_window_mod.DockWindow.on_hide_mode_changed(stub)

        stub.autohide.reset.assert_not_called()
        stub.autohide.set_hovered.assert_called_once_with(True)
        stub.autohide.reconcile.assert_called_once_with()
        stub.dodge_monitor.evaluate_now.assert_called_once_with()

    def test_on_hide_mode_changed_is_safe_without_dodge_monitor(self):
        stub = SimpleNamespace(
            autohide=_autohide(enabled=True),
            placement=SimpleNamespace(
                update_struts=MagicMock(), position_dock=MagicMock()
            ),
            update_input_region=MagicMock(),
            queue_redraw=MagicMock(),
            dodge_monitor=None,
            is_pointer_inside_dock=MagicMock(return_value=False),
        )

        dock_window_mod.DockWindow.on_hide_mode_changed(stub)

        stub.autohide.set_hovered.assert_called_once_with(False)
        stub.autohide.reconcile.assert_called_once_with()
        stub.placement.update_struts.assert_called_once_with()

    @pytest.mark.parametrize("sliding", [False, True])
    def test_on_draw_invokes_renderer_and_updates_region(self, sliding):
        # Given
        renderer = renderer_mod.DockRenderer()

        def draw(*_args):
            if sliding:
                renderer.slide_offsets["editor.desktop"] = 24.0

        renderer.draw = MagicMock(side_effect=draw)
        geometry = SimpleNamespace()
        geometry.build_frame = MagicMock()
        stub = _bind_geometry_signature(
            SimpleNamespace(
                autohide=_autohide(enabled=False),
                last_autohide_state=None,
                dock_hovered=False,
                dnd=SimpleNamespace(
                    drag_index=-1, drop_insert_index=-1, drop_target_id=""
                ),
                hover=SimpleNamespace(hovered_item=None),
                model=_model_mock(),
                config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
                theme=MagicMock(),
                tooltip=MagicMock(),
                _test_geometry_frame=SimpleNamespace(cursor_rect=Rect(0, 0, 100, 100)),
                update_input_region=MagicMock(),
                renderer=renderer,
                cursor_x=1.0,
                cursor_y=2.0,
                get_size=MagicMock(return_value=(1920, 122)),
                sync_background_blur_hint=MagicMock(),
                zoom_animator=SimpleNamespace(progress=1.0),
                geometry=geometry,
                placement=SimpleNamespace(set_struts=MagicMock()),
                _cache=_window_cache(
                    current_geometry_frame=SimpleNamespace(
                        cursor_rect=Rect(0, 0, 100, 100)
                    ),
                    current_geometry_frame_signature=(
                        1920,
                        122,
                        0.5,
                        1.0,
                        2.0,
                        -1,
                        None,
                        1.0,
                        0.0,
                    ),
                ),
            )
        )
        geometry.build_frame.side_effect = lambda **_kwargs: stub._test_geometry_frame
        stub.schedule_redraw = MagicMock()

        # When
        result = input_controller_mod.DockInputController._on_draw(
            _controller(stub), MagicMock(), MagicMock()
        )

        # Then
        assert result is True
        stub.renderer.draw.assert_called_once()
        stub.update_input_region.assert_called_once()
        stub.sync_background_blur_hint.assert_called_once_with(
            frame=stub._cache.geometry_frame.frame
        )
        geometry.build_frame.assert_not_called()
        assert stub.schedule_redraw.call_count == int(sliding)

    def test_on_draw_rebuilds_geometry_after_final_animation_mutation(self):
        stale_frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 100, 100),
            item_geometries=(SimpleNamespace(item=DockItem("removed.desktop")),),
        )
        current_frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 100, 100),
            item_geometries=(),
        )
        geometry = SimpleNamespace(build_frame=MagicMock(return_value=current_frame))
        renderer = SimpleNamespace(
            draw=MagicMock(),
            slide_offsets={},
            has_active_urgent_glow=lambda **_kwargs: False,
        )
        stub = _bind_geometry_signature(
            SimpleNamespace(
                autohide=_autohide(enabled=False),
                last_autohide_state=None,
                dock_hovered=False,
                dnd=SimpleNamespace(
                    drag_index=-1,
                    drop_insert_index=-1,
                    drop_target_id="",
                ),
                hover=SimpleNamespace(hovered_item=None),
                model=_model_mock(AnimationTickResult(changed=True, active=False)),
                config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
                theme=MagicMock(),
                tooltip=MagicMock(),
                update_input_region=MagicMock(),
                renderer=renderer,
                cursor_x=1.0,
                cursor_y=2.0,
                get_size=MagicMock(return_value=(1920, 122)),
                sync_background_blur_hint=MagicMock(),
                zoom_animator=SimpleNamespace(progress=1.0),
                geometry=geometry,
                placement=SimpleNamespace(set_struts=MagicMock()),
                _cache=_window_cache(
                    current_geometry_frame=stale_frame,
                    current_geometry_frame_signature=(
                        1920,
                        122,
                        0.5,
                        1.0,
                        2.0,
                        -1,
                        None,
                        1.0,
                        0.0,
                    ),
                ),
            )
        )
        stub.schedule_redraw = MagicMock()

        input_controller_mod.DockInputController._on_draw(
            _controller(stub), MagicMock(), MagicMock()
        )

        assert stub._cache.geometry_frame.frame is current_frame
        geometry.build_frame.assert_called_once()
        renderer.draw.assert_called_once()
        stub.schedule_redraw.assert_not_called()

    def test_on_draw_rebuilds_geometry_when_signature_changes(self):
        renderer = renderer_mod.DockRenderer()
        renderer.draw = MagicMock()
        frame = SimpleNamespace(cursor_rect=Rect(0, 0, 100, 100), item_geometries=())
        geometry = SimpleNamespace(build_frame=MagicMock(return_value=frame))
        stub = _bind_geometry_signature(
            SimpleNamespace(
                autohide=_autohide(enabled=False),
                last_autohide_state=None,
                dock_hovered=False,
                dnd=SimpleNamespace(
                    drag_index=-1, drop_insert_index=3, drop_target_id=""
                ),
                hover=SimpleNamespace(hovered_item=None),
                model=_model_mock(),
                config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
                theme=MagicMock(),
                tooltip=MagicMock(),
                update_input_region=MagicMock(),
                renderer=renderer,
                cursor_x=1.0,
                cursor_y=2.0,
                get_size=MagicMock(return_value=(1920, 122)),
                sync_background_blur_hint=MagicMock(),
                zoom_animator=SimpleNamespace(progress=1.0),
                geometry=geometry,
                _cache=_window_cache(
                    current_geometry_frame=SimpleNamespace(
                        cursor_rect=Rect(0, 0, 50, 50)
                    ),
                    current_geometry_frame_signature=(
                        1920,
                        122,
                        0.5,
                        1.0,
                        2.0,
                        -1,
                        None,
                        1.0,
                        0.0,
                    ),
                ),
            )
        )

        input_controller_mod.DockInputController._on_draw(
            _controller(stub), MagicMock(), MagicMock()
        )

        geometry.build_frame.assert_called_once_with(
            drop_insert_index=3,
            cursor_x=None,
            cursor_y=None,
        )
        assert stub._cache.geometry_frame.frame is frame

    def test_current_or_build_geometry_frame_returns_cached_frame(self):
        frame = SimpleNamespace()
        stub = _bind_geometry_signature(
            SimpleNamespace(
                _cache=_window_cache(
                    current_geometry_frame=frame,
                    current_geometry_frame_signature=(
                        1920,
                        122,
                        0.5,
                        1.0,
                        2.0,
                        -1,
                        None,
                        1.0,
                        0.0,
                    ),
                ),
                cursor_x=1.0,
                cursor_y=2.0,
                get_size=MagicMock(return_value=(1920, 122)),
                autohide=_autohide(enabled=False),
                zoom_animator=SimpleNamespace(progress=1.0),
            )
        )

        result = dock_window_mod.DockWindow.current_or_build_geometry_frame(stub)

        assert result is frame

    def test_current_or_build_geometry_frame_builds_on_cache_miss(self):
        frame = SimpleNamespace()
        geometry = SimpleNamespace(build_frame=MagicMock(return_value=frame))
        stub = _bind_geometry_signature(
            SimpleNamespace(
                _cache=_window_cache(),
                cursor_x=1.0,
                cursor_y=2.0,
                get_size=MagicMock(return_value=(1920, 122)),
                autohide=_autohide(enabled=False),
                zoom_animator=SimpleNamespace(progress=1.0),
                geometry=geometry,
            )
        )

        result = dock_window_mod.DockWindow.current_or_build_geometry_frame(stub)

        assert result is frame
        geometry.build_frame.assert_called_once()

    def test_on_draw_works_with_real_dock_renderer_instance(self):
        renderer = renderer_mod.DockRenderer()
        renderer.draw = MagicMock()
        stub = _bind_geometry_signature(
            SimpleNamespace(
                autohide=_autohide(enabled=True, state=HideState.HIDDEN),
                last_autohide_state=HideState.HIDDEN,
                dock_hovered=False,
                dnd=SimpleNamespace(
                    drag_index=-1, drop_insert_index=-1, drop_target_id=""
                ),
                hover=SimpleNamespace(hovered_item=None),
                model=_model_mock(),
                config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
                theme=SimpleNamespace(urgent_glow_time_ms=500),
                tooltip=MagicMock(),
                _test_geometry_frame=SimpleNamespace(
                    cursor_rect=Rect(0, 0, 100, 100),
                    item_geometries=(),
                ),
                update_input_region=MagicMock(),
                renderer=renderer,
                cursor_x=-1.0,
                cursor_y=-1.0,
                get_size=MagicMock(return_value=(1920, 122)),
                sync_background_blur_hint=MagicMock(),
                zoom_animator=SimpleNamespace(progress=0.0),
                geometry=SimpleNamespace(
                    build_frame=lambda **_kwargs: stub._test_geometry_frame
                ),
                drawing_area=MagicMock(),
                _cache=_window_cache(),
            )
        )
        stub.model.visible_items.return_value = []

        result = input_controller_mod.DockInputController._on_draw(
            _controller(stub), MagicMock(), MagicMock()
        )

        assert result is True
        stub.renderer.draw.assert_called_once()

    def test_on_draw_resets_cursor_when_hidden(self):
        # Given
        hovered = DockItem(desktop_id="hovered.desktop")
        stub = _bind_geometry_signature(
            SimpleNamespace(
                autohide=_autohide(enabled=True, state=HideState.HIDDEN),
                dnd=SimpleNamespace(
                    drag_index=-1, drop_insert_index=-1, drop_target_id=""
                ),
                hover=SimpleNamespace(hovered_item=hovered),
                renderer=SimpleNamespace(
                    draw=MagicMock(),
                    slide_offsets={},
                    has_active_urgent_glow=lambda **_kwargs: False,
                ),
                model=_model_mock(),
                config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
                theme=MagicMock(),
                tooltip=MagicMock(),
                _test_geometry_frame=SimpleNamespace(
                    cursor_rect=Rect(0, 0, 100, 100),
                    item_geometries=(),
                ),
                update_input_region=MagicMock(),
                cursor_x=25.0,
                cursor_y=33.0,
                get_size=MagicMock(return_value=(1920, 122)),
                sync_background_blur_hint=MagicMock(),
                zoom_animator=SimpleNamespace(progress=0.0),
                geometry=SimpleNamespace(
                    build_frame=lambda **_kwargs: stub._test_geometry_frame
                ),
                _cache=_window_cache(),
            )
        )

        # When
        input_controller_mod.DockInputController._on_draw(
            _controller(stub), MagicMock(), MagicMock()
        )

        # Then
        assert stub.cursor_x == -1.0
        assert stub.cursor_y == -1.0
        assert stub.hover.hovered_item is None
        stub.tooltip.hide.assert_called_once()

    def test_on_draw_refreshes_tooltip_once_when_showing_finishes(self):
        hovered = DockItem(desktop_id="hovered.desktop")
        frame = SimpleNamespace(cursor_rect=Rect(0, 0, 100, 100), item_geometries=())
        stub = _bind_geometry_signature(
            SimpleNamespace(
                autohide=_autohide(enabled=True, state=HideState.VISIBLE),
                last_autohide_state=HideState.SHOWING,
                dock_hovered=True,
                dnd=SimpleNamespace(
                    drag_index=-1, drop_insert_index=-1, drop_target_id=""
                ),
                hover=SimpleNamespace(hovered_item=hovered, update=MagicMock()),
                renderer=SimpleNamespace(
                    draw=MagicMock(),
                    slide_offsets={},
                    has_active_urgent_glow=lambda **_kwargs: False,
                ),
                model=_model_mock(),
                config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
                theme=MagicMock(),
                tooltip=MagicMock(),
                _test_geometry_frame=frame,
                update_input_region=MagicMock(),
                cursor_x=25.0,
                cursor_y=33.0,
                get_size=MagicMock(return_value=(1920, 122)),
                sync_background_blur_hint=MagicMock(),
                zoom_animator=SimpleNamespace(progress=1.0),
                geometry=SimpleNamespace(build_frame=lambda **_kwargs: frame),
                _cache=_window_cache(),
            )
        )

        input_controller_mod.DockInputController._on_draw(
            _controller(stub), MagicMock(), MagicMock()
        )

        stub.hover.update.assert_called_once_with(25.0, frame=frame)
        assert stub.last_autohide_state == HideState.VISIBLE

    def test_on_draw_opens_deferred_hover_folder_stack_when_showing_finishes(self):
        hovered = DockItem(
            desktop_id="file:///tmp/docs",
            kind=FOLDER_KIND,
            target="file:///tmp/docs",
        )
        item_geometry = SimpleNamespace(
            draw_rect=SimpleNamespace(x=4, y=5, w=48, h=48),
            anchor_point=lambda *, win_x, win_y, position: (win_x + 4, win_y + 5),
        )
        frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 100, 100),
            item_geometries=(),
            geometry_for_item=MagicMock(return_value=item_geometry),
        )
        stub = _bind_geometry_signature(
            SimpleNamespace(
                autohide=_autohide(enabled=True, state=HideState.VISIBLE),
                last_autohide_state=HideState.SHOWING,
                dock_hovered=True,
                dnd=SimpleNamespace(
                    drag_index=-1, drop_insert_index=-1, drop_target_id=""
                ),
                hover=SimpleNamespace(hovered_item=hovered, update=MagicMock()),
                renderer=SimpleNamespace(
                    draw=MagicMock(),
                    slide_offsets={},
                    has_active_urgent_glow=lambda **_kwargs: False,
                ),
                model=_model_mock(),
                config=SimpleNamespace(
                    pos=Position.BOTTOM,
                    stack_unfold="hover",
                    icon_size=48,
                ),
                theme=MagicMock(),
                tooltip=MagicMock(),
                _interactions=MagicMock(),
                _test_geometry_frame=frame,
                update_input_region=MagicMock(),
                cursor_x=25.0,
                cursor_y=33.0,
                get_position=MagicMock(return_value=(100, 200)),
                get_size=MagicMock(return_value=(1920, 122)),
                sync_background_blur_hint=MagicMock(),
                zoom_animator=SimpleNamespace(progress=1.0),
                geometry=SimpleNamespace(build_frame=lambda **_kwargs: frame),
                _cache=_window_cache(),
                additional_distance_from_edge=0,
            )
        )

        input_controller_mod.DockInputController._on_draw(
            _controller(stub), MagicMock(), MagicMock()
        )

        stub._interactions.show_folder_stack.assert_called_once()
        kwargs = stub._interactions.show_folder_stack.call_args.kwargs
        assert kwargs["item"] is hovered
        assert kwargs["anchor"] == input_controller_mod.StackAnchor(
            x=104,
            y=205,
            icon_w=48,
            position=Position.BOTTOM,
        )
        assert kwargs["toggle_if_same_item"] is False

    def test_on_motion_updates_cursor_and_hover(self, monkeypatch):
        # Given
        widget = MagicMock()
        timeout_add = MagicMock(return_value=77)
        monkeypatch.setattr(input_controller_mod.GLib, "timeout_add", timeout_add)
        times = iter((1_000_000, 1_016_000, 1_032_000, 1_082_000))
        monkeypatch.setattr(
            input_controller_mod.GLib, "get_monotonic_time", times.__next__
        )
        interactions = MagicMock()
        stub = _bind_geometry_signature(
            SimpleNamespace(
                cursor_x=-1.0,
                cursor_y=-1.0,
                get_size=MagicMock(return_value=(1920, 122)),
                dock_hovered=False,
                config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
                _test_geometry_frame=SimpleNamespace(
                    cursor_rect=Rect(0, 0, 100, 100),
                    item_at_point=MagicMock(return_value=None),
                ),
                update_input_region=MagicMock(),
                hover=SimpleNamespace(update=MagicMock()),
                _interactions=interactions,
                autohide=_autohide(enabled=False),
                zoom_animator=MagicMock(),
                geometry=SimpleNamespace(
                    build_frame=lambda **_kwargs: stub._test_geometry_frame
                ),
                _cache=_window_cache(),
                _redraw_source_id=None,
            )
        )
        stub.surface_service = MagicMock()
        stub.interaction = DockInteractionCoordinator(stub)
        event = SimpleNamespace(x=7.0, y=9.0)
        controller = _controller(stub)

        # When
        handled = input_controller_mod.DockInputController._on_motion(
            controller, widget, event
        )

        # Then
        assert handled is False
        assert stub.cursor_x == 7.0
        assert stub.cursor_y == 9.0
        assert stub.dock_hovered is True
        stub.update_input_region.assert_called_once()
        stub.hover.update.assert_called_once_with(7.0, frame=stub._test_geometry_frame)
        assert stub._redraw_source_id is None
        widget.queue_draw.assert_called_once_with()
        timeout_add.assert_not_called()
        interactions.close_stack_unless_target.assert_called_once_with(None)

        input_controller_mod.DockInputController._on_motion(controller, widget, event)
        input_controller_mod.DockInputController._on_motion(controller, widget, event)
        assert stub._redraw_source_id == 77
        timeout_add.assert_called_once()
        widget.queue_draw.assert_called_once()

        stub._redraw_source_id = None
        input_controller_mod.DockInputController._on_motion(controller, widget, event)
        assert widget.queue_draw.call_count == 2
        timeout_add.assert_called_once()

    def test_on_motion_closes_folder_stack_after_leaving_source_folder(self):
        other_item = DockItem(desktop_id="firefox.desktop")
        widget = MagicMock()
        interactions = MagicMock()
        frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 100, 100),
            item_at_point=MagicMock(return_value=other_item),
        )
        stub = _bind_geometry_signature(
            SimpleNamespace(
                cursor_x=-1.0,
                cursor_y=-1.0,
                get_size=MagicMock(return_value=(1920, 122)),
                dock_hovered=True,
                config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
                _test_geometry_frame=frame,
                update_input_region=MagicMock(),
                hover=SimpleNamespace(update=MagicMock()),
                _interactions=interactions,
                autohide=_autohide(enabled=False),
                zoom_animator=MagicMock(),
                geometry=SimpleNamespace(build_frame=lambda **_kwargs: frame),
                _cache=_window_cache(),
                _redraw_source_id=None,
            )
        )
        stub.surface_service = MagicMock()
        stub.interaction = DockInteractionCoordinator(stub)
        event = SimpleNamespace(x=12.0, y=9.0)

        handled = input_controller_mod.DockInputController._on_motion(
            _controller(stub), widget, event
        )

        assert handled is False
        interactions.close_stack_unless_target.assert_called_once_with(other_item)

    def test_on_button_press_records_click_state(self):
        # Given
        stub = SimpleNamespace(_click_x=0.0, _click_y=0.0, _click_button=0)
        controller = _controller(stub)
        event = SimpleNamespace(x=11.0, y=22.0, button=3)

        # When
        handled = input_controller_mod.DockInputController._on_button_press(
            controller, MagicMock(), event
        )

        # Then
        assert handled is False
        assert controller._click_x == 11.0
        assert controller._click_y == 22.0
        assert controller._click_button == 3

    def test_queue_redraw(self, monkeypatch):
        timeout_add = MagicMock(return_value=99)
        drawing_area = MagicMock()
        stub = _bind_geometry_signature(
            SimpleNamespace(
                drawing_area=drawing_area,
                _cache=_window_cache(),
                _redraw_source_id=None,
            )
        )
        monkeypatch.setattr(input_controller_mod.GLib, "timeout_add", timeout_add)

        dock_window_mod.DockWindow.queue_redraw(stub)

        assert stub._redraw_source_id == 99
        drawing_area.queue_draw.assert_not_called()
        timeout_add.assert_called_once()

    def test_schedule_redraw_coalesces_multiple_requests(self, monkeypatch):
        timeout_add = MagicMock(return_value=77)
        stub = _bind_geometry_signature(SimpleNamespace(_redraw_source_id=None))
        monkeypatch.setattr(input_controller_mod.GLib, "timeout_add", timeout_add)

        dock_window_mod.DockWindow.schedule_redraw(stub)
        dock_window_mod.DockWindow.schedule_redraw(stub)

        assert stub._redraw_source_id == 77
        timeout_add.assert_called_once()


class TestBlurHintSync:
    def test_sync_background_blur_hint_updates_once_and_caches(self):
        frame = SimpleNamespace(background_rect=Rect(10, 20, 100, 30))
        surface_service = MagicMock()
        stub = SimpleNamespace(
            get_scale_factor=lambda: 2,
            autohide=_autohide(enabled=False),
            theme=SimpleNamespace(roundness=4.0, round_bottom=True),
            config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
            _cache=_window_cache(),
            surface_service=surface_service,
        )

        dock_window_mod.DockWindow.sync_background_blur_hint(stub, frame=frame)
        dock_window_mod.DockWindow.sync_background_blur_hint(stub, frame=frame)

        surface_service.set_blur_region.assert_called_once_with(
            dock_window_mod.Rect(x=10, y=20, width=100, height=30)
        )
        assert stub._cache.last_blur_region == (
            10,
            20,
            100,
            30,
            4.0,
            True,
            Position.BOTTOM,
            2,
        )

    def test_sync_background_blur_hint_clears_when_hidden(self):
        surface_service = MagicMock()
        stub = SimpleNamespace(
            autohide=_autohide(enabled=True, state=HideState.HIDDEN),
            theme=SimpleNamespace(roundness=4.0, round_bottom=True),
            config=SimpleNamespace(pos=Position.BOTTOM, stack_unfold="click"),
            _cache=_window_cache(last_blur_region=(1, 2, 3, 4, 5, 6, 7, 8)),
            surface_service=surface_service,
        )

        dock_window_mod.DockWindow.sync_background_blur_hint(
            stub,
            frame=SimpleNamespace(background_rect=Rect(10, 20, 100, 30)),
        )

        surface_service.set_blur_region.assert_called_once_with(None)
        assert stub._cache.last_blur_region is None
