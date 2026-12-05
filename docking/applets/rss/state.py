"""Subscriptions, unread history, and local persistence for RSS."""

from __future__ import annotations

import hashlib
import ipaddress
import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import TypeGuard
from urllib.parse import quote, urlsplit

from docking.applets.http import is_valid_http_url
from docking.applets.syndication import FeedEntry
from docking.applets.text import normalize_text
from docking.core.paths import write_json_atomically

MAX_FEEDS = 20
MAX_ITEMS = 25
MAX_SEEN = 100


@dataclass(frozen=True, slots=True)
class Headline:
    id: str
    title: str
    url: str
    published: int
    first_seen: int
    unread: bool

    @property
    def sort_time(self) -> int:
        return self.published or self.first_seen


@dataclass(frozen=True, slots=True)
class Feed:
    url: str
    title: str
    items: tuple[Headline, ...] = ()
    seen: tuple[tuple[str, int], ...] = ()
    checked_at: int = 0
    response_url: str = ""
    etag: str = ""
    last_modified: str = ""


@dataclass(frozen=True, slots=True)
class FeedUpdate:
    url: str
    title: str = ""
    entries: tuple[FeedEntry, ...] | None = None  # HTTP 304
    etag: str = ""
    last_modified: str = ""


def is_public_address(value: str) -> bool:
    address = ipaddress.ip_address(value)
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address.is_global and not address.is_multicast and not address.is_reserved


def public_url(value: str, *, keep_fragment: bool = False) -> str:
    url = value.strip()
    if len(url) > 2048 or not is_valid_http_url(url):
        return ""
    parsed = urlsplit(url)
    host = (parsed.hostname or "").rstrip(".")
    if parsed.username is not None or not host or "\\" in host or "%" in host:
        return ""
    try:
        if not is_public_address(host):
            return ""
    except ValueError:
        if "." not in host or host.endswith((".localhost", ".local", ".internal")):
            return ""
        try:
            host = host.encode("idna").decode("ascii")
        except UnicodeError:
            return ""
    authority = f"[{host}]" if ":" in host else host
    default_port = 443 if parsed.scheme == "https" else 80
    if parsed.port is not None and parsed.port != default_port:
        authority = f"{authority}:{parsed.port}"
    normalized = parsed._replace(
        netloc=authority,
        path=quote(parsed.path or "/", safe="/%!$&'()*+,;=:@"),
        query=quote(parsed.query, safe="/?%!$&'()*+,;=:@"),
        fragment=quote(parsed.fragment, safe="/?%!$&'()*+,;=:@")
        if keep_fragment
        else "",
    ).geturl()
    return normalized if len(normalized) <= 2048 else ""


def feed_title(url: str) -> str:
    return urlsplit(url).netloc


def apply_update(feed: Feed, update: FeedUpdate, *, now: int) -> Feed:
    if update.entries is None:
        return replace(
            feed,
            checked_at=now,
            etag=update.etag or feed.etag,
            last_modified=update.last_modified or feed.last_modified,
        )

    known = dict(feed.seen)
    cached = {item.id: item for item in feed.items}
    latest = []
    for entry in update.entries:
        entry_id = hashlib.sha256(entry.id.encode("utf-8")).hexdigest()
        previous = cached.pop(entry_id, None)
        first_seen = previous.first_seen if previous else known.get(entry_id, now)
        latest.append(
            Headline(
                id=entry_id,
                title=entry.title,
                url=entry.url,
                published=entry.published,
                first_seen=first_seen,
                unread=previous.unread
                if previous
                else bool(feed.checked_at and entry_id not in known),
            )
        )
    retained = sorted(
        (*latest, *cached.values()),
        key=lambda item: (
            not item.unread,
            -item.first_seen if item.unread else 0,
            -item.sort_time,
        ),
    )[:MAX_ITEMS]
    items = sorted(retained, key=lambda item: -item.sort_time)
    seen = {item.id: item.first_seen for item in latest}
    for entry_id, first_seen in feed.seen:
        seen.setdefault(entry_id, first_seen)
    return replace(
        feed,
        title=update.title or feed.title,
        items=tuple(items),
        seen=tuple(seen.items())[:MAX_SEEN],
        checked_at=now,
        response_url=update.url,
        etag=update.etag,
        last_modified=update.last_modified,
    )


def _integer(value: object) -> int:
    return value if type(value) is int and 0 <= value <= 253402300799 else 0


def _id(value: object) -> TypeGuard[str]:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(char in "0123456789abcdef" for char in value)
    )


def _items(raw: object) -> tuple[Headline, ...]:
    if not isinstance(raw, list):
        return ()
    items: dict[str, Headline] = {}
    for item in raw[:MAX_ITEMS]:
        if not isinstance(item, dict):
            continue
        entry_id = item.get("id")
        title = normalize_text(item.get("title"))[:500]
        url = public_url(str(item.get("url", "")), keep_fragment=True)
        if _id(entry_id) and title and url:
            items[entry_id] = Headline(
                id=entry_id,
                title=title,
                url=url,
                published=_integer(item.get("published")),
                first_seen=_integer(item.get("first_seen")),
                unread=item.get("unread") is True,
            )
    return tuple(items.values())


def _seen(raw: object, items: tuple[Headline, ...]) -> tuple[tuple[str, int], ...]:
    if not isinstance(raw, list):
        return ()
    cached = {item.id: item.first_seen for item in items}
    oldest = min(cached.values(), default=0)
    seen: dict[str, int] = {}
    for value in raw[:MAX_SEEN]:
        if isinstance(value, list) and len(value) == 2 and _id(value[0]):
            seen[value[0]] = _integer(value[1])
        elif _id(value):
            # Early RSS snapshots stored IDs alone.
            seen[value] = cached.get(value, oldest)
    return tuple(seen.items())


def validator(value: str) -> str:
    return (
        value
        if len(value) <= 1024 and all(32 <= ord(char) <= 255 for char in value)
        else ""
    )


def load_feeds(path: Path) -> dict[str, Feed]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}
    if not isinstance(raw, list):
        return {}

    feeds: dict[str, Feed] = {}
    for data in raw[:MAX_FEEDS]:
        if not isinstance(data, dict):
            continue
        url = public_url(str(data.get("url", "")))
        if not url or url in feeds:
            continue
        items = _items(data.get("items"))
        feeds[url] = Feed(
            url=url,
            title=normalize_text(data.get("title"))[:300] or feed_title(url),
            items=items,
            seen=_seen(data.get("seen"), items),
            checked_at=_integer(data.get("checked_at")),
            response_url=public_url(str(data.get("response_url", ""))),
            etag=validator(str(data.get("etag", ""))),
            last_modified=validator(str(data.get("last_modified", ""))),
        )
    return feeds


def save_feeds(path: Path, feeds: dict[str, Feed]) -> None:
    write_json_atomically(path, [asdict(feed) for feed in feeds.values()])
