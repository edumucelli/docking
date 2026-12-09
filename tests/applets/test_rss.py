from __future__ import annotations

import socket
import threading
from dataclasses import replace
from email.message import Message
from unittest.mock import MagicMock

import pytest
from gi.repository import Gtk

from docking.applets import get_applet_catalog, load_applet_class
from docking.applets.rss import api, applet, subscriptions
from docking.applets.rss.state import (
    MAX_FEEDS,
    MAX_ITEMS,
    MAX_SEEN,
    Feed,
    FeedUpdate,
    apply_update,
    load_feeds,
    public_url,
    save_feeds,
)
from docking.applets.syndication import FeedEntry
from docking.core.config import Config

FEED_URL = "https://example.org/posts.xml"
OTHER_URL = "https://example.net/feed"
_RSS = b"""<rss version="2.0"><channel><title>Project news</title>
  <item><guid>release-1</guid><title>First release</title>
    <link>https://example.org/1</link>
    <pubDate>Sat, 05 Dec 2026 10:00:00 GMT</pubDate></item>
  <item><guid>release-1</guid><title>Duplicate</title>
    <link>https://example.org/duplicate</link></item>
  <item><title>Unsafe</title><link>file:///tmp/unsafe</link></item>
</channel></rss>"""


def _entry(number: int, *, published: int = 0) -> FeedEntry:
    return FeedEntry(
        str(number), f"Release {number}", f"https://example.org/{number}", "", published
    )


def _update(*entries: FeedEntry, url: str = FEED_URL) -> FeedUpdate:
    return FeedUpdate(url, "Project news", entries)


def test_catalog_discovers_rss_and_loads_its_class():
    assert get_applet_catalog()["rss"].name == "RSS"
    assert load_applet_class("rss") is applet.RssApplet


def test_feed_parser_keeps_stable_ids_and_resolves_atom_base():
    data = api.parse_feed(_RSS, url=FEED_URL)
    assert data.title == "Project news"
    assert [entry.id for entry in data.entries] == ["release-1"]
    assert data.entries[0].published > 0

    atom = api.parse_feed(
        b"""<feed xmlns="http://www.w3.org/2005/Atom" xml:base="/articles/">
            <title>Engineering</title>
            <entry><id>urn:releases:1</id><title>Release</title>
              <link rel="self" href="/api/1"/>
              <link xml:base="2026/" href="release#notes"/>
            </entry>
          </feed>""",
        url=FEED_URL,
    )
    assert atom.entries == (
        FeedEntry(
            "urn:releases:1",
            "Release",
            "https://example.org/articles/2026/release#notes",
            "",
            0,
        ),
    )


@pytest.mark.parametrize(
    "payload",
    [
        b"<rss",
        b"<rss/>",
        b"<html><item /></html>",
        b"<!DOCTYPE rss><rss><channel/></rss>",
    ],
)
def test_invalid_or_unsafe_documents_fail(payload):
    with pytest.raises(ValueError):
        api.parse_feed(payload, url=FEED_URL)


def test_discovery_uses_advertised_urls_and_document_base():
    result = api.discover_feeds(
        b"""<base href="/feeds/">
          <link rel="alternate" type="application/rss+xml" href="main.xml" title="Main">
          <link rel="alternate" type="application/rss+xml" href="main.xml#dup">
          <link rel="alternate alternate" type="application/atom+xml" href="../blog.xml">
          <link rel="alternate" type="application/atom+xml" href="http://127.0.0.1/feed">
          <a rel="alternate" type="application/rss+xml" href="/ignored">Ignored</a>""",
        url="https://example.org/redirected/index.html",
    )
    assert result == (
        Feed("https://example.org/feeds/main.xml", "Main"),
        Feed("https://example.org/blog.xml", "example.org"),
    )


def test_nested_opml_preview_skips_duplicate_invalid_and_over_limit():
    existing = {FEED_URL} | {f"https://example.org/{n}" for n in range(MAX_FEEDS - 2)}
    preview = api.parse_opml(
        b"""<opml version="2.0"><body><outline text="Folder">
            <outline text="Existing" xmlUrl="https://example.org:443/posts.xml"/>
            <outline text="Blog" xmlUrl="https://example.net/feed"/>
            <outline text="Duplicate" xmlUrl="https://example.net/feed#posts"/>
            <outline text="Invalid" xmlUrl="ftp://example.org/feed"/>
            <outline text="Over limit" xmlUrl="https://example.net/another"/>
          </outline><outline type="include" url="https://example.org/no-fetch"/>
          </body></opml>""",
        existing=existing,
    )
    assert preview == api.ImportPreview((Feed(OTHER_URL, "Blog"),), 1, 2, 1)
    with pytest.raises(ValueError, match="valid OPML"):
        api.parse_opml(b"<!DOCTYPE opml><opml><body/></opml>", existing=set())


