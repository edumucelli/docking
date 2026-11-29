"""Integration-style tests for preview popup methods.

This file loads ``docking/ui/preview.py`` in isolation with a typed GI stub so
PreviewPopup is a real Python class during tests.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from docking.core.config import Config
from docking.core.position import Position
from docking.platform.backends.base import Rect, WindowId, WindowSnapshot


def _load_preview_module():
    root = Path(__file__).resolve().parents[2]
    preview_path = root / "docking" / "ui" / "preview.py"

    original_gi = sys.modules.get("gi")
    original_repo = sys.modules.get("gi.repository")

    class FakeGtkWindow:
        def __init__(self, **_kwargs) -> None:
            return

    fake_gtk = types.SimpleNamespace(
        Window=FakeGtkWindow,
        WindowType=SimpleNamespace(POPUP=1),
        CssProvider=lambda: SimpleNamespace(load_from_data=lambda _data: None),
        StyleContext=SimpleNamespace(
            add_provider_for_screen=lambda *_args, **_kwargs: None
        ),
        STYLE_PROVIDER_PRIORITY_APPLICATION=600,
        Orientation=SimpleNamespace(HORIZONTAL=1, VERTICAL=2),
        Align=SimpleNamespace(CENTER=1),
        IconSize=SimpleNamespace(DIALOG=1),
        StateFlags=SimpleNamespace(NORMAL=0, PRELIGHT=2),
    )
    fake_gdk = types.SimpleNamespace(
        WindowTypeHint=SimpleNamespace(TOOLTIP=1),
        Screen=SimpleNamespace(get_default=lambda: object()),
        EventMask=SimpleNamespace(
            BUTTON_PRESS_MASK=1, ENTER_NOTIFY_MASK=2, LEAVE_NOTIFY_MASK=4
        ),
        NotifyType=SimpleNamespace(INFERIOR=1),
        CrossingMode=SimpleNamespace(NORMAL=1),
    )
    fake_glib = types.SimpleNamespace(
        Error=Exception,
        timeout_add=lambda *_args, **_kwargs: 1,
        source_remove=lambda *_args, **_kwargs: None,
    )
    fake_pango = types.SimpleNamespace(EllipsizeMode=SimpleNamespace(END=1))

    gi_module = types.ModuleType("gi")
    gi_module.require_version = lambda *_args, **_kwargs: None
    repo_module = types.ModuleType("gi.repository")
    repo_module.Gtk = fake_gtk
    repo_module.Gdk = fake_gdk
    repo_module.GdkPixbuf = SimpleNamespace(Pixbuf=object)
    repo_module.GLib = fake_glib
    repo_module.Pango = fake_pango
    gi_module.repository = repo_module
    sys.modules["gi"] = gi_module
    sys.modules["gi.repository"] = repo_module

    try:
        spec = importlib.util.spec_from_file_location("preview_isolated", preview_path)
        assert spec is not None
        assert spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if original_gi is None:
            sys.modules.pop("gi", None)
        else:
            sys.modules["gi"] = original_gi
        if original_repo is None:
            sys.modules.pop("gi.repository", None)
        else:
            sys.modules["gi.repository"] = original_repo


preview_mod = _load_preview_module()


class FakeScreen:
    def __init__(self, width: int = 320, height: int = 200) -> None:
        self._width = width
        self._height = height

    def get_width(self) -> int:
        return self._width

    def get_height(self) -> int:
        return self._height


class FakeBox:
    def __init__(self, orientation: int, spacing: int) -> None:
        self.orientation = orientation
        self.spacing = spacing
        self.children: list[object] = []
        self._style_context = FakeStyleContext()

    def get_style_context(self) -> FakeStyleContext:
        return self._style_context

    def set_size_request(self, width: int, height: int) -> None:
        self.size_request = (width, height)

    def set_halign(self, _value) -> None:
        return

    def set_margin_start(self, _value: int) -> None:
        return

    def set_margin_end(self, _value: int) -> None:
        return

    def set_margin_top(self, _value: int) -> None:
        return

    def set_margin_bottom(self, _value: int) -> None:
        return

    def pack_start(self, child, *_args) -> None:
        self.children.append(child)

    def show_all(self) -> None:
        return

    def get_preferred_size(self):
        return (
            SimpleNamespace(width=0, height=0),
            SimpleNamespace(width=220, height=120),
        )


class FakeStyleContext:
    def __init__(self) -> None:
        self.classes: set[str] = set()

    def add_class(self, klass: str) -> None:
        self.classes.add(klass)


class FakeEventBox:
    def __init__(self) -> None:
        self._style_context = FakeStyleContext()
        self.child = None

    def get_style_context(self) -> FakeStyleContext:
        return self._style_context

    def set_events(self, _events: int) -> None:
        return

    def connect(self, *_args) -> None:
        return

    def add(self, child) -> None:
        self.child = child


class FakeImage:
    def __init__(self) -> None:
        self.size_request: tuple[int, int] | None = None

    @classmethod
    def new_from_pixbuf(cls, _pixbuf):
        return cls()

    @classmethod
    def new_from_icon_name(cls, _icon_name: str, _icon_size: int):
        return cls()

    def set_size_request(self, width: int, height: int) -> None:
        self.size_request = (width, height)


class FakeLabel:
    def __init__(self, label: str) -> None:
        self.label = label
        self._style_context = FakeStyleContext()

    def get_style_context(self) -> FakeStyleContext:
        return self._style_context

    def set_ellipsize(self, _value) -> None:
        return

    def set_max_width_chars(self, _value: int) -> None:
        return

    def override_color(self, *_args, **_kwargs) -> None:
        return

    def set_halign(self, _value) -> None:
        return

    def set_hexpand(self, _value: bool) -> None:
        return


class FakePreviewService:
    asynchronous = False

    def __init__(self) -> None:
        self.capture = MagicMock(return_value=None)


def _snapshot(value: int, title: str = "Window") -> WindowSnapshot:
    return WindowSnapshot(
        id=WindowId.x11(value),
        desktop_id="firefox.desktop",
        title=title,
        can_activate=True,
        can_preview=True,
    )


def _make_popup():
    popup = object.__new__(preview_mod.PreviewPopup)
    popup._tracker = MagicMock()
    popup._preview_service = FakePreviewService()
    popup._autohide = None
    popup._pointer_inside_dock = None
    popup._hide_timer_id = 0
    popup._preview_refresh_timer_id = 0
    popup._relayout = None
    popup._thumbnail_images = {}
    popup._current_desktop_id = ""
    popup._application_icons = None
    popup._unsubscribe_icons = None
    popup._fallback_icons = {}
    popup._thumbnail_outline_enabled = lambda: False
    popup._thumbnail_width = lambda: preview_mod.THUMB_W
    popup._outline = None
    popup._outline_enabled = lambda: False
    popup.get_transient_for = MagicMock(return_value=None)
    return popup


class TestPreviewPopupIntegration:
    def test_show_for_item_hides_when_no_windows(self, monkeypatch):
        # Given
        popup = _make_popup()
        popup._tracker.list_preview_windows.return_value = []
        popup.hide = MagicMock()
        popup._hide_timer_id = 77
        popup._current_desktop_id = "firefox.desktop"
        remove = MagicMock()
        monkeypatch.setattr(preview_mod.GLib, "source_remove", remove)

        # When
        preview_mod.PreviewPopup.show_for_item(
            popup,
            desktop_id="firefox.desktop",
            anchor_x=10.0,
            icon_w=48.0,
            anchor_y=10.0,
            position=Position.BOTTOM,
        )

        # Then
        popup.hide.assert_called_once()
        remove.assert_called_once_with(77)
        assert popup._hide_timer_id == 0
        assert popup.current_desktop_id == ""

    def test_show_for_item_builds_content_and_moves(self, monkeypatch):
        # Given
        popup = _make_popup()
        popup._tracker.list_preview_windows.return_value = [_snapshot(1), _snapshot(2)]
        popup._tracker.icon_name_for_desktop.return_value = "firefox"
        popup._cancel_hide_timer = MagicMock()
        popup._make_thumbnail_for_window = MagicMock(return_value=object())
        popup.get_child = MagicMock(return_value=None)
        popup.remove = MagicMock()
        popup.add = MagicMock()
        popup.get_transient_for = MagicMock(return_value=None)
        popup.get_screen = MagicMock(return_value=FakeScreen(width=320, height=200))
        popup.move = MagicMock()
        popup.resize = MagicMock()
        popup.hide = MagicMock()
        popup.show_all = MagicMock()
        scroller = MagicMock()
        scroller.get_vscrollbar().get_preferred_width.return_value = (13, 13)
        scroller.get_hscrollbar().get_preferred_height.return_value = (13, 13)
        monkeypatch.setattr(
            preview_mod, "popup_workarea", lambda *_: Rect(0, 0, 320, 200)
        )
        monkeypatch.setattr(
            preview_mod,
            "Gtk",
            SimpleNamespace(
                Box=FakeBox,
                ScrolledWindow=lambda: scroller,
                ShadowType=SimpleNamespace(NONE=0),
                PolicyType=SimpleNamespace(AUTOMATIC=1),
                Orientation=SimpleNamespace(HORIZONTAL=1, VERTICAL=2),
            ),
        )

        # When
        preview_mod.PreviewPopup.show_for_item(
            popup,
            desktop_id="firefox.desktop",
            anchor_x=0.0,
            icon_w=48.0,
            anchor_y=10.0,
            position=Position.BOTTOM,
        )

        # Then
        popup._cancel_hide_timer.assert_called_once()
        popup.add.assert_called_once()
        popup.move.assert_called_once_with(0, 0)
        popup.resize.assert_called_once_with(236, 136)
        popup.show_all.assert_called_once()
        assert popup._current_desktop_id == "firefox.desktop"

    def test_make_thumbnail_truncates_label(self, monkeypatch):
        # Given
        popup = _make_popup()
        popup._preview_service.capture.return_value = None
        monkeypatch.setattr(
            preview_mod,
            "Gtk",
            SimpleNamespace(
                EventBox=FakeEventBox,
                Box=FakeBox,
                Orientation=SimpleNamespace(HORIZONTAL=1, VERTICAL=2),
                Image=FakeImage,
                Label=FakeLabel,
                IconSize=SimpleNamespace(DIALOG=1),
                Align=SimpleNamespace(CENTER=1),
                StateFlags=SimpleNamespace(NORMAL=1),
            ),
        )
        monkeypatch.setattr(
            preview_mod,
            "Gdk",
            SimpleNamespace(
                EventMask=SimpleNamespace(
                    BUTTON_PRESS_MASK=1, ENTER_NOTIFY_MASK=2, LEAVE_NOTIFY_MASK=4
                ),
                RGBA=lambda *_args, **_kwargs: None,
            ),
        )
        # When
        widget = preview_mod.PreviewPopup._make_thumbnail_for_window(
            popup, window=_snapshot(42, title="A" * 40), fallback_icon_name="app"
        )

        # Then
        vbox = widget.child
        label = vbox.children[1]
        assert label.label.endswith("\u2026")

    @staticmethod
    def _patch_thumbnail_toolkit(monkeypatch, image_cls=FakeImage):
        monkeypatch.setattr(
            preview_mod,
            "Gtk",
            SimpleNamespace(
                EventBox=FakeEventBox,
                Box=FakeBox,
                Orientation=SimpleNamespace(HORIZONTAL=1, VERTICAL=2),
                Image=image_cls,
                Label=FakeLabel,
                IconSize=SimpleNamespace(DIALOG=1),
                Align=SimpleNamespace(CENTER=1),
                StateFlags=SimpleNamespace(NORMAL=1),
            ),
        )
        monkeypatch.setattr(
            preview_mod,
            "Gdk",
            SimpleNamespace(
                EventMask=SimpleNamespace(
                    BUTTON_PRESS_MASK=1, ENTER_NOTIFY_MASK=2, LEAVE_NOTIFY_MASK=4
                ),
                RGBA=lambda *_args, **_kwargs: None,
            ),
        )

    def test_configured_width_reaches_snapshot_request_and_size_request(
        self, monkeypatch
    ):
        self._patch_thumbnail_toolkit(monkeypatch)
        popup = _make_popup()
        popup._thumbnail_width = lambda: 320
        popup._preview_service.capture.return_value = None

        widget = preview_mod.PreviewPopup._make_thumbnail_for_window(
            popup, window=_snapshot(7), fallback_icon_name="app"
        )

        popup._preview_service.capture.assert_called_once_with(
            _snapshot(7).id, width=320, height=240
        )
        assert widget.child.size_request == (320, -1)

    def test_thumbnail_highlight_frame_contains_only_image(self, monkeypatch):
        self._patch_thumbnail_toolkit(monkeypatch)
        popup = _make_popup()

        widget = preview_mod.PreviewPopup._make_thumbnail_for_window(
            popup, window=_snapshot(7), fallback_icon_name="app"
        )

        image_frame, label = widget.child.children
        assert "preview-thumb" in widget.get_style_context().classes
        assert "preview-image" in image_frame.get_style_context().classes
        assert image_frame.children == [popup._thumbnail_images[_snapshot(7).id][0]]
        assert image_frame.children[0].size_request is None
        assert "preview-image" not in label.get_style_context().classes

    def test_wider_thumbnail_keeps_more_of_the_title(self, monkeypatch):
        self._patch_thumbnail_toolkit(monkeypatch)
        title = "PartnerBookingRulesApi.yml - bookings-api - VSCodium"
        labels = {}
        for width in (200, 320):
            popup = _make_popup()
            popup._thumbnail_width = lambda width=width: width
            popup._preview_service.capture.return_value = None
            widget = preview_mod.PreviewPopup._make_thumbnail_for_window(
                popup, window=_snapshot(1, title=title), fallback_icon_name="app"
            )
            labels[width] = widget.child.children[1].label

        assert len(labels[200]) == 25
        assert len(labels[320]) == 40
        assert labels[320].startswith(labels[200][:-1])

    def test_set_thumbnail_width_probe_stores_probe(self):
        popup = _make_popup()

        preview_mod.PreviewPopup.set_thumbnail_width_probe(popup, lambda: 300)

        assert popup._thumbnail_width() == 300

    def test_timer_and_leave_branches(self, monkeypatch):
        # Given
        popup = _make_popup()
        popup._autohide = MagicMock()
        popup._pointer_inside_dock = MagicMock(return_value=False)
        popup._schedule_hide = MagicMock()
        inferior = SimpleNamespace(detail=preview_mod.Gdk.NotifyType.INFERIOR, mode=1)
        normal = SimpleNamespace(detail=object(), mode=1)

        # When
        preview_mod.PreviewPopup._on_leave(popup, MagicMock(), inferior)
        preview_mod.PreviewPopup._on_leave(popup, MagicMock(), normal)

        # Then
        popup._schedule_hide.assert_called_once()
        popup._autohide.on_mouse_leave.assert_not_called()

        # Given
        popup._hide_timer_id = 77
        popup.hide = MagicMock()
        popup.get_visible = MagicMock(return_value=True)
        remove = MagicMock()
        monkeypatch.setattr(preview_mod.GLib, "source_remove", remove)
        schedule = MagicMock(return_value=88)
        monkeypatch.setattr(preview_mod.GLib, "timeout_add", schedule)

        # When
        preview_mod.PreviewPopup._schedule_hide(popup)
        result = preview_mod.PreviewPopup._do_hide(popup)

        # Then
        remove.assert_called_once_with(77)
        schedule.assert_called_once_with(
            preview_mod.PREVIEW_HIDE_DELAY_MS, popup._do_hide
        )
        assert popup._hide_timer_id == 0
        assert popup._current_desktop_id == ""
        assert result is False
        popup.hide.assert_called_once()
        popup._autohide.on_mouse_leave.assert_called_once()

    def test_schedule_hide_skips_hidden_popup(self, monkeypatch):
        popup = _make_popup()
        popup.get_visible = MagicMock(return_value=False)
        popup._hide_timer_id = 77
        remove = MagicMock()
        schedule = MagicMock()
        monkeypatch.setattr(preview_mod.GLib, "source_remove", remove)
        monkeypatch.setattr(preview_mod.GLib, "timeout_add", schedule)

        popup.schedule_hide()

        remove.assert_called_once_with(77)
        schedule.assert_not_called()

    def test_do_hide_skips_pointer_check_when_autohide_is_off(self):
        popup = _make_popup()
        popup._autohide = MagicMock(enabled=False)
        popup._pointer_inside_dock = MagicMock()
        popup.hide = MagicMock()

        assert preview_mod.PreviewPopup._do_hide(popup) is False

        popup.hide.assert_called_once()
        popup._pointer_inside_dock.assert_not_called()
        popup._autohide.on_mouse_leave.assert_not_called()

    def test_do_hide_keeps_dock_visible_when_pointer_returned_to_dock(self):
        popup = _make_popup()
        popup._autohide = MagicMock()
        popup._pointer_inside_dock = MagicMock(return_value=True)
        popup.hide = MagicMock()

        result = preview_mod.PreviewPopup._do_hide(popup)

        assert result is False
        popup.hide.assert_called_once()
        popup._autohide.on_mouse_leave.assert_not_called()

    def test_thumb_click_releases_autohide_when_pointer_is_off_dock(self, monkeypatch):
        popup = _make_popup()
        popup._autohide = MagicMock()
        popup._pointer_inside_dock = MagicMock(return_value=False)
        popup.hide = MagicMock()
        popup._hide_timer_id = 77
        popup._current_desktop_id = "firefox.desktop"
        remove = MagicMock()
        monkeypatch.setattr(preview_mod.GLib, "source_remove", remove)

        handled = preview_mod.PreviewPopup._on_thumb_click(
            popup, MagicMock(), MagicMock(), window_id=WindowId.x11(42)
        )

        assert handled is True
        popup._tracker.activate.assert_called_once_with(WindowId.x11(42))
        popup.hide.assert_called_once()
        popup._autohide.on_mouse_leave.assert_called_once()
        remove.assert_called_once_with(77)
        assert popup._hide_timer_id == 0
        assert popup.current_desktop_id == ""

    def test_cancel_hide_keeps_current_popup_and_autohide_hold(self, monkeypatch):
        popup = _make_popup()
        popup._hide_timer_id = 77
        popup._current_desktop_id = "firefox.desktop"
        popup.hide = MagicMock()
        popup._autohide = MagicMock()
        remove = MagicMock()
        monkeypatch.setattr(preview_mod.GLib, "source_remove", remove)

        popup.cancel_hide()
        popup.cancel_hide()

        remove.assert_called_once_with(77)
        assert popup._hide_timer_id == 0
        assert popup.current_desktop_id == "firefox.desktop"
        popup.hide.assert_not_called()
        popup._autohide.on_mouse_leave.assert_not_called()

    def test_thumb_enter_sets_prelight_when_thumbnail_outline_enabled(self):
        popup = _make_popup()
        popup._thumbnail_outline_enabled = lambda: True
        widget = MagicMock()

        preview_mod.PreviewPopup._on_thumb_enter(
            popup, widget, MagicMock(), _snapshot(1)
        )

        widget.set_state_flags.assert_called_once_with(
            preview_mod.Gtk.StateFlags.PRELIGHT, False
        )

    def test_thumb_enter_never_sets_prelight_when_thumbnail_outline_disabled(self):
        popup = _make_popup()
        popup._thumbnail_outline_enabled = lambda: False
        widget = MagicMock()

        preview_mod.PreviewPopup._on_thumb_enter(
            popup, widget, MagicMock(), _snapshot(1)
        )

        widget.set_state_flags.assert_not_called()

    def test_thumb_enter_does_not_set_prelight_with_default_config(self):
        popup = _make_popup()
        popup._thumbnail_outline_enabled = lambda: (
            Config().window_preview_highlight_thumbnails_on_hover
        )
        widget = MagicMock()

        preview_mod.PreviewPopup._on_thumb_enter(
            popup, widget, MagicMock(), _snapshot(1)
        )

        widget.set_state_flags.assert_not_called()

    def test_thumb_leave_clears_prelight_even_if_option_turned_off_meanwhile(self):
        popup = _make_popup()
        popup._thumbnail_outline_enabled = lambda: False
        widget = MagicMock()
        outside = SimpleNamespace(detail=object())
        inferior = SimpleNamespace(detail=preview_mod.Gdk.NotifyType.INFERIOR)

        preview_mod.PreviewPopup._on_thumb_leave(popup, widget, inferior)
        widget.unset_state_flags.assert_not_called()
        preview_mod.PreviewPopup._on_thumb_leave(popup, widget, outside)

        widget.unset_state_flags.assert_called_once_with(
            preview_mod.Gtk.StateFlags.PRELIGHT
        )

    def test_set_thumbnail_outline_enabled_stores_probe(self):
        popup = _make_popup()

        preview_mod.PreviewPopup.set_thumbnail_outline_enabled(popup, lambda: True)

        assert popup._thumbnail_outline_enabled() is True

    @staticmethod
    def _hover_popup(*, enabled: bool = True):
        popup = _make_popup()
        popup._outline = MagicMock()
        popup._outline_enabled = lambda: enabled
        popup.get_window = MagicMock()
        return popup

    def test_thumb_enter_applies_prelight_and_overlay_when_both_enabled(self):
        popup = self._hover_popup()
        popup._thumbnail_outline_enabled = lambda: True
        widget = MagicMock()
        geometry = Rect(10, 20, 800, 600)
        window = replace(_snapshot(1), geometry=geometry)

        preview_mod.PreviewPopup._on_thumb_enter(popup, widget, MagicMock(), window)

        widget.set_state_flags.assert_called_once_with(
            preview_mod.Gtk.StateFlags.PRELIGHT, False
        )
        popup._outline.show_around.assert_called_once_with(geometry)

    def test_thumb_enter_overlay_only_does_not_set_prelight(self):
        popup = self._hover_popup()
        popup._thumbnail_outline_enabled = lambda: False
        widget = MagicMock()
        geometry = Rect(10, 20, 800, 600)
        window = replace(_snapshot(1), geometry=geometry)

        preview_mod.PreviewPopup._on_thumb_enter(popup, widget, MagicMock(), window)

        widget.set_state_flags.assert_not_called()
        popup._outline.show_around.assert_called_once_with(geometry)

    def test_thumb_enter_prelight_survives_overlay_skips(self):
        popup = self._hover_popup(enabled=False)
        popup._thumbnail_outline_enabled = lambda: True
        widget = MagicMock()

        preview_mod.PreviewPopup._on_thumb_enter(
            popup, widget, MagicMock(), _snapshot(1)
        )

        widget.set_state_flags.assert_called_once_with(
            preview_mod.Gtk.StateFlags.PRELIGHT, False
        )
        popup._outline.show_around.assert_not_called()

    def test_thumb_leave_clears_prelight_and_hides_overlay(self):
        popup = self._hover_popup()
        widget = MagicMock()
        outside = SimpleNamespace(detail=object())

        preview_mod.PreviewPopup._on_thumb_leave(popup, widget, outside)

        widget.unset_state_flags.assert_called_once_with(
            preview_mod.Gtk.StateFlags.PRELIGHT
        )
        popup._outline.hide.assert_called_once()

    def test_thumb_enter_outlines_window_geometry_when_enabled(self):
        popup = self._hover_popup()
        geometry = Rect(10, 20, 800, 600)
        window = replace(_snapshot(1), geometry=geometry)

        handled = preview_mod.PreviewPopup._on_thumb_enter(
            popup, MagicMock(), MagicMock(), window
        )

        assert handled is False
        popup._outline.show_around.assert_called_once_with(geometry)
        popup.get_window.return_value.raise_.assert_called_once()

    def test_thumb_enter_does_nothing_when_disabled(self):
        popup = self._hover_popup(enabled=False)
        window = replace(_snapshot(1), geometry=Rect(0, 0, 10, 10))

        preview_mod.PreviewPopup._on_thumb_enter(
            popup, MagicMock(), MagicMock(), window
        )

        popup._outline.show_around.assert_not_called()

    def test_thumb_enter_skips_unknown_geometry_and_minimized_windows(self):
        popup = self._hover_popup()
        no_geometry = _snapshot(1)
        minimized = replace(_snapshot(2), geometry=Rect(0, 0, 10, 10), minimized=True)

        for window in (no_geometry, minimized):
            preview_mod.PreviewPopup._on_thumb_enter(
                popup, MagicMock(), MagicMock(), window
            )

        popup._outline.show_around.assert_not_called()

    @pytest.mark.parametrize(
        "state",
        [
            {"visible": False},
            {"on_current_workspace": False},
        ],
    )
    def test_thumb_enter_skips_windows_that_are_not_on_screen(self, state):
        popup = self._hover_popup()
        window = replace(_snapshot(1), geometry=Rect(0, 0, 10, 10), **state)

        preview_mod.PreviewPopup._on_thumb_enter(
            popup, MagicMock(), MagicMock(), window
        )

        popup._outline.show_around.assert_not_called()

    def test_thumb_enter_outlines_when_visibility_is_unknown_or_true(self):
        popup = self._hover_popup()
        geometry = Rect(0, 0, 10, 10)

        for state in ({}, {"visible": True, "on_current_workspace": True}):
            window = replace(_snapshot(1), geometry=geometry, **state)
            preview_mod.PreviewPopup._on_thumb_enter(
                popup, MagicMock(), MagicMock(), window
            )

        assert popup._outline.show_around.call_count == 2

    def test_thumb_enter_without_overlay_is_a_noop(self):
        popup = _make_popup()
        window = replace(_snapshot(1), geometry=Rect(0, 0, 10, 10))

        handled = preview_mod.PreviewPopup._on_thumb_enter(
            popup, MagicMock(), MagicMock(), window
        )

        assert handled is False

    def test_thumb_leave_hides_outline_except_for_inferior_crossings(self):
        popup = self._hover_popup()
        inferior = SimpleNamespace(detail=preview_mod.Gdk.NotifyType.INFERIOR)
        outside = SimpleNamespace(detail=object())

        preview_mod.PreviewPopup._on_thumb_leave(popup, MagicMock(), inferior)
        popup._outline.hide.assert_not_called()
        preview_mod.PreviewPopup._on_thumb_leave(popup, MagicMock(), outside)

        popup._outline.hide.assert_called_once()

    def test_do_hide_hides_outline(self):
        popup = self._hover_popup()
        popup.hide = MagicMock()

        preview_mod.PreviewPopup._do_hide(popup)

        popup._outline.hide.assert_called_once()

    def test_set_window_outline_stores_overlay_and_probe(self):
        popup = _make_popup()
        overlay = MagicMock()

        preview_mod.PreviewPopup.set_window_outline(popup, overlay, lambda: True)

        assert popup._outline is overlay
        assert popup._outline_enabled() is True
