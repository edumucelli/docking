"""Persisted shortcut assignments for pinned items."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import uuid4

_MODIFIERS = {"CTRL", "ALT", "SHIFT", "LOGO", "NUM"}
_KEY_NAME = re.compile(r"[A-Za-z0-9_]+")
_MODIFIER_KEY = re.compile(r"(control|alt|shift|super|meta|hyper)_[lr]")
_REGISTRATION_ID = re.compile(r"[0-9a-f]{32}")


def shortcut_signature(trigger: str) -> tuple[frozenset[str], str]:
    """Compare preferred triggers independently of modifier order and case."""
    *modifiers, key = trigger.strip().split("+")
    return frozenset(part.strip().upper() for part in modifiers), key.strip().lower()


def is_safe_shortcut(trigger: str) -> bool:
    """Apply the recorder's typing-key restrictions to settings loaded from disk."""
    modifiers, key = shortcut_signature(trigger)
    if not modifiers <= _MODIFIERS or not _KEY_NAME.fullmatch(key):
        return False
    if (
        key.upper() in _MODIFIERS
        or key in {"escape", "iso_level3_shift", "mode_switch"}
        or _MODIFIER_KEY.fullmatch(key)
    ):
        return False
    return bool(modifiers & {"CTRL", "ALT", "LOGO"}) or (
        len(key) > 1 and key not in {"space", "return", "tab", "backspace", "delete"}
    )


@dataclass(frozen=True)
class LauncherShortcut:
    trigger: str
    registration_id: str

    @classmethod
    def create(cls, trigger: str) -> LauncherShortcut:
        return cls(trigger=trigger, registration_id=uuid4().hex)

    @classmethod
    def from_raw(cls, raw: object) -> LauncherShortcut | None:
        if isinstance(raw, cls):
            trigger, registration_id = raw.trigger, raw.registration_id
        elif isinstance(raw, dict):
            trigger, registration_id = raw.get("trigger"), raw.get("registration_id")
        else:
            return None
        if (
            isinstance(trigger, str)
            and is_safe_shortcut(trigger)
            and isinstance(registration_id, str)
            and _REGISTRATION_ID.fullmatch(registration_id)
        ):
            return cls(trigger.strip(), registration_id)
        return None