def test_history_starts_quiet_and_remembers_evicted_entries(tmp_path):
    feed = Feed(FEED_URL, "Project")
    feed = apply_update(feed, _update(*map(_entry, range(MAX_SEEN))), now=10)
    assert len(feed.items) == MAX_ITEMS
    assert len(feed.seen) == MAX_SEEN
    assert not any(item.unread for item in feed.items)
    feed = apply_update(
        feed, _update(_entry(MAX_SEEN), _entry(MAX_ITEMS + 1), _entry(0)), now=20
    )
    assert [item.title for item in feed.items if item.unread] == [f"Release {MAX_SEEN}"]
    path = tmp_path / "rss.json"
    save_feeds(path, {FEED_URL: feed})
    assert load_feeds(path) == {FEED_URL: feed}
    loaded = load_feeds(path)[FEED_URL]
    not_modified = apply_update(loaded, FeedUpdate(FEED_URL), now=30)
    assert not_modified == replace(feed, checked_at=30)


def test_valid_empty_feed_establishes_a_baseline():
    feed = apply_update(Feed(FEED_URL, "Project"), _update(), now=10)
    feed = apply_update(feed, _update(_entry(1)), now=20)
    assert feed.items[0].unread


def test_unchanged_undated_feed_keeps_new_unread_headline(tmp_path):
    entries = tuple(map(_entry, range(1, 51)))
    feed = apply_update(Feed(FEED_URL, "Project"), _update(*entries), now=10)
    update = _update(_entry(51), *entries)
    feed = apply_update(feed, update, now=20)
    assert feed.items[0].title == "Release 51"
    assert feed.items[0].unread

    path = tmp_path / "rss.json"
    save_feeds(path, {FEED_URL: feed})
    refreshed = apply_update(load_feeds(path)[FEED_URL], update, now=30)
    assert refreshed.items == feed.items


def test_backdated_unread_headline_survives_the_cache_limit():
    entries = tuple(_entry(n, published=n + 100) for n in range(MAX_ITEMS))
    feed = apply_update(Feed(FEED_URL, "Project"), _update(*entries), now=200)
    feed = apply_update(feed, _update(*entries, _entry(99, published=10)), now=201)
    assert len(feed.items) == MAX_ITEMS
    assert [item.title for item in feed.items if item.unread] == ["Release 99"]


def _mock_connection(monkeypatch, status, *, headers=None, chunks=()):
    response = MagicMock(status=status)
    response.__enter__.return_value = response
    response.getheader.side_effect = lambda name, default=None: (headers or {}).get(
        name, default
    )
    response.headers = Message()
    response.read1.side_effect = [*chunks, b""]
    connection = MagicMock()
    connection.getresponse.return_value = response
    factory = MagicMock(return_value=connection)
    monkeypatch.setattr(api.http.client, "HTTPSConnection", factory)
    return factory, connection


def test_http_uses_validators_and_handles_304(monkeypatch):
    _factory, connection = _mock_connection(monkeypatch, 304, headers={"ETag": '"new"'})
    feed = Feed(
        FEED_URL,
        "Project",
        checked_at=10,
        response_url=FEED_URL,
        etag='"old"',
        last_modified="Sat, 05 Dec 2026 10:00:00 GMT",
    )
    result = api.refresh_feed(feed)
    assert result == FeedUpdate(FEED_URL, etag='"new"')
    method, path = connection.request.call_args.args
    assert (method, path) == ("GET", "/posts.xml")
    headers = connection.request.call_args.kwargs["headers"]
    assert headers["If-None-Match"] == '"old"'
    assert headers["If-Modified-Since"] == feed.last_modified


def test_http_rejects_oversized_body_and_private_redirect(monkeypatch):
    monkeypatch.setattr(api, "MAX_BYTES", 10)
    _mock_connection(monkeypatch, 200, chunks=(b"x" * 11,))
    with pytest.raises(ValueError, match="too large"):
        api.inspect_url(FEED_URL)
    factory, _connection = _mock_connection(
        monkeypatch, 302, headers={"Location": "http://127.0.0.1:8080/feed"}
    )
    with pytest.raises(ValueError, match="public"):
        api.inspect_url(FEED_URL)
    factory.assert_called_once()


