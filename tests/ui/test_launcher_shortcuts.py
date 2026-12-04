"""Launcher shortcut registration, persistence, and activation."""

from itertools import count
from types import SimpleNamespace
from unittest.mock import MagicMock

import gi
import pytest

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk

from docking.core.config import Config, PinnedEntry
from docking.core.items import APP_KIND, DockItem
from docking.core.launcher_shortcuts import LauncherShortcut
from docking.search.services.global_shortcuts import (
    GlobalShortcutActivation,
    GlobalShortcutBinding,
    GlobalShortcutsState,
    GlobalShortcutsStatus,
)
from docking.ui import launcher_shortcut
from docking.ui.launcher_shortcut import LauncherShortcuts
from docking.ui.shortcut_capture import ShortcutCaptureButton


class _Registration:
    def __init__(self, *, shortcut_id, on_status_changed, on_activated, **_kwargs):
        self.shortcut_id = shortcut_id
        self.on_status_changed = on_status_changed
        self.on_activated = on_activated
        self.start = MagicMock(
            side_effect=lambda: self.publish(GlobalShortcutsState.STARTING)
        )
        self.stop = MagicMock(
            side_effect=lambda: self.publish(GlobalShortcutsState.STOPPED)
        )

    def publish(self, state, trigger=None):
        binding = (
            GlobalShortcutBinding(self.shortcut_id, "Activate", trigger)
            if state is GlobalShortcutsState.BOUND
            else None
        )
        self.on_status_changed(GlobalShortcutsStatus(state, binding=binding))

    def activate(self):
        self.on_activated(GlobalShortcutActivation(self.shortcut_id, 0, None))


@pytest.fixture
def rig(tmp_path, monkeypatch):
    sources = count(1)
    callbacks = {}

    def idle_add(callback, *args):
        source = next(sources)
        callbacks[source] = (callback, args)
        return source

    def flush_idle():
        for source in tuple(callbacks):
            callback, args = callbacks.pop(source)
            callback(*args)

    monkeypatch.setattr(
        launcher_shortcut,
        "GLib",
        SimpleNamespace(
            idle_add=idle_add,
            source_remove=lambda source: callbacks.pop(source, None) is not None,
        ),
    )
    item = DockItem("example.desktop", name="Example", is_pinned=True)
    path = tmp_path / "dock.json"
    config = Config.load(
        path, initial_pinned_factory=lambda: [PinnedEntry(APP_KIND, item.desktop_id)]
    )
    assignment = LauncherShortcut.create("CTRL+ALT+e")
    config.launcher_shortcuts[item.desktop_id] = assignment
    config.save()
    model = MagicMock(pinned_items=[item])
    model.find_by_desktop_id.return_value = item
    registrations = []

    def primary(**kwargs):
        registration = _Registration(**kwargs)
        registrations.append(registration)
        return registration

    integration = MagicMock()
    integration.primary.side_effect = primary
    integration.fallback.return_value = None
    activate = MagicMock()
    controller = LauncherShortcuts(config, model, integration, activate)
    controller.start()
    registrations[0].publish(GlobalShortcutsState.BOUND, "Ctrl+Alt+E")
    yield SimpleNamespace(
        config=config,
        path=path,
        item=item,
        model=model,
        old=registrations[0],
        assignment=assignment,
        registrations=registrations,
        activate=activate,
        controller=controller,
        flush_idle=flush_idle,
    )
    controller.stop()


@pytest.mark.parametrize(
    "state",
    [
        GlobalShortcutsState.DENIED,
        GlobalShortcutsState.CANCELLED,
        GlobalShortcutsState.BOUND,
    ],
)
def test_refused_or_empty_assignment_keeps_previous_shortcut(rig, state):
    finished = MagicMock()
    assert rig.controller.begin_assignment(rig.item, "CTRL+ALT+j", finished) is None
    candidate = rig.registrations[-1]
    candidate.publish(state)
    rig.flush_idle()

    assert finished.call_args.args[0]
    candidate.stop.assert_called_once()
    rig.old.stop.assert_not_called()
    assert Config.load(rig.path).launcher_shortcuts == {
        rig.item.desktop_id: rig.assignment
    }
    candidate.activate()
    rig.old.activate()
    rig.activate.assert_called_once_with(rig.item)


def test_successful_registration_replaces_previous_shortcut_and_persists(rig):
    finished = MagicMock()
    assert rig.controller.begin_assignment(rig.item, "CTRL+ALT+j", finished) is None
    candidate = rig.registrations[-1]
    rig.old.activate()
    candidate.publish(GlobalShortcutsState.BOUND, "Ctrl+Alt+K")
    candidate.activate()
    rig.activate.assert_called_once_with(rig.item)
    rig.flush_idle()

    finished.assert_called_once_with("")
    rig.old.stop.assert_called_once()
    assignment = Config.load(rig.path).launcher_shortcuts[rig.item.desktop_id]
    assert assignment.trigger == "CTRL+ALT+j"
    assert candidate.shortcut_id == f"launcher-{assignment.registration_id}"
    rig.activate.reset_mock()
    rig.old.activate()
    candidate.activate()
    rig.activate.assert_called_once_with(rig.item)

    rig.config.launcher_shortcuts.clear()
    rig.model.pinned_items.clear()
    (on_model_change,) = rig.model.add_change_listener.call_args.args
    on_model_change()
    candidate.stop.assert_called_once()
    rig.activate.reset_mock()
    candidate.activate()
    rig.activate.assert_not_called()


