"""GTK views for unread headlines, recent headlines, and subscriptions."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import cast

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, Gtk, Pango

from docking.applets.freshness import publication_age
from docking.applets.popup import prepare_dialog_content
from docking.applets.rss.state import MAX_FEEDS, Feed
from docking.i18n import _


class Inbox(Gtk.Dialog):
    def __init__(
        self,
        *,
        parent: Gtk.Window | None,
        open_headline: Callable[[str, str], None],
        mark_read: Callable[[str, str], None],
        mark_all_read: Callable[[], None],
        remove_feed: Callable[[str], None],
        add_url: Callable[[Gtk.Window], None],
        import_opml: Callable[[Gtk.Window], None],
    ) -> None:
        super().__init__(title=_("RSS"), transient_for=parent, destroy_with_parent=True)
        self.connect("response", lambda dialog, _response: dialog.destroy())
        self.add_button(_("Close"), Gtk.ResponseType.CLOSE)
        content = prepare_dialog_content(dialog=self, width=600, height=365)
        self._tabs = Gtk.Notebook()
        content.pack_start(self._tabs, True, True, 0)
        self._unread, self._unread_status = self._headlines_page(
            _("Unread"), open_headline
        )
        self._unread.connect("button-press-event", self._unread_context_menu, mark_read)
        self._unread.connect("popup-menu", self._show_read_menu, mark_read)
        self._recent, self._recent_status = self._headlines_page(
            _("Recent"), open_headline
        )

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=8)
        self._feeds = _add_list(page, (_("Feed"), _("URL"), _("Status")), keys=0)
        self._feeds.set_tooltip_column(2)
        self._tabs.append_page(page, Gtk.Label(label=_("Subscriptions")))
        actions = Gtk.Box(spacing=8)
        page.pack_start(actions, False, False, 0)
        self._add = _button(actions, _("Add URL..."), lambda: add_url(self))
        self._import = _button(actions, _("Import OPML..."), lambda: import_opml(self))
        self._remove = _button(
            actions,
            _("Remove"),
            lambda: self._remove_selected(remove_feed),
        )
        self._remove.set_sensitive(False)
        self._feeds.get_selection().connect(
            "changed",
            lambda selection: self._remove.set_sensitive(
                selection.count_selected_rows() > 0
            ),
        )
        self._mark = _button(content, _("Mark All Read"), mark_all_read)
        self._mark.set_halign(Gtk.Align.START)
        self._mark.set_no_show_all(True)
        self._tabs.connect(
            "switch-page",
            lambda _tabs, _page, index: self._mark.set_visible(index != 2),
        )
        self._message = _status_label(content)

    def _headlines_page(
        self, title: str, open_headline: Callable[[str, str], None]
    ) -> tuple[Gtk.TreeView, Gtk.Label]:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=8)
        view = _add_list(page, (_("Headline"), _("Feed"), _("Published")), keys=2)
        view.set_activate_on_single_click(True)
        view.set_tooltip_column(0)

        def activated(view: Gtk.TreeView, path: Gtk.TreePath, _column) -> None:
            store = _model(view)
            row = store.get_iter(path)
            if row is not None:
                open_headline(store.get_value(row, 3), store.get_value(row, 4))

        view.connect("row-activated", activated)
        self._tabs.append_page(page, Gtk.Label(label=title))
        return view, _status_label(page)

    def select_page(self, *, manage: bool, unread: bool) -> None:
        self._tabs.set_current_page(2 if manage else 0 if unread else 1)
        self._mark.set_visible(not manage)

    def _unread_context_menu(
        self,
        view: Gtk.TreeView,
        event: Gdk.EventButton,
        mark_read: Callable[[str, str], None],
    ) -> bool:
        if event.button != Gdk.BUTTON_SECONDARY:
            return False
        hit = view.get_path_at_pos(int(event.x), int(event.y))
        if hit is None or hit[0] is None:
            return False
        view.set_cursor(hit[0])
        return self._show_read_menu(view, mark_read, event)

    @staticmethod
    def _show_read_menu(
        view: Gtk.TreeView,
        mark_read: Callable[[str, str], None],
        event: Gdk.EventButton | None = None,
    ) -> bool:
        store, row = view.get_selection().get_selected()
        if store is None or row is None:
            return False
        url, entry_id = store.get_value(row, 3), store.get_value(row, 4)
        menu = Gtk.Menu()
        action = Gtk.MenuItem(label=_("Mark as Read"))
        action.connect("activate", lambda _: mark_read(url, entry_id))
        menu.append(action)
        menu.connect("selection-done", lambda widget: widget.destroy())
        menu.show_all()
        if event is not None:
            menu.popup_at_pointer(event)
        else:
            menu.popup_at_widget(
                view,
                Gdk.Gravity.NORTH_WEST,
                Gdk.Gravity.NORTH_WEST,
                Gtk.get_current_event(),
            )
        return True

    def _remove_selected(self, remove_feed: Callable[[str], None]) -> None:
        store, row = self._feeds.get_selection().get_selected()
        if row is not None and store is not None:
            remove_feed(store.get_value(row, 1))

    def update(
        self,
        *,
        feeds: dict[str, Feed],
        errors: dict[str, str],
        checking: str,
        pending: set[str],
        message: str,
    ) -> None:
        headlines = sorted(
            ((feed, item) for feed in feeds.values() for item in feed.items),
            key=lambda row: -row[1].sort_time,
        )
        recent = []
        unread = []
        for feed, item in headlines:
            row = (
                item.title,
                feed.title,
                publication_age(item.published),
                feed.url,
                item.id,
            )
            recent.append(row)
            if item.unread:
                unread.append(row)
        _replace_rows(self._recent, recent, key_start=3)
        _replace_rows(self._unread, unread, key_start=3)
        _set_status(self._unread_status, "" if unread else _("No unread headlines."))
        _set_status(self._recent_status, "" if recent else _("No headlines yet."))
        _set_status(self._message, message)
        self._mark.set_sensitive(bool(unread))
        self._add.set_sensitive(len(feeds) < MAX_FEEDS)
        self._import.set_sensitive(len(feeds) < MAX_FEEDS)
        _replace_rows(
            self._feeds,
            (
                (
                    feed.title,
                    url,
                    _feed_status(feed, errors.get(url), checking, pending),
                )
                for url, feed in feeds.items()
            ),
            key_start=1,
            key_end=2,
        )


def _feed_status(
    feed: Feed, error: str | None, checking: str, pending: set[str]
) -> str:
    if feed.url == checking:
        return _("Refreshing...")
    if error:
        return error
    if feed.url in pending:
        return _("Waiting to refresh")
    if feed.checked_at:
        return _("Checked {age}").format(age=publication_age(feed.checked_at))
    return _("Waiting for first refresh")


def _add_list(box: Gtk.Box, columns: tuple[str, ...], *, keys: int) -> Gtk.TreeView:
    store = Gtk.ListStore(*([str] * (len(columns) + keys)))
    view = Gtk.TreeView(model=store, search_column=0)
    for index, title in enumerate(columns):
        renderer = Gtk.CellRendererText()
        renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
        column = Gtk.TreeViewColumn(title, renderer)
        column.add_attribute(renderer, "text", index)
        column.set_resizable(True)
        column.set_min_width(90)
        column.set_expand(index == 0)
        if index:
            column.set_fixed_width(140)
            column.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        view.append_column(column)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.add(view)
    box.pack_start(scroll, True, True, 0)
    return view


def _model(view: Gtk.TreeView) -> Gtk.ListStore:
    return cast("Gtk.ListStore", view.get_model())


def _replace_rows(
    view: Gtk.TreeView,
    rows: Iterable[tuple[str, ...]],
    *,
    key_start: int,
    key_end: int | None = None,
) -> None:
    store = _model(view)
    data = list(rows)
    columns = range(store.get_n_columns())
    old = [tuple(row[column] for column in columns) for row in store]
    if old == data:
        return
    path, _column = view.get_cursor()
    index = path.get_indices()[0] if path is not None else None
    key = old[index][key_start:key_end] if index is not None else ()
    store.clear()
    for row in data:
        store.append(row)
    if index is not None and data:
        selected = next(
            (i for i, row in enumerate(data) if row[key_start:key_end] == key),
            min(index, len(data) - 1),
        )
        view.set_cursor(Gtk.TreePath.new_from_indices([selected]))


def _button(box: Gtk.Box, label: str, action: Callable[[], None]) -> Gtk.Button:
    button = Gtk.Button(label=label)
    button.connect("clicked", lambda _: action())
    box.pack_start(button, False, False, 0)
    return button


def _status_label(box: Gtk.Box) -> Gtk.Label:
    label = Gtk.Label(xalign=0, wrap=True)
    label.set_no_show_all(True)
    box.pack_start(label, False, False, 0)
    return label


def _set_status(label: Gtk.Label, text: str) -> None:
    label.set_text(text)
    label.set_visible(bool(text))
