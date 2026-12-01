"""GTK buttons for applet actions revealed on hover."""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from docking.applets.draw import ROUNDED_TILE_RADIUS_RATIO
from docking.core.items import APPLET_KIND
from docking.core.position import Position, is_horizontal
from docking.ui.autohide import HideState
from docking.ui.display import clamp_popup, popup_workarea
from docking.ui.tooltip import compute_tooltip_position

if TYPE_CHECKING:
    from docking.applets.base import Applet, HoverAction
    from docking.applets.popup import PopupAnchor
    from docking.core.items import DockItem
    from docking.ui.dock_window import DockWindow
    from docking.ui.geometry import DockGeometryFrame

SHOW_DELAY_MS = 150
LEAVE_DELAY_MS = 200
GAP_PX = 6


@lru_cache(maxsize=1)
def _install_css(screen: Gdk.Screen) -> None:
    radius = f"{100 * ROUNDED_TILE_RADIUS_RATIO:g}%"
    provider = Gtk.CssProvider()
    provider.load_from_data(
        f"""
        .applet-hover-actions {{ background: transparent; }}
        .applet-hover-actions button {{
            border-radius: 0;
            min-width: 32px;
            min-height: 32px;
            padding: 0;
        }}
        .applet-hover-actions button:first-child {{
            border-top-left-radius: {radius};
            border-bottom-left-radius: {radius};
        }}
        .applet-hover-actions button:last-child {{
            border-top-right-radius: {radius};
            border-bottom-right-radius: {radius};
        }}
        """.encode()
    )
    Gtk.StyleContext.add_provider_for_screen(
        screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )


