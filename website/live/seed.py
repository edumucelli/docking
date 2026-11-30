"""Build the live demo's starter shelf and Overview app launchers."""

import json
import sys
from pathlib import Path

from tools.linux.tours.overview_preset import OVERVIEW_ITEMS

STARTER_ITEMS = {
    "applet://applications",
    "firefox-stable.desktop",
    "terminator.desktop",
    "caja.desktop",
    None,  # The tour folder.
    "applet://hydration",
    "applet://screenshot",
    "applet://clock",
    "applet://trash",
    "applet://keyboardlayout",
    "applet://desktop",
}

APPS = {
    "google-chrome": ("Chrome", "google-chrome", "Browser"),
    "firefox-stable": ("Firefox", "firefox", "Browser"),
    "sublime_text": ("Sublime Text", "sublime-text", "Editor"),
    "terminator": ("Terminal", "terminator", "Terminal"),
    "pycharm": ("PyCharm", "pycharm", "Editor"),
    "caja": ("Files", "system-file-manager", "Files"),
}


def seed(output: Path) -> None:
    apps = output / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    assert set(APPS) == {
        item.removesuffix(".desktop")
        for item in OVERVIEW_ITEMS
        if item and item.endswith(".desktop")
    }
    assert STARTER_ITEMS.issubset(OVERVIEW_ITEMS)
    for desktop_id, (name, icon, kind) in APPS.items():
        exec_command = {
            "Terminal": "xterm",
            "Files": 'pcmanfm "/home/user/Tour files"',
        }.get(
            kind,
            "/usr/bin/python3 /usr/lib/docking-demo/desktop.py "
            f'{kind} "{name}" {desktop_id}',
        )
        label = name if kind in {"Terminal", "Files"} else f"{name} (demo)"
        window_class = {"Terminal": "XTerm", "Files": "Pcmanfm"}.get(kind, desktop_id)
        (apps / f"{desktop_id}.desktop").write_text(
            "[Desktop Entry]\nType=Application\n"
            f"Name={label}\nIcon={icon}\nExec={exec_command}\n"
            f"StartupWMClass={window_class}\n",
            encoding="utf-8",
        )
    config = {
        "pinned": [
            item or {"kind": "file", "target": "file:///home/user/Tour%20files"}
            for item in OVERVIEW_ITEMS
            if item in STARTER_ITEMS
        ],
        "icon_size": 32,
        "position": "bottom",
        "hide_mode": "none",
        "zoom_enabled": True,
        "tooltips_enabled": True,
        "stack_unfold": "click",
        "window_preview_thumbnails_enabled": True,
        "window_preview_highlight_thumbnails_on_hover": True,
        "update_check_enabled": False,
        "startup_tips_enabled": False,
        "show_recent_apps": False,
        "applet_prefs": {
            "bluetooth": {"continuous_discovery": False},
            "weather": {"city_display": "Paris, France", "lat": 48.8566, "lng": 2.3522},
        },
    }
    (output / "dock.json").write_text(
        json.dumps(config, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    seed(Path(sys.argv[1]))
