"""Tests for the settings window controller."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

try:
    import gi  # noqa: F401
except ModuleNotFoundError:  # pragma: no cover - fallback for non-GI environments
    gi_mock = MagicMock()
    gi_mock.require_version = MagicMock()
    gi_mock.repository.GLib.markup_escape_text.side_effect = lambda text: text
    sys.modules.setdefault("gi", gi_mock)
    sys.modules.setdefault("gi.repository", gi_mock.repository)

import docking.ui.settings as settings_mod
from docking.core.launcher_shortcuts import LauncherShortcut


def _settings_controller(**kwargs):
    """Build a settings controller."""
    kwargs["actions"].dock_shortcut_mode_pending.return_value = False
    kwargs["actions"].dock_shortcut_status.return_value = ""
    kwargs["actions"].dock_shortcut_label.return_value = None
    kwargs.setdefault("application_registry", MagicMock())
    return settings_mod.SettingsWindowController(**kwargs)


def _catalog_entry(*, applet_id, name: str, category=None):
    return settings_mod.AppletMeta(
        id=str(applet_id),
        name=name,
        category=category or settings_mod.AppletCategory.OTHER,
    )


class FakeStyleContext:
    def add_class(self, _name: str) -> None:
        pass


class FakeLabel:
    def __init__(self, label: str = "") -> None:
        self._label = label
        self.markup = None
        self.xalign = 0.0
        self.hexpand = False
        self.margin_top = 0
        self.margin_bottom = 0
        self.line_wrap = False
        self.max_width_chars = -1
        self.tooltip_text = None

    def get_label(self) -> str:
        return self._label

    def set_label(self, value: str) -> None:
        self._label = value

    def set_markup(self, value: str) -> None:
        self.markup = value

    def set_xalign(self, value: float) -> None:
        self.xalign = value

    def set_hexpand(self, value: bool) -> None:
        self.hexpand = value

    def set_line_wrap(self, value: bool) -> None:
        self.line_wrap = value

    def set_margin_top(self, value: int) -> None:
        self.margin_top = value

    def set_margin_bottom(self, value: int) -> None:
        self.margin_bottom = value

    def set_max_width_chars(self, value: int) -> None:
        self.max_width_chars = value

    def set_line_wrap_mode(self, mode: int) -> None:
        pass

    def set_tooltip_text(self, value: str) -> None:
        self.tooltip_text = value

    def get_style_context(self) -> FakeStyleContext:
        return FakeStyleContext()

    def set_size_request(self, width: int, height: int) -> None:
        pass


class FakeBox:
    def __init__(self, **kwargs) -> None:
        self.orientation = kwargs.get("orientation")
        self.children: list[object] = []
        self.sensitive = True
        self.border_width = 0
        self.hexpand = False
        self.size_request = None
        self.margin_start = 0
        self.margin_end = 0
        self.tooltip_text = None
        self.show_count = 0

    def set_sensitive(self, value: bool) -> None:
        self.sensitive = value

    def set_visible(self, value: bool) -> None:
        self.visible = value

    def set_border_width(self, value: int) -> None:
        self.border_width = value

    def set_margin_start(self, value: int) -> None:
        self.margin_start = value

    def set_margin_end(self, value: int) -> None:
        self.margin_end = value

    def set_hexpand(self, value: bool) -> None:
        self.hexpand = value

    def set_size_request(self, width: int, height: int) -> None:
        self.size_request = (width, height)

    def set_tooltip_text(self, value: str) -> None:
        self.tooltip_text = value

    def pack_start(self, child, *_args) -> None:
        self.children.append(child)

    def pack_end(self, child, *_args) -> None:
        self.children.append(child)

    def get_children(self) -> list[object]:
        return list(self.children)

    def remove(self, child) -> None:
        if child in self.children:
            self.children.remove(child)

    def show_all(self) -> None:
        self.show_count += 1


class FakeGrid:
    def __init__(self) -> None:
        self.children: list[object] = []
        self.attachments: list[tuple[object, int, int, int, int]] = []
        self.column_spacing = 0
        self.row_spacing = 0
        self.column_homogeneous = False

    def set_column_spacing(self, value: int) -> None:
        self.column_spacing = value

    def set_row_spacing(self, value: int) -> None:
        self.row_spacing = value

    def set_column_homogeneous(self, value: bool) -> None:
        self.column_homogeneous = value

    def attach(self, child, left: int, top: int, width: int, height: int) -> None:
        self.children.append(child)
        self.attachments.append((child, left, top, width, height))


class FakeWindow:
    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.child = None
        self.callbacks: dict[str, object] = {}
        self.show_count = 0
        self.present_count = 0
        self.destroy_count = 0
        self.position = None
        self.default_size = None

    def set_default_size(self, width: int, height: int) -> None:
        self.default_size = (width, height)

    def set_modal(self, *_args) -> None:
        return

    def set_resizable(self, *_args) -> None:
        return

    def set_position(self, value) -> None:
        self.position = value

    def connect(self, signal: str, callback) -> None:
        self.callbacks[signal] = callback

    def add(self, child) -> None:
        self.child = child

    def set_hexpand(self, value: bool) -> None:
        self.hexpand = value

    def set_size_request(self, width: int, height: int) -> None:
        self.size_request = (width, height)

    def show_all(self) -> None:
        self.show_count += 1

    def present(self) -> None:
        self.present_count += 1

    def destroy(self) -> None:
        self.destroy_count += 1
        callback = self.callbacks.get("destroy")
        if callback is not None:
            callback(self)


class FakeNotebook:
    def __init__(self) -> None:
        self.pages: list[tuple[object, object]] = []
        self.scrollable = False

    def set_scrollable(self, value: bool) -> None:
        self.scrollable = value

    def append_page(self, child, tab_label) -> None:
        self.pages.append((child, tab_label))


class FakeStack:
    def __init__(self) -> None:
        self.pages: list[tuple[object, str, str]] = []

    def add_titled(self, child, name: str, title: str) -> None:
        self.pages.append((child, name, title))


class FakeStackSwitcher:
    def __init__(self) -> None:
        self.stack = None
        self.halign = None

    def set_stack(self, stack) -> None:
        self.stack = stack

    def set_halign(self, value) -> None:
        self.halign = value


class FakeComboBoxText:
    def __init__(self) -> None:
        self.items: list[tuple[str, str]] = []
        self._active_id: str | None = None
        self.callbacks: dict[str, object] = {}
        self.sensitive = True
        self.tooltip_text = None

    def append(self, item_id: str, text: str) -> None:
        self.items.append((item_id, text))

    def remove_all(self) -> None:
        self.items.clear()
        self._active_id = None

    def connect(self, signal: str, callback) -> None:
        self.callbacks[signal] = callback

    def set_active_id(self, value: str) -> None:
        self._active_id = value

    def set_size_request(self, width: int, height: int) -> None:
        pass

    def get_active_id(self) -> str | None:
        return self._active_id

    def emit_changed(self) -> None:
        callback = self.callbacks.get("changed")
        if callback is not None:
            callback(self)

    def set_sensitive(self, value: bool) -> None:
        self.sensitive = value

    def set_tooltip_text(self, value: str) -> None:
        self.tooltip_text = value


class FakeSpinButton:
    def __init__(self) -> None:
        self._value = 0.0
        self.range = None
        self.callbacks: dict[str, object] = {}
        self.properties: dict[str, object] = {}
        self.sensitive = True
        self.tooltip_text = None

    @classmethod
    def new_with_range(cls, minimum, maximum, step):
        spin = cls()
        spin.range = (minimum, maximum, step)
        return spin

    def connect(self, signal: str, callback) -> None:
        self.callbacks[signal] = callback

    def set_property(self, name: str, value: object) -> None:
        self.properties[name] = value

    def set_value(self, value: float) -> None:
        self._value = value

    def get_value(self) -> float:
        return self._value

    def emit_value_changed(self) -> None:
        callback = self.callbacks.get("value-changed")
        if callback is not None:
            callback(self)

    def set_sensitive(self, value: bool) -> None:
        self.sensitive = value

    def set_size_request(self, width: int, height: int) -> None:
        self.size_request = (width, height)

    def set_tooltip_text(self, value: str) -> None:
        self.tooltip_text = value


class FakeScale(FakeSpinButton):
    def __init__(self):
        super().__init__()
        self.marks = []

    @classmethod
    def new_with_range(cls, *_args):
        return cls()

    def set_digits(self, value: int) -> None:
        self.digits = value

    def set_draw_value(self, value: bool) -> None:
        self.draw_value = value

    def set_hexpand(self, value: bool) -> None:
        self.hexpand = value

    def clear_marks(self) -> None:
        self.marks.clear()

    def add_mark(self, value, position, label) -> None:
        self.marks.append((value, position, label))


class FakeSwitch:
    def __init__(self) -> None:
        self._active = False
        self.callbacks: dict[str, object] = {}
        self.sensitive = True
        self.tooltip_text = None

    def connect(self, signal: str, callback, *args) -> None:
        self.callbacks[signal] = (callback, args)

    def set_active(self, active: bool) -> None:
        self._active = active

    def get_active(self) -> bool:
        return self._active

    def emit_notify_active(self) -> None:
        callback, args = self.callbacks["notify::active"]
        callback(self, *args)

    def set_sensitive(self, value: bool) -> None:
        self.sensitive = value

    def set_tooltip_text(self, value: str) -> None:
        self.tooltip_text = value


class FakeCheckButton(FakeSwitch):
    def __init__(self, label: str = "") -> None:
        super().__init__()
        self._label = label
        self.tooltip_text = None
        self.child = None
        self.hexpand = False
        self.size_request = None

    def get_label(self) -> str:
        return self._label

    def set_tooltip_text(self, value: str) -> None:
        self.tooltip_text = value

    def add(self, child) -> None:
        self.child = child

    def set_hexpand(self, value: bool) -> None:
        self.hexpand = value

    def set_size_request(self, width: int, height: int) -> None:
        self.size_request = (width, height)


class FakeButton:
    def __init__(self, label: str = "") -> None:
        self.label = label
        self.callbacks: dict[str, object] = {}
        self.sensitive = True

    def connect(self, signal: str, callback) -> None:
        self.callbacks[signal] = callback

    def click(self) -> None:
        callback = self.callbacks.get("clicked")
        if callback is not None:
            callback(self)

    def set_sensitive(self, value: bool) -> None:
        self.sensitive = value

    def set_label(self, value: str) -> None:
        self.label = value

    def set_tooltip_text(self, value: str | None) -> None:
        self.tooltip_text = value


class FakeEntry:
    def __init__(self) -> None:
        self.text = ""
        self.placeholder = ""
        self.callbacks: dict[str, object] = {}
        self.sensitive = True

    def set_width_chars(self, _value: int) -> None:
        pass

    def set_placeholder_text(self, value: str) -> None:
        self.placeholder = value

    def connect(self, signal: str, callback, *args) -> None:
        self.callbacks[signal] = (callback, args)

    def set_text(self, value: str) -> None:
        self.text = value

    def get_text(self) -> str:
        return self.text

    def set_sensitive(self, value: bool) -> None:
        self.sensitive = value


class FakeShortcutCaptureButton(FakeButton):
    def __init__(self, *, accessible_name=None) -> None:
        super().__init__()
        self.shortcut = ""
        self.capturing = False

    def set_shortcut(self, value: str) -> None:
        self.shortcut = value
        self.label = value

    def get_shortcut(self) -> str:
        return self.shortcut

    def emit_shortcut_changed(self, value: str) -> None:
        self.shortcut = value
        callback = self.callbacks.get("shortcut-changed")
        if callback is not None:
            callback(self, value)


class FakeImage:
    def __init__(self, source: object) -> None:
        self.source = source
        self.pixel_size = None
        self.size_request = None
        self.tooltip_text = None

    @classmethod
    def new_from_icon_name(cls, icon_name: str, icon_size):
        return cls(("icon", icon_name, icon_size))

    @classmethod
    def new_from_pixbuf(cls, pixbuf):
        return cls(("pixbuf", pixbuf))

    def set_pixel_size(self, value: int) -> None:
        self.pixel_size = value

    def set_size_request(self, width: int, height: int) -> None:
        self.size_request = (width, height)

    def set_tooltip_text(self, value: str) -> None:
        self.tooltip_text = value


class FakePixbuf:
    def __init__(self, name: str, width: int = 16, height: int = 16) -> None:
        self.name = name
        self.width = width
        self.height = height

    def get_width(self) -> int:
        return self.width

    def get_height(self) -> int:
        return self.height

    def scale_simple(self, width: int, height: int, _interp) -> FakePixbuf:
        return FakePixbuf(self.name, width=width, height=height)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FakePixbuf):
            return False
        return (
            self.name == other.name
            and self.width == other.width
            and self.height == other.height
        )


class FakeEventBox:
    def __init__(self) -> None:
        self.child = None
        self.visible_window = True
        self.size_request = None
        self.tooltip_text = None
        self.events = 0
        self.callbacks: dict[str, object] = {}

    def set_visible_window(self, value: bool) -> None:
        self.visible_window = value

    def set_size_request(self, width: int, height: int) -> None:
        self.size_request = (width, height)

    def add_events(self, events: int) -> None:
        self.events |= events

    def connect(self, signal: str, callback) -> None:
        self.callbacks[signal] = callback

    def set_tooltip_text(self, value: str) -> None:
        self.tooltip_text = value

    def add(self, child) -> None:
        self.child = child

    def emit_enter(self) -> None:
        callback = self.callbacks.get("enter-notify-event")
        if callback is not None:
            callback(self, object())

    def emit_leave(self) -> None:
        callback = self.callbacks.get("leave-notify-event")
        if callback is not None:
            callback(self, object())


class FakePopover:
    def __init__(self, relative_to) -> None:
        self.relative_to = relative_to
        self.child = None
        self.modal = True
        self.position = None
        self.popup_count = 0
        self.popdown_count = 0
        self.show_all_count = 0

    @classmethod
    def new(cls, relative_to):
        return cls(relative_to)

    def set_modal(self, value: bool) -> None:
        self.modal = value

    def set_position(self, value) -> None:
        self.position = value

    def add(self, child) -> None:
        self.child = child

    def show_all(self) -> None:
        self.show_all_count += 1

    def popup(self) -> None:
        self.popup_count += 1

    def popdown(self) -> None:
        self.popdown_count += 1


class FakeScrolledWindow:
    def __init__(self) -> None:
        self.child = None
        self.policy = None
        self.vexpand = False
        self.propagate_natural_height = None
        self.propagate_natural_width = None

    def set_policy(self, horizontal, vertical) -> None:
        self.policy = (horizontal, vertical)

    def add(self, child) -> None:
        self.child = child

    def set_vexpand(self, value: bool) -> None:
        self.vexpand = value

    def set_hexpand(self, value: bool) -> None:
        self.hexpand = value

    def set_size_request(self, width: int, height: int) -> None:
        self.size_request = (width, height)

    def set_propagate_natural_height(self, value: bool) -> None:
        self.propagate_natural_height = value

    def set_propagate_natural_width(self, value: bool) -> None:
        self.propagate_natural_width = value


class FakeOrientation:
    HORIZONTAL = 0
    VERTICAL = 1


class FakePolicyType:
    NEVER = 0
    AUTOMATIC = 1


class FakeAlign:
    CENTER = 0


class FakeIconSize:
    MENU = 0


class FakePositionType:
    TOP = 0
    BOTTOM = 1


class FakeEventMask:
    ENTER_NOTIFY_MASK = 1
    LEAVE_NOTIFY_MASK = 2


class FakeWindowPosition:
    CENTER = 0


class FakeGtkSettings:
    current = None

    def __init__(self) -> None:
        self.properties = {"gtk-im-module": None}

    @classmethod
    def get_default(cls):
        if cls.current is None:
            cls.current = cls()
        return cls.current

    def get_property(self, name: str):
        return self.properties.get(name)

    def set_property(self, name: str, value: object) -> None:
        self.properties[name] = value


class FakeGtk:
    Window = FakeWindow
    Notebook = FakeNotebook
    Stack = FakeStack
    StackSwitcher = FakeStackSwitcher
    Label = FakeLabel
    Box = FakeBox
    Grid = FakeGrid
    ComboBoxText = FakeComboBoxText
    SpinButton = FakeSpinButton
    Scale = FakeScale
    Switch = FakeSwitch
    CheckButton = FakeCheckButton
    Button = FakeButton
    Entry = FakeEntry
    Image = FakeImage
    EventBox = FakeEventBox
    Popover = FakePopover
    ScrolledWindow = FakeScrolledWindow
    Orientation = FakeOrientation
    PolicyType = FakePolicyType
    Align = FakeAlign
    IconSize = FakeIconSize
    PositionType = FakePositionType
    WindowPosition = FakeWindowPosition
    MessageType = SimpleNamespace(WARNING=1)
    Settings = FakeGtkSettings


class FakeMonitor:
    def __init__(self, height: int = 1080) -> None:
        self.workarea = SimpleNamespace(height=height)

    def get_workarea(self):
        return self.workarea

    def get_geometry(self):
        return self.workarea


class FakeDisplay:
    default = None

    def __init__(self, monitor: FakeMonitor | None = None) -> None:
        self.monitor = monitor or FakeMonitor()

    @classmethod
    def get_default(cls):
        if cls.default is None:
            cls.default = cls()
        return cls.default

    def get_primary_monitor(self):
        return self.monitor

    def get_monitor(self, _index: int):
        return self.monitor

    def get_monitor_at_window(self, _window):
        return self.monitor


class FakeGdk:
    EventMask = FakeEventMask
    Display = FakeDisplay


@pytest.fixture(autouse=True)
def _fake_shortcut_capture(monkeypatch):
    real_shortcut_capture = settings_mod.ShortcutCaptureButton
    monkeypatch.setattr(
        settings_mod,
        "ShortcutCaptureButton",
        FakeShortcutCaptureButton,
    )
    return real_shortcut_capture


def _stack_page_child(stack, index: int):
    child = stack.pages[index][0]
    return child.child if isinstance(child, FakeScrolledWindow) else child


def _parent_window(display: FakeDisplay | None = None):
    return SimpleNamespace(
        get_display=lambda: display or FakeDisplay.get_default(),
        get_window=lambda: object(),
    )


def _config():
    return SimpleNamespace(
        hide_mode="autohide",
        window_preview_thumbnails_enabled=True,
        window_preview_highlight_thumbnails_on_hover=True,
        window_preview_outline_window_on_hover=False,
        window_preview_thumbnail_width=200,
        tooltips_enabled=True,
        left_click_action="toggle",
        middle_click_action="new-window",
        dock_item_click_effects_enabled=True,
        dock_item_click_effect="bounce",
        stack_unfold="click",
        window_list_sort="default",
        show_window_count_numbers=False,
        show_launcher_badges=True,
        show_launcher_progress=True,
        lock_icons=False,
        pinned_only=False,
        current_workspace_only=False,
        active_display=False,
        monitor_index=-1,
        monitor_connector=None,
        anchor_applets=False,
        anchor_files=False,
        zoom_enabled=True,
        theme="default",
        transparency=1.0,
        position="bottom",
        dock_alignment=0.5,
        icon_size=48,
        zoom_percent=1.5,
        hide_delay_ms=0,
        unhide_delay_ms=0,
        update_check_enabled=True,
        update_check_interval_hours=24,
        startup_tips_enabled=True,
        additional_distance_from_edge=0,
        pressure_reveal_enabled=False,
        pressure_threshold=50,
        show_recent_apps=True,
        recent_apps_max=5,
        recent_apps_retention_days=14,
        recent_apps=[],
        show_recent_docs_in_menu=True,
        recent_docs_max=10,
        global_search_enabled=True,
        global_search_shortcut="CTRL+ALT+space",
        launcher_shortcuts={},
        dock_shortcut="",
        global_search_web_engine="duckduckgo",
        save=MagicMock(),
    )


@pytest.fixture(autouse=True)
def _fake_info_icon(monkeypatch):
    # The owned widget subclass must use the same fake GTK tree as its siblings.
    real_info_icon = settings_mod._InfoIcon
    monkeypatch.setattr(settings_mod, "_InfoIcon", FakeEventBox)
    return real_info_icon


class TestSettingsWindowController:
    @pytest.mark.parametrize("import_supported", [False, True])
    def test_show_reuses_single_window_and_builds_tabs(
        self, monkeypatch, import_supported
    ):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        monkeypatch.setattr(
            settings_mod, "dock_import_supported", lambda: import_supported
        )
        review = MagicMock(return_value=None)
        monkeypatch.setattr(settings_mod, "review_dock_import", review)
        file_path = Path("shared-dock.json")
        pick_file = MagicMock(side_effect=[None, file_path])
        monkeypatch.setattr(settings_mod, "choose_docking_config_file", pick_file)
        registry = MagicMock()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
            application_registry=registry,
        )

        controller.show()
        window = controller._window
        assert window is not None
        controller.show()

        assert controller._window is window
        assert window.show_count == 2
        assert window.present_count == 2
        assert window.position == FakeWindowPosition.CENTER
        switcher, stack = window.child.children
        assert isinstance(switcher, FakeStackSwitcher)
        assert switcher.halign == FakeAlign.CENTER
        assert switcher.stack is stack
        expected_tabs = ["Appearance", "Behavior", "Applets", "Updates", "Import"]
        assert [title for _, _, title in stack.pages] == expected_tabs
        tab = _stack_page_child(stack, 4)
        (section,) = tab.children
        header, content = section.children
        assert header.markup == "<b>Import from</b>"
        if import_supported:
            dock_row, file_row = content.children
            label, controls = dock_row.children
            assert label.get_label() == "Another dock"
            actions, help_icon = controls.children
            assert actions.orientation == FakeOrientation.HORIZONTAL
            plank_button, cairo_button = actions.children
            assert plank_button.label == "Plank"
            assert cairo_button.label == "Cairo-Dock"
            assert help_icon.child.source == controller._hide_mode_info.child.source
            assert "Plank Reloaded" in help_icon._docking_info_text
            assert "skipped items" in help_icon._docking_info_text
            for button, kind in ((plank_button, "plank"), (cairo_button, "cairo-dock")):
                button.click()
                review.assert_called_once_with(
                    window,
                    controller._config,
                    registry,
                    first_run=False,
                    kind=kind,
                    file_path=None,
                )
                review.reset_mock()
                assert tab.sensitive
        else:
            (file_row,) = content.children
        label, controls = file_row.children
        browse, help_icon = controls.children
        assert label.get_label() == "Docking file"
        assert browse.label == "Browse…"
        assert help_icon.child.source == controller._hide_mode_info.child.source
        browse.click()
        pick_file.assert_called_once_with(window)
        review.assert_not_called()
        assert tab.sensitive
        browse.click()
        review.assert_called_once_with(
            window,
            controller._config,
            registry,
            first_run=False,
            kind=None,
            file_path=file_path,
        )
        assert tab.sensitive
        assert window.default_size == (
            settings_mod.PREFERENCES_WINDOW_WIDTH_PX,
            settings_mod.PREFERENCES_WINDOW_HEIGHT_PX,
        )
        for page, _, _ in stack.pages:
            assert isinstance(page, FakeScrolledWindow)
            assert page.policy == (FakePolicyType.NEVER, FakePolicyType.AUTOMATIC)
            assert page.vexpand is True
            assert page.propagate_natural_height is False
        assert stack.pages[0][0].propagate_natural_width is True
        assert stack.pages[1][0].propagate_natural_width is True
        assert stack.pages[2][0].propagate_natural_width is False
        assert stack.pages[3][0].propagate_natural_width is True
        appearance_box = _stack_page_child(stack, 0)
        section_labels = [
            child.get_children()[0].markup
            for child in appearance_box.get_children()
            if isinstance(child, FakeBox) and child.get_children()
        ]
        assert section_labels == [
            "<b>Look</b>",
            "<b>Placement</b>",
            "<b>Preview</b>",
            "<b>Monitor</b>",
            "<b>Layout</b>",
        ]
        preview_section = appearance_box.get_children()[2]
        layout_section = appearance_box.get_children()[4]
        edit_row = layout_section.get_children()[1].get_children()[-1]
        assert edit_row.get_children()[0].get_label() == "Pinned Items"
        edit_button = edit_row.get_children()[1]
        assert edit_button.label == "Edit Layout…"
        editor = MagicMock()
        editor.return_value.run.return_value = False
        monkeypatch.setattr(settings_mod, "DockLayoutEditor", editor)
        edit_button.click()
        editor.assert_called_once_with(
            window, controller._config, controller._model, registry
        )
        editor.return_value.run.assert_called_once_with()
        pinned_row = layout_section.get_children()[1].get_children()[0]
        assert pinned_row.get_children()[0].get_label() == "Pinned Only"
        assert (
            pinned_row.get_children()[1].get_children()[0]
            is controller._pinned_only_switch
        )
        assert [
            row.get_children()[0].get_label()
            for row in preview_section.get_children()[1].get_children()
        ] == [
            "Display Window Preview Thumbnails",
            "Outline Thumbnail on Hover",
            "Outline Window on Preview Hover",
            "Thumbnail Width",
        ]
        behavior_box = _stack_page_child(stack, 1)
        behavior_labels = [
            child.get_children()[0].markup
            for child in behavior_box.get_children()
            if isinstance(child, FakeBox) and child.get_children()
        ]
        assert behavior_labels == [
            "<b>Mouse</b>",
            "<b>Behavior</b>",
            "<b>Stacks</b>",
            "<b>Recent Apps</b>",
            "<b>Recent Documents</b>",
            "<b>Global Search</b>",
        ]
        updates_box = _stack_page_child(stack, 3)
        updates_labels = [
            child.get_children()[0].markup
            for child in updates_box.get_children()
            if isinstance(child, FakeBox) and child.get_children()
        ]
        assert updates_labels == ["<b>Update Checks</b>"]

    def test_captured_search_shortcut_is_saved_and_applied(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        actions = MagicMock()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=actions,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
            config=config,
        )
        controller.show()
        capture = controller._global_search_shortcut_entry

        assert capture.get_shortcut() == "CTRL+ALT+space"
        capture.callbacks["capture-started"](capture)
        actions.suspend_shortcuts.assert_called_once_with()
        capture.emit_shortcut_changed("CTRL+LOGO+space")
        capture.callbacks["capture-ended"](capture)

        assert config.global_search_shortcut == "CTRL+LOGO+space"
        config.save.assert_called()
        actions.refresh_search_settings.assert_called()
        actions.resume_shortcuts.assert_called_once_with()

        config.launcher_shortcuts["example.desktop"] = LauncherShortcut.create(
            "CTRL+ALT+j"
        )
        notice = MagicMock()
        monkeypatch.setattr(controller, "_show_message", notice)
        monkeypatch.setattr(settings_mod.GLib, "idle_add", lambda fn, *args: fn(*args))
        config.save.reset_mock()
        capture.emit_shortcut_changed("ALT+CTRL+j")
        assert (
            capture.get_shortcut() == config.global_search_shortcut == "CTRL+LOGO+space"
        )
        config.save.assert_not_called()
        notice.assert_called_once()

    def test_dock_shortcut_capture_and_mode_wait_for_registration(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        actions = MagicMock()
        actions.dock_shortcut_active.return_value = False
        controller = _settings_controller(
            parent=_parent_window(),
            actions=actions,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
            config=config,
        )
        actions.request_dock_shortcut_mode.side_effect = lambda: setattr(
            actions.dock_shortcut_mode_pending, "return_value", True
        )
        controller.show()
        capture = controller._dock_shortcut_entry
        assert not controller._dock_shortcut_row.visible
        controller._hide_mode_combo.set_active_id("shortcut-only")
        controller._hide_mode_combo.emit_changed()
        assert controller._dock_shortcut_row.visible
        assert capture.tooltip_text is None
        capture.callbacks["capture-started"](capture)
        capture.emit_shortcut_changed("CTRL+ALT+d")
        capture.callbacks["capture-ended"](capture)
        assert config.dock_shortcut == "CTRL+ALT+d"
        actions.suspend_shortcuts.assert_called_once()
        actions.resume_shortcuts.assert_called_once()
        actions.refresh_dock_shortcut_settings.assert_called_once()
        actions.request_dock_shortcut_mode.assert_called_once()
        assert config.hide_mode == "autohide"
        assert controller._hide_mode_combo.get_active_id() == "shortcut-only"
        config.hide_mode = "shortcut-only"
        actions.dock_shortcut_active.return_value = True
        actions.dock_shortcut_mode_pending.return_value = False
        controller._update_dock_shortcut_status()
        assert controller._hide_mode_combo.get_active_id() == "shortcut-only"
        assert controller._unhide_delay_spin.sensitive is False
        assert controller._pressure_reveal_switch.sensitive is False
        actions.request_dock_shortcut_mode.assert_called_once()
        actions.dock_shortcut_label.return_value = "Super+J"
        controller._update_dock_shortcut_status()
        assert capture.label == "Super+J"
        assert capture.get_shortcut() == "CTRL+ALT+d"
        capture.capturing = True
        capture.set_label("Press shortcut...")
        controller._update_dock_shortcut_status()
        assert capture.label == "Press shortcut..."
        capture.capturing = False
        actions.dock_shortcut_status.return_value = "Shortcut already in use"
        controller._update_dock_shortcut_status()
        assert capture.tooltip_text == "Shortcut already in use"

    def test_pending_shortcut_mode_can_be_cancelled_by_retaining_current_mode(
        self, monkeypatch
    ):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        actions = MagicMock()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=actions,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
            config=config,
        )
        actions.request_dock_shortcut_mode.side_effect = lambda: setattr(
            actions.dock_shortcut_mode_pending, "return_value", True
        )
        actions.cancel_dock_shortcut_mode.side_effect = lambda: setattr(
            actions.dock_shortcut_mode_pending, "return_value", False
        )
        controller.show()
        assert not controller._dock_shortcut_row.visible
        combo = controller._hide_mode_combo
        combo.set_active_id("shortcut-only")
        combo.emit_changed()
        assert config.hide_mode == "autohide"
        assert combo.get_active_id() == "shortcut-only"
        assert controller._dock_shortcut_row.visible
        controller._update_dock_shortcut_status()
        assert combo.get_active_id() == "shortcut-only"
        assert controller._dock_shortcut_row.visible
        combo.set_active_id("autohide")
        combo.emit_changed()
        actions.cancel_dock_shortcut_mode.assert_called_once()
        assert config.hide_mode == "autohide"
        controller._update_dock_shortcut_status()
        assert combo.get_active_id() == "autohide"
        assert not controller._dock_shortcut_row.visible

    @pytest.mark.parametrize(
        "mode", settings_mod.SettingsWindowController._HIDE_MODE_DESCRIPTIONS
    )
    def test_dock_shortcut_row_only_appears_in_shortcut_mode(self, monkeypatch, mode):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        config.hide_mode = mode
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
            config=config,
        )
        controller.show()
        assert controller._dock_shortcut_row.visible == (mode == "shortcut-only")

    def test_shortcut_status_is_concise_secondary_text(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        actions = MagicMock()
        actions.search_shortcut_status.return_value = "Assigned: Super+Space"
        actions.search_shortcut_status_summary.return_value = "Active"
        controller = _settings_controller(
            parent=_parent_window(),
            actions=actions,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
            config=_config(),
        )

        controller.show()

        assert controller._global_search_shortcut_box.children == [
            controller._global_search_shortcut_entry,
            controller._global_search_status_label,
        ]
        assert controller._global_search_status_label.get_label() == (
            "Shortcut Status: Active"
        )
        assert controller._global_search_status_label.tooltip_text == (
            "Assigned: Super+Space"
        )

        actions.search_shortcut_status.return_value = "Permission denied"
        actions.search_shortcut_status_summary.return_value = "Denied"
        controller._update_search_shortcut_status()

        assert controller._global_search_status_label.get_label() == (
            "Shortcut Status: Denied"
        )
        assert controller._global_search_status_label.tooltip_text == (
            "Permission denied"
        )

    def test_close_unsubscribes_status_listener_and_destroys_window_once(
        self,
        monkeypatch,
    ):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        listeners = []
        actions = MagicMock()
        actions.search_shortcut_status.return_value = "Assigned: Super+Space"
        actions.search_shortcut_status_summary.return_value = "Active"

        def subscribe(listener):
            listeners.append(listener)
            subscribed = True

            def unsubscribe():
                nonlocal subscribed
                if not subscribed:
                    return
                subscribed = False
                listeners.remove(listener)

            return unsubscribe

        actions.add_search_shortcut_status_listener.side_effect = subscribe
        controller = _settings_controller(
            parent=_parent_window(),
            actions=actions,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
            config=_config(),
        )
        controller.show()
        window = controller._window
        assert window is not None
        assert len(listeners) == 1

        actions.search_shortcut_status.return_value = "Permission denied"
        actions.search_shortcut_status_summary.return_value = "Denied"
        listeners[0]()
        assert controller._global_search_status_label.get_label() == (
            "Shortcut Status: Denied"
        )

        controller.close()
        controller.close()

        assert listeners == []
        assert controller._window is None
        assert window.destroy_count == 1
        actions.search_shortcut_status.return_value = "Unexpected callback"
        actions.search_shortcut_status_summary.return_value = "Failed"
        for listener in tuple(listeners):
            listener()
        assert controller._global_search_status_label.get_label() == (
            "Shortcut Status: Denied"
        )

    def test_web_search_engine_setting_is_bound(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        actions = MagicMock()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=actions,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
            config=config,
        )
        controller.show()

        controller._global_search_web_engine_combo.set_active_id("google")
        controller._global_search_web_engine_combo.emit_changed()
        assert config.global_search_web_engine == "google"
        assert controller._global_search_web_engine_combo.sensitive

    def test_window_height_is_clamped_to_monitor_workarea(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        workarea = SimpleNamespace(height=360)
        monitor = SimpleNamespace(get_workarea=lambda: workarea)
        display = SimpleNamespace(get_monitor_at_window=lambda _window: monitor)
        parent = SimpleNamespace(
            get_display=lambda: display,
            get_window=lambda: object(),
        )
        controller = _settings_controller(
            parent=parent,
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )

        controller.show()

        assert controller._window.default_size == (
            settings_mod.PREFERENCES_WINDOW_WIDTH_PX,
            288,
        )

    def test_numeric_spin_buttons_use_simple_im_context(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        FakeGtkSettings.current = None
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )

        controller.show()

        assert controller._icon_size_spin.properties["im-module"] == (
            "gtk-im-context-simple"
        )
        assert controller._zoom_percent_spin.properties["im-module"] == (
            "gtk-im-context-simple"
        )
        assert controller._hide_delay_spin.properties["im-module"] == (
            "gtk-im-context-simple"
        )
        assert controller._unhide_delay_spin.properties["im-module"] == (
            "gtk-im-context-simple"
        )
        assert FakeGtkSettings.get_default().properties["gtk-im-module"] is None

    def test_hide_controls_exist_only_in_behavior_tab(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )

        controller.show()
        stack = controller._window.child.children[1]
        appearance_box = _stack_page_child(stack, 0)
        behavior_box = _stack_page_child(stack, 1)

        def row_labels(tab_box):
            labels = []
            for section in tab_box.get_children():
                if not isinstance(section, FakeBox):
                    continue
                children = section.get_children()
                if len(children) < 2 or not isinstance(children[1], FakeBox):
                    continue
                content = children[1]
                for row in content.get_children():
                    if isinstance(row, FakeBox) and row.get_children():
                        title = row.get_children()[0]
                        if isinstance(title, FakeLabel):
                            labels.append(title.get_label())
            return labels

        appearance_rows = row_labels(appearance_box)
        behavior_rows = row_labels(behavior_box)

        assert "Hide Mode" not in appearance_rows
        assert "Hide Delay" not in appearance_rows
        assert "Unhide Delay" not in appearance_rows
        assert "Open On" not in appearance_rows
        assert "Follow Cursor" in appearance_rows
        assert "Monitor" in appearance_rows
        assert "Hide Mode" in behavior_rows
        assert "Hide Delay" in behavior_rows
        assert "Unhide Delay" in behavior_rows
        assert "Open On" in behavior_rows

    def test_appearance_and_behavior_rows_have_visible_info_icons(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )

        controller.show()
        stack = controller._window.child.children[1]
        appearance_box = _stack_page_child(stack, 0)
        behavior_box = _stack_page_child(stack, 1)

        def rows_by_label(tab_box):
            rows = {}
            for section in tab_box.get_children():
                if not isinstance(section, FakeBox):
                    continue
                children = section.get_children()
                if len(children) < 2 or not isinstance(children[1], FakeBox):
                    continue
                for row in children[1].get_children():
                    if not isinstance(row, FakeBox) or len(row.get_children()) < 2:
                        continue
                    title = row.get_children()[0]
                    if isinstance(title, FakeLabel):
                        rows[title.get_label()] = row
            return rows

        appearance_rows = rows_by_label(appearance_box)
        behavior_rows = rows_by_label(behavior_box)
        rows = {**appearance_rows, **behavior_rows}
        existing_info_rows = {
            "Extra Distance from Edge",
            "Hide Mode",
            "Monitor",
            "Pressure Threshold",
        }
        expected_tooltip_rows = {
            "Theme",
            "Icon Size",
            "Transparency",
            "Zoom",
            "Zoom Percent",
            "Show Tooltips",
            "Display Window Preview Thumbnails",
            "Show Window Counts",
            "Application Badges",
            "Application Progress",
            "Position",
            "Alignment",
            "Follow Cursor",
            "Current Workspace Only",
            "Lock Positions",
            "Anchor Applets to End",
            "Anchor Files to End",
            "Left Click",
            "Middle Click",
            "Enable Effects When Clicking Dock Items",
            "Click Effect",
            "Window List Sort",
            "Hide Delay",
            "Unhide Delay",
            "Pressure Reveal",
            "Show Startup Tips",
            "Open On",
        }

        for label in expected_tooltip_rows:
            row = rows[label]
            title, control = row.get_children()[:2]
            assert title.tooltip_text is None
            assert isinstance(control, FakeBox)
            control_children = control.get_children()
            assert len(control_children) == 2
            assert isinstance(control_children[1], FakeEventBox)
            assert control_children[1]._docking_info_label.get_label()

        for label in existing_info_rows:
            row = rows[label]
            title, control = row.get_children()[:2]
            assert row.tooltip_text is None
            assert title.tooltip_text is None
            assert getattr(control, "tooltip_text", None) is None

    def test_monitor_selector_saves_connector_and_repositions(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        runtime.get_monitor_choices.return_value = [
            SimpleNamespace(label="Display 1 - eDP-1", index=0, connector="eDP-1"),
            SimpleNamespace(label="Display 2 - DP-1", index=1, connector="DP-1"),
        ]
        runtime.current_monitor_choice.return_value = 0
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._monitor_combo.set_active_id("1")
        controller._monitor_combo.emit_changed()

        assert config.monitor_index == 1
        assert config.monitor_connector == "DP-1"
        config.save.assert_called_once()
        runtime.reposition.assert_called_once()

    def test_follow_cursor_disables_monitor_selector_without_clearing_target(
        self, monkeypatch
    ):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        runtime.get_monitor_choices.return_value = [
            SimpleNamespace(label="Display 1 - eDP-1", index=0, connector="eDP-1"),
            SimpleNamespace(label="Display 2 - DP-1", index=1, connector="DP-1"),
        ]
        runtime.current_monitor_choice.return_value = 1
        config = _config()
        config.monitor_index = 1
        config.monitor_connector = "DP-1"
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._active_display_switch.set_active(True)
        controller._active_display_switch.emit_notify_active()

        assert config.active_display is True
        assert config.monitor_index == 1
        assert config.monitor_connector == "DP-1"
        assert controller._monitor_combo.sensitive is False
        runtime.set_active_display.assert_called_once_with(True)
        runtime.reposition.assert_called_once()

    def test_pressure_threshold_uses_info_icon_tooltip(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )

        controller.show()
        stack = controller._window.child.children[1]
        behavior_box = _stack_page_child(stack, 1)

        pressure_row = None
        for section in behavior_box.get_children():
            if not isinstance(section, FakeBox):
                continue
            children = section.get_children()
            if len(children) < 2 or not isinstance(children[1], FakeBox):
                continue
            for row in children[1].get_children():
                if not isinstance(row, FakeBox) or not row.get_children():
                    continue
                title = row.get_children()[0]
                if isinstance(title, FakeLabel) and title.get_label() == (
                    "Pressure Threshold"
                ):
                    pressure_row = row
                    break

        assert pressure_row is not None
        pressure_box = pressure_row.get_children()[1]
        assert isinstance(pressure_box, FakeBox)
        assert pressure_box.get_children() == [
            controller._pressure_threshold_scale,
            controller._pressure_threshold_info,
        ]
        assert isinstance(controller._pressure_threshold_info, FakeEventBox)
        assert controller._pressure_threshold_info.tooltip_text is None
        assert controller._pressure_threshold_info.events == (
            FakeEventMask.ENTER_NOTIFY_MASK | FakeEventMask.LEAVE_NOTIFY_MASK
        )
        assert "cursor pressure" in (
            controller._pressure_threshold_info._docking_info_label.get_label()
        )

        controller._pressure_threshold_info.emit_enter()
        popover = controller._pressure_threshold_info._docking_info_popover
        assert isinstance(popover.child, FakeBox)
        assert popover.child.border_width == settings_mod.INFO_POPOVER_PADDING_PX
        assert popover.child.get_children() == [
            controller._pressure_threshold_info._docking_info_label
        ]
        assert popover.show_all_count == 1
        assert popover.popup_count == 1
        controller._pressure_threshold_info.emit_leave()
        assert popover.popdown_count == 1

    def test_alignment_controls_save_and_follow_orientation(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "load_catalog_icon", lambda **_kwargs: None)
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        actions = MagicMock()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=actions,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
            config=config,
        )
        controller.show()
        scale = controller._dock_alignment_scale
        assert scale.get_value() == 50
        assert [mark[2] for mark in scale.marks] == ["Left", "Center", "Right"]

        scale.set_value(25)
        scale.emit_value_changed()
        controller._position_combo.set_active_id("left")
        controller._position_combo.emit_changed()

        assert config.dock_alignment == 0.25
        assert [mark[2] for mark in scale.marks] == ["Top", "Center", "Bottom"]
        assert config.save.call_count == 2
        assert actions.reposition.call_count == 2
        controller.show()
        assert scale.get_value() == 25

    def test_theme_change_updates_config_and_runtime(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        base_theme = MagicMock()
        applied_theme = object()
        base_theme.with_opacity.return_value = applied_theme
        monkeypatch.setattr(settings_mod.Theme, "load", lambda name, size: base_theme)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        widget = controller._theme_combo
        widget.set_active_id("slate")
        widget.emit_changed()

        assert config.theme == "slate"
        config.save.assert_called_once()
        base_theme.with_opacity.assert_called_once_with(config.transparency)
        runtime.set_theme.assert_called_once_with(applied_theme)
        runtime.reposition.assert_called_once()
        runtime.queue_draw.assert_called_once()

    def test_transparency_change_updates_config_and_runtime(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        base_theme = MagicMock()
        applied_theme = object()
        base_theme.with_opacity.return_value = applied_theme
        monkeypatch.setattr(settings_mod.Theme, "load", lambda name, size: base_theme)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._transparency_scale.set_value(65)
        controller._transparency_scale.emit_value_changed()

        assert config.transparency == 0.65
        config.save.assert_called_once()
        base_theme.with_opacity.assert_called_once_with(0.65)
        runtime.set_theme.assert_called_once_with(applied_theme)
        runtime.queue_draw.assert_called_once()
        runtime.reposition.assert_not_called()

    def test_mouse_click_action_bindings_update_config(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._left_click_combo.set_active_id("most-recent")
        controller._left_click_combo.emit_changed()
        controller._middle_click_combo.set_active_id("close-focused")
        controller._middle_click_combo.emit_changed()

        assert config.left_click_action == "most-recent"
        assert config.middle_click_action == "close-focused"
        assert config.save.call_count == 2
        runtime.assert_not_called()

    def test_stack_unfold_binding_updates_config(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._stack_unfold_combo.set_active_id("hover")
        controller._stack_unfold_combo.emit_changed()

        assert config.stack_unfold == "hover"
        config.save.assert_called_once()
        runtime.assert_not_called()

    def test_window_list_sort_binding_updates_config(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._window_list_sort_combo.set_active_id("alphabetical")
        controller._window_list_sort_combo.emit_changed()

        assert config.window_list_sort == "alphabetical"
        config.save.assert_called_once()

    def test_show_window_count_numbers_binding_updates_config_and_redraws(
        self, monkeypatch
    ):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod,
            "load_catalog_icon",
            lambda applet_id, size: None,
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._window_count_numbers_switch.set_active(True)
        controller._window_count_numbers_switch.emit_notify_active()

        assert config.show_window_count_numbers is True
        config.save.assert_called_once()
        runtime.queue_draw.assert_called_once()

    def test_launcher_overlay_bindings_update_config_and_reconcile_model(
        self, monkeypatch
    ):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod,
            "load_catalog_icon",
            lambda applet_id, size: None,
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        actions = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=actions,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._launcher_badges_switch.set_active(False)
        controller._launcher_badges_switch.emit_notify_active()
        controller._launcher_progress_switch.set_active(False)
        controller._launcher_progress_switch.emit_notify_active()

        assert config.show_launcher_badges is False
        assert config.show_launcher_progress is False
        assert config.save.call_count == 2
        assert actions.refresh_launcher_overlay_visibility.call_count == 2

    @pytest.mark.parametrize("effect", ["bounce", "pulse", "wobble"])
    def test_dock_item_click_effect_switch_controls_selector(self, monkeypatch, effect):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "load_catalog_icon", lambda **_kwargs: None)
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        actions = MagicMock()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=actions,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
            config=config,
        )

        controller.show()
        selector = controller._dock_item_click_effect_combo
        switch = controller._dock_item_click_effects_enabled_switch
        assert selector.items == [
            ("bounce", "Bounce"),
            ("pulse", "Pulse"),
            ("wobble", "Wobble"),
        ]
        assert selector.get_active_id() == "bounce"
        assert selector.sensitive is True

        selector.set_active_id(effect)
        selector.emit_changed()
        assert config.dock_item_click_effect == effect
        config.save.reset_mock()
        actions.queue_draw.reset_mock()

        switch.set_active(False)
        switch.emit_notify_active()
        assert config.dock_item_click_effects_enabled is False
        assert selector.sensitive is False
        assert selector.get_active_id() == effect

        switch.set_active(True)
        switch.emit_notify_active()
        assert config.dock_item_click_effects_enabled is True
        assert selector.sensitive is True
        assert selector.get_active_id() == effect
        assert config.save.call_count == 2
        assert actions.queue_draw.call_count == 2

    def test_pinned_only_persists_and_notifies_layout_without_rebuilding(
        self, monkeypatch
    ):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda *_args, **_kwargs: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        model = SimpleNamespace(
            pinned_items=[],
            get_applet=lambda _desktop_id: None,
            notify=MagicMock(),
            rebuild_recent_apps=MagicMock(),
        )
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=model,
            config=config,
        )
        controller.show()
        model.notify.assert_not_called()
        for value in (True, False):
            controller._pinned_only_switch.set_active(value)
            controller._pinned_only_switch.emit_notify_active()
            assert config.pinned_only is value
        assert config.save.call_count == 2
        assert model.notify.call_count == 2
        model.rebuild_recent_apps.assert_not_called()

    def test_current_workspace_only_updates_surface_scope(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod,
            "load_catalog_icon",
            lambda applet_id, size: None,
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._workspace_only_switch.set_active(True)
        controller._workspace_only_switch.emit_notify_active()

        assert config.current_workspace_only is True
        config.save.assert_called_once()
        runtime.set_current_workspace_only.assert_called_once_with(True)
        runtime.queue_draw.assert_not_called()

    def test_hide_mode_change_updates_runtime(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        widget = controller._hide_mode_combo
        widget.set_active_id("none")
        widget.emit_changed()

        assert config.hide_mode == "none"
        runtime.on_hide_mode_changed.assert_called_once()

    @pytest.mark.parametrize("mode", ["none", "always-behind"])
    def test_binding_sync_updates_dependent_sensitivity(self, monkeypatch, mode):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        config.hide_mode = mode
        config.zoom_enabled = False
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()

        assert controller._hide_delay_spin.sensitive is False
        assert controller._unhide_delay_spin.sensitive is False
        assert controller._zoom_percent_spin.sensitive is False
        if mode == "always-behind":
            assert controller._hide_mode_combo.get_active_id() == "always-behind"
            assert (
                "always-behind",
                settings_mod._("Always behind"),
            ) in controller._hide_mode_combo.items
            assert not controller._pressure_reveal_switch.sensitive
            assert not controller._pressure_threshold_scale.sensitive

    @pytest.mark.parametrize(
        ("window_preview_thumbnails_enabled", "expected_sensitive"),
        [(True, True), (False, False)],
    )
    def test_thumbnail_controls_follow_window_preview_thumbnails_enabled_switch(
        self, monkeypatch, window_preview_thumbnails_enabled, expected_sensitive
    ):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        config.window_preview_thumbnails_enabled = window_preview_thumbnails_enabled
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
            window_outline_supported=True,
        )

        controller.show()

        switch = controller._window_preview_highlight_thumbnails_on_hover_switch
        outline_switch = controller._preview_outline_switch
        assert switch.sensitive is expected_sensitive
        assert outline_switch.sensitive is expected_sensitive
        assert (
            controller._window_preview_thumbnail_width_spin.sensitive
            is expected_sensitive
        )

        enabled_switch = controller._window_preview_thumbnails_enabled_switch
        for enabled in (
            not window_preview_thumbnails_enabled,
            window_preview_thumbnails_enabled,
        ):
            enabled_switch.set_active(enabled)
            enabled_switch.emit_notify_active()

            assert config.window_preview_thumbnails_enabled is enabled
            assert switch.sensitive is enabled
            assert outline_switch.sensitive is enabled
            assert controller._window_preview_thumbnail_width_spin.sensitive is enabled
            assert config.window_preview_highlight_thumbnails_on_hover is True
            assert config.window_preview_thumbnail_width == 200

    def test_thumbnail_outline_switch_persists_to_config(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._window_preview_highlight_thumbnails_on_hover_switch.set_active(
            False
        )
        controller._window_preview_highlight_thumbnails_on_hover_switch.emit_notify_active()

        assert config.window_preview_highlight_thumbnails_on_hover is False

    def test_thumbnail_width_spin_range_and_persistence(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        spin = controller._window_preview_thumbnail_width_spin
        assert spin.range == (120, 400, 10)
        assert spin.get_value() == 200
        spin.set_value(320)
        spin.emit_value_changed()

        assert config.window_preview_thumbnail_width == 320

    @pytest.mark.parametrize(
        ("supported", "previews_enabled", "expected_sensitive"),
        [(True, True, True), (True, False, False), (False, True, False)],
    )
    def test_preview_outline_switch_sensitivity(
        self, monkeypatch, supported, previews_enabled, expected_sensitive
    ):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        config.window_preview_thumbnails_enabled = previews_enabled
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
            window_outline_supported=supported,
        )

        controller.show()

        assert controller._preview_outline_switch.sensitive is expected_sensitive

    def test_preview_outline_switch_persists_to_config(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
            window_outline_supported=True,
        )

        controller.show()
        controller._preview_outline_switch.set_active(True)
        controller._preview_outline_switch.emit_notify_active()

        assert config.window_preview_outline_window_on_hover is True

    def test_binding_change_updates_config_once_and_runtime(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        save_before = config.save.call_count
        controller._zoom_enabled_switch.set_active(False)
        controller._zoom_enabled_switch.emit_notify_active()

        assert config.zoom_enabled is False
        assert config.save.call_count == save_before + 1
        runtime.queue_draw.assert_called_once()
        assert controller._zoom_percent_spin.sensitive is False

    def test_updates_tab_controls_preferences_and_runtime_actions(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        monkeypatch.setattr(
            settings_mod,
            "load_state",
            lambda: SimpleNamespace(
                last_seen_version="", last_checked_at="", last_result=""
            ),
        )
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller.show()
        controller._update_check_switch.set_active(False)
        controller._update_check_switch.emit_notify_active()
        controller._update_interval_combo.set_active_id("168")
        controller._update_interval_combo.emit_changed()

        assert config.update_check_enabled is False
        assert config.update_check_interval_hours == 168
        assert config.save.call_count == 2
        assert controller._update_status_label.get_label() == "Not checked yet"

        updates_box = _stack_page_child(controller._window.child.children[1], 3)
        actions_row = updates_box.children[0].children[1].children[3]
        actions_box = actions_row.children[1]
        check_now, view_releases = actions_box.children
        check_now.click()
        view_releases.click()

        runtime.check_for_updates_now.assert_called_once()
        runtime.open_releases_page.assert_called_once()

    def test_applet_toggle_adds_and_removes_items(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(
            settings_mod,
            "get_applet_catalog",
            lambda: {
                "clock": _catalog_entry(
                    applet_id="clock",
                    name="Clock",
                ),
            },
        )
        model = MagicMock()
        model.pinned_items = []
        model.get_applet.return_value = None
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=model,
            config=_config(),
        )

        on_widget = FakeCheckButton(label="Clock")
        on_widget.set_active(True)
        controller._on_applet_toggled(on_widget, "clock")
        model.add_applet.assert_called_once_with("clock")

        off_widget = FakeCheckButton(label="Clock")
        off_widget.set_active(False)
        controller._on_applet_toggled(off_widget, "clock")
        model.remove_applet.assert_called_once_with("applet://clock")

    def test_applet_tab_uses_checkbox_grid_per_category(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod,
            "load_catalog_icon",
            lambda applet_id, size: FakePixbuf(f"{applet_id}:{size}"),
        )
        monkeypatch.setattr(
            settings_mod,
            "get_applet_catalog",
            lambda: {
                "clock": _catalog_entry(
                    applet_id="clock",
                    name="Clock",
                    category=settings_mod.AppletCategory.PRODUCTIVITY,
                ),
                "weather": _catalog_entry(
                    applet_id="weather",
                    name="Weather",
                    category=settings_mod.AppletCategory.INFORMATION,
                ),
            },
        )
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )

        controller.show()

        applets_scroller = controller._window.child.children[1].pages[2][0]
        applets_box = applets_scroller.child
        section_headers = [
            child for child in applets_box.children if isinstance(child, FakeLabel)
        ]
        applet_grids = [
            child for child in applets_box.children if isinstance(child, FakeGrid)
        ]
        assert len(section_headers) == 2
        assert all(header.markup is not None for header in section_headers)
        assert len(applet_grids) == 2
        assert all(grid.column_spacing == 16 for grid in applet_grids)
        assert all(grid.row_spacing == 8 for grid in applet_grids)
        assert all(grid.column_homogeneous is True for grid in applet_grids)
        first_grid = applet_grids[0]
        assert [attachment[1:3] for attachment in first_grid.attachments] == [
            (0, 0),
            (1, 0),
            (2, 0),
        ]
        assert isinstance(first_grid.attachments[1][0], FakeBox)
        assert isinstance(first_grid.attachments[2][0], FakeBox)
        second_grid = applet_grids[1]
        assert [attachment[1:3] for attachment in second_grid.attachments] == [
            (0, 0),
            (1, 0),
            (2, 0),
        ]
        assert isinstance(second_grid.attachments[1][0], FakeBox)
        assert isinstance(second_grid.attachments[2][0], FakeBox)
        first_check = first_grid.children[0]
        assert isinstance(first_check, FakeCheckButton)
        assert isinstance(first_check.child, FakeBox)
        assert isinstance(first_check.child.children[0], FakeImage)
        image = first_check.child.children[0]
        assert image.source[0] == "pixbuf"
        assert image.source[1].name == f"clock:{settings_mod.APPLET_LIST_ICON_PX}"
        assert image.pixel_size == settings_mod.APPLET_LIST_ICON_PX
        assert isinstance(first_check.child.children[1], FakeLabel)
        assert first_check.child.children[1].get_label() == "Clock"

    def test_applet_tab_uses_catalog_icon_assets(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        catalog_loader = MagicMock(return_value=FakePixbuf("clock"))
        monkeypatch.setattr(settings_mod, "load_catalog_icon", catalog_loader)
        monkeypatch.setattr(
            settings_mod,
            "get_applet_catalog",
            lambda: {
                "clock": _catalog_entry(applet_id="clock", name="Clock"),
            },
        )
        model = SimpleNamespace(
            pinned_items=[],
            get_applet=lambda _desktop_id: SimpleNamespace(
                item=SimpleNamespace(icon=FakePixbuf("live-clock", width=32, height=32))
            ),
        )
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=model,
            config=_config(),
        )

        controller.show()

        applets_scroller = controller._window.child.children[1].pages[2][0]
        first_check = applets_scroller.child.children[1].children[0]
        assert first_check.child.children[0].source == (
            "pixbuf",
            FakePixbuf("clock"),
        )
        assert catalog_loader.call_count >= 1
        assert catalog_loader.call_args_list[0].kwargs == {
            "applet_id": "clock",
            "size": settings_mod.APPLET_LIST_ICON_PX,
        }

    def test_applet_grid_places_three_items_per_row(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod,
            "load_catalog_icon",
            lambda applet_id, size: FakePixbuf(f"{applet_id}:{size}"),
        )
        monkeypatch.setattr(
            settings_mod,
            "get_applet_catalog",
            lambda: {
                "clock": _catalog_entry(applet_id="clock", name="Clock"),
                "calendar": _catalog_entry(applet_id="calendar", name="Calendar"),
                "pomodoro": _catalog_entry(applet_id="pomodoro", name="Pomodoro"),
            },
        )
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )

        controller.show()

        applets_scroller = controller._window.child.children[1].pages[2][0]
        first_grid = next(
            child
            for child in applets_scroller.child.children
            if isinstance(child, FakeGrid)
        )
        assert [attachment[1:3] for attachment in first_grid.attachments] == [
            (0, 0),
            (1, 0),
            (2, 0),
        ]

    def test_applet_tab_uses_catalog_without_importing_applet_modules(
        self, monkeypatch
    ):
        import docking.applets as applets_mod

        applets_mod.get_applet_catalog.cache_clear()
        applets_mod.get_applet_catalog()
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        controller = _settings_controller(
            parent=_parent_window(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )

        with patch.object(
            applets_mod,
            "import_module",
            side_effect=AssertionError("unexpected import"),
        ):
            controller.show()

        assert controller._applets_box is not None
        assert any(
            isinstance(child, FakeGrid) for child in controller._applets_box.children
        )
        previous_show_count = controller._applets_box.show_count
        controller._rebuild_applet_tab()
        assert controller._applets_box.show_count == previous_show_count + 1
        applets_mod.get_applet_catalog.cache_clear()


class TestRecentSettingsBehavior:
    """Tests for recent apps/docs settings controls."""

    def test_recent_apps_retention_uses_free_numeric_selector(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)

        config = _config()
        runtime = MagicMock()
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )
        controller.show()

        selector = controller._recent_apps_retention_spin
        assert isinstance(selector, FakeSpinButton)
        assert selector.range == (
            settings_mod.MIN_RECENT_APPS_RETENTION_DAYS,
            settings_mod.MAX_RECENT_APPS_RETENTION_DAYS,
            1,
        )

        selector.set_value(23)
        selector.emit_value_changed()

        assert config.recent_apps_retention_days == 23
        config.save.assert_called_once()
        runtime.queue_draw.assert_called_once()

    def test_recent_apps_max_and_retention_only_save_and_redraw(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)

        config = _config()
        runtime = MagicMock()
        model = MagicMock()
        model.pinned_items = []
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=model,
            config=config,
        )
        controller.show()
        config.save.reset_mock()
        runtime.reset_mock()
        model.reset_mock()

        assert controller._recent_apps_max_spin.range == (1, 15, 1)
        controller._recent_apps_max_spin.set_value(3)
        controller._recent_apps_max_spin.emit_value_changed()
        controller._recent_apps_retention_spin.set_value(7)
        controller._recent_apps_retention_spin.emit_value_changed()

        assert config.recent_apps_max == 3
        assert config.recent_apps_retention_days == 7
        assert config.save.call_count == 2
        assert runtime.queue_draw.call_count == 2
        model.rebuild_recent_apps.assert_not_called()

    def test_recent_apps_toggle_clears_config_and_refreshes_model(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)

        config = _config()
        config.recent_apps = [{"desktop_id": "stale.desktop", "last_closed": 1000}]
        runtime = MagicMock()
        stale_item = object()
        model = MagicMock()
        model.pinned_items = []
        model._recent_apps = [stale_item]

        def rebuild_recent_apps():
            if not config.show_recent_apps:
                config.recent_apps.clear()
                config.save()
                model._recent_apps = []

        model.rebuild_recent_apps.side_effect = rebuild_recent_apps
        controller = _settings_controller(
            parent=_parent_window(),
            actions=runtime,
            model=model,
            config=config,
        )
        controller.show()
        config.save.reset_mock()
        runtime.reset_mock()
        model.reset_mock()
        saved_states: list[tuple[bool, list[str]]] = []
        config.save.side_effect = lambda: saved_states.append(
            (
                config.show_recent_apps,
                [entry["desktop_id"] for entry in config.recent_apps],
            )
        )

        controller._recent_apps_switch.set_active(False)
        controller._recent_apps_switch.emit_notify_active()
        controller._recent_apps_switch.set_active(True)
        controller._recent_apps_switch.emit_notify_active()

        assert saved_states == [
            (False, ["stale.desktop"]),
            (False, []),
            (True, []),
        ]
        assert model._recent_apps == []
        assert model.rebuild_recent_apps.call_count == 2
        assert runtime.queue_draw.call_count == 2

    def test_show_recent_apps_changed_rebuilds_model_and_redraws(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)

        config = _config()
        config.show_recent_apps = True
        config.recent_apps = [{"desktop_id": "test.desktop", "last_closed": 1000}]
        runtime = MagicMock()
        model = SimpleNamespace(
            pinned_items=[],
            get_applet=lambda _desktop_id: None,
            rebuild_recent_apps=MagicMock(),
        )
        controller = _settings_controller(
            parent=MagicMock(),
            actions=runtime,
            model=model,
            config=config,
        )
        controller.show()
        config.save.reset_mock()

        # Disable recent apps
        config.show_recent_apps = False
        controller._after_show_recent_apps_changed()

        model.rebuild_recent_apps.assert_called_once_with()
        assert config.recent_apps == [
            {"desktop_id": "test.desktop", "last_closed": 1000}
        ]
        config.save.assert_not_called()
        runtime.queue_draw.assert_called()


class TestBindingEdgeCases:
    """Test edge cases in the binding/sync system."""

    def test_sync_widgets_no_window_is_noop(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        controller = _settings_controller(
            parent=MagicMock(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )
        controller._window = None
        # Should not raise
        controller._sync_widgets()

    def test_binding_changed_ignores_none_value(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        controller = _settings_controller(
            parent=MagicMock(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )
        original = config.icon_size
        binding = MagicMock()
        binding.config_attr = "icon_size"
        binding.read_widget.return_value = None
        binding.on_change = None

        controller._on_binding_changed(binding)

        assert config.icon_size == original

    def test_binding_changed_value_unchanged_skips_save(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        config.save.reset_mock()
        controller = _settings_controller(
            parent=MagicMock(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )
        binding = MagicMock()
        binding.config_attr = "icon_size"
        binding.read_widget.return_value = config.icon_size
        binding.on_change = None

        controller._on_binding_changed(binding)

        config.save.assert_not_called()

    def test_binding_changed_during_sync_is_noop(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        config = _config()
        controller = _settings_controller(
            parent=MagicMock(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )
        controller._syncing_widgets = True
        binding = MagicMock()

        controller._on_binding_changed(binding)

        binding.read_widget.assert_not_called()


class TestSettingsRuntimeCallbacks:
    def test_after_icon_size_changed_applies_theme_and_repositions(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=MagicMock(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        controller._after_theme_changed()

        runtime.reposition.assert_called()
        runtime.queue_draw.assert_called()

    def test_after_tooltips_changed_disabled_hides_tooltip(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=MagicMock(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        config.tooltips_enabled = False
        controller._after_tooltips_changed()

        runtime.hide_tooltip.assert_called_once()

    def test_after_tooltips_changed_enabled_no_hide(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        runtime = MagicMock()
        config = _config()
        controller = _settings_controller(
            parent=MagicMock(),
            actions=runtime,
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=config,
        )

        config.tooltips_enabled = True
        controller._after_tooltips_changed()

        runtime.hide_tooltip.assert_not_called()

    def test_update_hide_mode_description_without_combo(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        controller = _settings_controller(
            parent=MagicMock(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )
        controller._hide_mode_combo = None
        # Should not raise
        controller._update_hide_mode_description()

    def test_refresh_update_status_without_label(self, monkeypatch):
        monkeypatch.setattr(settings_mod, "Gtk", FakeGtk)
        monkeypatch.setattr(settings_mod, "Gdk", FakeGdk)
        monkeypatch.setattr(
            settings_mod, "load_catalog_icon", lambda applet_id, size: None
        )
        monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
        controller = _settings_controller(
            parent=MagicMock(),
            actions=MagicMock(),
            model=SimpleNamespace(pinned_items=[], get_applet=lambda _desktop_id: None),
            config=_config(),
        )
        controller._update_status_label = None
        # Should not raise
        controller.refresh_update_status()


@pytest.mark.skipif(not settings_mod.Gtk.init_check()[0], reason="GTK display required")
def test_check_now_updates_the_open_preferences_and_persisted_error(
    tmp_path, monkeypatch, _fake_info_icon, _fake_shortcut_capture
):
    from queue import Queue

    from docking import __version__
    from docking.core import updates
    from docking.ui import update_popup
    from docking.ui.runtime import DockRuntime

    completions = Queue()
    monkeypatch.setattr(
        update_popup,
        "GLib",
        SimpleNamespace(
            idle_add=lambda callback, *args: completions.put((callback, args))
        ),
    )
    monkeypatch.setattr(updates, "DEFAULT_STATE_FILE", tmp_path / "updates.json")
    monkeypatch.setattr(settings_mod, "_InfoIcon", _fake_info_icon)
    monkeypatch.setattr(settings_mod, "ShortcutCaptureButton", _fake_shortcut_capture)
    monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
    gtk = settings_mod.Gtk
    parent = gtk.Window()
    config = _config()
    checker = update_popup.UpdateCheckController(window=parent, config=config)
    current = updates.ReleaseInfo(
        version=__version__,
        name="Installed release",
        url="https://example.test/installed",
    )
    newer = updates.ReleaseInfo(
        version="999.0.0", name="New release", url="https://example.test/new"
    )
    monkeypatch.setattr(
        update_popup,
        "fetch_latest_release",
        MagicMock(side_effect=[current, RuntimeError("offline"), newer]),
    )
    show_popup = MagicMock()
    monkeypatch.setattr(checker, "_show_popup", show_popup)
    runtime = DockRuntime(parent, update_checker=checker)
    actions = MagicMock()
    actions.search_shortcut_status.return_value = ""
    actions.check_for_updates_now.side_effect = runtime.check_for_updates_now
    controller = _settings_controller(
        parent=parent,
        actions=actions,
        model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
        config=config,
    )
    checker.on_state_changed = controller.refresh_update_status

    def find_check_now(widget):
        if isinstance(widget, gtk.Button) and widget.get_label() == "Check Now":
            return widget
        if isinstance(widget, gtk.Container):
            for child in widget.get_children():
                if button := find_check_now(child):
                    return button
        return None

    try:
        controller.show()
        assert controller._update_status_label.get_label() == "Not checked yet"
        for expected in (
            f"Last seen version: {__version__}",
            "Update check failed",
            "Last seen version: 999.0.0",
        ):
            button = find_check_now(controller._window)
            assert button is not None
            button.clicked()
            complete, args = completions.get(timeout=2)
            complete(*args)
            assert controller._update_status_label.get_label() == expected
            if expected == "Update check failed":
                state = updates.load_state()
                assert state.last_result == "error"
                assert state.last_seen_version == __version__
                controller._window.destroy()
                controller.show()
                assert controller._update_status_label.get_label() == expected
        show_popup.assert_called_once_with(release=newer)
    finally:
        controller.close()
        parent.destroy()


@pytest.mark.skipif(not settings_mod.Gtk.init_check()[0], reason="GTK display required")
def test_start_at_login_updates_desktop_entry_from_preferences(
    tmp_path, monkeypatch, _fake_info_icon, _fake_shortcut_capture
):
    from gi.repository import GLib

    from docking.platform.desktop.implementations.unix.startup import LinuxLoginStartup

    monkeypatch.setattr(GLib, "get_system_config_dirs", list)
    monkeypatch.setattr(settings_mod, "_InfoIcon", _fake_info_icon)
    monkeypatch.setattr(settings_mod, "ShortcutCaptureButton", _fake_shortcut_capture)
    monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
    parent = settings_mod.Gtk.Window()
    startup = LinuxLoginStartup(
        tmp_path / "autostart", command="docking", try_exec="docking"
    )
    config = _config()
    actions = MagicMock()
    actions.search_shortcut_status.return_value = ""
    controller = _settings_controller(
        parent=parent,
        actions=actions,
        model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
        config=config,
        login_startup=startup,
    )
    try:
        controller.show()
        switch = controller._login_startup_switch
        assert switch.get_visible()
        assert not switch.get_active()
        assert not startup.enabled()

        switch.set_active(True)
        assert startup.enabled()
        assert switch.get_state()
        controller.show()
        assert switch.get_active()

        switch.set_active(False)
        assert not startup.enabled()
        assert controller._window.get_visible()
        config.save.assert_not_called()

        report = MagicMock()
        monkeypatch.setattr(controller, "_show_message", report)
        monkeypatch.setattr(startup, "set_enabled", MagicMock(side_effect=OSError))
        switch.set_active(True)
        assert not switch.get_active()
        assert not switch.get_state()
        assert not startup.enabled()
        report.assert_called_once()
    finally:
        controller.close()
        parent.destroy()


@pytest.mark.skipif(not settings_mod.Gtk.init_check()[0], reason="GTK display required")
def test_real_shortcut_field_visibility_survives_show_all(
    monkeypatch, _fake_info_icon, _fake_shortcut_capture
):
    monkeypatch.setattr(settings_mod, "_InfoIcon", _fake_info_icon)
    monkeypatch.setattr(settings_mod, "ShortcutCaptureButton", _fake_shortcut_capture)
    monkeypatch.setattr(settings_mod, "get_applet_catalog", dict)
    parent = settings_mod.Gtk.Window()
    config = _config()
    actions = MagicMock()
    actions.search_shortcut_status_summary.return_value = "Active"
    actions.search_shortcut_status.return_value = "Assigned"
    controller = _settings_controller(
        parent=parent,
        actions=actions,
        model=SimpleNamespace(pinned_items=[], get_applet=lambda _id: None),
        config=config,
    )
    actions.request_dock_shortcut_mode.side_effect = lambda: setattr(
        actions.dock_shortcut_mode_pending, "return_value", True
    )
    actions.cancel_dock_shortcut_mode.side_effect = lambda: setattr(
        actions.dock_shortcut_mode_pending, "return_value", False
    )
    try:
        controller.show()
        row = controller._dock_shortcut_row
        capture = controller._dock_shortcut_entry
        assert not row.get_visible()
        controller.show()
        assert not row.get_visible()
        controller._hide_mode_combo.set_active_id("shortcut-only")
        assert config.hide_mode == "autohide"
        assert row.get_visible()
        assert capture.get_visible()
        assert capture.get_shortcut() == ""
        assert capture.get_tooltip_text() is None
        controller.show()
        assert row.get_visible()
        controller._hide_mode_combo.set_active_id("autohide")
        assert not row.get_visible()
    finally:
        controller.close()
        parent.destroy()


@pytest.mark.skipif(not settings_mod.Gtk.init_check()[0], reason="GTK display required")
def test_real_info_icon_displays_updates_and_closes_its_popover(
    monkeypatch, _fake_info_icon
):
    monkeypatch.setattr(settings_mod, "_InfoIcon", _fake_info_icon)
    controller = object.__new__(settings_mod.SettingsWindowController)
    window = settings_mod.Gtk.Window()
    icon = controller._new_info_icon("Details")
    popover = icon._docking_info_popover
    popover.set_transitions_enabled(False)
    try:
        window.add(icon)
        window.show_all()
        assert isinstance(icon, _fake_info_icon)
        assert icon.get_visible()
        assert controller._on_info_icon_enter(icon, None) is False
        assert popover.get_visible()
        controller._set_info_icon_text(icon, "Updated details")
        assert icon._docking_info_label.get_label() == "Updated details"
        assert controller._on_info_icon_leave(icon, None) is False
        assert not popover.get_visible()
    finally:
        popover.destroy()
        window.destroy()
