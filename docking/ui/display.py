# Author: Eduardo Mucelli Rezende Oliveira
# E-mail: edumucelli@gmail.com
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.

"""Display and screen-space helpers shared across UI surfaces."""

from __future__ import annotations

from dataclasses import replace
from typing import NamedTuple, cast

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk

from docking.log import get_logger
from docking.platform.backends.base import MonitorSnapshot, Rect, Size, SurfaceService

log = get_logger("display")


class ScreenPosition(NamedTuple):
    """Screen-space coordinates."""

    x: int
    y: int


def monitor_connector(display: Gdk.Display | None, index: int) -> str | None:
    if display is None or index < 0:
        return None
    # GTK 3 exposes output names through Screen using the display's monitor index.
    screen = display.get_default_screen()
    if screen is None:
        return None
    return (screen.get_monitor_plug_name(index) or "").strip() or None


def scrolled_popup_size(content: Size, available: Size, scrollbar: Size) -> Size:
    """Fit content and non-overlay scrollbars, including their mutual overflow."""
    # A non-overlay scrollbar consumes space inside the popup. Fitting one
    # axis can cause overflow on the other even when that dimension initially
    # fits. For content 100 wide and 110 tall inside a 100 x 100 area,
    #
    #   height 110 > 100
    #       |
    #       +-- vertical bar consumes 12 px -> width budget becomes 88
    #                                               |
    #                         width 100 > 88 -------+
    #                               |
    #                               +-- horizontal bar reduces height budget
    #
    # Recheck both axes before computing the outer size, including bars.
    horizontal = content.width > available.width
    vertical = content.height > available.height
    for _ in range(2):
        horizontal = content.width > available.width - (
            scrollbar.width if vertical else 0
        )
        vertical = content.height > available.height - (
            scrollbar.height if horizontal else 0
        )
    return Size(
        min(available.width, content.width + (scrollbar.width if vertical else 0)),
        min(available.height, content.height + (scrollbar.height if horizontal else 0)),
    )


def backend_surface_position(window: object) -> ScreenPosition | None:
    """Return backend-owned screen coordinates for a window, when known."""
    surface_service = window_surface_service(window)
    if surface_service is None:
        return None
    try:
        position = surface_service.get_surface_position()
    except Exception as exc:
        log.debug("Failed to query backend surface position: %s", exc)
        return None
    if position is None:
        return None
    try:
        x, y = position
    except (TypeError, ValueError):
        return None
    try:
        return ScreenPosition(x=int(x), y=int(y))
    except (TypeError, ValueError):
        return None


def window_size(window: Gtk.Window) -> tuple[int, int]:
    """Return GTK's integer dimensions, including before the window is mapped."""
    # GTK's nullable output pointers do not make the Python result nullable.
    return cast(tuple[int, int], window.get_size())


def window_screen_position(window: Gtk.Window) -> ScreenPosition:
    """Return the best known screen position for a GTK window.

    Native Wayland backends can position the dock through the compositor, which
    means GTK may report ``(0, 0)`` even when the surface is edge-anchored on a
    monitor.  Prefer the backend-owned position when it exists and fall back to
    GTK for X11 and generic GTK sessions.
    """
    backend_position = backend_surface_position(window)
    if backend_position is not None:
        return backend_position
    x, y = window.get_position()
    return ScreenPosition(x=int(x), y=int(y))


def window_surface_service(window: object) -> SurfaceService | None:
    """Return an explicitly attached surface service, if one exists."""
    try:
        attrs = vars(window)
    except TypeError:
        return None
    if "surface_service" in attrs:
        # GTK windows may be plain popup parents or carry Docking's service.
        return cast(SurfaceService | None, attrs["surface_service"])
    return None


def get_pointer_position(display: Gdk.Display) -> ScreenPosition | None:
    """Return screen coordinates of the pointer, or *None* if unavailable."""
    seat = display.get_default_seat()
    if not seat:
        return None
    pointer = seat.get_pointer()
    if not pointer:
        return None
    try:
        _, screen_x, screen_y = pointer.get_position()
    except Exception as exc:
        log.debug("Failed to query pointer position: %s", exc)
        return None
    return ScreenPosition(x=int(screen_x), y=int(screen_y))


def clamp_to_screen(
    rect_x: int,
    rect_y: int,
    rect_w: int,
    rect_h: int,
    screen_w: int,
    screen_h: int,
) -> ScreenPosition:
    """Clamp a rectangle so it stays within screen bounds."""
    return ScreenPosition(
        x=max(0, min(rect_x, screen_w - rect_w)),
        y=max(0, min(rect_y, screen_h - rect_h)),
    )


