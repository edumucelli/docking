"""Retain the native Calendar surface between opens in the accelerated demo."""

from datetime import date

from gi.repository import Gtk

from docking.applets.popup import position_popup_near_anchor


def toggle_retained_calendar(popup, anchor):
    """Move a prepared Calendar into or out of the guest screen."""
    if popup is None:
        return False
    parked = getattr(popup, "_browser_calendar_parked", False)
    if not popup.get_visible():
        popup._browser_calendar_parked = False
        return False

    parent = anchor.parent if anchor is not None else None
    browser = getattr(getattr(parent, "renderer", None), "_browser_paint", None)
    frame = popup.get_child()
    calendar = frame.get_child() if isinstance(frame, Gtk.Frame) else None
    today = date.today()
    native = popup.get_window()
    if (
        anchor is None
        or browser is None
        or not browser.blank
        or popup.get_transient_for() != parent
        or popup.has_toplevel_focus()
        or native is None
        or not isinstance(calendar, Gtk.Calendar)
        or calendar.get_date() != (today.year, today.month - 1, today.day)
    ):
        if parked:
            popup._browser_calendar_parked = False
            popup.hide()
        return False

    if parked:
        position_popup_near_anchor(window=popup, anchor=anchor)
        native.raise_()
    else:
        # Keep the mapped X11 pixmap available while moving the popup off-screen.
        width, height = popup.get_size()
        popup.move(-2 * width, -2 * height)
    popup._browser_calendar_parked = not parked
    return True