def test_connections_skip_nonpublic_dns_answers(monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 443)),
        ],
    )
    sock = MagicMock()
    monkeypatch.setattr(socket, "socket", lambda *_args: sock)
    assert api._connect_public(("example.org", 443), 10) is sock
    sock.connect.assert_called_once_with(("1.1.1.1", 443))
    assert not public_url("https://user:password@example.org")
    assert not public_url("https://[::ffff:127.0.0.1]/")
    assert (
        public_url("https://Example.org:443/café#section")
        == "https://example.org/caf%C3%A9"
    )


def test_url_length_is_checked_after_encoding():
    assert public_url("https://example.org/" + "é" * 300)
    assert not public_url("https://example.org/" + "é" * 400)


def test_slow_dns_expires_before_connecting(monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_args, **_kwargs: release.wait())
    try:
        with pytest.raises(TimeoutError):
            api._connect_public(("example.org", 443), 0.05)
    finally:
        release.set()


def test_refresh_deadline_interrupts_a_stalled_header_read(monkeypatch):
    monkeypatch.setattr(api, "REQUEST_TIMEOUT_S", 0.15)
    shutdown = threading.Event()
    duplicate = MagicMock()
    duplicate.__enter__.return_value = duplicate
    duplicate.shutdown.side_effect = lambda _: shutdown.set()
    sock = MagicMock()
    sock.dup.return_value = duplicate
    monkeypatch.setattr(api, "_connect_public", lambda *_args: sock)

    connection = MagicMock()
    connection.request.side_effect = lambda *_args, **_kwargs: (
        connection._create_connection(("example.org", 80), 3)
    )

    def read_headers():
        assert shutdown.wait(2)
        raise ConnectionResetError

    connection.getresponse.side_effect = read_headers
    monkeypatch.setattr(
        api.http.client, "HTTPConnection", lambda *_a, **_kw: connection
    )
    with pytest.raises(ConnectionResetError):
        api.inspect_url("http://example.org/feed")
    duplicate.shutdown.assert_called_once_with(socket.SHUT_RDWR)


def test_refresh_does_not_restore_removed_subscription_or_overwrite_read_state():
    rss = applet.RssApplet(icon_size=48, config=Config())
    rss.start(lambda: None)
    worker = MagicMock()
    rss._worker = worker
    try:
        rss._add_feeds((Feed(FEED_URL, "Project"),), _update(_entry(1)))
        rss._refresh_all()
        old = worker.run.call_args.kwargs["on_result"]
        rss._remove_feed(FEED_URL)
        rss._add_feeds((Feed(FEED_URL, "Project"),), _update(_entry(4)))
        old(_update(_entry(2)))
        assert [item.title for item in rss._feeds[FEED_URL].items] == ["Release 4"]
        rss._refresh_all()
        worker.run.call_args.kwargs["on_result"](_update(_entry(5), _entry(4)))
        assert rss.item.badge_count == 1
        rss._refresh_all()
        in_flight = worker.run.call_args.kwargs
        rss._mark_all_read()
        in_flight["on_result"](_update(_entry(6), _entry(5)))
        assert rss.item.badge_count == 1
        assert not next(
            item for item in rss._feeds[FEED_URL].items if item.title == "Release 5"
        ).unread
        rss._refresh_all()
        worker.run.call_args.kwargs["on_error"](OSError())
        assert rss.item.badge_count == 1
        assert FEED_URL in rss._errors
        rss._refresh_all()
        late = worker.run.call_args.kwargs["on_result"]
        rss.stop()
        rss.start(lambda: None)
        late(_update(_entry(7)))
        assert rss._feeds[FEED_URL].items[0].title == "Release 6"
        assert applet.RssApplet(icon_size=48, config=Config()).item.badge_count == 1
    finally:
        rss.stop()


