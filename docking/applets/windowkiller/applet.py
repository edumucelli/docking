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

"""Overlay lifecycle and window-picking flow for the Window Killer applet.

What this applet is trying to emulate

The user experience is intentionally close to ``xkill``: click the dock icon,
get a full-screen crosshair overlay, then click a window to terminate the
process behind it.

That means this module is mostly about control flow and event capture:

- create a transparent full-screen popup window,
- grab pointer and keyboard input so the next click is unambiguous,
- translate a root-window click into a backend-selected window at that point,
- ask the backend to validate and terminate the selected live target,
- cleanly dismiss the overlay on success or Escape.

Why the kill call is delegated

The backend resolves the live window again before terminating it. This keeps
stale compositor handles and native PID checks out of the applet.

Why this module needs long-form explanation

Overlay input grabs are one of the more fragile interaction patterns in the
codebase. Documenting the intended flow here reduces the risk of future changes
accidentally leaving the seat grabbed or changing the target-selection rules.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk

from docking.applets.base import Applet
from docking.applets.popup import (
    create_capture_overlay,
    dismiss_capture_overlay,
    draw_transparent_capture_overlay,
)
from docking.applets.services import AppletServices
from docking.applets.windowkiller import meta
from docking.applets.windowkiller.render import create_icon
from docking.i18n import _
from docking.log import get_logger, with_context
from docking.platform.backends.base import (
    ActionResult,
    WindowPickService,
    WindowSnapshot,
)

if TYPE_CHECKING:
    from docking.core.config import Config

log = with_context(get_logger(name="windowkiller"), applet_id=meta.id)


class WindowKillerApplet(Applet):
    """Click to select a window, then force-kill it (xkill-style)."""

    id = meta.id
    name = _("Window Killer")
    icon_name = "process-stop"

    def __init__(self, icon_size: int, config: Config) -> None:
        self._overlay: Gtk.Window | None = None
        self._dialog: Gtk.MessageDialog | None = None
        self._window_picker: WindowPickService | None = None
        super().__init__(icon_size=icon_size, config=config)
        self.present()

    def set_services(self, services: AppletServices) -> None:
        self._window_picker = services.window_picker

    def create_icon(self, size: int) -> GdkPixbuf.Pixbuf | None:
        return create_icon(size=size)

    def refresh_tooltip(self) -> None:
        self.item.name = _("Click, then select a window to kill")

    def on_clicked(self) -> None:
        self._start_pick()

    def stop(self) -> None:
        self._dismiss_overlay()
        if self._dialog is not None:
            self._dialog.destroy()
        super().stop()

    # -- Overlay (reuses colorpicker pattern) ---------------------------------

    def _start_pick(self) -> None:
        if self._dialog is not None:
            self._dialog.present()
            return
        if self._overlay or self._window_picker is None:
            return

        if getattr(self._window_picker, "interactive", False) is True:
            self._confirm_target(self._window_picker.select_window())
            return

        self._overlay = create_capture_overlay(
            draw_handler=self._on_overlay_draw,
            click_handler=self._on_overlay_click,
            key_handler=self._on_overlay_key,
            cursor_type=Gdk.CursorType.PIRATE,
            anchor=self.popup_anchor,
        )

    @staticmethod
    def _on_overlay_draw(widget: Gtk.Window, cr) -> bool:
        return draw_transparent_capture_overlay(widget, cr)

    def _on_overlay_click(self, _widget: Gtk.Window, event: Gdk.EventButton) -> bool:
        self._dismiss_overlay()

        picker = self._window_picker
        if picker is None:
            return True
        x, y = int(event.x_root), int(event.y_root)
        target = picker.pick_window_at(x=x, y=y)
        self._confirm_target(target)
        return True

    def _confirm_target(self, target: WindowSnapshot | None) -> None:
        picker = self._window_picker
        if target is None or picker is None:
            return
        pid = target.pid or picker.pid_for(target.id)
        title = target.title or _("Untitled window")
        dialog = self._message_dialog(
            Gtk.MessageType.WARNING, _("Force close “{title}”?").format(title=title)
        )
        dialog.format_secondary_text(_("Unsaved changes in this app may be lost."))
        dialog.add_button(_("Cancel"), Gtk.ResponseType.CANCEL)
        dialog.add_button(_("Force Close"), Gtk.ResponseType.ACCEPT)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)

        def confirm(_dialog: Gtk.MessageDialog, response: int) -> None:
            if self._dialog is not dialog:
                return
            dialog.destroy()
            if response != Gtk.ResponseType.ACCEPT or picker is not self._window_picker:
                return
            result = (
                ActionResult.NOT_FOUND
                if pid is not None and picker.pid_for(target.id) != pid
                else picker.kill(target.id)
            )
            log.bind(action="kill").info(
                "Kill %s: %s", title, result is ActionResult.OK
            )
            if result is not ActionResult.OK:
                error = self._message_dialog(
                    Gtk.MessageType.ERROR,
                    _("Could not force close “{title}”.").format(title=title),
                )
                error.add_button(_("Close"), Gtk.ResponseType.CLOSE)
                error.connect("response", lambda widget, _: widget.destroy())
                error.present()

        dialog.connect("response", confirm)
        dialog.present()

    def _message_dialog(
        self, message_type: Gtk.MessageType, text: str
    ) -> Gtk.MessageDialog:
        dialog = Gtk.MessageDialog(
            transient_for=self.popup_anchor.parent if self.popup_anchor else None,
            modal=True,
            destroy_with_parent=True,
            message_type=message_type,
            text=text,
        )
        self._dialog = dialog
        dialog.connect("destroy", lambda _: setattr(self, "_dialog", None))
        return dialog

    def _on_overlay_key(self, _widget: Gtk.Window, event: Gdk.EventKey) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            self._dismiss_overlay()
        return True

    def _dismiss_overlay(self) -> None:
        if self._overlay:
            dismiss_capture_overlay(self._overlay)
            self._overlay = None
