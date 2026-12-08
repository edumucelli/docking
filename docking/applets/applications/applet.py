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

"""GTK lifecycle glue for Applications applet."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

import gi

from docking.applets.platform import AppletPlatformServices

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk

from docking.applets.applications import meta
from docking.applets.applications.icons import MenuIcons
from docking.applets.applications.render import create_icon, make_menu_item_with_icon
from docking.applets.applications.state import (
    CATEGORY_ICONS,
    build_app_categories,
)
from docking.applets.base import ApplicationServicesApplet
from docking.applets.popup import prepare_menu_popup
from docking.core.icons import IconSource
from docking.i18n import _
from docking.platform.applications.drag import (
    APPLICATION_DRAG_INFO,
    APPLICATION_DRAG_MIME,
)
from docking.platform.applications.launcher import ApplicationLauncher
from docking.platform.applications.listing import (
    activate_listing,
    listing_drag_file_uri,
    listing_gicon,
)
from docking.platform.applications.registry import ApplicationRegistry
from docking.platform.applications.types import ApplicationInfo, ApplicationListing

if TYPE_CHECKING:
    from docking.applets.services import AppletServices
    from docking.core.config import Config
    from docking.platform.application_icons import ApplicationIcons
    from docking.platform.backends.base import SurfaceService

SEARCH_ENTRY_WIDTH_CHARS = 24
_URI_TARGET = Gtk.TargetEntry.new("text/uri-list", 0, 0)
_APPLICATION_TARGET = Gtk.TargetEntry.new(
    APPLICATION_DRAG_MIME, Gtk.TargetFlags.SAME_APP, APPLICATION_DRAG_INFO
)


class ApplicationsApplet(ApplicationServicesApplet):
    """Categorized application launcher via left-click menu."""

    id = meta.id
    name = _("Applications")
    icon_name = "view-app-grid"
    icon_source_options = (IconSource.DOCKING, IconSource.SYSTEM)

    def __init__(
        self,
        icon_size: int,
        config: Config,
        *,
        application_registry: ApplicationRegistry,
        application_launcher: ApplicationLauncher,
        platform_services: AppletPlatformServices,
    ) -> None:
        self._platform = platform_services
        super().__init__(
            icon_size=icon_size,
            config=config,
            application_registry=application_registry,
            application_launcher=application_launcher,
            platform_services=platform_services,
        )
        self._popup_menu: Gtk.Menu | None = None
        self._application_icons: ApplicationIcons | None = None
        self._surface: SurfaceService | None = None
        self.present()

    def set_services(self, services: AppletServices) -> None:
        if (
            self._application_icons is not services.application_icons
            or self._surface is not services.surface
        ):
            if self._popup_menu is not None:
                self._popup_menu.popdown()
            self._application_icons = services.application_icons
            self._surface = services.surface

    def create_docking_icon(self, size: int) -> GdkPixbuf.Pixbuf | None:
        return create_icon(size=size)

    def on_clicked(self) -> None:
        """Show the categorized application menu on left-click."""
        menu = self._build_launcher_menu()
        if not menu.get_children():
            return

        self._popup_menu = menu

        def clear_popup(*_args: object) -> None:
            self._popup_menu = None

        menu.connect("hide", clear_popup)
        menu.connect("deactivate", clear_popup)
        menu.show_all()
        prepare_menu_popup(menu, self.popup_anchor)
        menu.popup_at_pointer(None)

    def stop(self) -> None:
        if self._popup_menu is not None:
            self._popup_menu.popdown()
            self._popup_menu = None
        super().stop()

    def get_menu_items(self) -> list[Gtk.MenuItem]:
        """Use left-click for the launcher menu; keep right-click minimal."""
        return []

    def _build_launcher_menu(self) -> Gtk.Menu:
        """Build the categorized launcher menu lazily on each open."""
        menu = Gtk.Menu()
        artwork = (
            MenuIcons(self._application_icons)
            if self._application_icons is not None
            else None
        )
        if artwork is not None:
            menu.connect("hide", artwork.stop)
            menu.connect("destroy", artwork.stop)
        categories = build_app_categories(self._application_registry)
        category_rows: list[tuple[Gtk.MenuItem, list[ApplicationListing]]] = []

        search_entry = Gtk.Entry()
        search_entry.set_placeholder_text(_("Search applications..."))
        search_entry.set_width_chars(SEARCH_ENTRY_WIDTH_CHARS)
        search_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        search_box.pack_start(search_entry, True, True, 0)
        search_item = Gtk.MenuItem()
        search_item.set_reserve_indicator(True)
        search_item.add(search_box)
        menu.append(search_item)
        menu.append(Gtk.SeparatorMenuItem())

        for cat_name in sorted(categories.keys()):
            apps = categories[cat_name]
            if not apps:
                continue

            cat_item = make_menu_item_with_icon(
                label=cat_name,
                icon_name=CATEGORY_ICONS.get(cat_name),
            )
            submenu = Gtk.Menu()

            _populate_app_submenu(
                submenu=submenu,
                apps=apps,
                config=self._config,
                registry=self._application_registry,
                launcher=self._application_launcher,
                artwork=artwork,
                surface=self._surface,
            )

            cat_item.set_submenu(submenu)
            menu.append(cat_item)
            category_rows.append((cat_item, apps))

        search_results: list[Gtk.MenuItem] = []

        def apply_filter(query: str) -> None:
            nonlocal search_results
            lowered = query.strip().casefold()
            for result in search_results:
                if artwork is not None:
                    artwork.forget(result)
                menu.remove(result)
            search_results = []

            matches: list[ApplicationListing] = []
            for cat_item, apps in category_rows:
                if lowered:
                    cat_item.hide()
                    matches.extend(_filter_apps(apps=apps, query=lowered))
                else:
                    cat_item.show()

            for app_info in sorted(
                matches,
                key=lambda app: (
                    lowered not in _app_name(app).casefold(),
                    _app_name(app).casefold(),
                ),
            ):
                result = _application_menu_item(
                    app_info=app_info,
                    config=self._config,
                    registry=self._application_registry,
                    launcher=self._application_launcher,
                    artwork=artwork,
                    surface=self._surface,
                )
                menu.append(result)
                result.show_all()
                search_results.append(result)

        def on_search_changed(entry: Gtk.Entry) -> None:
            apply_filter(entry.get_text())

        def on_search_mapped(entry: Gtk.Entry, *_args: object) -> None:
            apply_filter(entry.get_text())
            entry.grab_focus()

        search_entry.connect("changed", on_search_changed)
        search_entry.connect("map", on_search_mapped)

        return menu


def _app_name(app_info: ApplicationListing) -> str:
    return app_info.name or "Unknown"


def _clear_menu(*, menu: Gtk.Menu) -> None:
    for child in list(menu.get_children()):
        menu.remove(child)


def _populate_app_submenu(
    *,
    submenu: Gtk.Menu,
    apps: Iterable[ApplicationListing],
    config: Config,
    registry: ApplicationRegistry,
    launcher: ApplicationLauncher,
    artwork: MenuIcons | None,
    surface: SurfaceService | None,
) -> None:
    _clear_menu(menu=submenu)
    for app_info in apps:
        submenu.append(
            _application_menu_item(
                app_info=app_info,
                config=config,
                registry=registry,
                launcher=launcher,
                artwork=artwork,
                surface=surface,
            )
        )
    submenu.show_all()


def _application_menu_item(
    *,
    app_info: ApplicationListing,
    config: Config,
    registry: ApplicationRegistry,
    launcher: ApplicationLauncher,
    artwork: MenuIcons | None,
    surface: SurfaceService | None,
) -> Gtk.MenuItem:
    image = Gtk.Image() if artwork is not None else None
    menu_item = make_menu_item_with_icon(
        label=_app_name(app_info),
        gicon=listing_gicon(registry, app_info),
        image=image,
    )
    if artwork is not None and image is not None:
        artwork.bind(menu_item, app_info, image)
    menu_item.connect(
        "activate",
        lambda _, info=app_info: _launch_app(
            app_info=info,
            launcher=launcher,
        ),
    )
    _configure_drag_source(
        menu_item=menu_item,
        app_info=app_info,
        config=config,
        registry=registry,
        artwork=artwork,
        surface=surface,
    )
    return menu_item


def _configure_drag_source(
    *,
    menu_item: Gtk.MenuItem,
    app_info: ApplicationListing,
    config: Config,
    registry: ApplicationRegistry,
    artwork: MenuIcons | None,
    surface: SurfaceService | None,
) -> None:
    """Offer a desktop URI or a canonical ID for listings without a file."""
    if config.lock_icons:
        return
    uri = listing_drag_file_uri(app_info)
    native_file = (
        isinstance(app_info, ApplicationInfo) and app_info.export_file is not None
    )
    if (
        native_file
        and surface is not None
        and surface.prepare_file_drag_source(
            menu_item, application_id=app_info.desktop_id, data=app_info.export_data
        )
    ):
        return
    if uri is None and not isinstance(app_info, ApplicationInfo):
        return
    menu_item.drag_source_set(
        Gdk.ModifierType.BUTTON1_MASK,
        [_APPLICATION_TARGET, _URI_TARGET]
        if native_file
        else [_URI_TARGET]
        if uri is not None
        else [_APPLICATION_TARGET],
        Gdk.DragAction.COPY,
    )
    menu_item.connect("drag-begin", _on_drag_begin, app_info, registry, artwork)
    if uri is not None and not native_file:
        menu_item.connect("drag-data-get", _on_drag_data_get, uri)
    else:
        menu_item.connect(
            "drag-data-get",
            _on_application_drag_data_get,
            app_info.desktop_id,
            uri,
        )


def _on_drag_begin(
    menu_item: Gtk.MenuItem,
    context: Gdk.DragContext,
    app_info: ApplicationListing,
    registry: ApplicationRegistry,
    artwork: MenuIcons | None,
) -> None:
    """Show the application's icon beside the pointer while it is dragged."""
    if artwork is not None:
        pixbuf = artwork.drag_icon(menu_item)
        if pixbuf is not None:
            Gtk.drag_set_icon_pixbuf(context, pixbuf, 0, 0)
            return
    icon = listing_gicon(registry, app_info)
    if icon is not None:
        Gtk.drag_set_icon_gicon(context, icon, 0, 0)


