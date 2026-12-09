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

"""USB Watch applet behavior and GTK wiring."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk

from docking.applets.base import Applet
from docking.applets.menu import disabled_menu_item, menu_sections
from docking.applets.usbwatch import meta
from docking.applets.usbwatch.render import create_usbwatch_icon
from docking.applets.usbwatch.state import (
    MountedUsbDevice,
    mounted_usb_devices,
    usbwatch_tooltip,
)
from docking.core.icons import IconSource
from docking.i18n import _
from docking.log import get_logger, with_context

if TYPE_CHECKING:
    from docking.core.config import Config

log = with_context(get_logger(name="usbwatch"), applet_id=meta.id)


class UsbWatchApplet(Applet):
    """Shows mounted removable USB devices and provides safe remove actions."""

    id = meta.id
    name = _("USB Watch")
    icon_name = "drive-removable-media-usb"
    icon_source_options = (IconSource.DOCKING, IconSource.SYSTEM)

    def __init__(self, icon_size: int, config: Config) -> None:
        self._monitor = Gio.VolumeMonitor.get()
        self._devices: list[MountedUsbDevice] = mounted_usb_devices(self._monitor)
        self._handler_ids: list[int] = []
        self._removal: Gio.Cancellable | None = None
        self._removal_status = ""
        super().__init__(icon_size=icon_size, config=config)
        self.present()

    def create_docking_icon(self, size: int):
        return create_usbwatch_icon(size=size, device_count=len(self._devices))

    def system_icon_name(self) -> str:
        if self._devices:
            return "drive-removable-media-usb"
        return "drive-removable-media"

    def refresh_tooltip(self) -> None:
        self.item.name = usbwatch_tooltip(self._devices)
        if self._removal_status:
            self.item.name += "\n" + self._removal_status

    def get_menu_items(self) -> list[Gtk.MenuItem]:
        if not self._devices:
            return [
                disabled_menu_item(self._removal_status or _("No mounted USB devices"))
            ]

        status = (
            [disabled_menu_item(self._removal_status)] if self._removal_status else []
        )
        manage: list[Gtk.MenuItem] = []
        for device in self._devices:
            status.append(disabled_menu_item(device.name))
            if device.mount_path:
                status.append(disabled_menu_item(device.mount_path))
            remove_item = Gtk.MenuItem(
                label=_("Safely Remove {name}").format(name=device.name)
            )
            remove_item.set_sensitive(
                self._removal is None and (device.can_unmount or device.can_eject)
            )
            remove_item.connect(
                "activate",
                lambda _widget, d=device: self._safe_remove(device=d),
            )
            manage.append(remove_item)
        return menu_sections(status=status, manage=manage)

    def start(self, notify: Callable[[], None]) -> None:
        """Monitor mount/device changes."""
        super().start(notify=notify)
        for signal_name in (
            "mount-added",
            "mount-changed",
            "mount-removed",
            "volume-added",
            "volume-changed",
            "volume-removed",
            "drive-changed",
            "drive-connected",
            "drive-disconnected",
        ):
            self._handler_ids.append(
                self._monitor.connect(signal_name, self._on_changed)
            )

    def stop(self) -> None:
        """Disconnect volume monitor handlers."""
        if self._removal is not None:
            removal, self._removal = self._removal, None
            removal.cancel()
        self._removal_status = ""
        for handler_id in self._handler_ids:
            self._monitor.disconnect(handler_id)
        self._handler_ids = []
        super().stop()

    def _on_changed(self, *_args: object) -> None:
        self._refresh_devices()

    def _refresh_devices(self) -> None:
        self._devices = mounted_usb_devices(self._monitor)
        self.present()

    def _safe_remove(self, *, device: MountedUsbDevice) -> None:
        if self._removal is not None:
            return
        self._removal = removal = Gio.Cancellable()
        self._removal_status = _("Removing {name}…").format(name=device.name)
        self.present()
        operation = Gtk.MountOperation()
        target = (device, removal)
        if device.can_unmount:
            device.mount.unmount_with_operation(
                Gio.MountUnmountFlags.NONE,
                operation,
                removal,
                self._on_unmount_finished,
                target,
            )
            return
        if not self._eject_device(target, operation):
            self._finish_removal(
                _("Eject is unavailable for {name}.").format(name=device.name)
            )

    def _on_unmount_finished(
        self,
        mount: Gio.Mount,
        result: Gio.AsyncResult,
        target: tuple[MountedUsbDevice, Gio.Cancellable],
    ) -> None:
        device, removal = target
        try:
            success = mount.unmount_with_operation_finish(result)
        except GLib.Error as exc:
            self._removal_failed(target, exc)
            return
        if removal is not self._removal:
            return
        if not success:
            self._removal_failed(target)
        elif not device.can_eject or not self._eject_device(
            target, Gtk.MountOperation()
        ):
            self._finish_removal(_("Unmounted {name}").format(name=device.name))

    def _eject_device(
        self,
        target: tuple[MountedUsbDevice, Gio.Cancellable],
        operation: Gtk.MountOperation,
    ) -> bool:
        device, removal = target
        ejector = device.mount if device.mount.can_eject() else device.drive
        if not ejector.can_eject():
            return False
        ejector.eject_with_operation(
            Gio.MountUnmountFlags.NONE,
            operation,
            removal,
            self._on_eject_finished,
            target,
        )
        return True

    def _on_eject_finished(
        self,
        ejector: Gio.Mount | Gio.Drive,
        result: Gio.AsyncResult,
        target: tuple[MountedUsbDevice, Gio.Cancellable],
    ) -> None:
        device, removal = target
        try:
            success = ejector.eject_with_operation_finish(result)
        except GLib.Error as exc:
            self._removal_failed(target, exc)
            return
        if removal is not self._removal:
            return
        if success:
            self._finish_removal(_("Ejected {name}").format(name=device.name))
        else:
            self._removal_failed(target)

    def _removal_failed(
        self,
        target: tuple[MountedUsbDevice, Gio.Cancellable],
        error: GLib.Error | None = None,
    ) -> None:
        device, removal = target
        if removal is not self._removal:
            return
        log.bind(action="remove", device=device.name).warning(
            "Failed to remove %s: %s", device.name, error
        )
        message = _("Could not safely remove {name}").format(name=device.name)
        if error is not None:
            message += "\n" + str(error)
        self._finish_removal(message)

    def _finish_removal(self, message: str) -> None:
        self._removal = None
        self._removal_status = message
        self._refresh_devices()