class HoverActionsPopup:
    def __init__(self, dock: DockWindow) -> None:
        self._dock = dock
        self._applet: Applet | None = None
        self._popup: Gtk.Window | None = None
        self._row: Gtk.Box | None = None
        self._anchor: PopupAnchor | None = None
        self._actions: tuple[HoverAction, ...] = ()
        self._timer_id = 0
        self._pointer_in_popup = False

    @property
    def visible(self) -> bool:
        return self._popup is not None

    def update(self, item: DockItem | None) -> None:
        if self._applet is not None and item is self._applet.item:
            if self._popup is not None:
                self._cancel_timer()
            return
        if self._popup is not None:
            if not self._pointer_in_popup:
                self._schedule_close()
            return

        self.close()
        if item is None or item.kind != APPLET_KIND:
            return
        applet = self._dock.model.get_applet(item.desktop_id)
        if applet is not None and applet.hover_actions():
            self._applet = applet
            self._timer_id = GLib.timeout_add(SHOW_DELAY_MS, self._show)

    def refresh(self) -> None:
        applet = self._applet
        if applet is None:
            return
        if self._dock.model.get_applet(applet.item.desktop_id) is not applet:
            self.close()
        elif self._popup is not None:
            actions = applet.hover_actions()
            if actions:
                self._set_actions(actions)
            else:
                self.close()

    def reposition(self, frame: DockGeometryFrame) -> None:
        popup, row, applet = self._popup, self._row, self._applet
        if popup is None or row is None or applet is None:
            return
        autohide = self._dock.autohide
        if autohide.enabled and autohide.state != HideState.VISIBLE:
            self.close()
            return
        anchor = self._dock.popup_anchor_for_item(applet.item, frame)
        if anchor is None or anchor.bounds is None:
            self.close()
        elif anchor != self._anchor:
            self._position(popup, row, anchor)

    def tooltip_gap(self, item: DockItem) -> int:
        if self._row is None or self._applet is None or item is not self._applet.item:
            return 0
        size = self._row.get_preferred_size()[1]
        return GAP_PX + (
            size.height if is_horizontal(pos=self._dock.config.pos) else size.width
        )

    def dock_left(self) -> bool:
        if self._popup is None:
            self.close()
            return False
        if not self._pointer_in_popup:
            self._schedule_close()
        return True

    def close(self, *, reconcile: bool = True) -> None:
        self._cancel_timer()
        popup, self._popup = self._popup, None
        self._applet = self._row = None
        self._anchor = None
        self._actions = ()
        self._pointer_in_popup = False
        if popup is not None:
            popup.destroy()
            if reconcile and not self._dock.dock_hovered:
                self._dock.interaction.on_effective_leave(self._dock.drawing_area)

    def _show(self) -> bool:
        self._timer_id = 0
        applet = self._applet
        autohide = self._dock.autohide
        if (
            applet is None
            or not self._dock.dock_hovered
            or (autohide.enabled and autohide.state != HideState.VISIBLE)
        ):
            self.close()
            return False
        frame = self._dock.current_or_build_geometry_frame()
        anchor = self._dock.popup_anchor_for_item(applet.item, frame)
        actions = applet.hover_actions()
        if anchor is None or anchor.bounds is None or not actions:
            self.close()
            return False

        popup = Gtk.Window(type=Gtk.WindowType.POPUP, transient_for=self._dock)
        popup.set_accept_focus(False)
        popup.set_resizable(False)
        popup.set_app_paintable(True)
        screen = popup.get_screen()
        _install_css(screen)
        visual = screen.get_rgba_visual()
        if visual is not None:
            popup.set_visual(visual)
        popup.get_style_context().add_class("applet-hover-actions")
        popup.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        popup.connect("enter-notify-event", self._on_enter)
        popup.connect("leave-notify-event", self._on_leave)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, homogeneous=True)
        row.set_direction(Gtk.TextDirection.LTR)
        row.get_style_context().add_class(Gtk.STYLE_CLASS_LINKED)
        popup.add(row)
        self._popup, self._row = popup, row
        self._set_actions(actions)
        self._position(popup, row, anchor)
        popup.show()
        self._dock.tooltip.update(applet.item, frame)
        return False

    def _set_actions(self, actions: tuple[HoverAction, ...]) -> None:
        row = self._row
        if row is None or actions == self._actions:
            return
        buttons = row.get_children()
        if len(buttons) != len(actions):
            for child in buttons:
                child.destroy()
            buttons = []
            for index in range(len(actions)):
                button = Gtk.Button()
                button.set_always_show_image(True)
                button.connect("clicked", self._activate, index)
                row.add(button)
                buttons.append(button)
        for button, action in zip(buttons, actions, strict=True):
            assert isinstance(button, Gtk.Button)
            button.set_image(
                Gtk.Image.new_from_icon_name(action.icon_name, Gtk.IconSize.BUTTON)
            )
            button.set_tooltip_text(action.label)
            button.get_accessible().set_name(action.label)
            button.set_sensitive(action.enabled)
        self._actions = actions
        row.show_all()

    def _activate(self, _button: Gtk.Button, index: int) -> None:
        action = self._actions[index]
        if action.enabled:
            action.activate()

    def _position(self, popup: Gtk.Window, row: Gtk.Box, anchor: PopupAnchor) -> None:
        bounds = anchor.bounds
        assert bounds is not None
        self._anchor = anchor
        if self._dock.surface_service.popups_use_parent_relative_coordinates:
            rect = Gdk.Rectangle()
            rect.x, rect.y = bounds.x, bounds.y
            rect.width, rect.height = bounds.width, bounds.height
            edge, popup_edge, dx, dy = {
                Position.BOTTOM: (Gdk.Gravity.NORTH, Gdk.Gravity.SOUTH, 0, -GAP_PX),
                Position.TOP: (Gdk.Gravity.SOUTH, Gdk.Gravity.NORTH, 0, GAP_PX),
                Position.LEFT: (Gdk.Gravity.EAST, Gdk.Gravity.WEST, GAP_PX, 0),
                Position.RIGHT: (Gdk.Gravity.WEST, Gdk.Gravity.EAST, -GAP_PX, 0),
            }[anchor.position]
            # GTK 3 applies a Wayland popup's positioner when mapping it.
            mapped = popup.get_mapped()
            if mapped:
                popup.hide()
                if self._pointer_in_popup:
                    self._pointer_in_popup = False
                    self._schedule_close()
            popup.realize()
            native = popup.get_window()
            if native is not None:
                native.move_to_rect(
                    rect,
                    edge,
                    popup_edge,
                    Gdk.AnchorHints.SLIDE_X | Gdk.AnchorHints.SLIDE_Y,
                    dx,
                    dy,
                )
            if mapped:
                popup.show()
            return

        size = row.get_preferred_size()[1]
        x, y = compute_tooltip_position(
            anchor.position, anchor.x, anchor.y, size.width, size.height, gap=GAP_PX
        )
        pos = clamp_popup(
            popup,
            x,
            y,
            size.width,
            size.height,
            bounds=popup_workarea(popup, anchor.x, anchor.y),
        )
        popup.move(pos.x, pos.y)

    def _on_enter(self, _popup: Gtk.Window, event: Gdk.EventCrossing) -> bool:
        if self._popup is not None and event.detail != Gdk.NotifyType.INFERIOR:
            self._pointer_in_popup = True
            self._cancel_timer()
            if self._dock.dock_hovered:
                self._dock.interaction.on_effective_leave(self._dock.drawing_area)
        return False

    def _on_leave(self, _popup: Gtk.Window, event: Gdk.EventCrossing) -> bool:
        if self._popup is not None and event.detail != Gdk.NotifyType.INFERIOR:
            self._pointer_in_popup = False
            self._schedule_close()
        return False

    def _schedule_close(self) -> None:
        if not self._timer_id:
            self._timer_id = GLib.timeout_add(LEAVE_DELAY_MS, self._close_after_leave)

    def _close_after_leave(self) -> bool:
        self._timer_id = 0
        self.close()
        return False

    def _cancel_timer(self) -> None:
        if self._timer_id:
            GLib.source_remove(self._timer_id)
            self._timer_id = 0
