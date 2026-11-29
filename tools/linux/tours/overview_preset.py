"""The Overview recording's shelf order, also used by the live demo."""

from docking.applets.identity import applet_desktop_id

OVERVIEW_ITEMS = (
    applet_desktop_id("applications"),
    "google-chrome.desktop",
    "firefox-stable.desktop",
    "sublime_text.desktop",
    "terminator.desktop",
    applet_desktop_id("aiusage"),
    "pycharm.desktop",
    "caja.desktop",
    applet_desktop_id("systemmonitor"),
    applet_desktop_id("music"),
    None,  # The demo folder stack.
    applet_desktop_id("devices"),
    applet_desktop_id("hydration"),
    applet_desktop_id("screenshot"),
    applet_desktop_id("weather"),
    applet_desktop_id("clock"),
    applet_desktop_id("session"),
    applet_desktop_id("currencyfx"),
    applet_desktop_id("trash"),
    applet_desktop_id("network"),
    applet_desktop_id("bluetooth"),
    applet_desktop_id("hackernews"),
    applet_desktop_id("battery"),
    applet_desktop_id("certwatch"),
    applet_desktop_id("keyboardlayout"),
    applet_desktop_id("desktop"),
    applet_desktop_id("volume"),
    applet_desktop_id("whatsapp"),
    applet_desktop_id("telegram"),
)