def test_gtk_inbox_opens_headline_and_marks_it_read_after_browser_launch(monkeypatch):
    if not Gtk.init_check()[0]:
        pytest.skip("GTK display unavailable")
    rss = applet.RssApplet(icon_size=48, config=Config())
    rss._add_feeds((Feed(FEED_URL, "Project"),), _update(_entry(1)))
    feed = rss._feeds[FEED_URL]
    newer = apply_update(feed, _update(_entry(2)), now=feed.checked_at + 1)
    rss._commit({FEED_URL: newer})
    launch = MagicMock(side_effect=(False, True))
    monkeypatch.setattr(applet.targets, "open_target", launch)
    try:
        rss.on_clicked()
        assert rss.popup_visible
        inbox = rss._inbox
        assert inbox._tabs.get_current_page() == 0
        path = Gtk.TreePath.new_first()
        inbox._unread.set_cursor(path)
        column = inbox._unread.get_column(0)
        inbox._unread.row_activated(path, column)
        assert rss.item.badge_count == 1
        inbox._unread.row_activated(path, column)
        launch.assert_called_with("https://example.org/2")
        assert rss.item.badge_count == 0
        assert len(inbox._unread.get_model()) == 0
        assert len(inbox._recent.get_model()) == 2
    finally:
        rss.stop()


def test_keyboard_read_action_dismisses_one_headline(monkeypatch):
    if not Gtk.init_check()[0]:
        pytest.skip("GTK display unavailable")
    rss = applet.RssApplet(icon_size=48, config=Config())
    rss._add_feeds((Feed(FEED_URL, "Project"),), _update(_entry(1)))
    feed = rss._feeds[FEED_URL]
    latest = apply_update(feed, _update(_entry(2), _entry(3)), now=feed.checked_at + 1)
    rss._commit({FEED_URL: latest})
    launch = MagicMock()
    monkeypatch.setattr(applet.targets, "open_target", launch)
    shown = []
    monkeypatch.setattr(Gtk.Menu, "connect", lambda *_: None, raising=False)
    monkeypatch.setattr(Gtk.Menu, "show_all", lambda *_: None, raising=False)
    monkeypatch.setattr(
        Gtk.Menu, "popup_at_widget", lambda menu, *_: shown.append(menu), raising=False
    )
    try:
        rss.on_clicked()
        unread = rss._inbox._unread
        unread.set_cursor(Gtk.TreePath.new_first())
        assert unread.emit("popup-menu")
        (action,) = shown[0].get_children()
        action.activate()
        assert rss.item.badge_count == 1
        assert len(unread.get_model()) == 1
        assert sum(entry.unread for entry in load_feeds(rss._path)[FEED_URL].items) == 1
        launch.assert_not_called()
    finally:
        rss.stop()


def test_gtk_discovery_choice_and_opml_confirmation(monkeypatch, tmp_path):
    if not Gtk.init_check()[0]:
        pytest.skip("GTK display unavailable")
    rss = applet.RssApplet(icon_size=48, config=Config())
    rss.start(lambda: None)
    worker = MagicMock()
    rss._dialogs._worker = worker
    rss._worker = MagicMock()
    origin = "https://example.org/blog"
    monkeypatch.setattr(
        subscriptions,
        "inspect_url",
        MagicMock(return_value=(Feed(FEED_URL, "Project"),)),
    )
    monkeypatch.setattr(
        subscriptions, "refresh_feed", MagicMock(return_value=_update(_entry(1)))
    )

    def finish_dialog_job():
        job = worker.run.call_args.kwargs
        job["on_result"](job["fn"]())

    try:
        rss.on_clicked()
        assert rss._inbox._tabs.get_current_page() == 2
        rss._dialogs.show_add(rss._inbox)
        dialog = rss._dialogs._dialog
        entry = next(
            widget
            for widget in dialog.get_content_area().get_children()
            if isinstance(widget, Gtk.Entry)
        )
        entry.set_text(origin)
        dialog.response(Gtk.ResponseType.OK)
        finish_dialog_job()
        assert not rss._feeds
        dialog.response(Gtk.ResponseType.OK)
        finish_dialog_job()
        assert tuple(rss._feeds) == (FEED_URL,)
        assert rss.item.badge_count == 0

        opml = tmp_path / "subscriptions.opml"
        opml.write_text(
            f'<opml><body><outline text="Blog" xmlUrl="{OTHER_URL}"/></body></opml>',
            encoding="utf-8",
        )
        rss._dialogs._preview_import(rss._inbox, opml)
        finish_dialog_job()
        assert tuple(rss._feeds) == (FEED_URL,)
        rss._dialogs._dialog.response(Gtk.ResponseType.OK)
        assert tuple(rss._feeds) == (FEED_URL, OTHER_URL)
        rss._worker.run.call_args.kwargs["on_result"](_update(_entry(2), url=OTHER_URL))
        assert rss.item.badge_count == 0
    finally:
        rss.stop()
