"""Bounded feed requests, HTML discovery, and local OPML import."""

from __future__ import annotations

import http.client
import re
import socket
import threading
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from contextlib import ExitStack, closing, suppress
from dataclasses import dataclass, replace
from html.parser import HTMLParser
from pathlib import Path
from queue import Empty, Queue
from urllib.parse import urljoin, urlsplit

from docking.applets.http import DEFAULT_USER_AGENT
from docking.applets.rss.state import (
    MAX_FEEDS,
    MAX_SEEN,
    Feed,
    FeedUpdate,
    feed_title,
    is_public_address,
    public_url,
    validator,
)
from docking.applets.syndication import (
    element_text,
    local_name,
    parse_entries,
    parse_feed_xml,
)
from docking.applets.text import normalize_text
from docking.applets.xml_safety import parse_untrusted_xml
from docking.i18n import _

REFRESH_INTERVAL_S = 10 * 60
MAX_BYTES = 2 * 1024 * 1024
REQUEST_TIMEOUT_S = 10.0
MAX_REDIRECTS = 5
_FEED_TYPES = {"application/rss+xml", "application/atom+xml"}
_HTML_START = re.compile(rb"\s*<(?:!doctype\s+html\b|html\b|head\b)", re.I)
_DNS_SLOTS = threading.BoundedSemaphore(4)


@dataclass(frozen=True, slots=True)
class _Response:
    url: str
    content_type: str
    body: bytes | None
    etag: str
    last_modified: str


@dataclass(frozen=True, slots=True)
class ImportPreview:
    feeds: tuple[Feed, ...]
    invalid: int
    duplicates: int
    over_limit: int


def _resolve(host: str, port: int, timeout: float):
    if not _DNS_SLOTS.acquire(blocking=False):
        raise TimeoutError
    results = Queue(maxsize=1)

    def lookup() -> None:
        try:
            results.put(socket.getaddrinfo(host, port, type=socket.SOCK_STREAM))
        except OSError as exc:
            results.put(exc)
        finally:
            _DNS_SLOTS.release()

    # The system resolver can block past the socket's timeout.
    try:
        threading.Thread(target=lookup, daemon=True).start()
    except RuntimeError:
        _DNS_SLOTS.release()
        raise
    try:
        result = results.get(timeout=max(0, timeout))
    except Empty as exc:
        raise TimeoutError from exc
    if isinstance(result, OSError):
        raise result
    return result


def _connect_public(
    destination: tuple[str, int],
    timeout: float,
    source_address: tuple[str, int] | None = None,
) -> socket.socket:
    """Connect to a checked DNS result so a second lookup cannot change it."""
    host, port = destination
    deadline = time.monotonic() + timeout
    last_error: OSError | None = None
    for family, kind, protocol, _name, address in _resolve(host, port, timeout):
        if not is_public_address(str(address[0])):
            continue
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        sock = socket.socket(family, kind, protocol)
        try:
            sock.settimeout(remaining)
            if source_address is not None:
                sock.bind(source_address)
            sock.connect(address)
        except OSError as exc:
            sock.close()
            last_error = exc
        else:
            return sock
    if last_error is not None:
        raise last_error
    raise ValueError(_("RSS requires a public URL."))


def _deadline_connector(
    deadline: float, resources: ExitStack
) -> Callable[..., socket.socket]:
    def connect(
        destination: tuple[str, int],
        timeout: float,
        source_address: tuple[str, int] | None = None,
    ) -> socket.socket:
        remaining = min(timeout, deadline - time.monotonic())
        if remaining <= 0:
            raise TimeoutError
        sock = _connect_public(destination, remaining, source_address)
        resources.callback(sock.close)
        # Keep a handle to the same connection after TLS takes the socket.
        connection = resources.enter_context(sock.dup())

        def expire() -> None:
            with suppress(OSError):
                connection.shutdown(socket.SHUT_RDWR)

        timer = threading.Timer(max(0, deadline - time.monotonic()), expire)
        timer.daemon = True
        resources.callback(timer.cancel)
        timer.start()
        return sock

    return connect


def _fetch(url: str, *, feed: Feed | None = None) -> _Response:
    deadline = time.monotonic() + REQUEST_TIMEOUT_S
    for _hop in range(MAX_REDIRECTS + 1):
        url = public_url(url)
        if not url:
            raise ValueError(_("Enter a public HTTP or HTTPS URL."))
        parts = urlsplit(url)
        headers = {"User-Agent": DEFAULT_USER_AGENT}
        if feed is not None and feed.checked_at and feed.response_url == url:
            if feed.etag:
                headers["If-None-Match"] = feed.etag
            if feed.last_modified:
                headers["If-Modified-Since"] = feed.last_modified

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        factory = (
            http.client.HTTPSConnection
            if parts.scheme == "https"
            else http.client.HTTPConnection
        )
        with (
            closing(factory(parts.netloc, timeout=remaining)) as connection,
            ExitStack() as resources,
        ):
            # Keep http.client's TLS checks and SNI on the original hostname.
            connection._create_connection = _deadline_connector(  # ty: ignore[missing-attribute]
                deadline, resources
            )
            target = parts.path + (f"?{parts.query}" if parts.query else "")
            connection.request("GET", target, headers=headers)
            with connection.getresponse() as response:
                if time.monotonic() >= deadline:
                    raise TimeoutError
                if response.status in {301, 302, 303, 307, 308}:
                    location = response.getheader("Location")
                    if not location:
                        raise ValueError(_("Invalid RSS redirect."))
                    url = _resolve_url(url, location)
                    continue
                if response.status == 304 and len(headers) > 1:
                    body = None
                elif response.status == 200:
                    body = _read_body(response, deadline)
                else:
                    raise ValueError(
                        _("HTTP error {code}").format(code=response.status)
                    )
                if time.monotonic() >= deadline:
                    raise TimeoutError
                return _Response(
                    url=url,
                    content_type=response.headers.get_content_type(),
                    body=body,
                    etag=validator(response.getheader("ETag", "")),
                    last_modified=validator(response.getheader("Last-Modified", "")),
                )
    raise ValueError(_("Too many RSS redirects."))