def _on_drag_data_get(
    _menu_item: Gtk.MenuItem,
    _context: Gdk.DragContext,
    selection: Gtk.SelectionData,
    _info: int,
    _time: int,
    uri: str,
) -> None:
    """Provide the selected application's desktop-entry URI to the dock."""
    selection.set_uris([uri])


def _on_application_drag_data_get(
    _menu_item: Gtk.MenuItem,
    _context: Gdk.DragContext,
    selection: Gtk.SelectionData,
    info: int,
    _time: int,
    desktop_id: str,
    uri: str | None,
) -> None:
    if info == APPLICATION_DRAG_INFO:
        selection.set(selection.get_target(), 8, desktop_id.encode("utf-8"))
    elif info == 0 and uri is not None:
        selection.set_uris([uri])


def _filter_apps(
    *,
    apps: Iterable[ApplicationListing],
    query: str,
) -> Iterable[ApplicationListing]:
    if not query:
        return apps
    return [
        app
        for app in apps
        if any(
            query in field.casefold()
            for field in (
                _app_name(app),
                app.generic_name,
                app.description,
                *(app.keywords if isinstance(app, ApplicationInfo) else ()),
            )
        )
    ]


def _launch_app(
    *,
    app_info: ApplicationListing,
    launcher: ApplicationLauncher,
) -> bool:
    """Launch a registry listing through the injected application launcher."""
    return activate_listing(launcher, app_info)
