"""Anchor-monitor bounds and coordinate contracts, without a live compositor."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from docking.platform.backends.base import Rect, Size, SurfaceService
from docking.ui.display import ScreenPosition, clamp_popup, popup_workarea
from docking.ui.preview import preview_size


@pytest.mark.parametrize(
    "content,available,expected",
    [
        (Size(200, 150), Size(1000, 800), Size(200, 150)),
        (Size(1600, 150), Size(1000, 800), Size(1000, 163)),
        (Size(200, 1400), Size(1000, 800), Size(213, 800)),
        # One scrollbar makes the second necessary.
        (Size(1000, 801), Size(1000, 800), Size(1000, 800)),
        (Size(1001, 800), Size(1000, 800), Size(1000, 800)),
    ],
)
def test_size_includes_only_necessary_scrollbars(content, available, expected):
    assert preview_size(content, available, Size(13, 13)) == expected


def _popup(
    *,
    relative=False,
    external=None,
    geometry=None,
    workarea=None,
):
    monitor = MagicMock()
    monitor.get_geometry.return_value = geometry or Rect(-1280, 0, 1280, 800)
    monitor.get_workarea.return_value = workarea or Rect(-1280, 28, 1280, 719)
    monitor.get_scale_factor.return_value = 2
    display = MagicMock()
    primary = MagicMock()
    display.get_monitor_at_point.return_value = monitor
    display.get_primary_monitor.return_value = primary
    display.get_n_monitors.return_value = 2
    display.get_monitor.side_effect = [primary, monitor]
    display.get_default_screen().get_monitor_plug_name.return_value = "DP-2"
    surface = MagicMock(spec=SurfaceService)
    surface.external_workarea.return_value = external
    surface.cached_external_workarea.return_value = None
    surface.popups_use_parent_relative_coordinates = relative
    surface.get_surface_position.return_value = (-1280, 637)
    popup = MagicMock()
    popup.get_display.return_value = display
    popup.get_transient_for.return_value = SimpleNamespace(surface_service=surface)
    return popup, surface


def test_anchor_monitor_uses_external_area_in_logical_coordinates():
    popup, surface = _popup(external=Rect(-1280, 28, 1280, 772))
    assert popup_workarea(popup, -1240, 760) == Rect(-1280, 28, 1280, 772)
    popup.get_display().get_monitor_at_point.assert_called_once_with(-1240, 760)
    snapshot = surface.external_workarea.call_args.args[0]
    assert snapshot.index == 1
    assert snapshot.scale == 2
    assert snapshot.primary is False


def test_popup_reuses_tracked_external_area_without_gdk_round_trip():
    popup, surface = _popup()
    area = Rect(-1280, 28, 1280, 772)
    surface.cached_external_workarea.return_value = area

    assert popup_workarea(popup, -1240, 760) == area

    snapshot = surface.cached_external_workarea.call_args.args[0]
    assert snapshot.connector == "DP-2"
    assert snapshot.workarea is None
    popup.get_display().get_monitor_at_point.return_value.get_workarea.assert_not_called()
    surface.external_workarea.assert_not_called()


@pytest.mark.parametrize(
    "workarea,expected",
    [
        (Rect(-1280, 28, 1280, 650), Rect(-1280, 28, 1280, 650)),
        # An explicit surface without native bounds keeps GDK's workarea;
        # it must not switch to the parent's larger external workarea.
        (None, Rect(-1280, 28, 1280, 719)),
        (Rect(0, 0, 10, 10), Rect(-1280, 0, 1280, 800)),
    ],
)
def test_explicit_surface_keeps_owned_reservations_and_fallbacks(workarea, expected):
    popup, parent_surface = _popup(external=Rect(-1280, 0, 1280, 800))
    surface = MagicMock(spec=SurfaceService)
    surface.monitor_workarea.return_value = workarea
    assert popup_workarea(popup, -1240, 760, surface_service=surface) == expected
    snapshot = surface.monitor_workarea.call_args.args[0]
    assert snapshot.index == 1 and snapshot.scale == 2 and not snapshot.primary
    surface.monitor_workarea.assert_called_once()
    surface.cached_external_workarea.assert_not_called()
    surface.external_workarea.assert_not_called()
    parent_surface.external_workarea.assert_not_called()


@pytest.mark.parametrize("relative", [False, True])
def test_missing_external_reservations_fall_back_to_gdk_workarea(relative):
    popup, _ = _popup(relative=relative)
    assert popup_workarea(popup, -1240, 760) == Rect(-1280, 28, 1280, 719)


@pytest.mark.parametrize("area", [Rect(0, 0, 10, 10), Rect(-1280, 0, 0, 0)])
def test_invalid_or_disjoint_workarea_falls_back_to_monitor(area):
    popup, _ = _popup(external=area)
    assert popup_workarea(popup, -1240, 760) == Rect(-1280, 0, 1280, 800)


def test_no_panel_uses_whole_monitor():
    popup, _ = _popup(workarea=Rect(-1280, 0, 1280, 800))
    assert popup_workarea(popup, -1240, 760) == Rect(-1280, 0, 1280, 800)


def test_workarea_is_intersected_with_anchor_monitor():
    popup, _ = _popup(external=Rect(-1400, 28, 2600, 1000))
    assert popup_workarea(popup, -1240, 760) == Rect(-1280, 28, 1280, 772)


@pytest.mark.parametrize("relative", [False, True])
def test_bounded_clamp_preserves_wayland_parent_relative_path(relative):
    popup, _ = _popup(relative=relative)
    result = clamp_popup(popup, -1400, 600, 400, 200, bounds=Rect(-1280, 28, 1280, 772))
    assert result == (
        ScreenPosition(0, -37) if relative else ScreenPosition(-1280, 600)
    )


def test_window_size_preserves_gtk_initial_and_mapped_dimensions():
    from gi.repository import Gtk

    from docking.ui.display import window_size

    window = Gtk.Window()
    try:
        window.set_default_size(431, 217)
        assert window_size(window) == (431, 217)
        window.show()
        assert window_size(window) == window.get_size()
        assert all(isinstance(value, int) for value in window_size(window))
    finally:
        window.destroy()
