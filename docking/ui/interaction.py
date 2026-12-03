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

"""Dock interaction policy shared across raw events, menus, previews, and hover.

Why this module exists

The raw GTK events that hit the dock are lower-level than the behavior users
actually expect. A dock should react to concepts such as:

- "the pointer effectively entered the dock",
- "the pointer effectively left the dock",
- "a menu is open so the dock must stay alive",
- "a preview is visible, so leaving the icon does not immediately mean hide".

Those concepts cannot live comfortably in raw `enter-notify`, `leave-notify`,
and `motion-notify` handlers because the event stream alone is not enough.
The dock must reconcile events with geometry, autohide policy, previews, and
temporary UI state.

This module is that policy layer.

What this module owns

This coordinator owns:

- the public notion of `dock_hovered`,
- effective enter handling,
- effective leave handling,
- menu popup open/close policy,
- "is the pointer inside the current dock input region?" checks,
- leave behavior when previews are visible,
- "keep cursor identity" rules used for smooth hide animations.

This module does not own:

- raw GTK signal registration,
- geometry building,
- autohide animation math,
- tooltip rendering,
- preview rendering.

Think of it as the translation layer between:

    raw event stream
          +
    current dock frame
          +
    transient UI state
          =
    interaction decisions

The distinction between raw and effective enter/leave

GTK can report events that are technically true for the window but not true for
the dock as the user experiences it. For example:

- the pointer enters the GTK window but is still above the actual dock band,
- a popup or grab creates a crossing event,
- the pointer leaves an icon while a preview is still the intended target.

So the dock uses the idea of effective enter/leave:

    raw event
      |
      +-- inside current dock input region? -- no --> ignore as non-dock event
      |
      +-- yes --> effective enter/leave policy runs

This is how geometry and interaction are kept aligned. The dock should not hide
or show based on widget boundaries that do not match the actual active band.

Menu policy

Menus are special because the user is still actively interacting with the dock,
but the pointer may no longer be physically inside the dock's input region.
While a dock context menu is open:

- autohide is disabled,
- the dock remains available,
- closing the menu re-checks whether the pointer is back inside the dock.

That re-check is important:

    menu closes
      |
      +-- pointer inside dock --> remain effectively hovered
      |
      +-- pointer outside dock
            |
            +-- preview visible? schedule preview hide first
            +-- otherwise allow autohide leave

Preview-aware leave policy

Preview popups are intentionally not treated like ordinary tooltips. They are
the continuation of the same interaction. The intended user flow is:

    hover item
      |
      +-- preview appears
      |
      +-- pointer may move from dock toward preview

If leaving the dock immediately triggered autohide, the preview would become
unreachable or the dock would flicker underneath it. So this module applies the
rule:

    preview visible => schedule preview hide, do not immediately autohide

That creates one temporary interaction region:

    [ dock ] <---- intended movement ----> [ preview ]

ASCII view:

    pointer path
         \\
          \\        +-----------+
           +-----> | preview   |
    +-----------+  +-----------+
    | dock      |
    +-----------+

Leaving the dock while the preview is visible means:
"the user may be transitioning to the preview", not "interaction is over".

Keep-cursor policy

On leave, the dock sometimes preserves hover identity and cursor state briefly
instead of clearing them immediately. That sounds odd until you consider hide
animation:

    immediate clear on leave:
      icon snap -> then dock hides

    preserved cursor during hide:
      icon stays visually stable -> dock glides away

This coordinator decides when that preservation is appropriate:

- autohide enabled -> preserve during hide
- preview visible  -> preserve while preview policy is active
- neither          -> clear immediately

That is the purpose of `should_keep_cursor_on_leave(...)`.

What "pointer inside dock" really means

The dock does not use the full GTK window as its hover authority. It uses the
current input frame:

    current_geometry_frame or applied_input_frame

The reason for the fallback is practical:

- `current_geometry_frame`
  freshest frame from the current event/draw cycle

- `applied_input_frame`
  last frame that was actually installed as the live input mask

If the freshest frame is not available yet, the interaction layer can still ask
the correct question:

    "Would the active dock input region consider this pointer inside?"

That is a much better test than widget-level enter/leave.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from docking.log import get_logger
from docking.platform.environment import is_x11_backend
from docking.ui.display import get_pointer_position, window_screen_position
from docking.ui.geometry import current_input_rect, point_inside_input_rect
from docking.ui.hover_actions import HoverActionsPopup

if TYPE_CHECKING:
    from collections.abc import Callable

    from gi.repository import Gdk, Gtk

    from docking.ui.dock_window import DockWindow
    from docking.ui.geometry import DockGeometryFrame, Rect

log = get_logger(name="interaction")


def should_keep_cursor_on_leave(
    *, autohide_enabled: bool, preview_visible: bool
) -> bool:
    """Whether leave handling should preserve cursor/hover identity."""
    return autohide_enabled or preview_visible


class DockInteractionCoordinator:
    """Owns dock-hover state and effective enter/leave policy."""

    def __init__(self, window: DockWindow) -> None:
        self._window = window
        self._menu_popup_visible = False
        self.on_dock_hover_changed: Callable[[bool], None] | None = None
        self.hover_actions = HoverActionsPopup(window)

    @property
    def dock_hovered(self) -> bool:
        return self._window.dock_hovered

    @dock_hovered.setter
    def dock_hovered(self, value: bool) -> None:
        if self._window.dock_hovered != value:
            self._window.dock_hovered = value
            if self.on_dock_hover_changed is not None:
                self.on_dock_hover_changed(value)

    @property
    def menu_popup_visible(self) -> bool:
        return self._menu_popup_visible

    def menu_popup_opened(self) -> None:
        """Track that a dock context menu popup is currently active."""
        self._menu_popup_visible = True
        self.hover_actions.close()
        self._window.tooltip.hide()
        if self._window.autohide.enabled:
            self._window.autohide.set_disabled(True, reason="menu-open")

    def menu_popup_closed(self) -> None:
        """Reconcile autohide state when the context menu closes."""
        if not self._menu_popup_visible:
            return
        self._menu_popup_visible = False

        if not self._window.autohide.enabled:
            # A GTK menu grab can keep the dock from receiving the pointer leave.
            if self._window.dock_hovered and not self.pointer_inside_input_rect():
                self.on_effective_leave(self._window.drawing_area)
            return
        pointer_inside = self.pointer_inside_input_rect()
        if pointer_inside:
            self.on_effective_enter()
            self._window.autohide.set_hovered(True)
            self._window.autohide.set_disabled(
                False, reason="menu-close-pointer-inside"
            )
            return

        self._window.hover.hovered_item = None
        self._window.hover.cancel()
        self._window.tooltip.hide()

        preview_visible = bool(
            self._window.preview and self._window.preview.get_visible()
        )
        if self._window.preview and preview_visible:
            self._window.preview.schedule_hide()

        self._window.update_input_region()
        self._window.drawing_area.queue_draw()
        self._window.autohide.set_hovered(False)
        self._window.autohide.set_disabled(False, reason="menu-close-pointer-outside")
        if not preview_visible:
            self._window.autohide.on_mouse_leave()

    def pointer_inside_input_rect(self) -> bool:
        """Return True when pointer is inside current dock input region."""
        frame = self._window.current_interaction_frame()
        input_rect = current_input_rect(frame)
        if input_rect is None or not self._window.get_realized():
            return False
        display = self._window.get_display()
        if not display:
            return False
        if not is_x11_backend(display=display):
            return self._native_pointer_inside_input_rect(display, input_rect)
        pos = get_pointer_position(display)
        if pos is None:
            return False
        try:
            gtk_x, gtk_y = self._window.get_position()
        except Exception as exc:
            log.debug(
                "Failed to query GTK window position for dock hit test: %s",
                exc,
            )
            return False

        if _point_inside_frame_at_window_position(
            frame=frame,
            screen_x=pos.x,
            screen_y=pos.y,
            window_x=int(gtk_x),
            window_y=int(gtk_y),
        ):
            return True

        try:
            backend_pos = window_screen_position(self._window)
        except Exception as exc:
            log.debug(
                "Failed to query backend window position for dock hit test: %s",
                exc,
            )
            return False
        if backend_pos.x == int(gtk_x) and backend_pos.y == int(gtk_y):
            return False

        return _point_inside_frame_at_window_position(
            frame=frame,
            screen_x=pos.x,
            screen_y=pos.y,
            window_x=backend_pos.x,
            window_y=backend_pos.y,
        )

    def _native_pointer_inside_input_rect(
        self, display: Gdk.Display, rect: Rect
    ) -> bool:
        """Use the pointer's focused window and local coordinates, not a root."""
        seat = display.get_default_seat()
        pointer = seat.get_pointer() if seat else None
        dock_window = self._window.get_window()
        if pointer is None or dock_window is None:
            return False
        try:
            pointer_window, x, y = pointer.get_window_at_position()
            # Child-window coordinates must be translated into the dock frame.
            # Another toplevel (including a menu/preview) is not inside the dock.
            while pointer_window is not None and pointer_window != dock_window:
                x, y = pointer_window.coords_to_parent(x, y)
                pointer_window = pointer_window.get_parent()
            return pointer_window == dock_window and rect.contains(x, y)
        except Exception as exc:
            log.debug("Failed to query native dock pointer position: %s", exc)
            return False

    def on_effective_enter(self) -> None:
        if self._window.dock_hovered:
            return
        self.dock_hovered = True
        self._window.surface_service.set_pointer_leave_handler(
            self._on_backend_pointer_leave
        )
        self._window.zoom_animator.on_enter()
        self._window.autohide.on_mouse_enter()

    def on_effective_leave(self, widget: Gtk.DrawingArea) -> None:
        self._window.surface_service.set_pointer_leave_handler(None)
        if self.hover_actions.dock_left():
            self._window.dock_hovered = False
            self._window.tooltip.hide()
            return
        self._window.zoom_animator.on_leave()
        preview_visible = bool(
            self._window.preview and self._window.preview.get_visible()
        )
        if self._window.preview and preview_visible:
            self._window.preview.schedule_hide()

        autohide_on = self._window.autohide.enabled
        hovered_before = (
            self._window.hover.hovered_item.desktop_id
            if self._window.hover.hovered_item
            else "-"
        )
        keep_cursor = should_keep_cursor_on_leave(
            autohide_enabled=autohide_on,
            preview_visible=preview_visible,
        )
        self.dock_hovered = False
        if not keep_cursor:
            self._window.hover.hovered_item = None
            self._window.cursor_x = -1.0
            self._window.cursor_y = -1.0

        log.debug(
            (
                "leave-policy: hovered_before=%s keep_cursor=%s "
                "preview_visible=%s autohide=%s hovered_after=%s "
                "cursor=(%.0f,%.0f)"
            ),
            hovered_before,
            keep_cursor,
            preview_visible,
            autohide_on,
            (
                self._window.hover.hovered_item.desktop_id
                if self._window.hover.hovered_item
                else "-"
            ),
            self._window.cursor_x,
            self._window.cursor_y,
        )

        self._window.hover.cancel()
        self._window.tooltip.hide()
        self._window.update_input_region()
        widget.queue_draw()
        if autohide_on and not preview_visible:
            self._window.autohide.on_mouse_leave()

    def is_pointer_inside_dock(self) -> bool:
        """Return True when the current pointer is inside the dock input area."""
        return self.pointer_inside_input_rect()

    def _on_backend_pointer_leave(self) -> None:
        if self._window.dock_hovered:
            self.on_effective_leave(self._window.drawing_area)
        else:
            self._window.surface_service.set_pointer_leave_handler(None)

    def point_inside_event_frame(self, *, x: float, y: float) -> bool:
        frame = self._window.current_interaction_frame()
        input_rect = current_input_rect(frame)
        if input_rect is None:
            return False
        return input_rect.contains(x, y)


def _point_inside_frame_at_window_position(
    *,
    frame: DockGeometryFrame | None,
    screen_x: int,
    screen_y: int,
    window_x: int,
    window_y: int,
) -> bool:
    local_x = screen_x - window_x
    local_y = screen_y - window_y
    return point_inside_input_rect(frame, x=local_x, y=local_y)