def clamp_popup(
    popup: Gtk.Window,
    popup_x: int,
    popup_y: int,
    popup_w: int,
    popup_h: int,
    *,
    bounds: Rect | None = None,
) -> ScreenPosition:
    """Clamp a popup to screen bounds, respecting the coordinate space.

    On X11 ``Gtk.Window.move()`` uses screen-absolute coordinates
    regardless of ``set_transient_for``, so we clamp to the screen.

    On Wayland a popup with a transient parent receives *parent-relative*
    coordinates. Callers pass screen-absolute coordinates; this helper clamps
    them to optional monitor bounds, then converts them to parent-local
    coordinates when the backend reports a known parent surface position.
    Which coordinate space is in use is determined by the surface service
    backing the transient parent (``popups_use_parent_relative_coordinates``
    property).
    """
    # Workarea bounds and the requested popup origin share desktop
    # coordinates. Clamp there first, then change origins if this backend
    # places popups relative to the transient parent.
    #
    #   desktop x     1850         1920       2000
    #                   |            |          |
    #              requested      clamped    parent
    #                                |<-- 80 -->|
    #                                v
    #   parent x                    -80         0
    #
    # In this example 1920 is the anchor monitor's left edge and the 300 px
    # wide popup fits there. The negative parent-relative result is still
    # inside that monitor, so it must survive the coordinate conversion.
    if bounds is not None:
        popup_x = max(bounds.x, min(popup_x, bounds.right - popup_w))
        popup_y = max(bounds.y, min(popup_y, bounds.bottom - popup_h))
    parent = popup.get_transient_for()
    surface_service = window_surface_service(parent) if parent is not None else None
    if (
        parent is not None
        and surface_service is not None
        and surface_service.popups_use_parent_relative_coordinates
    ):
        parent_position = backend_surface_position(parent)
        if parent_position is not None:
            return ScreenPosition(
                x=popup_x - parent_position.x,
                y=popup_y - parent_position.y,
            )
        return ScreenPosition(x=popup_x, y=popup_y)
    # Screen-absolute or no parent: optionally use the anchor monitor's workarea.
    if bounds is not None:
        return ScreenPosition(
            x=max(bounds.x, min(popup_x, bounds.right - popup_w)),
            y=max(bounds.y, min(popup_y, bounds.bottom - popup_h)),
        )
    screen = popup.get_screen()
    return clamp_to_screen(
        popup_x,
        popup_y,
        popup_w,
        popup_h,
        screen.get_width(),
        screen.get_height(),
    )


def popup_workarea(
    popup: Gtk.Window,
    anchor_x: float,
    anchor_y: float,
    *,
    surface_service: SurfaceService | None = None,
) -> Rect:
    """Logical bounds of the anchor monitor, excluding external panels when known.

    Select from the icon, not the proposed popup origin: an overflowing popup
    can start on another monitor. Do not infer panel geometry on Wayland; use
    GDK's workarea when the surface backend cannot distinguish reservations.
    An explicit surface uses monitor_workarea(), including the dock's own
    reservation when fitting an independent palette into the usable desktop.
    Otherwise, use the transient parent's external_workarea().
    """
    display = popup.get_display()
    monitor = display.get_monitor_at_point(int(anchor_x), int(anchor_y))
    if monitor is None:
        screen = popup.get_screen()
        return Rect(0, 0, screen.get_width(), screen.get_height())
    geometry = monitor.get_geometry()
    bounds = Rect(geometry.x, geometry.y, geometry.width, geometry.height)
    surface = surface_service
    if surface is None:
        parent = popup.get_transient_for()
        surface = window_surface_service(parent) if parent is not None else None
    snapshot = None
    area = None
    if surface is not None:
        index = next(
            (
                i
                for i in range(display.get_n_monitors())
                if display.get_monitor(i) == monitor
            ),
            0,
        )
        snapshot = MonitorSnapshot(
            index=index,
            geometry=bounds,
            scale=monitor.get_scale_factor(),
            primary=monitor == display.get_primary_monitor(),
            connector=monitor_connector(display, index),
        )
        if surface_service is None:
            area = surface.cached_external_workarea(snapshot)
    if area is None:
        workarea = monitor.get_workarea()
        area = Rect(workarea.x, workarea.y, workarea.width, workarea.height)
        if surface is not None and snapshot is not None:
            snapshot = replace(snapshot, workarea=area)
            resolved = (
                surface.monitor_workarea(snapshot)
                if surface_service is not None
                else surface.external_workarea(snapshot)
            )
            if resolved is not None:
                area = resolved
    left, top = max(bounds.x, area.x), max(bounds.y, area.y)
    right, bottom = min(bounds.right, area.right), min(bounds.bottom, area.bottom)
    if right <= left or bottom <= top:
        return bounds
    return Rect(left, top, right - left, bottom - top)
