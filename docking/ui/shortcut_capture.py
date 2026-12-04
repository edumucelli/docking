"""Capture keyboard input and translate it to XDG shortcut syntax.

The portal and X11 fallback share one canonical string form, such as
``CTRL+ALT+space``. GDK events are normalized into that form while standalone
modifier keys and unsafe unmodified typing keys are rejected. The same module
renders canonical values into localized labels without changing the stored
trigger.

The capture button emits lifecycle signals so Preferences can suspend the
active global grab before capture starts and restore it afterward. Losing focus
or pressing Escape cancels capture without overwriting the previous shortcut.
"""

from __future__ import annotations

from typing import ClassVar

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GObject", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GObject, Gtk

from docking.core.launcher_shortcuts import is_safe_shortcut, shortcut_signature
from docking.i18n import _
from docking.platform.desktop.selection import desktop_services
from docking.platform.shortcuts import shortcut_label as shortcut_label

_MODIFIER_KEYVALS = {
    Gdk.KEY_Control_L,
    Gdk.KEY_Control_R,
    Gdk.KEY_Alt_L,
    Gdk.KEY_Alt_R,
    Gdk.KEY_Shift_L,
    Gdk.KEY_Shift_R,
    Gdk.KEY_Super_L,
    Gdk.KEY_Super_R,
    Gdk.KEY_Meta_L,
    Gdk.KEY_Meta_R,
    Gdk.KEY_Hyper_L,
    Gdk.KEY_Hyper_R,
    Gdk.KEY_ISO_Level3_Shift,
    Gdk.KEY_Mode_switch,
}


def is_capturable_shortcut(trigger: str) -> bool:
    if not is_safe_shortcut(trigger):
        return False
    modifiers, _key = shortcut_signature(trigger)
    if modifiers & {"CTRL", "ALT", "LOGO"}:
        return True
    keyval = Gdk.keyval_from_name(trigger.rsplit("+", 1)[-1].strip())
    return not Gdk.keyval_to_unicode(keyval)


def shortcut_from_key_event(keyval: int, state: Gdk.ModifierType) -> str | None:
    """Convert a safe GDK key event to canonical freedesktop syntax."""
    if (
        keyval in _MODIFIER_KEYVALS
        or state & Gdk.ModifierType.MOD5_MASK
        or desktop_services().text_modifier_active()
    ):
        return None
    if keyval == Gdk.KEY_ISO_Left_Tab:
        keyval = Gdk.KEY_Tab
    lowered = Gdk.keyval_to_lower(keyval)
    key_name = Gdk.keyval_name(lowered)
    if not key_name:
        return None

    modifiers: list[str] = []
    if state & Gdk.ModifierType.CONTROL_MASK:
        modifiers.append("CTRL")
    if state & Gdk.ModifierType.MOD1_MASK:
        modifiers.append("ALT")
    if state & Gdk.ModifierType.SHIFT_MASK:
        modifiers.append("SHIFT")
    logo_mask = (
        Gdk.ModifierType.SUPER_MASK
        | Gdk.ModifierType.META_MASK
        | Gdk.ModifierType.HYPER_MASK
        | Gdk.ModifierType.MOD4_MASK
    )
    if state & logo_mask:
        modifiers.append("LOGO")
    trigger = "+".join((*modifiers, key_name))
    return trigger if is_capturable_shortcut(trigger) else None


class ShortcutCaptureButton(Gtk.Button):
    """Capture one safe combination while preserving the prior value on cancel."""

    __gsignals__: ClassVar[dict[str, tuple[object, ...]]] = {
        "shortcut-changed": (
            GObject.SignalFlags.RUN_FIRST,
            None,
            (str,),
        ),
        "capture-started": (
            GObject.SignalFlags.RUN_FIRST,
            None,
            (),
        ),
        "capture-ended": (
            GObject.SignalFlags.RUN_FIRST,
            None,
            (),
        ),
    }

    def __init__(self, *, accessible_name: str | None = None) -> None:
        """Initialize an idle capture button with no stored shortcut."""
        super().__init__()
        self._shortcut = ""
        self._capturing = False
        self.connect("clicked", self._on_clicked)
        self.connect("key-press-event", self._on_key_press)
        self.connect("focus-out-event", self._on_focus_out)
        self.get_accessible().set_name(accessible_name or _("Keyboard Shortcut"))
        self._refresh_label()

    @property
    def capturing(self) -> bool:
        """Return whether the next valid key event will be committed."""
        return self._capturing

    def get_shortcut(self) -> str:
        """Return the canonical stored shortcut string."""
        return self._shortcut

    def set_shortcut(self, shortcut: str) -> None:
        """Set canonical shortcut text without entering capture mode."""
        self._shortcut = str(shortcut).strip()
        if not self._capturing:
            self._refresh_label()

    def begin_capture(self) -> None:
        """Enter capture mode, notify the owner, and claim keyboard focus."""
        if self._capturing:
            return
        self._capturing = True
        self.set_label(_("Press shortcut..."))
        self.emit("capture-started")
        self.grab_focus()

    def cancel_capture(self) -> None:
        """Leave capture mode without changing the stored shortcut."""
        if not self._capturing:
            return
        self._capturing = False
        self._refresh_label()
        self.emit("capture-ended")

    def _commit(self, shortcut: str) -> None:
        """Store one validated shortcut and emit change before capture ends."""
        self._shortcut = shortcut
        self._capturing = False
        self._refresh_label()
        self.emit("shortcut-changed", shortcut)
        self.emit("capture-ended")

    def _refresh_label(self) -> None:
        self.set_label(shortcut_label(self._shortcut))

    def _on_clicked(self, _button: Gtk.Button) -> None:
        if self._capturing:
            self.cancel_capture()
        else:
            self.begin_capture()

    def _on_key_press(self, _button: Gtk.Button, event: Gdk.EventKey) -> bool:
        if not self._capturing:
            return False
        if event.keyval == Gdk.KEY_Escape:
            self.cancel_capture()
            return True
        shortcut = shortcut_from_key_event(event.keyval, event.state)
        if shortcut is None:
            return True
        self._commit(shortcut)
        return True

    def _on_focus_out(self, *_args: object) -> bool:
        if self._capturing:
            self.cancel_capture()
        return False


__all__ = [
    "ShortcutCaptureButton",
    "is_capturable_shortcut",
    "shortcut_from_key_event",
    "shortcut_label",
]
