"""GTK lifecycle and polling for the RSS inbox."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import TYPE_CHECKING

import gi

gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import GdkPixbuf, GLib, Gtk

from docking.applets.base import Applet
from docking.applets.menu import menu_sections
from docking.applets.rss import meta
from docking.applets.rss.api import REFRESH_INTERVAL_S, refresh_feed
from docking.applets.rss.inbox import Inbox
from docking.applets.rss.render import render_icon
from docking.applets.rss.state import (
    MAX_FEEDS,
    Feed,
    FeedUpdate,
    apply_update,
    load_feeds,
    save_feeds,
)
from docking.applets.rss.subscriptions import SubscriptionDialogs
from docking.applets.timer import OneShotTimer
from docking.applets.tooltip import structured_tooltip
from docking.applets.worker import BackgroundWorker
from docking.i18n import _, ngettext
from docking.log import get_logger, with_context
from docking.platform import targets
from docking.platform.environment import docking_state_dir

if TYPE_CHECKING:
    from docking.core.config import Config

log = with_context(get_logger("rss"), applet_id=meta.id)


class RssApplet(Applet):
    id = meta.id
    name = _("RSS")
    icon_name = "application-rss+xml"

    def __init__(self, icon_size: int, config: Config) -> None:
        super().__init__(icon_size=icon_size, config=config)
        self._path = docking_state_dir() / "rss.json"
        self._feeds = load_feeds(self._path)
        self._errors: dict[str, str] = {}
        self._save_error = ""
        self._open_error = ""
        self._worker = BackgroundWorker(logger=log)
        self._startup = OneShotTimer()
        self._timer_id = 0
        self._pending: set[str] = set()
        self._request: object | None = None
        self._checking = ""
        self._removed_during_check = False
        self._inbox: Inbox | None = None
        self._dialogs = SubscriptionDialogs(
            worker=self._worker,
            existing=lambda: set(self._feeds),
            add=self._add_feeds,
        )
        self.present()

    def create_icon(self, size: int) -> GdkPixbuf.Pixbuf | None:
        return render_icon(size=size)

    def refresh_tooltip(self) -> None:
        unread = sum(
            item.unread for feed in self._feeds.values() for item in feed.items
        )
        self.item.badge_count = unread
        self.item.badge_visible = unread > 0
        primary = (
            ngettext(
                "{count} unread headline", "{count} unread headlines", unread
            ).format(count=unread)
            if self._feeds
            else _("Click to add a feed")
        )
        self.item.name = structured_tooltip(
            title=self.name,
            primary=primary,
            error=self._save_error
            or (_("Some feeds could not refresh.") if self._errors else ""),
        )

    def start(self, notify: Callable[[], None]) -> None:
        super().start(notify)
        if not self._timer_id:
            self._timer_id = GLib.timeout_add_seconds(
                REFRESH_INTERVAL_S, self._refresh_tick
            )
            if self._feeds:
                self._startup.schedule(2, self._refresh_all)

    def stop(self) -> None:
        self._startup.cancel()
        if self._timer_id:
            GLib.source_remove(self._timer_id)
            self._timer_id = 0
        self._request = None
        self._checking = ""
        self._pending.clear()
        self._errors.clear()
        self._dialogs.close()
        if self._inbox is not None:
            self._inbox.destroy()
        super().stop()

    @property
    def popup_visible(self) -> bool:
        return self._inbox is not None and self._inbox.get_visible()

    def on_clicked(self) -> None:
        self._show_inbox()

    def get_menu_items(self) -> list[Gtk.MenuItem]:
        refresh = Gtk.MenuItem(label=_("Refresh Now"))
        refresh.set_sensitive(bool(self._feeds))
        refresh.connect("activate", lambda _: self._refresh_all())
        subscriptions = Gtk.MenuItem(label=_("Subscriptions"))
        subscriptions.connect("activate", lambda _: self._show_inbox(manage=True))
        return menu_sections(refresh=[refresh], manage=[subscriptions])

    def _show_inbox(self, *, manage: bool = False) -> None:
        if self._inbox is None:
            inbox = Inbox(
                parent=self.popup_anchor.parent if self.popup_anchor else None,
                open_headline=self._open_headline,
                mark_read=self._mark_read,
                mark_all_read=self._mark_all_read,
                remove_feed=self._remove_feed,
                add_url=self._dialogs.show_add,
                import_opml=self._dialogs.show_import,
            )
            inbox.connect("destroy", self._inbox_closed)
            self._inbox = inbox
            self._sync_inbox()
            inbox.show_all()
            inbox.select_page(
                manage=manage or not self._feeds, unread=self.item.badge_visible
            )
        elif manage:
            self._inbox.select_page(manage=True, unread=False)
        self._inbox.present()

    def _inbox_closed(self, _inbox: Gtk.Dialog) -> None:
        self._inbox = None
        self._open_error = ""
        self._dialogs.close()

    def _sync_inbox(self) -> None:
        if self._inbox is not None:
            self._inbox.update(
                feeds=self._feeds,
                errors=self._errors,
                checking=self._checking,
                pending=self._pending,
                message=self._save_error or self._open_error,
            )

    def _commit(self, feeds: dict[str, Feed]) -> bool:
        try:
            save_feeds(self._path, feeds)
        except OSError as exc:
            log.debug("Could not save RSS subscriptions: %s", exc)
            self._save_error = _("Could not save RSS subscriptions and headlines.")
            self.present()
            self._sync_inbox()
            return False
        self._feeds = feeds
        self._save_error = ""
        self.present()
        self._sync_inbox()
        return True

    def _add_feeds(self, additions: Iterable[Feed], initial: FeedUpdate | None) -> str:
        feeds = dict(self._feeds)
        known_urls = set(feeds) | {feed.response_url for feed in feeds.values()}
        for feed in additions:
            if feed.url in known_urls:
                continue
            if len(feeds) == MAX_FEEDS:
                break
            known_urls.add(feed.url)
            feeds[feed.url] = (
                apply_update(feed, initial, now=int(time.time())) if initial else feed
            )
        if feeds == self._feeds:
            if len(feeds) == MAX_FEEDS:
                return _("The feed limit has been reached.")
            return _("That feed is already subscribed.")
        new_urls = feeds.keys() - self._feeds.keys()
        if not self._commit(feeds):
            return self._save_error
        if initial is None:
            self._queue_refresh(new_urls)
        return ""

    def _remove_feed(self, url: str) -> None:
        feeds = dict(self._feeds)
        if feeds.pop(url, None) is None or not self._commit(feeds):
            return
        if self._checking == url:
            self._removed_during_check = True
        self._pending.discard(url)
        self._errors.pop(url, None)
        self.present()
        self._sync_inbox()

    def _open_headline(self, url: str, entry_id: str) -> None:
        feed = self._feeds.get(url)
        item = (
            next((item for item in feed.items if item.id == entry_id), None)
            if feed
            else None
        )
        if feed is None or item is None:
            return
        if not targets.open_target(item.url):
            self._open_error = _("Could not open the headline in your browser.")
            self._sync_inbox()
            return
        self._open_error = ""
        if item.unread:
            self._mark_read(url, entry_id)
        else:
            self._sync_inbox()

    def _mark_read(self, url: str, entry_id: str) -> None:
        feed = self._feeds.get(url)
        if feed is None:
            return
        items = tuple(
            replace(item, unread=False) if item.id == entry_id and item.unread else item
            for item in feed.items
        )
        if items != feed.items:
            self._open_error = ""
            self._commit(self._feeds | {url: replace(feed, items=items)})

    def _mark_all_read(self) -> None:
        self._commit(
            {
                url: replace(
                    feed,
                    items=tuple(
                        replace(item, unread=False) if item.unread else item
                        for item in feed.items
                    ),
                )
                for url, feed in self._feeds.items()
            }
        )

    def _refresh_tick(self) -> bool:
        self._refresh_all()
        return True

    def _refresh_all(self) -> None:
        self._startup.cancel()
        self._queue_refresh(self._feeds)

    def _queue_refresh(self, urls: Iterable[str]) -> None:
        if not self._timer_id:
            return
        self._pending.update(urls)
        if not self._removed_during_check:
            self._pending.discard(self._checking)
        self._next_refresh()
        self._sync_inbox()

    def _next_refresh(self) -> None:
        if self._request is not None:
            return
        url = next((url for url in self._feeds if url in self._pending), "")
        if not url:
            return
        feed = self._feeds[url]
        self._pending.remove(url)
        token = self._request = object()
        self._checking = url
        self._removed_during_check = False
        self._worker.run(
            name="check-feed",
            fn=lambda: refresh_feed(feed),
            on_result=lambda update: self._finish_refresh(token, update=update),
            on_error=lambda exc: self._finish_refresh(token, error=exc),
        )

    def _finish_refresh(
        self,
        token: object,
        *,
        update: FeedUpdate | None = None,
        error: Exception | None = None,
    ) -> None:
        if token is not self._request:
            return
        url = self._checking
        self._request = None
        self._checking = ""
        if (
            not self._removed_during_check
            and (feed := self._feeds.get(url)) is not None
        ):
            if error is not None:
                self._errors[url] = (
                    str(error)
                    if isinstance(error, ValueError)
                    else _("Could not connect to this feed.")
                )
            elif update is not None:
                self._errors.pop(url, None)
                self._commit(
                    self._feeds
                    | {url: apply_update(feed, update, now=int(time.time()))}
                )
        self._next_refresh()
        self.present()
        self._sync_inbox()
