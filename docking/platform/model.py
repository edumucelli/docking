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

"""Canonical dock state: visible item order, persistence, and applet ownership.

Why this module exists

The dock has many consumers of item state:

- the renderer needs a stable ordered list of visible items,
- hover/menu/dnd need consistent item identity,
- window tracking needs somewhere to publish running/active/urgent status,
- applets need lifecycle ownership,
- configuration needs pinned order persisted back to disk.

If each of those subsystems mutated its own partial state, the dock would drift.
The renderer might still think an applet exists after it was removed, or window
tracking might mark an app active without the pinned order reflecting the same
item set.

This module is the source of truth that prevents that.

What the model owns

The model owns "what items exist in the dock" and "in what order they appear".
It combines two logical populations:

1. pinned items
   Persistent entries loaded from config:
   - applications
   - applets
   - files/folders
   - separators

2. transient items
   Non-pinned running applications that should appear only while active.

Visual order is:

    visible_items = pinned_items + transient_items

That rule is simple, but it is the basis for almost every dock interaction.

ASCII view:

    pinned:    [ Files ][ Firefox ][ Clock ][ Separator ]
    transient: [ Slack ][ Discord ]

    visible:   [ Files ][ Firefox ][ Clock ][ Separator ][ Slack ][ Discord ]

Pinned order is user-owned and persisted. Transient order is runtime-owned and
disappears when the underlying windows are gone.

Uniform item identity

Every visible entry is represented as a `DockItem` with a stable `desktop_id`.
That identity model unifies several different kinds of entries:

- application launcher:
  `firefox.desktop`

- applet:
  `applet://clock`

- multi-instance applet/separator:
  `applet://separator#2`

- file/folder:
  stable file URI in the pinned entry target

The important point is not the exact string format. The important point is that
all UI layers can talk about "the same item" through one stable identity key.

What this module does not own

DockModel does not resolve desktop files or icons itself. It relies on:

- Launcher
  desktop metadata, icon loading, file target resolution

- WindowTracker
  aggregation of real runtime windows into running/active/urgent state

- UI layer
  drawing, hover, menus, drag/drop, popup behavior

The model applies and preserves state; it does not interpret window manager or
GTK behavior directly.

Applet ownership

Applets are more than rows in a list. They are live objects with lifecycle:

- create applet instance from registry,
- own the applet object while its DockItem exists,
- start it with dock notify callbacks,
- stop and remove it when the model removes that entry,
- keep item registry and applet registry in sync.

That is why applet ownership belongs in the model instead of being spread across
menus, config, and UI code.

Persistence responsibilities

The model is also the place where user intent becomes persisted order:

    menu / dnd / user action
      |
      +--> mutate pinned_items
      |
      +--> rebuild persisted PinnedEntry list
      |
      +--> config.save()

Keeping that flow in one place ensures the dock that the user sees is the dock
that will return next launch.

Core invariants

After every mutation, these must remain true:

1. `visible_items()` is safe to render immediately.
2. Pinned order matches persisted config order.
3. Applet registry and DockItem list agree on which applets exist.
4. Running/active/urgent fields on items are coherent with the latest
   WindowTracker aggregate.
5. Stable identifiers continue to point to the same conceptual item.

If these invariants hold, the rest of the dock can remain much simpler.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

import gi

import docking.applets as applets
from docking.applets.base import (
    Applet,
    ApplicationServicesApplet,
    PlatformServicesApplet,
    TargetServicesApplet,
)
from docking.applets.identity import (
    applet_desktop_id,
    applet_id_from,
    is_applet_desktop_id,
    next_applet_instance_id,
    parse_applet_id,
)
from docking.applets.platform import AppletPlatformServices
from docking.applets.separator import meta as _separator_meta
from docking.applets.services import AppletServices
from docking.core.config import PinnedEntry, normalize_pinned_entries
from docking.core.items import (
    APP_KIND,
    APPLET_KIND,
    FILE_KIND,
    FOLDER_KIND,
    DockItem,
    ItemKind,
    pinned_section,
)
from docking.core.math import clamp
from docking.i18n import _
from docking.log import get_logger, with_context
from docking.platform import icon_overrides
from docking.platform.applications.projections import dock_icon_name
from docking.platform.applications.recents import (
    RecentApplications,
)
from docking.platform.applications.running import RunningAppInfo
from docking.platform.applications.types import (
    ApplicationInfo,
    ApplicationOrigin,
)
from docking.platform.icons import fallback_file_icon_name

gi.require_version("Gtk", "3.0")
from gi.repository import GLib

if TYPE_CHECKING:
    from docking.core.config import Config
    from docking.platform.applications.launcher import ApplicationLauncher
    from docking.platform.applications.registry import ApplicationRegistry
    from docking.platform.icons import IconLoader
    from docking.platform.targets import FileTargetInfo, TargetService

log = with_context(get_logger(name="model"))

ITEM_ANIMATION_DURATION_MS = 140
_ITEM_ANIMATION_DURATION_US = ITEM_ANIMATION_DURATION_MS * 1000


class LayoutConflictError(Exception):
    """The saved pins or anchoring changed since the draft was opened."""


@dataclass(frozen=True)
class _PinOrderPreview:
    original: tuple[PinnedEntry, ...]
    anchors: tuple[bool, bool]
    positions: dict[tuple[ItemKind, str], int]


@dataclass(frozen=True)
class _DragReorder:
    original: tuple[PinnedEntry, ...]
    anchors: tuple[bool, bool]
    order: list[DockItem]


@dataclass(frozen=True)
class AnimationTickResult:
    """Item animation mutations made by one UI frame."""

    changed: bool
    active: bool


@dataclass(frozen=True)
class LauncherEntryState:
    """Normalized Unity LauncherEntry overlay state for one sender."""

    sender_name: str
    desktop_id: str | None
    badge_count: int = 0
    badge_visible: bool = False
    progress: float = 0.0
    progress_visible: bool = False
    urgent: bool = False

    @property
    def shows_overlay(self) -> bool:
        return (
            self.urgent
            or self.progress_visible
            or (self.badge_visible and self.badge_count > 0)
        )


@dataclass(frozen=True)
class StatusNotifierOverlayState:
    """Badge state inferred from one StatusNotifier item."""

    source_id: str
    desktop_id: str
    badge_count: int = 0


def launcher_state_shows_effective_overlay(
    *,
    state: LauncherEntryState,
    config: Config,
) -> bool:
    """Whether publisher state should currently create a visible dock item."""
    return (
        state.urgent
        or (config.show_launcher_progress and state.progress_visible)
        or (
            config.show_launcher_badges
            and state.badge_visible
            and state.badge_count > 0
        )
    )


class DockModel:
    """Ordered collection of dock items, merging pinned and running apps."""

    def __init__(
        self,
        *,
        config: Config,
        applet_services: AppletServices,
        applet_platform: AppletPlatformServices,
        application_registry: ApplicationRegistry,
        application_launcher: ApplicationLauncher,
        icon_loader: IconLoader,
        target_service: TargetService,
        recent_applications: RecentApplications,
    ) -> None:
        self._config = config
        self._application_registry = application_registry
        self._application_launcher = application_launcher
        self._icon_loader = icon_loader
        self._target_service = target_service
        self._applet_platform = applet_platform
        self._applet_services = applet_services
        self.pinned_items: list[DockItem] = []
        self._transient: list[DockItem] = []
        self._applets: dict[str, Applet] = {}
        self._animating_out: list[DockItem] = []
        self._animation_last_update_us: dict[int, int] = {}
        self._change_listeners: list[Callable[[], None]] = []
        self._applet_change_listeners: list[Callable[[str], None]] = []
        self._launcher_entries: dict[str, LauncherEntryState] = {}
        self._launcher_item_by_sender: dict[str, str] = {}
        self._status_notifier_entries: dict[str, StatusNotifierOverlayState] = {}
        self._recent_apps: list[DockItem] = []
        self._recent_item_overrides: dict[str, DockItem] = {}
        self._pending_application_ids: set[str] = set()
        self._applying_layout = False
        self._pin_order_preview: _PinOrderPreview | None = None
        self._drag_reorder: _DragReorder | None = None
        self._initial_discovery_pending = application_registry.initial_discovery_pending
        raw_pinned = self._config.pinned
        if raw_pinned and not isinstance(raw_pinned[0], PinnedEntry):
            self._config.pinned = normalize_pinned_entries(list(raw_pinned))

        self._load_pinned()
        self._recent_applications = recent_applications
        self._recent_applications.load(pinned_ids=self._pinned_ids())
        self._materialize_recent_apps()

    @staticmethod
    def _apply_application_metadata(
        item: DockItem,
        application: ApplicationInfo,
    ) -> None:
        item.application_info = application
        item.name = application.name
        item.icon_name = dock_icon_name(application)
        item.wm_class = application.wm_class
        item.exec_line = application.exec_line

    def add_change_listener(self, callback: Callable[[], None]) -> None:
        """Register a callback fired whenever model-visible state changes.

        Callbacks fire in registration order.
        """
        if callback not in self._change_listeners:
            self._change_listeners.append(callback)

    def remove_change_listener(self, callback: Callable[[], None]) -> None:
        """Remove a previously registered change callback."""
        try:
            self._change_listeners.remove(callback)
        except ValueError as exc:
            log.debug("Tried to remove unknown change listener: %s", exc)

    def add_applet_change_listener(self, callback: Callable[[str], None]) -> None:
        """Register a callback receiving the applet whose presentation changed."""
        if callback not in self._applet_change_listeners:
            self._applet_change_listeners.append(callback)

    def remove_applet_change_listener(self, callback: Callable[[str], None]) -> None:
        """Remove a previously registered applet-change callback."""
        try:
            self._applet_change_listeners.remove(callback)
        except ValueError as exc:
            log.debug("Tried to remove unknown applet change listener: %s", exc)

    def _load_pinned(self) -> None:
        """Load pinned items from config and resolve their desktop info."""
        for entry in self._config.pinned:
            item = self._build_pinned_item(entry=entry)
            if item is not None:
                self.pinned_items.append(item)

    def _matches_saved_layout(
        self, pins: tuple[PinnedEntry, ...], anchors: tuple[bool, bool]
    ) -> bool:
        return (
            tuple(self._config.pinned) == pins
            and (
                self._config.anchor_files,
                self._config.anchor_applets,
            )
            == anchors
        )

    def preview_pinned_order(
        self,
        entries: list[PinnedEntry],
        *,
        expected_pins: tuple[PinnedEntry, ...],
        expected_anchors: tuple[bool, bool],
    ) -> None:
        """Show a draft's order using only items already present on the dock."""
        if not self._matches_saved_layout(expected_pins, expected_anchors):
            self.clear_pinned_order_preview()
            return
        original = [(entry.kind, entry.target) for entry in expected_pins]
        retained = set(original)
        order = [
            (entry.kind, entry.target)
            for entry in entries
            if (entry.kind, entry.target) in retained
        ]
        positions = {key: index for index, key in enumerate(order)}
        if order == [key for key in original if key in positions]:
            self.clear_pinned_order_preview()
            return
        preview = _PinOrderPreview(expected_pins, expected_anchors, positions)
        if preview != self._pin_order_preview:
            self._pin_order_preview = preview
            self.notify()

    def clear_pinned_order_preview(self) -> None:
        """Restore the saved order without saving or rebuilding live items."""
        if self._pin_order_preview is not None:
            self._pin_order_preview = None
            self.notify()

    def _previewed_pins(self) -> list[DockItem]:
        preview = self._pin_order_preview
        if preview is None or not self._matches_saved_layout(
            preview.original, preview.anchors
        ):
            return self.pinned_items
        positions = preview.positions
        retained = sorted(
            (
                item
                for item in self.pinned_items
                if (item.kind, item.desktop_id) in positions
            ),
            key=lambda item: positions[item.kind, item.desktop_id],
        )
        ordered = iter(retained)
        return [
            next(ordered) if (item.kind, item.desktop_id) in positions else item
            for item in self.pinned_items
        ]

    def apply_pinned_layout(
        self,
        entries: list[PinnedEntry],
        *,
        expected_pins: tuple[PinnedEntry, ...],
        expected_anchors: tuple[bool, bool],
    ) -> tuple[PinnedEntry, ...]:
        """Commit the saved order, then reconcile the live items in one batch."""
        if not self._matches_saved_layout(expected_pins, expected_anchors):
            raise LayoutConflictError
        if entries == self._config.pinned:
            return ()

        previous = {(entry.kind, entry.target) for entry in expected_pins}
        occupied = {
            entry.id for entry in entries if (entry.kind, entry.target) in previous
        }
        selected: set[tuple[ItemKind, str]] = set()
        prepared_files: dict[str, FileTargetInfo] = {}
        for entry in entries:
            identity = (entry.kind, entry.target)
            if identity in selected:
                raise ValueError(_("This item is already pinned."))
            selected.add(identity)
            if identity in previous:
                continue
            if entry.id in occupied:
                raise ValueError(_("This item is already pinned."))
            occupied.add(entry.id)
            if entry.kind == APP_KIND:
                app = self._application_registry.get(entry.target)
                if app is None or app.origin is ApplicationOrigin.RUNTIME:
                    raise ValueError(_("The selected application is unavailable."))
            elif entry.kind == APPLET_KIND:
                applet_id = parse_applet_id(entry.target)
                meta = applets.get_applet_catalog().get(applet_id or "")
                if meta is None or not meta.available_on_host:
                    raise ValueError(_("The selected applet is unavailable."))
            else:
                info = self._target_service.resolve_file(
                    target=entry.target, size=self._config.scaled_icon_size
                )
                if (
                    info is None
                    or info.target != entry.target
                    or info.is_dir != (entry.kind == FOLDER_KIND)
                ):
                    raise ValueError(_("The selected file or folder is unavailable."))
                prepared_files[entry.id] = info

        new_app_ids = {
            entry.id
            for entry in entries
            if entry.kind == APP_KIND and (entry.kind, entry.target) not in previous
        }
        self._config.save_replacement(
            replace(
                self._config,
                pinned=[replace(entry) for entry in entries],
                recent_apps=[
                    record
                    for record in self._config.recent_apps
                    if record.get("desktop_id") not in new_app_ids
                ],
            )
        )
        self._pin_order_preview = None
        self._applying_layout = True
        try:
            # Applet initialization may clean up old preferences. Keep the
            # backup of the previous layout until the next ordinary save.
            with self._config.memory_only():
                failed = self._reconcile_pinned_layout(
                    entries, selected, previous, prepared_files
                )
        finally:
            self._applying_layout = False
        self.notify()
        return failed

    def _reconcile_pinned_layout(
        self,
        entries: list[PinnedEntry],
        selected: set[tuple[ItemKind, str]],
        previous: set[tuple[ItemKind, str]],
        prepared_files: dict[str, FileTargetInfo],
    ) -> tuple[PinnedEntry, ...]:
        live: dict[tuple[str, str], DockItem] = {}
        for item in self.pinned_items:
            entry = self._entry_from_item(item)
            key = (entry.kind, entry.target)
            if key in selected:
                live[key] = item
                continue
            if entry.kind == APPLET_KIND:
                applet = self._applets.pop(entry.id)
                self._stop_applet(desktop_id=entry.id, applet=applet)
            item.is_pinned = False
            self._animation_last_update_us.pop(id(item), None)
            if entry.kind == APP_KIND and (
                item.is_running or self._is_launcher_only_transient(item)
            ):
                item.removal_index = -1
                self._transient.append(item)

        ordered: list[DockItem] = []
        failed: list[PinnedEntry] = []
        for entry in entries:
            key = (entry.kind, entry.target)
            if key in live:
                ordered.append(live[key])
                continue
            if key in previous:
                continue
            if entry.kind == APP_KIND:
                item = self.find_by_desktop_id(entry.id) or self._build_pinned_item(
                    entry
                )
                if item is not None:
                    self._promote_to_pinned(item)
            elif entry.kind == APPLET_KIND:
                item = self._build_pinned_item(entry)
                if item is not None and not self._activate_pinned_applet(entry.id):
                    item = None
            else:
                item = self._file_pinned_item(entry, prepared_files[entry.id])
            if item is None:
                failed.append(entry)
            else:
                ordered.append(item)

        self.pinned_items[:] = ordered
        self._pending_application_ids.intersection_update(self._pinned_ids())
        for item in list(self._animating_out):
            if (item.kind, self._entry_from_item(item).target) in selected:
                self._animating_out.remove(item)
                self._animation_last_update_us.pop(id(item), None)
        self._materialize_recent_apps()
        return tuple(failed)

    def append_imported_pins(self, entries: list[PinnedEntry]) -> list[PinnedEntry]:
        """Project newly saved pins and return entries that could not be loaded."""
        failed: list[PinnedEntry] = []
        for entry in entries:
            item = self.find_by_desktop_id(entry.id)
            if item is None:
                item = self._build_pinned_item(entry)
            if item is None:
                failed.append(entry)
                continue
            if entry.kind == APP_KIND:
                self._promote_to_pinned(item)
                continue
            self.pinned_items.append(item)
            if entry.kind == APPLET_KIND and not self._activate_pinned_applet(entry.id):
                self.pinned_items.remove(item)
                failed.append(entry)
        if entries:
            self._materialize_recent_apps()
            self.notify()
        return failed

    def refresh_applications(self) -> None:
        """Reconcile configured pins and metadata after registry publication."""
        pending = self._application_registry.initial_discovery_pending
        previous = {item.desktop_id: item for item in self.pinned_items}
        ordered: list[DockItem] = []
        changed = False
        for entry in self._config.pinned:
            item = previous.get(entry.id)
            if entry.kind == APP_KIND:
                application = self._application_registry.get(entry.target)
                if (
                    item is not None
                    and item.application_info is None
                    and entry.id in self._pending_application_ids
                    and application is None
                    and not pending
                ):
                    item.is_pinned = False
                    item.name = entry.target
                    if item.is_running or self._is_launcher_only_transient(item):
                        self._transient.append(item)
                    changed = True
                    continue
                if item is None:
                    if application is None and not pending:
                        continue
                    item = self.find_by_desktop_id(entry.id)
                    if item is None:
                        item = self._build_pinned_item(entry)
                    if item is not None:
                        self._promote_to_pinned(item)
                        changed = True
            if item is not None:
                ordered.append(item)
        self.pinned_items[:] = ordered
        self._pending_application_ids.intersection_update(self._pinned_ids())
        if self._initial_discovery_pending and not pending:
            before_recent = self._recent_applications.snapshot()
            self._recent_applications.load(pinned_ids=self._pinned_ids())
            changed = changed or before_recent != self._recent_applications.snapshot()
        self._initial_discovery_pending = pending
        for item in self.pinned_items + self._recent_apps + self._transient:
            if item.kind != APP_KIND:
                continue
            application = self._application_registry.get(item.target or item.desktop_id)
            if application is None:
                continue
            self._pending_application_ids.discard(item.desktop_id)
            if item.application_info != application:
                self._apply_application_metadata(item, application)
                if application.origin is not ApplicationOrigin.RUNTIME:
                    item.runtime_executable = ""
                item.icon = self._icon_loader.load_desktop_icon(
                    info=application,
                    size=self._config.scaled_icon_size,
                )
                self._apply_icon_override(item)
                changed = True
        if changed:
            self._materialize_recent_apps()
            self.notify()

    def rebuild_recent_apps(self) -> None:
        """Apply recent-app policy and rebuild its dock-item projection."""
        self._recent_applications.reload_policy(pinned_ids=self._pinned_ids())
        self._materialize_recent_apps()
        self.notify()

    def _pinned_ids(self) -> set[str]:
        return {item.desktop_id for item in self.pinned_items}

    def _materialize_recent_apps(self) -> None:
        """Project service records into model-owned DockItems."""
        existing = {item.desktop_id: item for item in self._recent_apps}
        recent_apps: list[DockItem] = []
        for record in self._recent_applications.snapshot():
            item = self._recent_item_overrides.get(record.desktop_id)
            should_set_last_closed = item is not None
            if item is None:
                item = existing.get(record.desktop_id)
            if item is None:
                item = self._make_app_item(
                    desktop_id=record.desktop_id,
                    is_pinned=False,
                    running_info=None,
                )
                should_set_last_closed = True
            item.is_pinned = False
            item.is_running = False
            item.is_active = False
            item.instance_count = 0
            item.is_recent = True
            if (
                item.application_info is None
                and self._application_registry.initial_discovery_pending
            ):
                item.name = _("Loading...")
            if should_set_last_closed:
                item.last_closed = float(record.last_closed)
            recent_apps.append(item)

        retained = {id(item) for item in recent_apps}
        for item in self._recent_apps:
            if id(item) not in retained:
                item.is_recent = False
        self._recent_apps = recent_apps

    def _build_pinned_item(self, entry: PinnedEntry) -> DockItem | None:
        icon_size = self._config.scaled_icon_size
        if entry.kind == APPLET_KIND:
            did = applet_id_from(desktop_id=entry.target)
            cls = applets.load_applet_class(did)
            if cls:
                try:
                    applet = self._instantiate_applet(cls=cls, icon_size=icon_size)
                    applet.item.desktop_id = entry.id
                    applet.item.kind = APPLET_KIND
                    applet.item.target = entry.target
                    applet.item.prefs_key = entry.target
                    applet.apply_prefs()
                    self._applets[entry.id] = applet
                    log.bind(applet_id=str(did), action="load_applet").info(
                        "Loaded applet %s", did
                    )
                    return applet.item
                except Exception:
                    log.bind(applet_id=str(did), action="load_applet").exception(
                        f"Failed to create applet {did}"
                    )
            else:
                log.bind(applet_id=str(did), action="load_applet").warning(
                    f"Unknown applet id: {did}"
                )
            return None

        if entry.kind == APP_KIND:
            application = self._application_registry.get(entry.target)
            if (
                application is None
                and not self._application_registry.initial_discovery_pending
            ):
                return None
            item = self._make_app_item(
                desktop_id=entry.target,
                is_pinned=True,
                running_info=None,
            )
            if application is None:
                self._pending_application_ids.add(entry.id)
                item.name = _("Loading...")
            return item

        info = self._target_service.resolve_file(
            target=entry.target,
            size=icon_size,
        )
        return self._file_pinned_item(entry, info)

    def _file_pinned_item(
        self, entry: PinnedEntry, info: FileTargetInfo | None
    ) -> DockItem:
        if info is None:
            icon_name = fallback_file_icon_name(is_dir=entry.kind == FOLDER_KIND)
            item = DockItem(
                desktop_id=entry.id,
                kind=entry.kind,
                target=entry.target,
                name=entry.target,
                icon_name=icon_name,
                is_pinned=True,
                icon=self._icon_loader.load_icon(
                    icon_name=icon_name,
                    size=self._config.scaled_icon_size,
                ),
                prefs_key=entry.target,
            )
            return self._apply_icon_override(item=item)
        item = DockItem(
            desktop_id=entry.id,
            kind=entry.kind,
            target=entry.target,
            name=info.name,
            icon_name=info.icon_name,
            is_pinned=True,
            icon=info.icon,
            prefs_key=entry.target,
        )
        return self._apply_icon_override(item=item)

    def _make_app_item(
        self, *, desktop_id: str, is_pinned: bool, running_info: RunningAppInfo | None
    ) -> DockItem:
        runtime = running_info.runtime_app if running_info is not None else None
        application = runtime or self._application_registry.get(desktop_id)
        icon_size = self._config.scaled_icon_size
        icon = (
            self._icon_loader.load_desktop_icon(info=application, size=icon_size)
            if application is not None
            else self._icon_loader.load_icon(
                icon_name="application-x-executable",
                size=icon_size,
            )
        )
        runtime_executable = (
            str(application.executable_path)
            if application is not None
            and application.origin is ApplicationOrigin.RUNTIME
            and application.executable_path is not None
            else ""
        )
        item = DockItem(
            desktop_id=desktop_id,
            kind=APP_KIND,
            target=desktop_id,
            name=application.name if application is not None else desktop_id,
            icon_name=(
                dock_icon_name(application)
                if application is not None
                else "application-x-executable"
            ),
            wm_class=application.wm_class if application is not None else "",
            exec_line=application.exec_line if application is not None else "",
            runtime_executable=runtime_executable,
            application_info=application,
            is_pinned=is_pinned,
            is_running=running_info is not None,
            is_active=running_info.active if running_info is not None else False,
            instance_count=running_info.count if running_info is not None else 0,
            icon=icon,
        )
        item.window_urgent = running_info.urgent if running_info is not None else False
        self._recompute_urgent(item=item)
        return self._apply_icon_override(item=item)

    def _default_icon_for_item(self, item: DockItem) -> None:
        """Reload an item's default icon fields without replacing the item."""
        icon_size = self._config.scaled_icon_size
        if item.kind == APP_KIND:
            current_application = item.application_info
            application = (
                current_application
                if current_application is not None
                and current_application.origin is ApplicationOrigin.GENERATED
                else (
                    self._application_registry.get(item.target or item.desktop_id)
                    or current_application
                )
            )
            if application is None:
                item.icon_name = item.icon_name or "application-x-executable"
                item.icon = self._icon_loader.load_icon(
                    icon_name=item.icon_name,
                    size=icon_size,
                )
                return
            self._apply_application_metadata(item, application)
            item.icon = self._icon_loader.load_desktop_icon(
                info=application,
                size=icon_size,
            )
            return

        if item.kind in {FILE_KIND, FOLDER_KIND}:
            info = self._target_service.resolve_file(
                target=item.target,
                size=icon_size,
            )
            if info is None:
                item.icon_name = fallback_file_icon_name(
                    is_dir=item.kind == FOLDER_KIND,
                )
                item.icon = self._icon_loader.load_icon(
                    icon_name=item.icon_name,
                    size=icon_size,
                )
                return
            item.target = info.target
            item.name = info.name
            item.icon_name = info.icon_name
            item.icon = info.icon

    def _apply_icon_override(self, item: DockItem) -> DockItem:
        """Apply a persisted custom icon to a normal dock item when available."""
        if item.kind not in {APP_KIND, FILE_KIND, FOLDER_KIND}:
            return item
        path = icon_overrides.custom_icon_path(config=self._config, item=item)
        if path is None:
            return item
        icon = self._icon_loader.load_icon_file(
            path=path,
            size=self._config.scaled_icon_size,
        )
        if icon is not None:
            item.icon = icon
            item.icon_name = path.name
        return item

    def _clear_launcher_state(self, item: DockItem) -> None:
        item.launcher_entry_badge_count = 0
        item.launcher_entry_badge_visible = False
        item.progress = 0.0
        item.progress_visible = False
        item.launcher_entry_urgent = False
        self._recompute_badge(item=item)

    def _apply_launcher_state(
        self, *, item: DockItem, state: LauncherEntryState
    ) -> None:
        item.launcher_entry_badge_count = state.badge_count
        item.launcher_entry_badge_visible = state.badge_visible
        item.progress = clamp(state.progress, 0.0, 1.0)
        item.progress_visible = (
            self._config.show_launcher_progress and state.progress_visible
        )
        item.launcher_entry_urgent = state.urgent
        self._recompute_badge(item=item)
        self._recompute_urgent(item=item)

    def _recompute_badge(self, *, item: DockItem) -> None:
        item.badge_count = max(
            0,
            item.launcher_entry_badge_count if item.launcher_entry_badge_visible else 0,
            item.status_notifier_badge_count
            if item.status_notifier_badge_visible
            else 0,
        )
        item.badge_visible = self._config.show_launcher_badges and item.badge_count > 0

    def _recompute_urgent(self, *, item: DockItem) -> None:
        effective = (
            item.window_urgent
            or item.launcher_entry_urgent
            or item.status_notifier_urgent
        )
        if effective and not item.is_urgent:
            item.last_urgent = GLib.get_monotonic_time()
        item.is_urgent = effective

    def _find_launcher_target(
        self, *, sender_name: str, desktop_id: str | None
    ) -> DockItem | None:
        if desktop_id:
            item = self.find_by_desktop_id(desktop_id=desktop_id)
            if item is not None:
                return item
        previous_desktop_id = self._launcher_item_by_sender.get(sender_name)
        if previous_desktop_id:
            return self.find_by_desktop_id(desktop_id=previous_desktop_id)
        return None

    @staticmethod
    def _is_launcher_only_transient(item: DockItem) -> bool:
        return (
            item.kind == APP_KIND
            and not item.is_pinned
            and not item.is_running
            and (
                item.launcher_entry_urgent
                or item.progress_visible
                or (item.badge_visible and item.badge_count > 0)
            )
        )

    def _drop_transient(self, *, item: DockItem) -> None:
        if item in self._transient:
            self._transient.remove(item)

    def apply_launcher_entry(
        self,
        *,
        state: LauncherEntryState,
        create_transient: bool,
    ) -> bool:
        """Apply LauncherEntry state to a visible item or create a transient one."""
        sender_name = state.sender_name
        self._launcher_entries.pop(sender_name, None)
        self._launcher_entries[sender_name] = state
        item = self._find_launcher_target(
            sender_name=sender_name,
            desktop_id=state.desktop_id,
        )
        if (
            item is None
            and create_transient
            and state.desktop_id
            and launcher_state_shows_effective_overlay(
                state=state,
                config=self._config,
            )
        ):
            item = self.find_by_desktop_id(desktop_id=state.desktop_id)
            if item is None:
                application = self._application_registry.get(state.desktop_id)
                if application is not None:
                    item = self._make_app_item(
                        desktop_id=state.desktop_id,
                        is_pinned=False,
                        running_info=None,
                    )
                    self._transient.append(item)
        if item is None:
            return False

        self._launcher_item_by_sender[sender_name] = item.desktop_id
        self._apply_launcher_state(item=item, state=state)
        if (
            item in self._transient
            and not item.is_running
            and not launcher_state_shows_effective_overlay(
                state=state,
                config=self._config,
            )
        ):
            self._drop_transient(item=item)
        self.notify()
        return True

    def refresh_launcher_overlay_visibility(self) -> None:
        """Reapply cached publisher state after an overlay preference changes.

        LauncherEntry state is retained even while hidden so re-enabling a
        preference restores an active overlay without waiting for another
        D-Bus signal. Rebuilding launcher-only transients here also prevents
        hidden badge/progress state from leaving unexplained icons in the dock.
        """
        existing_transient = {
            item.desktop_id: item for item in self._transient if item.kind == APP_KIND
        }
        self._transient = [item for item in self._transient if item.is_running]

        stable_items = self.pinned_items + self._recent_apps + self._transient
        items_by_desktop_id = {
            item.desktop_id: item for item in stable_items if item.kind == APP_KIND
        }
        for item in items_by_desktop_id.values():
            self._clear_launcher_state(item)
            self._recompute_urgent(item=item)

        for sender_name, state in self._launcher_entries.items():
            desktop_id = state.desktop_id or self._launcher_item_by_sender.get(
                sender_name
            )
            item = items_by_desktop_id.get(desktop_id) if desktop_id else None
            if (
                item is None
                and desktop_id
                and launcher_state_shows_effective_overlay(
                    state=state,
                    config=self._config,
                )
            ):
                item = existing_transient.get(desktop_id)
                if item is None:
                    application = self._application_registry.get(desktop_id)
                    if application is not None:
                        item = self._make_app_item(
                            desktop_id=desktop_id,
                            is_pinned=False,
                            running_info=None,
                        )
                if item is not None:
                    item.is_pinned = False
                    item.is_running = False
                    item.is_active = False
                    item.instance_count = 0
                    item.window_urgent = False
                    self._transient.append(item)
                    items_by_desktop_id[desktop_id] = item

            if item is None:
                if desktop_id is None:
                    self._launcher_item_by_sender.pop(sender_name, None)
                continue
            self._launcher_item_by_sender[sender_name] = item.desktop_id
            self._apply_launcher_state(item=item, state=state)

        self.notify()

    def remove_launcher_entry(self, *, sender_name: str) -> None:
        """Clear LauncherEntry state for a vanished sender."""
        state = self._launcher_entries.pop(sender_name, None)
        desktop_id = self._launcher_item_by_sender.pop(sender_name, None)
        if desktop_id is None and state is not None:
            desktop_id = state.desktop_id
        if not desktop_id:
            return

        item = self.find_by_desktop_id(desktop_id=desktop_id)
        if item is None:
            return

        replacement = next(
            (
                other_state
                for other_sender, other_state in self._launcher_entries.items()
                if self._launcher_item_by_sender.get(other_sender) == desktop_id
            ),
            None,
        )
        if replacement is not None:
            self._apply_launcher_state(item=item, state=replacement)
        else:
            self._clear_launcher_state(item)
            self._recompute_urgent(item=item)
            if item in self._transient and not item.is_running:
                self._drop_transient(item=item)
        self.notify()

    def apply_status_notifier_overlay(
        self,
        *,
        source_id: str,
        desktop_id: str,
        badge_count: int,
    ) -> bool:
        """Apply one tray-derived badge without overwriting Unity state."""
        if not source_id or not desktop_id:
            return False
        previous_count = self._status_notifier_count(desktop_id=desktop_id)
        previous = self._status_notifier_entries.get(source_id)
        normalized = StatusNotifierOverlayState(
            source_id=source_id,
            desktop_id=desktop_id,
            badge_count=max(0, int(badge_count)),
        )
        self._status_notifier_entries[source_id] = normalized

        changed = False
        if previous is not None and previous.desktop_id != desktop_id:
            _found, old_changed = self._refresh_status_notifier_item(
                desktop_id=previous.desktop_id,
                pulse=False,
            )
            changed = changed or old_changed

        current_count = self._status_notifier_count(desktop_id=desktop_id)
        found, current_changed = self._refresh_status_notifier_item(
            desktop_id=desktop_id,
            pulse=current_count > previous_count,
        )
        changed = changed or current_changed
        if changed:
            self.notify()
        return found

    def remove_status_notifier_overlay(self, *, source_id: str) -> bool:
        """Remove one vanished tray-derived overlay and recompute the item."""
        previous = self._status_notifier_entries.pop(source_id, None)
        if previous is None:
            return False
        found, changed = self._refresh_status_notifier_item(
            desktop_id=previous.desktop_id,
            pulse=False,
        )
        if changed:
            self.notify()
        return found

    def _status_notifier_count(self, *, desktop_id: str) -> int:
        return max(
            (
                state.badge_count
                for state in self._status_notifier_entries.values()
                if state.desktop_id == desktop_id
            ),
            default=0,
        )

    def _refresh_status_notifier_item(
        self,
        *,
        desktop_id: str,
        pulse: bool,
    ) -> tuple[bool, bool]:
        item = self.find_by_desktop_id(desktop_id=desktop_id)
        if item is None:
            return False, False
        before = (
            item.badge_count,
            item.badge_visible,
            item.status_notifier_badge_count,
            item.status_notifier_badge_visible,
            item.status_notifier_urgent,
            item.is_urgent,
            item.last_urgent,
        )
        count = self._status_notifier_count(desktop_id=desktop_id)
        item.status_notifier_badge_count = count
        item.status_notifier_badge_visible = count > 0
        item.status_notifier_urgent = count > 0
        self._recompute_badge(item=item)
        was_urgent = item.is_urgent
        self._recompute_urgent(item=item)
        if pulse and was_urgent:
            item.last_urgent = GLib.get_monotonic_time()
        after = (
            item.badge_count,
            item.badge_visible,
            item.status_notifier_badge_count,
            item.status_notifier_badge_visible,
            item.status_notifier_urgent,
            item.is_urgent,
            item.last_urgent,
        )
        return True, before != after

    def get_applet(self, desktop_id: str) -> Applet | None:
        """Look up active applet by desktop_id."""
        return self._applets.get(desktop_id)

    def set_applet_services(self, services: AppletServices) -> None:
        """Attach applet-facing backend services to current and future applets."""
        self._applet_services = services
        for applet in self._applets.values():
            applet.set_services(services)

    def _instantiate_applet(self, *, cls: type[Applet], icon_size: int) -> Applet:
        """Construct an applet with every service required by its declared type."""
        if isinstance(cls, type) and issubclass(cls, ApplicationServicesApplet):
            applet = cls(
                icon_size=icon_size,
                config=self._config,
                application_registry=self._application_registry,
                application_launcher=self._application_launcher,
                platform_services=self._applet_platform,
            )
        elif isinstance(cls, type) and issubclass(cls, PlatformServicesApplet):
            applet = cls(
                icon_size=icon_size,
                config=self._config,
                platform_services=self._applet_platform,
            )
        elif isinstance(cls, type) and issubclass(cls, TargetServicesApplet):
            applet = cls(
                icon_size=icon_size,
                config=self._config,
                icon_loader=self._icon_loader,
                target_service=self._target_service,
            )
        else:
            applet = cls(icon_size=icon_size, config=self._config)
        applet.set_services(self._applet_services)
        return applet

    def add_applet(self, applet_id: str) -> None:
        """Instantiate a applet and add to the dock."""
        did = applet_id
        if did not in applets.get_applet_catalog():
            log.bind(applet_id=applet_id, action="add_applet").warning(
                f"Invalid applet id: {applet_id}"
            )
            return

        desktop_id = applet_desktop_id(applet_id=did)
        if desktop_id in self._applets:
            log.bind(applet_id=str(did), action="add_applet").warning(
                f"Applet already present: {did}"
            )
            return
        cls = applets.load_applet_class(did)
        if not cls:
            log.bind(applet_id=str(did), action="add_applet").warning(
                f"No class registered for applet: {did}"
            )
            return
        icon_size = self._config.scaled_icon_size
        try:
            applet = self._instantiate_applet(cls=cls, icon_size=icon_size)
        except Exception:
            log.bind(applet_id=str(did), action="add_applet").exception(
                f"Failed to create applet {did}"
            )
            return
        self._applets[desktop_id] = applet
        applet.item.kind = APPLET_KIND
        applet.item.target = desktop_id
        applet.item.prefs_key = desktop_id
        applet.item.insert_factor = 0.0
        self._start_item_animation(applet.item)
        self.pinned_items.append(applet.item)
        if not self._start_applet(desktop_id=desktop_id, applet=applet):
            self._stop_applet(desktop_id=desktop_id, applet=applet)
            self._applets.pop(desktop_id, None)
            if applet.item in self.pinned_items:
                self.pinned_items.remove(applet.item)
            self._animation_last_update_us.pop(id(applet.item), None)
            return
        self.sync_pinned_to_config()
        self._config.save()
        self.notify()

    def add_separator(self, index: int = -1) -> None:
        """Add a separator instance at the given pinned index (-1 = end)."""
        cls = applets.load_applet_class(_separator_meta.id)
        if not cls:
            return

        desktop_id = next_applet_instance_id(
            _separator_meta.id, (entry.id for entry in self._config.pinned)
        )

        icon_size = self._config.scaled_icon_size
        try:
            applet = self._instantiate_applet(cls=cls, icon_size=icon_size)
        except Exception:
            log.bind(applet_id="separator", action="add_separator").exception(
                "Failed to create separator",
            )
            return
        applet.item.desktop_id = desktop_id
        applet.item.kind = APPLET_KIND
        applet.item.target = desktop_id
        applet.item.prefs_key = desktop_id
        applet.item.insert_factor = 0.0
        self._start_item_animation(applet.item)
        applet.apply_prefs()
        self._applets[desktop_id] = applet
        if index < 0 or index >= len(self.pinned_items):
            self.pinned_items.append(applet.item)
        else:
            self.pinned_items.insert(index, applet.item)
        if not self._start_applet(desktop_id=desktop_id, applet=applet):
            self._stop_applet(desktop_id=desktop_id, applet=applet)
            self._applets.pop(desktop_id, None)
            if applet.item in self.pinned_items:
                self.pinned_items.remove(applet.item)
            self._animation_last_update_us.pop(id(applet.item), None)
            return
        self.sync_pinned_to_config()
        self._config.save()
        self.notify()

    def remove_applet(self, desktop_id: str) -> None:
        """Stop and remove a applet from the dock (animated)."""
        applet = self._applets.pop(desktop_id, None)
        if applet:
            self._stop_applet(desktop_id=desktop_id, applet=applet)
            if applet.item in self.pinned_items:
                applet.item.removal_index = self.visible_items().index(applet.item)
                self._reverse_item_animation(applet.item, target=1.0)
                self.pinned_items.remove(applet.item)
                self._animating_out.append(applet.item)
            try:
                self._persist_pinned_changes(removed_id=desktop_id)
            finally:
                self.notify()

    def start_applets(self) -> None:
        """Start all active applets (call after dock is ready)."""
        changed = False
        for desktop_id, applet in list(self._applets.items()):
            if not self._activate_pinned_applet(desktop_id):
                if applet.item in self.pinned_items:
                    self.pinned_items.remove(applet.item)
                changed = True
        if changed:
            self.notify()

    def _activate_pinned_applet(self, desktop_id: str) -> bool:
        applet = self._applets[desktop_id]
        if self._start_applet(desktop_id=desktop_id, applet=applet):
            return True
        self._stop_applet(desktop_id=desktop_id, applet=applet)
        self._applets.pop(desktop_id, None)
        return False

    def stop_applets(self) -> None:
        """Stop all active applets (call on shutdown)."""
        for desktop_id, applet in list(self._applets.items()):
            self._stop_applet(desktop_id=desktop_id, applet=applet)

    def _start_applet(self, *, desktop_id: str, applet: Applet) -> bool:
        """Start one applet without letting it break the dock lifecycle."""
        try:
            applet.start(
                notify=lambda: self._notify_applet_changed(desktop_id=desktop_id)
            )
        except Exception:
            log.bind(applet_id=desktop_id, action="start_applet").exception(
                "Failed to start applet",
            )
            return False
        return True

    def _stop_applet(self, *, desktop_id: str, applet: Applet) -> bool:
        """Stop one applet without blocking removal or process shutdown."""
        try:
            applet.stop()
        except Exception:
            log.bind(applet_id=desktop_id, action="stop_applet").exception(
                "Failed to stop applet",
            )
            return False
        return True

    def visible_items(self) -> list[DockItem]:
        """Apply the dock's display policy without discarding tracked apps."""
        drag = self._drag_reorder
        if drag is not None and self._drag_reorder_is_current(drag):
            return self._ordered_items(
                drag.order, pinned_only=self._config.pinned_only, previewing_drag=True
            )
        return self._ordered_items(
            self._previewed_pins(), pinned_only=self._config.pinned_only
        )

    def tracked_items(self) -> list[DockItem]:
        """Unfiltered items in dock order for identity matching and Search."""
        return self._ordered_items(self.pinned_items, pinned_only=False)

    def _ordered_items(
        self,
        pinned: list[DockItem],
        *,
        pinned_only: bool,
        previewing_drag: bool = False,
    ) -> list[DockItem]:
        if not self._config.show_recent_apps:
            recent: list[DockItem] = []
        else:
            recent = [item for item in self._recent_apps if not item.is_running]
        if previewing_drag:
            previewed = {id(item) for item in pinned}
            items = pinned + [
                item for item in recent + self._transient if id(item) not in previewed
            ]
        else:
            items = pinned + recent + self._transient
        anchor_applets = self._config.anchor_applets
        anchor_files = self._config.anchor_files
        if not anchor_applets and not anchor_files:
            ordered = list(items)
        else:
            # Rebuild the visible order with the optional "anchor applets/files
            # to the end" policy applied. This is a presentation rule only; the
            # underlying pinned/transient ownership does not change here.
            sections: tuple[list[DockItem], ...] = ([], [], [])
            for item in items:
                section = pinned_section(
                    item.kind, anchor_files=anchor_files, anchor_applets=anchor_applets
                )
                sections[section].append(item)
            ordered = [item for section in sections for item in section]

        if pinned_only:
            ordered = [
                item for item in ordered if item.kind != APP_KIND or item.is_pinned
            ]
        if not self._animating_out:
            return ordered

        result = list(ordered)
        # Removed items keep animating in their former visible slot instead of
        # being appended at the end. Appending them would make the shelf grow on
        # the trailing edge while the icon shrinks, which looks like the wrong
        # item is being removed.
        for item in sorted(
            self._animating_out,
            key=lambda outgoing: (
                outgoing.removal_index
                if outgoing.removal_index >= 0
                else len(ordered) + len(self._animating_out)
            ),
        ):
            if pinned_only and item.kind == APP_KIND and not item.is_pinned:
                continue
            if item.removal_index < 0 or item.removal_index > len(result):
                result.append(item)
            else:
                result.insert(item.removal_index, item)
        return result

    def find_by_desktop_id(self, desktop_id: str) -> DockItem | None:
        for item in self.pinned_items + self._recent_apps + self._transient:
            if item.desktop_id == desktop_id:
                return item
        return None

    def set_custom_icon(self, item: DockItem, path: Path) -> bool:
        """Persist a custom icon for a pinned normal item and refresh matches."""
        if not self._can_edit_custom_icon(item=item):
            return False
        selected = path.expanduser()
        if (
            not selected.is_absolute()
            or not selected.is_file()
            or self._icon_loader.load_icon_file(
                path=selected,
                size=self._config.scaled_icon_size,
            )
            is None
        ):
            return False
        icon_overrides.set_custom_icon(config=self._config, item=item, path=selected)
        self._config.save()
        self.refresh_item_icons(item=item)
        return True

    def reset_custom_icon(self, item: DockItem) -> None:
        """Remove a custom icon override for a pinned normal item."""
        if not self._can_edit_custom_icon(item=item):
            return
        icon_overrides.reset_custom_icon(config=self._config, item=item)
        self._config.save()
        self.refresh_item_icons(item=item)

    def refresh_item_icons(self, item: DockItem) -> None:
        """Refresh icon fields for all model items sharing the same preference key."""
        key = icon_overrides.item_icon_key(item=item)
        candidates = [
            candidate
            for candidate in self.pinned_items + self._recent_apps + self._transient
            if candidate.kind in {APP_KIND, FILE_KIND, FOLDER_KIND}
            and icon_overrides.item_icon_key(item=candidate) == key
        ]
        refreshed = False
        for candidate in candidates:
            self._default_icon_for_item(item=candidate)
            self._apply_icon_override(item=candidate)
            refreshed = True
        if refreshed:
            self.notify()

    @staticmethod
    def _can_edit_custom_icon(item: DockItem) -> bool:
        return item.is_pinned and item.kind in {APP_KIND, FILE_KIND, FOLDER_KIND}

    def update_running(
        self,
        running: dict[str, RunningAppInfo],
        *,
        all_running_ids: set[str] | None = None,
        tracking_stopped: bool = False,
    ) -> None:
        """Publish taskbar state and reconcile history against unfiltered IDs."""
        if tracking_stopped:
            self._recent_applications.reset_running()
        else:
            self._recent_applications.reconcile_running(
                running.keys() if all_running_ids is None else all_running_ids,
                pinned_ids=self._pinned_ids(),
            )

        # Keep the old transient objects available while rebuilding the list.
        # Reusing them preserves icon pixbufs, LauncherEntry overlays, and any
        # animation fields already attached to the DockItem.
        existing_transient = {item.desktop_id: item for item in self._transient}
        self._reset_pinned_running_state()
        matched_ids = self._apply_running_to_pinned(running=running)
        new_transient = self._build_running_transients(
            running=running,
            matched_ids=matched_ids,
            existing_transient=existing_transient,
        )

        items_by_desktop_id = {
            item.desktop_id: item for item in self.pinned_items + new_transient
        }
        self._apply_launcher_entries(
            items_by_desktop_id=items_by_desktop_id,
            new_transient=new_transient,
            existing_transient=existing_transient,
        )

        self._transient = new_transient
        self._materialize_recent_apps()
        self.notify()

    def _reset_pinned_running_state(self) -> None:
        """Clear live window state before applying the latest scan."""
        for item in self.pinned_items:
            if item.kind != APP_KIND:
                continue
            # Only reset live-window fields here. LauncherEntry badge/progress
            # state is separate and must survive Wnck rescans.
            item.is_running = False
            item.is_active = False
            item.instance_count = 0

    def _apply_running_to_pinned(
        self, *, running: dict[str, RunningAppInfo]
    ) -> set[str]:
        """Apply scan results to pinned app items and return matched IDs."""
        matched_ids: set[str] = set()
        for item in self.pinned_items:
            if item.kind != APP_KIND:
                continue
            info = running.get(item.desktop_id)
            if info is None:
                # No Wnck windows matched this pinned app. Clear only window
                # urgency, then recompute effective urgency so launcher-driven
                # urgency can remain visible.
                item.window_urgent = False
                self._recompute_urgent(item=item)
                continue
            self._apply_running_state(item=item, info=info)
            matched_ids.add(item.desktop_id)
        return matched_ids

    def _build_running_transients(
        self,
        *,
        running: dict[str, RunningAppInfo],
        matched_ids: set[str],
        existing_transient: dict[str, DockItem],
    ) -> list[DockItem]:
        """Build transient items for running apps not already pinned."""
        new_transient: list[DockItem] = []
        for desktop_id, info in running.items():
            if desktop_id in matched_ids:
                continue
            existing = existing_transient.get(desktop_id)
            if existing:
                # Existing transient wins over allocating a new DockItem. This
                # keeps visual/launcher state stable while only live-window
                # fields are refreshed from RunningAppInfo.
                self._apply_running_state(item=existing, info=info)
                new_transient.append(existing)
                continue
            new_transient.append(
                self._make_app_item(
                    desktop_id=desktop_id,
                    is_pinned=False,
                    running_info=info,
                )
            )
        return new_transient

    def _apply_running_state(self, *, item: DockItem, info: RunningAppInfo) -> None:
        """Apply one running aggregate to one dock item."""
        runtime = info.runtime_app
        if (
            runtime is not None
            and item.application_info != runtime
            and (
                item.application_info is None
                or item.application_info.origin is not ApplicationOrigin.GENERATED
            )
        ):
            self._apply_application_metadata(item, runtime)
            item.runtime_executable = (
                str(runtime.executable_path)
                if runtime.executable_path is not None
                else ""
            )
            item.icon = self._icon_loader.load_desktop_icon(
                info=runtime,
                size=self._config.scaled_icon_size,
            )
            self._apply_icon_override(item=item)
        item.is_running = True
        item.is_active = info.active
        item.instance_count = info.count
        item.window_urgent = info.urgent
        self._recompute_urgent(item=item)

    def _apply_launcher_entries(
        self,
        *,
        items_by_desktop_id: dict[str, DockItem],
        new_transient: list[DockItem],
        existing_transient: dict[str, DockItem],
    ) -> None:
        """Reapply Unity LauncherEntry overlays after rebuilding running state."""
        for sender_name, state in self._launcher_entries.items():
            # LauncherEntry signals are sender-based. Prefer the current
            # desktop_id from the signal, but fall back to the item previously
            # associated with the same sender so overlays survive imperfect or
            # delayed desktop ID updates.
            item = self._visible_launcher_entry_item(
                sender_name=sender_name,
                state=state,
                items_by_desktop_id=items_by_desktop_id,
            )
            if item is None:
                # A launcher overlay can exist before any Wnck window appears.
                # Keep or create a launcher-only transient so progress/badge or
                # urgency remains visible during that gap.
                item = self._launcher_only_transient(
                    state=state,
                    existing_transient=existing_transient,
                    items_by_desktop_id=items_by_desktop_id,
                )
                if item is not None:
                    new_transient.append(item)
                    items_by_desktop_id[item.desktop_id] = item
            if item is None:
                self._launcher_item_by_sender.pop(sender_name, None)
                continue
            self._launcher_item_by_sender[sender_name] = item.desktop_id
            self._apply_launcher_state(item=item, state=state)

    def _visible_launcher_entry_item(
        self,
        *,
        sender_name: str,
        state: LauncherEntryState,
        items_by_desktop_id: dict[str, DockItem],
    ) -> DockItem | None:
        """Find a current pinned/running item for a LauncherEntry sender."""
        if state.desktop_id:
            item = items_by_desktop_id.get(state.desktop_id)
            if item is not None:
                return item
        previous_desktop_id = self._launcher_item_by_sender.get(sender_name)
        if previous_desktop_id:
            return items_by_desktop_id.get(previous_desktop_id)
        return None

    def _launcher_only_transient(
        self,
        *,
        state: LauncherEntryState,
        existing_transient: dict[str, DockItem],
        items_by_desktop_id: dict[str, DockItem],
    ) -> DockItem | None:
        """Return or create a transient item that only has launcher overlay state."""
        if not state.desktop_id or not launcher_state_shows_effective_overlay(
            state=state,
            config=self._config,
        ):
            return None
        if state.desktop_id in items_by_desktop_id:
            return items_by_desktop_id[state.desktop_id]
        item = existing_transient.get(state.desktop_id)
        if item is None:
            # Only create launcher-only transients for desktop files we can
            # resolve. Otherwise a stale LauncherEntry sender could create a
            # generic, unlaunchable item that has no real app identity.
            application = self._application_registry.get(state.desktop_id)
            if application is None:
                return None
            item = self._make_app_item(
                desktop_id=state.desktop_id,
                is_pinned=False,
                running_info=None,
            )
        # Launcher-only transients intentionally look non-running. Their visual
        # presence is driven by badge/progress/urgent overlay state that gets
        # applied by _apply_launcher_state immediately after this returns.
        item.is_pinned = False
        item.is_running = False
        item.is_active = False
        item.instance_count = 0
        item.window_urgent = False
        return item

    def pin_item(self, desktop_id: str) -> None:
        """Pin a transient or recent item to the dock."""
        item = next((t for t in self._transient if t.desktop_id == desktop_id), None)
        if item is None:
            item = next(
                (r for r in self._recent_apps if r.desktop_id == desktop_id), None
            )
        if item:
            if not self._prepare_runtime_item_for_pinning(item):
                return
            self._promote_to_pinned(item)
            self._persist_pinned_changes()
            self._materialize_recent_apps()
            self.notify()

    def _promote_to_pinned(self, item: DockItem, index: int | None = None) -> None:
        """Move an app item into pinned ownership without persisting order."""
        if item in self._transient:
            self._transient.remove(item)
        self._recent_applications.discard(item.desktop_id)
        item.is_recent = False
        item.is_pinned = True
        if item not in self.pinned_items:
            insert_at = (
                len(self.pinned_items)
                if index is None
                else max(0, min(index, len(self.pinned_items)))
            )
            self.pinned_items.insert(insert_at, item)

    def _prepare_runtime_item_for_pinning(self, item: DockItem) -> bool:
        """Persist a safe launcher before a runtime-only item becomes pinned."""
        if not item.runtime_executable:
            return True
        # Keep the runtime identity and its windows while persisting the
        # corresponding native launcher through the registry.
        try:
            application = self._application_registry.register_executable(
                item.runtime_executable,
                startup_wm_class=item.wm_class,
            )
        except OSError as exc:
            log.warning("Could not resolve executable pin: %s", exc)
            return False
        if application is None or application.desktop_id != item.desktop_id:
            return False
        item.target = application.desktop_id
        item.prefs_key = application.desktop_id
        self._apply_application_metadata(item, application)
        item.runtime_executable = ""
        item.icon = self._icon_loader.load_desktop_icon(
            info=application,
            size=self._config.scaled_icon_size,
        )
        return True

    def pin_application(self, desktop_id: str) -> bool:
        """Pin an installed application even when it has no visible dock item."""
        existing = self.find_by_desktop_id(desktop_id=desktop_id)
        if existing is not None:
            if existing.is_pinned:
                return False
            self.pin_item(desktop_id)
            return existing.is_pinned
        if self._application_registry.get(desktop_id) is None:
            return False
        item = self._make_app_item(
            desktop_id=desktop_id,
            is_pinned=True,
            running_info=None,
        )
        self._recent_applications.discard(desktop_id)
        self.pinned_items.append(item)
        self._persist_pinned_changes()
        self._materialize_recent_apps()
        self.notify()
        return True

    def pinned_index_before(self, kind: ItemKind, following: Sequence[DockItem]) -> int:
        """Map a visible gap to a saved insertion point in this item's section."""
        section = self._section_for_kind(kind)
        indices = {
            id(item): index
            for index, item in enumerate(self.pinned_items)
            if self._section_for_kind(item.kind) == section
        }
        for item in following:
            if id(item) in indices:
                return indices[id(item)]
        return max(indices.values(), default=len(self.pinned_items) - 1) + 1

    def _section_for_kind(self, kind: ItemKind) -> int:
        return pinned_section(
            kind,
            anchor_files=self._config.anchor_files,
            anchor_applets=self._config.anchor_applets,
        )

    def insert_pinned_application(self, *, desktop_id: str, index: int) -> bool:
        """Resolve and insert an application at an explicit pinned position."""
        existing = self.find_by_desktop_id(desktop_id=desktop_id)
        if existing is not None:
            if (
                existing.kind != APP_KIND
                or existing.is_pinned
                or not self._prepare_runtime_item_for_pinning(existing)
            ):
                return False
            self._promote_to_pinned(existing, index)
            self._persist_pinned_changes()
            self._materialize_recent_apps()
            self.notify()
            return True
        if self._application_registry.get(desktop_id) is None:
            return False
        item = self._make_app_item(
            desktop_id=desktop_id,
            is_pinned=True,
            running_info=None,
        )
        return self.insert_pinned_item(item=item, index=index)

    def insert_pinned_item(self, item: DockItem, index: int) -> bool:
        """Insert a resolved pinned item, applying final model-owned persistence."""
        if item.kind not in {APP_KIND, FILE_KIND, FOLDER_KIND}:
            return False
        if self.find_by_desktop_id(item.desktop_id) is not None:
            return False
        self._recent_applications.discard(item.desktop_id)
        item.is_recent = False
        item.is_pinned = True
        self._apply_icon_override(item=item)
        insert_at = max(0, min(index, len(self.pinned_items)))
        self.pinned_items.insert(insert_at, item)
        self._persist_pinned_changes()
        self._materialize_recent_apps()
        self.notify()
        return True

    def unpin_item(self, desktop_id: str) -> None:
        """Unpin an item. If running, becomes transient. If recently used, becomes
        a recent app. Otherwise animated out.

        Applets are fully removed (stop + cleanup) since they can't be transient.
        """
        if is_applet_desktop_id(desktop_id=desktop_id):
            self.remove_applet(desktop_id=desktop_id)
            return
        item = next((p for p in self.pinned_items if p.desktop_id == desktop_id), None)
        if item:
            visible_index = self.visible_items().index(item)
            self._recent_item_overrides[desktop_id] = item
            try:
                self.pinned_items.remove(item)
                item.is_pinned = False
                item.is_recent = False
                try:
                    if item.kind == APP_KIND and (
                        item.is_running or self._is_launcher_only_transient(item)
                    ):
                        item.removal_index = -1
                        self._transient.append(item)
                    elif (
                        item.kind == APP_KIND
                        and self._config.show_recent_apps
                        and self._recent_applications.record_unpinned(desktop_id)
                    ):
                        pass
                    else:
                        item.removal_index = visible_index
                        self._reverse_item_animation(item, target=1.0)
                        self._animating_out.append(item)
                finally:
                    # Recording a recent app can save before the final pin save.
                    self.sync_pinned_to_config(removed_id=desktop_id)
                    self._materialize_recent_apps()
                self._config.save()
            finally:
                self._recent_item_overrides.pop(desktop_id, None)
                self.notify()

    def _drag_reorder_is_current(self, drag: _DragReorder) -> bool:
        if not self._matches_saved_layout(drag.original, drag.anchors):
            return False
        pinned = {id(item) for item in self.pinned_items}
        live = set(pinned)
        if not self._config.pinned_only:
            live.update(id(item) for item in self._transient)
            if self._config.show_recent_apps:
                live.update(id(item) for item in self._recent_apps)
        return pinned <= {id(item) for item in drag.order} <= live

    def preview_drag_reorder(self, from_index: int, to_index: int) -> bool:
        """Project an internal drag without changing ownership or persisting pins."""
        drag = self._drag_reorder
        if drag is not None and not self._drag_reorder_is_current(drag):
            return False
        items = self.visible_items()
        if from_index == to_index or not (
            0 <= from_index < len(items) and 0 <= to_index < len(items)
        ):
            return False

        item = items[from_index]
        target = items[to_index]
        if any(
            outgoing is item or outgoing is target for outgoing in self._animating_out
        ):
            return False
        section = self._section_for_kind(item.kind)
        step = 1 if from_index < to_index else -1
        target = next(
            (
                items[index]
                for index in range(to_index, from_index, -step)
                if self._section_for_kind(items[index].kind) == section
                and all(
                    items[index] is not outgoing for outgoing in self._animating_out
                )
            ),
            None,
        )
        if target is None:
            return False

        order = list(drag.order if drag is not None else self.pinned_items)
        endpoints = (item, target) if step == 1 else (target, item)
        for endpoint in endpoints:
            if endpoint not in order:
                order.append(endpoint)
        source_index, dest_index = order.index(item), order.index(target)
        order.pop(source_index)
        order.insert(dest_index, item)
        self._drag_reorder = _DragReorder(
            tuple(self._config.pinned),
            (self._config.anchor_files, self._config.anchor_applets),
            order,
        )
        return True

    def finish_drag_reorder(self, *, commit: bool) -> bool:
        drag, self._drag_reorder = self._drag_reorder, None
        if not commit or drag is None:
            return True
        if not self._drag_reorder_is_current(drag):
            return False
        for item in drag.order:
            if not item.is_pinned and not self._prepare_runtime_item_for_pinning(item):
                return False
        try:
            self.apply_pinned_layout(
                self._pinned_entries_for_items(drag.order),
                expected_pins=drag.original,
                expected_anchors=drag.anchors,
            )
        except (LayoutConflictError, OSError, ValueError) as exc:
            log.warning("Could not save dragged dock layout: %s", exc)
            return False
        return True

    def sync_pinned_to_config(self, *, removed_id: str | None = None) -> None:
        """Project live pin order while retaining unavailable saved entries."""
        self._config.pinned = self._pinned_entries_for_items(
            self.pinned_items, removed_id=removed_id
        )
        if removed_id is not None:
            self._config.launcher_shortcuts.pop(removed_id, None)

    def _pinned_entries_for_items(
        self, items: Iterable[DockItem], *, removed_id: str | None = None
    ) -> list[PinnedEntry]:
        saved = {(entry.kind, entry.target): entry for entry in self._config.pinned}
        entries = [self._entry_from_item(item=item) for item in items]
        entries = [saved.get((entry.kind, entry.target), entry) for entry in entries]
        live = {(entry.kind, entry.target) for entry in entries}
        for index, entry in enumerate(self._config.pinned):
            if entry.id != removed_id and (entry.kind, entry.target) not in live:
                entries.insert(index, entry)
        return entries

    def _persist_pinned_changes(self, *, removed_id: str | None = None) -> None:
        """Sync current pinned order to config and flush it to disk."""
        self.sync_pinned_to_config(removed_id=removed_id)
        self._config.save()

    @staticmethod
    def _entry_from_item(item: DockItem) -> PinnedEntry:
        if item.kind == APPLET_KIND:
            return PinnedEntry(kind=APPLET_KIND, target=item.desktop_id)
        if item.kind == APP_KIND:
            return PinnedEntry(kind=APP_KIND, target=item.desktop_id)
        if item.kind == FOLDER_KIND:
            return PinnedEntry(kind=FOLDER_KIND, target=item.target)
        return PinnedEntry(kind=FILE_KIND, target=item.target)

    def notify(self) -> None:
        """Fire change callbacks to trigger redraws and side effects.

        Iterate over a shallow copy so listeners can unsubscribe themselves
        safely while notifications are in flight.
        """
        for callback in list(self._change_listeners):
            try:
                callback()
            except Exception:
                log.bind(
                    action="notify_listener",
                    listener=repr(callback),
                ).exception("Model change listener failed")

    def _notify_applet_changed(self, *, desktop_id: str) -> None:
        """Notify general redraw listeners and applet-specific consumers."""
        if self._applying_layout:
            return
        self.notify()
        for callback in list(self._applet_change_listeners):
            try:
                callback(desktop_id)
            except Exception:
                log.bind(
                    action="notify_applet_listener",
                    listener=repr(callback),
                    applet_id=desktop_id,
                ).exception("Applet change listener failed")

    def _start_item_animation(
        self,
        item: DockItem,
        *,
        now_us: int | None = None,
    ) -> None:
        self._animation_last_update_us[id(item)] = (
            GLib.get_monotonic_time() if now_us is None else now_us
        )

    def _advance_item_animation(
        self,
        item: DockItem,
        *,
        target: float,
        now_us: int,
    ) -> bool:
        key = id(item)
        last_update_us = self._animation_last_update_us.get(key)
        if last_update_us is None:
            self._animation_last_update_us[key] = now_us
            return False

        elapsed_us = max(0, now_us - last_update_us)
        self._animation_last_update_us[key] = now_us
        if elapsed_us == 0:
            return False

        previous = item.insert_factor
        distance = elapsed_us / _ITEM_ANIMATION_DURATION_US
        if target > previous:
            item.insert_factor = min(target, previous + distance)
        else:
            item.insert_factor = max(target, previous - distance)
        if item.insert_factor == target:
            self._animation_last_update_us.pop(key, None)
        return item.insert_factor != previous

    def _reverse_item_animation(self, item: DockItem, *, target: float) -> None:
        """Settle elapsed progress before changing an item's direction."""
        now_us = GLib.get_monotonic_time()
        self._advance_item_animation(item, target=target, now_us=now_us)
        self._start_item_animation(item, now_us=now_us)

    def tick_animations(self) -> AnimationTickResult:
        """Advance item animations by elapsed time for the current UI frame."""
        now_us = GLib.get_monotonic_time()
        changed = False
        active = False

        for item in self.pinned_items + self._transient:
            if item.insert_factor >= 1.0:
                self._animation_last_update_us.pop(id(item), None)
                continue
            changed |= self._advance_item_animation(
                item,
                target=1.0,
                now_us=now_us,
            )
            active |= item.insert_factor < 1.0

        done: list[DockItem] = []
        for item in self._animating_out:
            if item.insert_factor > 0.0:
                changed |= self._advance_item_animation(
                    item,
                    target=0.0,
                    now_us=now_us,
                )
            if item.insert_factor <= 0.0:
                done.append(item)
            else:
                active = True
        for item in done:
            self._animating_out.remove(item)
            self._animation_last_update_us.pop(id(item), None)
            item.removal_index = -1
            changed = True

        return AnimationTickResult(changed=changed, active=active)
