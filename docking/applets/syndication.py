"""Shared entry parsing for RSS, RDF, and Atom feeds."""

from __future__ import annotations

import datetime as dt
import email.utils
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin

from docking.applets.text import normalize_text
from docking.applets.xml_safety import UnsafeXmlError, parse_untrusted_xml
from docking.i18n import _

_XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"


@dataclass(frozen=True, slots=True)
class FeedEntry:
    id: str
    title: str
    url: str
    author: str
    published: int


def parse_feed_xml(payload: bytes | str) -> ET.Element:
    try:
        return parse_untrusted_xml(payload)
    except UnsafeXmlError as exc:
        raise ValueError(_("Unsafe RSS response")) from exc
    except (ET.ParseError, TypeError, LookupError) as exc:
        raise ValueError(_("Invalid RSS response")) from exc


def local_name(tag: object) -> str:
    return str(tag).rsplit("}", 1)[-1].casefold()


def element_text(element: ET.Element) -> str:
    return normalize_text(" ".join(element.itertext()))


def _child_text(node: ET.Element, names: tuple[str, ...]) -> str:
    for child in node:
        if local_name(child.tag) in names and (text := element_text(child)):
            return text
    return ""


def _join(base: str, link: str) -> str:
    if not base:
        return link
    try:
        return urljoin(base, link)
    except ValueError:
        return ""


def _entry_url(
    node: ET.Element,
    base: str,
    normalize_url: Callable[[str], str],
) -> str:
    for child in node:
        if local_name(child.tag) != "link":
            continue
        rel = normalize_text(child.get("rel", "alternate")).casefold()
        if rel not in {"", "alternate"}:
            continue
        href = child.get("href") or element_text(child)
        if href:
            link_base = _join(base, child.get(_XML_BASE, "")) if base else ""
            if url := normalize_url(_join(link_base, href)):
                return url
    return normalize_url(_child_text(node, ("guid",)))


def parse_entries(
    root: ET.Element,
    *,
    limit: int,
    normalize_url: Callable[[str], str],
    base_url: str = "",
) -> tuple[FeedEntry, ...]:
    """Read bounded, distinct browser-openable entries in feed order."""
    entries: list[FeedEntry] = []
    seen: set[str] = set()
    pending = [(root, base_url)]
    while pending and len(entries) < limit:
        node, base = pending.pop()
        if base:
            base = _join(base, node.get(_XML_BASE, ""))
        pending.extend((child, base) for child in reversed(node))
        if local_name(node.tag) not in {"item", "entry"}:
            continue
        title = _child_text(node, ("title",))
        url = _entry_url(node, base, normalize_url)
        entry_id = (_child_text(node, ("guid", "id")) or url)[:2048]
        if not title or not url or entry_id in seen:
            continue
        entries.append(
            FeedEntry(
                id=entry_id,
                title=title[:500],
                url=url,
                author=_child_text(node, ("author", "creator"))[:200],
                published=_parse_timestamp(
                    _child_text(node, ("published", "updated", "pubdate", "date"))
                ),
            )
        )
        seen.add(entry_id)
    return tuple(entries)


def _parse_timestamp(value: str) -> int:
    if not value:
        return 0
    try:
        try:
            parsed = email.utils.parsedate_to_datetime(value)
        except (TypeError, ValueError):
            parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return max(0, int(parsed.timestamp()))
    except (ValueError, OverflowError, OSError):
        return 0