def test_cancel_invalidates_queued_assignment_and_capture_releases_grabs(rig):
    finished = MagicMock()
    assert rig.controller.begin_assignment(rig.item, "CTRL+ALT+j", finished) is None
    candidate = rig.registrations[-1]
    candidate.publish(GlobalShortcutsState.BOUND, "Ctrl+Alt+J")
    rig.controller.cancel_assignment()
    rig.flush_idle()
    finished.assert_not_called()
    assert rig.config.launcher_shortcuts[rig.item.desktop_id] == rig.assignment

    rig.controller.suspend_shortcuts()
    rig.old.activate()
    rig.activate.assert_not_called()
    rig.controller.resume_shortcuts()
    rig.old.publish(GlobalShortcutsState.BOUND, "Ctrl+Alt+E")
    rig.old.activate()
    rig.activate.assert_called_once_with(rig.item)


def test_failed_config_write_leaves_previous_shortcut_registered(rig, monkeypatch):
    monkeypatch.setattr(
        rig.config, "save_replacement", MagicMock(side_effect=OSError("read-only"))
    )
    finished = MagicMock()
    assert rig.controller.begin_assignment(rig.item, "CTRL+ALT+j", finished) is None
    candidate = rig.registrations[-1]
    candidate.publish(GlobalShortcutsState.BOUND, "Ctrl+Alt+J")
    rig.flush_idle()

    assert finished.call_args.args[0]
    assert rig.config.launcher_shortcuts[rig.item.desktop_id] == rig.assignment
    candidate.stop.assert_called_once()
    rig.old.stop.assert_not_called()


def test_conflicting_combinations_are_rejected_before_registration(rig):
    rig.config.dock_shortcut = "CTRL+ALT+d"
    other_item = "other.desktop"
    rig.config.launcher_shortcuts[other_item] = LauncherShortcut.create("CTRL+ALT+b")
    for trigger in ("ALT+CTRL+D", "ALT+CTRL+space", "alt+ctrl+b"):
        assert rig.controller.begin_assignment(rig.item, trigger, MagicMock())
    assert rig.registrations == [rig.old]


@pytest.mark.skipif(not Gtk.init_check()[0], reason="GTK display unavailable")
def test_shortcut_editor_reports_invalid_saved_trigger(rig):
    rig.controller.stop()
    invalid = LauncherShortcut.create("SHIFT+comma")
    rig.config.launcher_shortcuts[rig.item.desktop_id] = invalid
    rig.config.save()
    rig.config.launcher_shortcuts = Config.load(rig.path).launcher_shortcuts
    assert rig.config.launcher_shortcuts[rig.item.desktop_id] == invalid
    rig.controller.start()
    assert rig.registrations == [rig.old]

    parent = Gtk.Window()
    try:
        rig.controller.edit(
            parent,
            rig.item,
            suspend=rig.controller.suspend_shortcuts,
            resume=rig.controller.resume_shortcuts,
        )
        dialog = rig.controller._dialog
        assert any(
            child.get_text() == "Choose a valid shortcut."
            for child in dialog.get_content_area().get_children()
            if isinstance(child, Gtk.Label)
        )
    finally:
        parent.destroy()


@pytest.mark.skipif(not Gtk.init_check()[0], reason="GTK display unavailable")
def test_shortcut_editor_captures_cancels_and_clears(rig):
    parent = Gtk.Window()
    try:
        rig.controller.edit(
            parent,
            rig.item,
            suspend=rig.controller.suspend_shortcuts,
            resume=rig.controller.resume_shortcuts,
        )
        dialog = rig.controller._dialog
        capture = next(
            child
            for child in dialog.get_content_area().get_children()
            if isinstance(child, ShortcutCaptureButton)
        )
        capture.begin_capture()
        event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
        event.keyval = Gdk.KEY_Escape
        assert capture.emit("key-press-event", event)
        assert capture.get_shortcut() == rig.assignment.trigger
        rig.old.start.assert_called()

        capture.begin_capture()
        event.keyval = Gdk.KEY_j
        event.state = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK
        assert capture.emit("key-press-event", event)
        dialog.response(Gtk.ResponseType.APPLY)
        rig.registrations[-1].publish(GlobalShortcutsState.BOUND, "Ctrl+Alt+J")
        rig.flush_idle()
        assert (
            rig.config.launcher_shortcuts[rig.item.desktop_id].trigger == "CTRL+ALT+j"
        )
        dialog.response(Gtk.ResponseType.REJECT)
        assert not Config.load(rig.path).launcher_shortcuts
        assert capture.get_shortcut() == ""
        dialog.response(Gtk.ResponseType.CANCEL)
        assert rig.controller._dialog is None
    finally:
        parent.destroy()
