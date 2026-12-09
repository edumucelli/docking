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

"""GTK lifecycle glue for Desktop applet."""

from __future__ import annotations

from typing import TYPE_CHECKING

import gi

gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import GdkPixbuf, GLib

from docking.applets.base import Applet
from docking.applets.desktop import meta
from docking.applets.desktop.render import create_icon
from docking.core.icons import IconSource
from docking.i18n import _
from docking.platform.backends.base import ActionResult

if TYPE_CHECKING:
    from docking.applets.services import AppletServices
    from docking.core.config import Config
    from docking.platform.backends.base import DesktopActionService


class DesktopApplet(Applet):
    """Click to toggle showing the desktop (minimize/restore all windows)."""

    id = meta.id
    name = _("Desktop")
    icon_name = "user-desktop"
    icon_source_options = (IconSource.DOCKING, IconSource.SYSTEM)

    def __init__(self, icon_size: int, config: Config) -> None:
        self._desktop_actions: DesktopActionService | None = None
        self._status = ""
        self._pending_timer = 0
        super().__init__(icon_size=icon_size, config=config)
        self.present()

    def set_services(self, services: AppletServices) -> None:
        if self._desktop_actions is services.desktop_actions:
            return
        self._cancel_pending()
        self._desktop_actions = services.desktop_actions
        self._status = ""
        self.present()

    def create_docking_icon(self, size: int) -> GdkPixbuf.Pixbuf | None:
        return create_icon(size=size)

    def refresh_tooltip(self) -> None:
        status = self._status
        if self._desktop_actions is None:
            status = _("Show Desktop is unavailable in this session.")
        self.item.name = f"{self.name}\n{status}" if status else self.name

    def stop(self) -> None:
        self._cancel_pending()
        self._status = ""
        super().stop()

    def on_clicked(self) -> None:
        """Toggle show desktop through the selected backend service."""
        service = self._desktop_actions
        if service is None:
            self.present()
            return
        self._cancel_pending()
        result = service.show_desktop()
        if result is ActionResult.OK and service.pending:
            self._status = _("Waiting for Show Desktop…")
            self._pending_timer = GLib.timeout_add(200, self._check_completion)
            self.present()
            return
        if result is ActionResult.OK:
            result = service.last_result or result
        self._show_result(result)

    def _check_completion(self) -> bool:
        service = self._desktop_actions
        if service is not None and service.pending:
            return True
        self._pending_timer = 0
        self._show_result(service.last_result if service else None)
        return False

    def _cancel_pending(self) -> None:
        if self._pending_timer:
            GLib.source_remove(self._pending_timer)
            self._pending_timer = 0

    def _show_result(self, result: ActionResult | None) -> None:
        if result is ActionResult.UNSUPPORTED:
            self._status = _("Show Desktop is unavailable in this session.")
        elif result in (ActionResult.NOT_FOUND, ActionResult.FAILED):
            self._status = _("Could not toggle Show Desktop.")
        else:
            self._status = ""
        self.present()
