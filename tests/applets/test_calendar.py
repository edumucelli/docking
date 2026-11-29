"""Tests for the calendar applet."""

from __future__ import annotations

import time
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

import cairo
import pytest

import docking.applets.calendar.applet as calendar_applet_mod
from docking.applets.calendar.applet import CalendarApplet
from docking.applets.calendar.render import _render_calendar_icon
from docking.applets.calendar.state import CalendarSnapshot
from docking.core.config import Config


class TestRenderCalendarIcon:
    """_render_calendar_icon should draw a non-empty icon for any valid day."""

    @pytest.mark.parametrize("day", [1, 15, 28, 31])
    def test_renders_without_error(self, day):
        size = 48
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        cr = cairo.Context(surface)
        # Given a valid day and weekday
        _render_calendar_icon(cr=cr, size=size, day=day, weekday="Mon")
        # Then no exception and surface has content
        data = surface.get_data()
        assert any(b != 0 for b in data)

    @pytest.mark.parametrize("size", [32, 48, 64, 96])
    def test_renders_at_various_sizes(self, size):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        cr = cairo.Context(surface)
        _render_calendar_icon(cr=cr, size=size, day=25, weekday="Tue")
        data = surface.get_data()
        assert any(b != 0 for b in data)


class TestCalendarApplet:
    def test_same_day_number_with_new_weekday_repaints_icon(self, monkeypatch):
        snapshots = [CalendarSnapshot(15, "Thu", "Thu, Jan 15")]
        monkeypatch.setattr(calendar_applet_mod, "snapshot_from", lambda: snapshots[0])
        applet = CalendarApplet(48, config=Config())
        before = bytes(applet.item.icon.get_pixels())
        snapshots[0] = CalendarSnapshot(15, "Sun", "Sun, Feb 15")

        applet._tick()

        assert bytes(applet.item.icon.get_pixels()) != before
        assert applet.item.name == "Sun, Feb 15"

    def test_creates_with_icon(self):
        applet = CalendarApplet(48, config=Config())
        assert applet.item.icon is not None

    def test_tooltip_is_full_date(self):
        applet = CalendarApplet(48, config=Config())
        # Given a second create_icon call (item exists after __init__)
        applet.create_icon(48)
        # Then tooltip contains current day number
        today = str(time.localtime().tm_mday)
        assert today in applet.item.name

    def test_icon_renders_at_various_sizes(self):
        for size in [32, 48, 64]:
            applet = CalendarApplet(size, config=Config())
            pixbuf = applet.create_icon(size)
            assert pixbuf is not None
            assert pixbuf.get_width() == size

    def test_no_menu_items(self):
        applet = CalendarApplet(48, config=Config())
        assert applet.get_menu_items() == []

    def test_start_and_stop_manage_timer(self, monkeypatch):
        # Given
        applet = CalendarApplet(48, config=Config())
        remove = MagicMock()
        monkeypatch.setattr(
            calendar_applet_mod.GLib, "timeout_add_seconds", lambda *_a: 77
        )
        monkeypatch.setattr(calendar_applet_mod.GLib, "source_remove", remove)

        # When
        applet.start(notify=lambda: None)
        applet.stop()

        # Then
        assert applet._timer_id == 0
        remove.assert_called_once_with(77)

    def test_tick_refreshes_presentation_when_day_changes(self, monkeypatch):
        # Given
        applet = CalendarApplet(48, config=Config())
        applet._last_day = 10
        applet.present = MagicMock()
        monkeypatch.setattr(
            calendar_applet_mod,
            "snapshot_from",
            lambda: SimpleNamespace(day=11, weekday="Tue", tooltip="Tue, Jan 11"),
        )

        # When
        result = applet._tick()

        # Then
        assert result is True
        applet.present.assert_called_once()
        assert "Jan 11" in applet._tooltip_text

    def test_tick_updates_tooltip_only_when_same_day(self, monkeypatch):
        # Given
        applet = CalendarApplet(48, config=Config())
        applet._last_day = 10
        applet.present = MagicMock()
        monkeypatch.setattr(
            calendar_applet_mod,
            "snapshot_from",
            lambda: SimpleNamespace(
                day=10, weekday=applet._last_weekday, tooltip="Mon, Jan 10"
            ),
        )

        # When
        result = applet._tick()

        # Then
        assert result is True
        applet.present.assert_not_called()
        assert applet.item.name == "Mon, Jan 10"

    def test_on_clicked_hides_existing_popup(self):
        # Given
        applet = CalendarApplet(48, config=Config())
        applet._popup = MagicMock()
        applet._popup.get_visible.return_value = True
        applet._show_popup = MagicMock()

        # When
        applet.on_clicked()

        # Then
        applet._popup.hide.assert_called_once()
        applet._show_popup.assert_not_called()