def _read_body(response: http.client.HTTPResponse, deadline: float) -> bytes:
    body = bytearray()
    while True:
        if time.monotonic() >= deadline:
            raise TimeoutError
        chunk = response.read1(min(65536, MAX_BYTES + 1 - len(body)))
        if not chunk:
            return bytes(body)
        body.extend(chunk)
        if len(body) > MAX_BYTES:
            raise ValueError(_("RSS response is too large."))


def parse_feed(payload: bytes, *, url: str) -> FeedUpdate:
    root = parse_feed_xml(payload)
    kind = local_name(root.tag)
    if kind not in {"rss", "rdf", "feed"}:
        raise ValueError(_("This URL did not return an RSS or Atom feed."))
    channel = next(
        (child for child in root if local_name(child.tag) == "channel"), None
    )
    if kind == "rss" and channel is None:
        raise ValueError(_("Invalid RSS response"))
    metadata = channel if channel is not None else root
    title = next(
        (
            element_text(child)[:300]
            for child in metadata
            if local_name(child.tag) == "title"
        ),
        "",
    )
    return FeedUpdate(
        url=url,
        title=title,
        entries=parse_entries(
            root, limit=MAX_SEEN, normalize_url=_article_url, base_url=url
        ),
    )


def _article_url(url: str) -> str:
    return public_url(url, keep_fragment=True)


def refresh_feed(feed: Feed) -> FeedUpdate:
    response = _fetch(feed.url, feed=feed)
    parsed = (
        parse_feed(response.body, url=response.url)
        if response.body is not None
        else FeedUpdate(url=response.url)
    )
    return replace(
        parsed,
        etag=response.etag,
        last_modified=response.last_modified,
    )


def inspect_url(url: str) -> FeedUpdate | tuple[Feed, ...]:
    response = _fetch(url)
    body = response.body
    assert body is not None
    try:
        parsed = parse_feed(body, url=response.url)
    except ValueError:
        if response.content_type != "text/html" and not _HTML_START.match(body):
            raise
        return discover_feeds(body, url=response.url)
    return replace(
        parsed,
        etag=response.etag,
        last_modified=response.last_modified,
    )


def _resolve_url(base: str, value: str) -> str:
    try:
        return public_url(urljoin(base, value))
    except ValueError:
        return ""


class _FeedLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.base: str | None = None
        self.links: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        href = attributes.get("href") or ""
        if tag == "base" and href and self.base is None:
            self.base = href
        if (
            tag == "link"
            and href
            and "alternate" in (attributes.get("rel") or "").lower().split()
            and (attributes.get("type") or "").lower().strip() in _FEED_TYPES
        ):
            self.links.append((href, normalize_text(attributes.get("title"))[:300]))


def discover_feeds(payload: bytes, *, url: str) -> tuple[Feed, ...]:
    parser = _FeedLinks()
    parser.feed(payload.decode("utf-8-sig", errors="replace"))
    parser.close()
    base = _resolve_url(url, parser.base) if parser.base else url
    feeds: dict[str, Feed] = {}
    for href, title in parser.links:
        if candidate := _resolve_url(base, href):
            feeds.setdefault(candidate, Feed(candidate, title or feed_title(candidate)))
        if len(feeds) >= MAX_FEEDS:
            break
    return tuple(feeds.values())


def parse_opml(payload: bytes, *, existing: set[str]) -> ImportPreview:
    if len(payload) > MAX_BYTES:
        raise ValueError(_("The OPML file is too large."))
    try:
        root = parse_untrusted_xml(payload)
    except (ET.ParseError, TypeError, LookupError, ValueError) as exc:
        raise ValueError(_("The file is not a valid OPML subscription list.")) from exc
    body = next((child for child in root if local_name(child.tag) == "body"), None)
    if local_name(root.tag) != "opml" or body is None:
        raise ValueError(_("The file is not a valid OPML subscription list."))

    added: list[Feed] = []
    seen = set(existing)
    invalid = duplicates = over_limit = 0
    for node in body.iter():
        if local_name(node.tag) != "outline" or "xmlUrl" not in node.attrib:
            continue
        url = public_url(node.get("xmlUrl", ""))
        if not url:
            invalid += 1
            continue
        if url in seen:
            duplicates += 1
            continue
        seen.add(url)
        if len(existing) + len(added) >= MAX_FEEDS:
            over_limit += 1
            continue
        title = normalize_text(node.get("title") or node.get("text"))[:300]
        added.append(Feed(url, title or feed_title(url)))
    return ImportPreview(tuple(added), invalid, duplicates, over_limit)


def read_opml(path: Path, *, existing: set[str]) -> ImportPreview:
    if not path.is_file():
        raise ValueError(_("Choose an OPML file."))
    with path.open("rb") as handle:
        return parse_opml(handle.read(MAX_BYTES + 1), existing=existing)
