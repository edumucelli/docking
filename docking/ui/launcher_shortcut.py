"""Register and edit shortcuts for pinned dock items."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from docking.applets.identity import parse_applet_id
from docking.applets.separator import meta as separator
from docking.core.items import APP_KIND
from docking.core.launcher_shortcuts import (
    LauncherShortcut,
    shortcut_signature,
)
from docking.i18n import _
from docking.log import get_logger
from docking.platform.shortcuts import ShortcutController
from docking.search.services.global_shortcuts import (
    GlobalShortcutActivation,
    GlobalShortcutsState,
)
from docking.ui.shortcut_capture import (
    ShortcutCaptureButton,
    is_capturable_shortcut,
)

if TYPE_CHECKING:
    from docking.core.config import Config
    from docking.core.items import DockItem
    from docking.platform.model import DockModel
    from docking.search.services.platform import SearchIntegration

log = get_logger("launcher_shortcut")

_PENDING_STATES = {
    GlobalShortcutsState.STOPPED,
    GlobalShortcutsState.STARTING,
    GlobalShortcutsState.CREATING,
    GlobalShortcutsState.BINDING,
}


def can_assign_launcher_shortcut(item: DockItem) -> bool:
    return item.is_pinned and parse_applet_id(item.desktop_id) != separator.id


class _LauncherBinding(ShortcutController):
    def __init__(
        self,
        integration: SearchIntegration,
        assignment: LauncherShortcut,
        name: str,
        activate: Callable[[LauncherShortcut], None],
    ) -> None:
        self.assignment = assignment
        self.shortcut_id = f"launcher-{assignment.registration_id}"
        self.shortcut_description = _("Activate {item} from Docking").format(item=name)
        self._activate = activate
        self._init_shortcuts(integration, GLib.idle_add, GLib.source_remove)

    def _current_shortcut_preferences(self) -> tuple[bool, str]:
        return True, self.assignment.trigger

    def _on_global_shortcut(self, activation: GlobalShortcutActivation) -> None:
        if (
            self._started
            and not self._shortcut_suspended
            and self.shortcut_active
            and activation.shortcut_id == self.shortcut_id
        ):
            self._activate(self.assignment)

    def start(self, *, suspended: bool) -> None:
        self._started = True
        self._shortcut_suspended = suspended
        if not suspended:
            self._start_shortcut_services()

    def stop(self) -> None:
        self._started = False
        self._stop_shortcut_services()

    def status_text(self) -> str:
        status = self.shortcut_status
        if (
            not self.shortcut_active
            and status is not None
            and status.state
            in {GlobalShortcutsState.BOUND, GlobalShortcutsState.REASSIGNED}
        ):
            return _("The desktop has not assigned a shortcut.")
        return self.shortcut_status_text()


@dataclass
class _PendingAssignment:
    item: DockItem
    binding: _LauncherBinding
    finished: Callable[[str], None]
    source: int = 0


class LauncherShortcuts:
    def __init__(
        self,
        config: Config,
        model: DockModel,
        integration: SearchIntegration,
        activate: Callable[[DockItem], None],
    ) -> None:
        self._config = config
        self._model = model
        self._integration = integration
        self._activate_item = activate
        self._bindings: dict[str, _LauncherBinding] = {}
        self._started = False
        self._suspended = False
        self._pending: _PendingAssignment | None = None
        self._dialog: Gtk.Dialog | None = None
        self._refresh_dialog: Callable[[], None] | None = None

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._model.add_change_listener(self._sync)
        self._sync()

    def stop(self) -> None:
        if not self._started:
            return
        self._started = False
        self._model.remove_change_listener(self._sync)
        if self._dialog is not None:
            self._dialog.destroy()
        self.cancel_assignment()
        for binding in self._bindings.values():
            binding.stop()
        self._bindings.clear()

    def suspend_shortcuts(self) -> None:
        if not self._suspended:
            self._suspended = True
            for binding in self._bindings.values():
                binding.suspend_shortcuts()

    def resume_shortcuts(self) -> None:
        if self._suspended:
            self._suspended = False
            if self._started:
                for binding in self._bindings.values():
                    binding.resume_shortcuts()

    def _sync(self) -> None:
        saved = self._config.launcher_shortcuts
        if self._pending is not None and not self._is_pinned(self._pending.item):
            pending = self._pending
            self.cancel_assignment()
            pending.finished(_("This item is no longer pinned."))
        for item_id, binding in tuple(self._bindings.items()):
            if binding.assignment != saved.get(item_id):
                del self._bindings[item_id]
                binding.stop()
        for item_id, assignment in saved.items():
            if (
                item_id in self._bindings
                or parse_applet_id(item_id) == separator.id
                or not is_capturable_shortcut(assignment.trigger)
            ):
                continue
            item = self._model.find_by_desktop_id(item_id)
            name = item_id
            if item is not None and (
                item.kind != APP_KIND or item.application_info is not None
            ):
                name = item.name or item_id
            binding = self._new_binding(item_id, name, assignment)
            self._bindings[item_id] = binding
            binding.start(suspended=self._suspended)

    def _new_binding(
        self, item_id: str, name: str, assignment: LauncherShortcut
    ) -> _LauncherBinding:
        binding = _LauncherBinding(
            self._integration,
            assignment,
            name,
            lambda activated: self._activate(item_id, activated),
        )
        binding.add_shortcut_status_listener(lambda: self._status_changed(binding))
        return binding

    def _is_pinned(self, item: DockItem) -> bool:
        return can_assign_launcher_shortcut(item) and any(
            live is item for live in self._model.pinned_items
        )

    def _activate(self, item_id: str, assignment: LauncherShortcut) -> None:
        if (
            self._started
            and not self._suspended
            and self._config.launcher_shortcuts.get(item_id) == assignment
        ):
            item = self._model.find_by_desktop_id(item_id)
            if item is not None and self._is_pinned(item):
                try:
                    self._activate_item(item)
                except Exception:
                    log.exception("Could not activate pinned item %s", item_id)

    def _status_changed(self, binding: _LauncherBinding) -> None:
        pending = self._pending
        status = binding.shortcut_status
        if (
            pending is not None
            and pending.binding is binding
            and not pending.source
            and status is not None
            and status.state not in _PENDING_STATES
        ):
            # Finish after the portal publishes the whole batch of statuses.
            pending.source = GLib.idle_add(self._finish_assignment, pending)
        if self._refresh_dialog is not None:
            self._refresh_dialog()

    def begin_assignment(
        self, item: DockItem, trigger: str, finished: Callable[[str], None]
    ) -> str | None:
        if self._pending is not None:
            return _("Registering shortcut…")
        if not self._started or not self._is_pinned(item):
            return _("This item is no longer pinned.")
        if not is_capturable_shortcut(trigger):
            return _("Choose a valid shortcut.")
        signature = shortcut_signature(trigger)
        others = (
            assignment.trigger
            for item_id, assignment in self._config.launcher_shortcuts.items()
            if item_id != item.desktop_id
        )
        if any(
            signature == shortcut_signature(other)
            for other in (
                self._config.global_search_shortcut,
                self._config.dock_shortcut,
                *others,
            )
        ):
            return _("Shortcut already in use")

        binding = self._new_binding(
            item.desktop_id, item.name, LauncherShortcut.create(trigger)
        )
        self._pending = _PendingAssignment(item, binding, finished)
        binding.start(suspended=False)
        return None

    def _finish_assignment(self, pending: _PendingAssignment) -> bool:
        pending.source = 0
        if pending is not self._pending:
            return False
        status = pending.binding.shortcut_status
        if status is None or status.state in _PENDING_STATES:
            return False
        if not self._is_pinned(pending.item):
            error = _("This item is no longer pinned.")
        elif not pending.binding.shortcut_active:
            error = pending.binding.status_text()
        else:
            error = self._save(pending.item.desktop_id, pending.binding.assignment)
        self._pending = None
        if error:
            pending.binding.stop()
        else:
            item_id = pending.item.desktop_id
            previous = self._bindings.get(item_id)
            self._bindings[item_id] = pending.binding
            if previous is not None:
                previous.stop()
        pending.finished(error)
        return False

    def cancel_assignment(self) -> None:
        pending, self._pending = self._pending, None
        if pending is not None:
            if pending.source:
                GLib.source_remove(pending.source)
            pending.binding.stop()

    def _save(self, item_id: str, assignment: LauncherShortcut | None) -> str:
        assignments = self._config.launcher_shortcuts.copy()
        if assignment is None:
            assignments.pop(item_id, None)
        else:
            assignments[item_id] = assignment
        try:
            self._config.save_replacement(
                replace(self._config, launcher_shortcuts=assignments)
            )
        except (OSError, ValueError) as exc:
            log.warning("Could not save launcher shortcut: %s", exc)
            return _("Could not save the shortcut.")
        return ""

    def edit(
        self,
        parent: Gtk.Window,
        item: DockItem,
        *,
        suspend: Callable[[], None],
        resume: Callable[[], None],
    ) -> None:
        if not self._is_pinned(item):
            return
        if self._dialog is not None:
            self._dialog.present()
            return

        dialog = Gtk.Dialog(
            title=_("Keyboard Shortcut"),
            transient_for=parent,
            modal=True,
            destroy_with_parent=True,
        )
        self._dialog = dialog
        dialog.add_button(_("Cancel"), Gtk.ResponseType.CANCEL)
        dialog.add_button(_("Clear"), Gtk.ResponseType.REJECT)
        dialog.add_button(_("Apply"), Gtk.ResponseType.APPLY)
        content = dialog.get_content_area()
        content.set_border_width(12)
        content.set_spacing(8)
        name = Gtk.Label(label=item.name, xalign=0)
        name.set_line_wrap(True)
        content.pack_start(name, False, False, 0)
        capture = ShortcutCaptureButton(accessible_name=_("Keyboard Shortcut"))
        content.pack_start(capture, False, False, 0)
        status = Gtk.Label(xalign=0)
        status.set_line_wrap(True)
        content.pack_start(status, False, False, 0)
        item_id = item.desktop_id
        saved = self._config.launcher_shortcuts.get(item_id)
        capture.set_shortcut(saved.trigger if saved is not None else "")
        error = ""

        def refresh() -> None:
            if self._dialog is not dialog:
                return
            assignment = self._config.launcher_shortcuts.get(item_id)
            binding = self._bindings.get(item_id)
            pending = self._pending is not None
            editing = self._is_pinned(item) and not pending
            capture.set_sensitive(editing)
            dialog.set_response_sensitive(
                Gtk.ResponseType.APPLY,
                editing
                and not capture.capturing
                and bool(capture.get_shortcut())
                and (
                    assignment is None
                    or assignment.trigger != capture.get_shortcut()
                    or binding is None
                    or not binding.shortcut_active
                ),
            )
            dialog.set_response_sensitive(
                Gtk.ResponseType.REJECT, editing and assignment is not None
            )
            message = error
            if not message:
                if pending:
                    message = _("Registering shortcut…")
                elif binding is not None:
                    message = binding.status_text()
                elif assignment is not None and not is_capturable_shortcut(
                    assignment.trigger
                ):
                    message = _("Choose a valid shortcut.")
            status.set_text(message)

        def finished(message: str) -> None:
            nonlocal error
            error = message
            if not message:
                assignment = self._config.launcher_shortcuts.get(item_id)
                capture.set_shortcut(assignment.trigger if assignment else "")
            refresh()

        def on_response(_dialog: Gtk.Dialog, response: int) -> None:
            nonlocal error
            if response == Gtk.ResponseType.APPLY:
                error = ""
                message = self.begin_assignment(item, capture.get_shortcut(), finished)
                if message is not None:
                    finished(message)
                refresh()
            elif response == Gtk.ResponseType.REJECT:
                if self._pending is not None or not self._is_pinned(item):
                    return
                error = self._save(item_id, None)
                if not error:
                    self._sync()
                finished(error)
            else:
                dialog.destroy()

        def capture_started(*_args: object) -> None:
            nonlocal error
            error = ""
            suspend()
            refresh()

        def capture_ended(*_args: object) -> None:
            resume()
            refresh()

        def on_destroy(_dialog: Gtk.Dialog) -> None:
            self._refresh_dialog = None
            self._dialog = None
            self.cancel_assignment()
            capture.cancel_capture()

        capture.connect("capture-started", capture_started)
        capture.connect("capture-ended", capture_ended)
        dialog.connect("response", on_response)
        dialog.connect("destroy", on_destroy)
        self._refresh_dialog = refresh
        refresh()
        dialog.show_all()
        dialog.present()