class _FakeChild:
    pass


class _FakeCalendar:
    def set_margin_start(self, _value: int) -> None:
        return

    def set_margin_end(self, _value: int) -> None:
        return

    def set_margin_top(self, _value: int) -> None:
        return

    def set_margin_bottom(self, _value: int) -> None:
        return


class _FakeStyleContext:
    def __init__(self) -> None:
        self.classes: list[str] = []

    def add_class(self, name: str) -> None:
        self.classes.append(name)

    def list_classes(self) -> list[str]:
        return list(self.classes)


class _FakeFrame:
    def __init__(self) -> None:
        self.child = None
        self.shadow_type = None
        self._style_context = _FakeStyleContext()

    def set_shadow_type(self, shadow_type) -> None:
        self.shadow_type = shadow_type

    def get_style_context(self) -> _FakeStyleContext:
        return self._style_context

    def add(self, child) -> None:
        self.child = child


class _FakePopupScreen:
    def __init__(self, width: int = 500, height: int = 320) -> None:
        self._width = width
        self._height = height

    def get_rgba_visual(self):
        return object()

    def get_width(self) -> int:
        return self._width

    def get_height(self) -> int:
        return self._height


class _FakePopupWindow:
    def __init__(self, **_kwargs) -> None:
        self._child = _FakeChild()
        self._screen = _FakePopupScreen()
        self.move = MagicMock()
        self.show_all = MagicMock()
        self.connect = MagicMock()
        self.remove = MagicMock(side_effect=self._remove)
        self.add = MagicMock(side_effect=self._add)
        self.destroy = MagicMock()
        self.set_decorated = MagicMock()
        self.set_skip_taskbar_hint = MagicMock()
        self.set_type_hint = MagicMock()
        self.set_app_paintable = MagicMock()
        self.set_visual = MagicMock()

    def _remove(self, _child) -> None:
        self._child = None

    def _add(self, child) -> None:
        self._child = child

    def get_child(self):
        return self._child

    def get_screen(self):
        return self._screen

    def get_preferred_size(self):
        return (
            SimpleNamespace(width=0, height=0),
            SimpleNamespace(width=200, height=130),
        )


class TestCalendarPopup:
    def test_reopening_reuses_calendar_and_selects_today(self, monkeypatch):
        from gi.repository import Gdk, Gtk

        if Gdk.Display.get_default() is None:
            pytest.skip("Calendar popup requires a GTK display")

        popup = calendar_applet_mod.show_calendar_popup(popup=None, anchor=None)
        try:
            frame = popup.get_child()
            assert isinstance(frame, Gtk.Frame)
            calendar = frame.get_child()
            assert isinstance(calendar, Gtk.Calendar)
            calendar.select_month(0, 2025)
            calendar.select_day(20)
            popup.hide()

            monkeypatch.setattr(
                calendar_applet_mod,
                "date",
                SimpleNamespace(today=lambda: date(2025, 2, 2)),
            )
            reopened = calendar_applet_mod.show_calendar_popup(popup=popup, anchor=None)

            assert reopened is popup
            assert popup.get_child() is frame
            assert frame.get_child() is calendar
            assert calendar.get_date() == (2025, 1, 2)
        finally:
            popup.destroy()

    def test_show_popup_creates_window_and_uses_shared_surface(self, monkeypatch):
        # Given
        applet = CalendarApplet(48, config=Config())
        fake_popup = _FakePopupWindow()
        shown: dict[str, object] = {}

        def show_wrapped_popup(*, window, content, gap_px, anchor=None):
            shown["window"] = window
            shown["content"] = content
            shown["gap_px"] = gap_px
            shown["anchor"] = anchor
            window.add(content)
            window.show_all()

        monkeypatch.setattr(
            calendar_applet_mod,
            "Gtk",
            SimpleNamespace(
                Calendar=_FakeCalendar,
            ),
        )
        monkeypatch.setattr(
            calendar_applet_mod, "create_popup_window", lambda: fake_popup
        )
        monkeypatch.setattr(
            calendar_applet_mod, "show_wrapped_popup", show_wrapped_popup
        )

        # When
        applet._show_popup()

        # Then
        assert applet._popup is fake_popup
        fake_popup.add.assert_called_once()
        fake_popup.show_all.assert_called_once()
        assert shown["window"] is fake_popup
        assert isinstance(shown["content"], _FakeCalendar)
        assert shown["gap_px"] == calendar_applet_mod.CALENDAR_POPUP_CURSOR_GAP_PX
        assert shown["anchor"] is None

    def test_stop_destroys_popup(self):
        # Given
        applet = CalendarApplet(48, config=Config())
        popup = MagicMock()
        applet._popup = popup

        # When
        applet.stop()

        # Then
        popup.destroy.assert_called_once()
        assert applet._popup is None
