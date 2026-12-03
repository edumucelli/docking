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

"""GTK lifecycle glue for Music applet."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING

import gi

from docking.applets.platform import AppletPlatformServices

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from docking.applets.base import ApplicationServicesApplet, HoverAction
from docking.applets.menu import disabled_menu_item, menu_sections, radio_menu_items
from docking.applets.music import meta
from docking.applets.worker import SerialWorker
from docking.i18n import _
from docking.log import get_logger, with_context
from docking.platform.applications.associations import (
    AssociationResolution,
    AssociationStatus,
)
from docking.platform.applications.listing import (
    activate_listing,
)

from .artwork import CoverArtResolver
from .backend import MusicBackend
from .render import create_music_icon
from .state import (
    VOLUME_STEP,
    MusicState,
    clamp_percent,
    has_active_media,
    play_pause_menu_label,
    tooltip_text,
    unavailable_state,
)

if TYPE_CHECKING:
    from docking.core.config import Config
    from docking.platform.applications.launcher import ApplicationLauncher
    from docking.platform.applications.registry import ApplicationRegistry
    from docking.platform.applications.types import ApplicationInfo

POLL_INTERVAL_S = 1
SCROLL_SYNC_DELAY_MS = 220
LAUNCH_APP_PREF = "launch_app_id"
MEDIA_CONTENT_TYPES = (
    "audio/mpeg",
    "audio/flac",
    "audio/ogg",
    "audio/x-wav",
    "video/mp4",
)
log = with_context(get_logger(name="music"), applet_id=meta.id)


class MusicApplet(ApplicationServicesApplet):
    """Media control applet with album-art rendering."""

    id = meta.id
    name = _("Music")
    icon_name = "audio-x-generic"

    def __init__(
        self,
        icon_size: int,
        config: Config,
        *,
        platform_services: AppletPlatformServices,
        application_registry: ApplicationRegistry,
        application_launcher: ApplicationLauncher,
    ) -> None:
        self._platform = platform_services
        super().__init__(
            icon_size=icon_size,
            config=config,
            platform_services=platform_services,
            application_registry=application_registry,
            application_launcher=application_launcher,
        )
        self._backend = self._platform.backends.music()
        self._cover_art = CoverArtResolver()
        self._state = unavailable_state()
        self._album_art: GdkPixbuf.Pixbuf | None = None
        self._timer_id: int = 0
        self._scroll_sync_id: int = 0
        self._poll_generation = 0
        self._stopped = False
        self._loading = True
        self._error = False
        self._lifetime = 0
        launch_app_id = self.load_prefs().get(LAUNCH_APP_PREF)
        self._launch_app_id = launch_app_id if isinstance(launch_app_id, str) else ""
        self._pending_media_launch = False
        self._association_unsubscribe: Callable[[], None] | None = (
            application_registry.subscribe(self._on_associations_changed)
        )
        self._worker = SerialWorker(on_close=self._backend.close, logger=log)
        self.present()
        self._tick()

    def create_icon(self, size: int) -> GdkPixbuf.Pixbuf | None:
        return create_music_icon(
            size=size,
            playback_status=self._state.playback_status,
            album_art=self._album_art,
            volume_percent=self._state.volume_percent
            if self._state.can_set_volume
            else None,
            available=self._state.available,
        )

    def _tooltip(self) -> str:
        if self._loading:
            return self.name + "\n" + _("Loading...")
        if self._error:
            return self.name + "\n" + _("Unavailable")
        return tooltip_text(state=self._state)

    def refresh_tooltip(self) -> None:
        self.item.name = self._tooltip()
        self.item.tooltip_builder = self._build_tooltip_widget

    def start(self, notify: Callable[[], None]) -> None:
        if self._association_unsubscribe is None:
            self._association_unsubscribe = self._application_registry.subscribe(
                self._on_associations_changed
            )
        if self._stopped:
            self._stopped = False
            self._loading = True
            self._error = False
            self._backend = self._platform.backends.music()
            self._worker = SerialWorker(on_close=self._backend.close, logger=log)
            self._tick()
        super().start(notify=notify)
        if not self._timer_id:
            self._timer_id = GLib.timeout_add_seconds(POLL_INTERVAL_S, self._tick)

    def stop(self) -> None:
        if self._stopped:
            return
        self._stopped = True
        self._pending_media_launch = False
        if self._association_unsubscribe is not None:
            self._association_unsubscribe()
            self._association_unsubscribe = None
        self._lifetime += 1
        self._poll_generation += 1
        self._backend.stop()
        self._worker.stop()
        if self._scroll_sync_id:
            GLib.source_remove(self._scroll_sync_id)
            self._scroll_sync_id = 0
        if self._timer_id:
            GLib.source_remove(self._timer_id)
            self._timer_id = 0
        super().stop()

    def on_clicked(self) -> None:
        if self._stopped or self._loading:
            return
        if self._error:
            self._refresh_now()
            return
        if not has_active_media(self._state):
            if self._pending_media_launch:
                return
            self._launch_media_app()
            return
        self._action_play_pause()

    def hover_actions(self) -> tuple[HoverAction, ...]:
        state = self._state
        if self._stopped or self._loading or self._error or not has_active_media(state):
            return ()
        toggle_icon = (
            "media-playback-pause-symbolic"
            if state.playback_status == "Playing"
            else "media-playback-start-symbolic"
        )
        return (
            HoverAction(
                _("Previous"),
                "media-skip-backward-symbolic",
                self._action_previous,
                state.can_go_previous,
            ),
            HoverAction(
                play_pause_menu_label(state),
                toggle_icon,
                self._action_play_pause,
                state.can_play_pause,
            ),
            HoverAction(
                _("Next"),
                "media-skip-forward-symbolic",
                self._action_next,
                state.can_go_next,
            ),
        )

    def on_scroll(self, direction_up: bool) -> None:
        if self._stopped or not self._state.available or not self._state.can_set_volume:
            return
        delta = VOLUME_STEP if direction_up else -VOLUME_STEP
        state, backend, lifetime = self._state, self._backend, self._lifetime
        target = clamp_percent(state.volume_percent + delta)
        self._poll_generation += 1
        generation = self._poll_generation
        self._state = replace(state, volume_percent=target)
        self.present()

        def change() -> bool:
            if not self._current(generation, lifetime):
                return False
            return backend.set_volume(state=state, volume_percent=target)

        self._worker.run(
            name="music-volume",
            fn=change,
            on_error=lambda _error: self._refresh_if_current(generation, lifetime),
        )
        self._schedule_scroll_sync()

    def get_menu_items(self) -> list[Gtk.MenuItem]:
        launch_menu = self._build_launch_menu()
        if not self._state.available:
            return menu_sections(
                status=[
                    disabled_menu_item(
                        _("Unavailable") if self._error else _("No active player")
                    )
                ],
                settings=[launch_menu],
            )

        previous_item = Gtk.MenuItem(label=_("Previous"))
        previous_item.set_sensitive(self._state.can_go_previous)
        previous_item.connect("activate", lambda _w: self._action_previous())

        play_pause_item = Gtk.MenuItem(label=play_pause_menu_label(state=self._state))
        play_pause_item.set_sensitive(self._state.can_play_pause)
        play_pause_item.connect("activate", lambda _w: self._action_play_pause())

        next_item = Gtk.MenuItem(label=_("Next"))
        next_item.set_sensitive(self._state.can_go_next)
        next_item.connect("activate", lambda _w: self._action_next())

        volume_up_item = Gtk.MenuItem(label=_("Volume Up"))
        volume_up_item.set_sensitive(self._state.can_set_volume)
        volume_up_item.connect(
            "activate",
            lambda _w: self._action_volume(direction_up=True),
        )

        volume_down_item = Gtk.MenuItem(label=_("Volume Down"))
        volume_down_item.set_sensitive(self._state.can_set_volume)
        volume_down_item.connect(
            "activate", lambda _w: self._action_volume(direction_up=False)
        )

        return menu_sections(
            primary=[play_pause_item],
            navigation=[previous_item, next_item],
            display=[volume_up_item, volume_down_item],
            settings=[launch_menu],
        )

    def _build_launch_menu(self) -> Gtk.MenuItem:
        registry = self._application_registry
        status, handlers = registry.installed_handlers_for_content_types(
            MEDIA_CONTENT_TYPES
        )
        apps = {app.desktop_id: app for app in handlers}
        apps.update(
            (app.desktop_id, app)
            for app in registry.snapshot()
            if "Music" in app.categories
            or (
                "Player" in app.categories
                and ("Audio" in app.categories or "AudioVideo" in app.categories)
            )
        )
        preferred = self._visible_application(self._launch_app_id)
        if preferred is not None:
            apps[preferred.desktop_id] = preferred

        names = Counter(app.name.casefold() for app in apps.values())
        choices = [(_("System Default"), "")]
        for app in sorted(
            apps.values(), key=lambda app: (app.name.casefold(), app.desktop_id)
        ):
            label = app.name
            if names[app.name.casefold()] > 1:
                label = _("%(name)s (%(id)s)") % {
                    "name": app.name,
                    "id": app.desktop_id,
                }
            choices.append((label, app.desktop_id))
        missing = bool(self._launch_app_id and preferred is None)
        if missing:
            choices.append((_("Preferred app unavailable"), self._launch_app_id))

        items = radio_menu_items(
            choices=choices,
            active_value=self._launch_app_id,
            on_selected=self._select_launch_app,
        )
        if missing:
            items[-1].set_sensitive(False)
        submenu = Gtk.Menu()
        for (_label, desktop_id), item in zip(choices, items, strict=True):
            if desktop_id == "mpv.desktop" and desktop_id in apps:
                item.set_tooltip_text(
                    _(
                        "Install or enable %(plugin)s and restart mpv for playback "
                        "controls and track details."
                    )
                    % {"plugin": "mpv-mpris"}
                )
            submenu.append(item)
        if status is AssociationStatus.PENDING:
            submenu.append(disabled_menu_item(_("Loading...")))
        elif not apps:
            submenu.append(
                disabled_menu_item(
                    _("Unavailable")
                    if status is AssociationStatus.UNAVAILABLE
                    else _("No compatible apps found")
                )
            )
        menu = Gtk.MenuItem(label=_("Launch App"))
        menu.set_submenu(submenu)
        return menu

    def _select_launch_app(self, _item: Gtk.RadioMenuItem, desktop_id: str) -> None:
        if self._stopped or desktop_id == self._launch_app_id:
            return
        if desktop_id and self._visible_application(desktop_id) is None:
            return
        self._pending_media_launch = False
        self._launch_app_id = desktop_id
        self.save_prefs({LAUNCH_APP_PREF: desktop_id})

    def _action_previous(self) -> None:
        if self._state.can_go_previous:
            self._request_action(self._backend.previous_track)

    def _action_play_pause(self) -> None:
        if self._state.can_play_pause:
            self._request_action(self._backend.play_pause)

    def _action_next(self) -> None:
        if self._state.can_go_next:
            self._request_action(self._backend.next_track)

    def _action_volume(self, direction_up: bool) -> None:
        self.on_scroll(direction_up=direction_up)

    def _current(self, generation: int, lifetime: int) -> bool:
        return (
            not self._stopped
            and lifetime == self._lifetime
            and generation == self._poll_generation
        )

    def _request_action(self, operation: Callable[[MusicState], bool]) -> None:
        if self._stopped:
            return
        state, backend, lifetime = self._state, self._backend, self._lifetime
        self._poll_generation += 1
        generation = self._poll_generation

        def action() -> tuple[MusicState, GdkPixbuf.Pixbuf | None]:
            # Every explicit transport click is ordered; a newer click does not
            # erase it. Stop/restart still invalidates the complete old lifetime.
            if self._stopped or lifetime != self._lifetime:
                return unavailable_state(), None
            operation(state)
            return self._poll_worker(backend)

        self._worker.run(
            name="music-action",
            fn=action,
            on_result=lambda result: (
                self._on_poll_result(result)
                if self._current(generation, lifetime)
                else False
            ),
            on_error=lambda _error: self._failed(generation, lifetime),
        )

    def _tick(self) -> bool:
        if self._stopped:
            return False
        generation, lifetime, backend = (
            self._poll_generation,
            self._lifetime,
            self._backend,
        )
        self._worker.run_guarded(
            key="poll",
            name="music-poll",
            fn=lambda: (
                self._poll_worker(backend)
                if self._current(generation, lifetime)
                else (unavailable_state(), None)
            ),
            on_result=lambda result: (
                self._on_poll_result(result)
                if self._current(generation, lifetime)
                else False
            ),
            on_error=lambda _error: self._failed(generation, lifetime),
        )
        return True

    def _poll_worker(
        self, backend: MusicBackend
    ) -> tuple[MusicState, GdkPixbuf.Pixbuf | None]:
        state = backend.poll()
        art = self._cover_art.resolve(state=state)
        return state, art

    def _on_poll_result(
        self, result: tuple[MusicState, GdkPixbuf.Pixbuf | None]
    ) -> bool:
        had_error, self._error = self._error, False
        state, art = result
        return self._apply_poll_result(state, art, force=had_error)

    def _failed(self, generation: int, lifetime: int) -> bool:
        if self._current(generation, lifetime):
            self._error = True
            self._apply_poll_result(unavailable_state(), None, force=True)
        return False

    def _refresh_if_current(self, generation: int, lifetime: int) -> bool:
        if self._current(generation, lifetime):
            self._refresh_now()
        return False

    def _refresh_now(self) -> None:
        if self._stopped:
            return
        self._poll_generation += 1
        self._fresh_poll()

    def _fresh_poll(self) -> None:
        generation, lifetime, backend = (
            self._poll_generation,
            self._lifetime,
            self._backend,
        )
        self._worker.run(
            name="music-refresh",
            fn=lambda: (
                self._poll_worker(backend)
                if self._current(generation, lifetime)
                else (unavailable_state(), None)
            ),
            on_result=lambda result: (
                self._on_poll_result(result)
                if self._current(generation, lifetime)
                else False
            ),
            on_error=lambda _error: self._failed(generation, lifetime),
        )

    def _apply_poll_result(
        self,
        state: MusicState,
        art: GdkPixbuf.Pixbuf | None,
        *,
        force: bool,
    ) -> bool:
        if has_active_media(state):
            self._pending_media_launch = False
        state = self._state_with_registry_icon(state)
        was_loading, self._loading = self._loading, False
        if (
            not force
            and not was_loading
            and state == self._state
            and art is self._album_art
        ):
            return False
        self._state = state
        self._album_art = art
        self.present()
        return False

    def _state_with_registry_icon(self, state: MusicState) -> MusicState:
        registry = self._application_registry
        if not state.player_application_id:
            return state
        for desktop_id in self._backend.application_ids(state):
            application = registry.get(desktop_id)
            if application is None:
                continue
            if application.declared_icon:
                return replace(state, player_icon_name=application.declared_icon)
            return state
        return state

    def _visible_application(self, desktop_id: str) -> ApplicationInfo | None:
        app = self._application_registry.get(desktop_id) if desktop_id else None
        return app if app is not None and app.visible else None

    def _find_media_application(self) -> AssociationResolution:
        preferred = self._visible_application(self._launch_app_id)
        if preferred is not None:
            return AssociationResolution(AssociationStatus.READY, preferred)
        return self._application_registry.preferred_listing_for_content_types(
            MEDIA_CONTENT_TYPES
        )

    def _on_associations_changed(self) -> None:
        if self._pending_media_launch and not self._stopped:
            if has_active_media(self._state):
                self._pending_media_launch = False
            else:
                self._launch_media_app()

    def _launch_media_app(self) -> bool:
        resolution = self._find_media_application()
        self._pending_media_launch = resolution.status is AssociationStatus.PENDING
        if (
            resolution.status is not AssociationStatus.READY
            or resolution.listing is None
        ):
            return False
        return activate_listing(self._application_launcher, resolution.listing)

    def _schedule_scroll_sync(self) -> None:
        if self._scroll_sync_id:
            GLib.source_remove(self._scroll_sync_id)
        self._scroll_sync_id = GLib.timeout_add(
            SCROLL_SYNC_DELAY_MS,
            self._run_scroll_sync,
        )

    def _run_scroll_sync(self) -> bool:
        self._scroll_sync_id = 0
        if not self._stopped:
            self._fresh_poll()
        return False

    def _build_tooltip_widget(self) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        lines = self._tooltip().splitlines() or [self.name]
        for line in lines:
            label = Gtk.Label(label=line)
            label.set_xalign(0.5)
            label.set_justify(Gtk.Justification.CENTER)
            label.override_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(1, 1, 1, 1))
            box.pack_start(label, False, False, 0)
        return box
