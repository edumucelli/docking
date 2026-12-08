"""Tests for the Window Killer applet."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import docking.applets.windowkiller.applet as windowkiller_applet_mod
from docking.applets.services import AppletServices
from docking.applets.windowkiller.applet import WindowKillerApplet
from docking.core.config import Config
from docking.platform.backends.base import ActionResult, WindowId, WindowSnapshot


class TestAppletCreation:
    def test_creates_with_icon(self):
        applet = WindowKillerApplet(48, config=Config())
        assert applet.item.icon is not None

    def test_tooltip(self):
        applet = WindowKillerApplet(48, config=Config())
        applet.refresh_tooltip()
        assert "kill" in applet.item.name.lower()

    def test_renders_at_various_sizes(self):
        for size in [32, 48, 64]:
            applet = WindowKillerApplet(size, config=Config())
            pixbuf = applet.create_icon(size)
            assert pixbuf is not None


class TestAppletOverlay:
    def test_on_clicked_starts_pick(self, monkeypatch):
        applet = WindowKillerApplet(48, config=Config())
        pick = MagicMock()
        monkeypatch.setattr(applet, "_start_pick", pick)
        applet.on_clicked()
        pick.assert_called_once()

    def test_stop_dismisses_overlay(self, monkeypatch):
        applet = WindowKillerApplet(48, config=Config())
        overlay = MagicMock()
        applet._overlay = overlay
        seat = MagicMock()
        display = SimpleNamespace(get_default_seat=lambda: seat)
        monkeypatch.setattr(
            windowkiller_applet_mod.Gdk.Display, "get_default", lambda: display
        )
        applet.stop()
        seat.ungrab.assert_called_once_with()
        overlay.destroy.assert_called_once()
        assert applet._overlay is None

    def test_dismiss_without_overlay_is_safe(self):
        applet = WindowKillerApplet(48, config=Config())
        applet._dismiss_overlay()  # should not raise

    def test_start_pick_noop_when_overlay_exists(self):
        applet = WindowKillerApplet(48, config=Config())
        marker = object()
        applet._overlay = marker
        applet.set_services(AppletServices(window_picker=object()))

        applet._start_pick()

        assert applet._overlay is marker

    def test_start_pick_noop_without_window_picker_service(self):
        applet = WindowKillerApplet(48, config=Config())

        applet._start_pick()

        assert applet._overlay is None

    def test_start_pick_creates_overlay_and_grabs_input(self, monkeypatch):
        applet = WindowKillerApplet(48, config=Config())
        applet.set_services(AppletServices(window_picker=object()))
        calls: list[object] = []

        class _Seat:
            def grab(self, *args):
                calls.append("grab")

        class _Display:
            def get_default_seat(self):
                return _Seat()

        class _Screen:
            def get_rgba_visual(self):
                return "rgba"

            def get_width(self):
                return 1920

            def get_height(self):
                return 1080

        class _OverlayWindow:
            def set_cursor(self, cursor):
                calls.append(("cursor", cursor))

        class _Overlay:
            def __init__(self, **_kwargs):
                self.screen = _Screen()
                self.window = _OverlayWindow()

            def set_decorated(self, _value):
                return

            def set_app_paintable(self, _value):
                return

            def get_screen(self):
                return self.screen

            def set_visual(self, visual):
                calls.append(("visual", visual))

            def set_default_size(self, *_args):
                return

            def move(self, *_args):
                return

            def connect(self, *_args):
                return

            def set_events(self, _events):
                return

            def show_all(self):
                return

            def get_window(self):
                return self.window

        monkeypatch.setattr(windowkiller_applet_mod.Gtk, "Window", _Overlay)
        monkeypatch.setattr(
            windowkiller_applet_mod.Gdk.Display, "get_default", lambda: _Display()
        )
        monkeypatch.setattr(
            windowkiller_applet_mod.Gdk.Cursor,
            "new_for_display",
            lambda *_args: "crosshair",
        )

        applet._start_pick()

        assert applet._overlay is not None
        assert ("visual", "rgba") in calls
        assert ("cursor", "crosshair") in calls
        assert "grab" in calls

    def test_overlay_draw_paints_transparent_mask(self):
        applet = WindowKillerApplet(48, config=Config())
        cr = MagicMock()

        assert applet._on_overlay_draw(MagicMock(), cr) is True
        cr.set_source_rgba.assert_called_once_with(0, 0, 0, 0.01)
        cr.paint.assert_called_once_with()

    def test_overlay_click_kills_selected_window(self, monkeypatch):
        applet = WindowKillerApplet(48, config=Config())
        dismiss = []
        monkeypatch.setattr(applet, "_dismiss_overlay", lambda: dismiss.append(True))
        window_id = WindowId.x11(7)
        target = WindowSnapshot(id=window_id, desktop_id="", title="Firefox")
        picker = MagicMock()
        picker.pick_window_at.return_value = target
        picker.pid_for.return_value = 123
        picker.kill.return_value = ActionResult.OK
        applet.set_services(AppletServices(window_picker=picker))
        dialog = MagicMock()
        monkeypatch.setattr(
            windowkiller_applet_mod.Gtk, "MessageDialog", lambda **_: dialog
        )
        logger = SimpleNamespace(info=MagicMock(), warning=MagicMock())
        monkeypatch.setattr(
            windowkiller_applet_mod.log, "bind", lambda **_kwargs: logger
        )

        event = SimpleNamespace(x_root=10, y_root=20)
        assert applet._on_overlay_click(MagicMock(), event) is True
        assert dismiss == [True]
        picker.pick_window_at.assert_called_once_with(x=10, y=20)
        picker.kill.assert_not_called()
        respond = dialog.connect.call_args_list[-1].args[1]
        respond(dialog, windowkiller_applet_mod.Gtk.ResponseType.ACCEPT)
        picker.kill.assert_called_once_with(window_id)
        logger.info.assert_called_once()

    def test_overlay_click_reports_backend_failure(self, monkeypatch):
        applet = WindowKillerApplet(48, config=Config())
        monkeypatch.setattr(applet, "_dismiss_overlay", lambda: None)
        window_id = WindowId.x11(7)
        target = WindowSnapshot(id=window_id, desktop_id="", title="Nameless")
        picker = MagicMock()
        picker.pick_window_at.return_value = target
        picker.kill.return_value = ActionResult.NOT_FOUND
        applet.set_services(AppletServices(window_picker=picker))
        confirm, error = MagicMock(), MagicMock()
        dialogs = MagicMock(side_effect=(confirm, error))
        monkeypatch.setattr(windowkiller_applet_mod.Gtk, "MessageDialog", dialogs)
        logger = SimpleNamespace(info=MagicMock(), warning=MagicMock())
        monkeypatch.setattr(
            windowkiller_applet_mod.log, "bind", lambda **_kwargs: logger
        )

        assert (
            applet._on_overlay_click(MagicMock(), SimpleNamespace(x_root=0, y_root=0))
            is True
        )
        picker.kill.assert_not_called()
        respond = confirm.connect.call_args_list[-1].args[1]
        respond(confirm, windowkiller_applet_mod.Gtk.ResponseType.ACCEPT)
        picker.kill.assert_called_once_with(window_id)
        assert "Nameless" in dialogs.call_args.kwargs["text"]
        error.present.assert_called_once()
        logger.info.assert_called_once()

    def test_overlay_key_other_key_is_noop(self):
        applet = WindowKillerApplet(48, config=Config())
        dismiss = []
        applet._dismiss_overlay = lambda: dismiss.append(True)  # type: ignore[method-assign]

        class _Event:
            keyval = 0

        assert applet._on_overlay_key(MagicMock(), _Event()) is True
        assert dismiss == []
