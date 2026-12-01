"""Integration-style tests for WindowTracker control flow."""

from __future__ import annotations

import sys
from enum import IntFlag
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from tests.platform.application_fakes import application, identity_services
from tests.platform_factories import make_dock_model

try:
    import gi  # noqa: F401
except ModuleNotFoundError:  # pragma: no cover - fallback for non-GI environments
    gi_mock = MagicMock()
    gi_mock.require_version = MagicMock()
    sys.modules.setdefault("gi", gi_mock)
    sys.modules.setdefault("gi.repository", gi_mock.repository)

import docking.platform.backends.x11.impl.window_tracker as window_tracker_mod
from docking.applets.services import AppletServices
from docking.core.config import Config
from docking.platform.applications.identity import ProcessIdentity
from docking.platform.applications.recents import (
    RecentApplications,
    RecentApplicationsPersistence,
)
from docking.platform.applications.types import (
    ApplicationMatch,
    MatchEvidence,
    MatchMethod,
)
from docking.platform.backends.base import ActionResult, DisplayServer, WindowId
from docking.platform.backends.diagnostics import (
    IdentityHintStatus,
    WindowIdentityHint,
    WindowReason,
)
from docking.platform.backends.x11.services.windows import X11WindowService
from docking.platform.model import DockItem
from docking.ui.runtime import DockRuntime


def _match(desktop_id: str) -> ApplicationMatch:
    return ApplicationMatch(
        desktop_id=desktop_id,
        application=None,
        evidence=MatchEvidence(
            method=MatchMethod.DESKTOP_ID,
            raw_app_id=desktop_id,
        ),
    )


class FakeWindow:
    def __init__(
        self,
        xid: int,
        class_group: str = "App",
        class_instance: str | None = None,
        window_type: int = 0,
        skip_tasklist: bool = False,
        urgent: bool = False,
        minimized: bool = False,
        pid: int = 99999,
    ) -> None:
        self._xid = xid
        self._class_group = class_group
        self._class_instance = class_instance
        self._window_type = window_type
        self._skip_tasklist = skip_tasklist
        self._urgent = urgent
        self._minimized = minimized
        self._pid = pid
        self._name = class_group
        self.activated_with: list[int] = []
        self.closed_with: list[int] = []
        self.minimize_count = 0
        self.unminimize_count = 0
        self.connections: dict[int, tuple[str, object]] = {}
        self.disconnected: list[int] = []
        self._next_handler_id = 1

    def get_window_type(self) -> int:
        return self._window_type

    def is_skip_tasklist(self) -> bool:
        return self._skip_tasklist

    def get_class_group_name(self) -> str:
        return self._class_group

    def get_class_instance_name(self) -> str | None:
        return self._class_instance

    def get_xid(self) -> int:
        return self._xid

    def get_name(self) -> str:
        return self._name

    def needs_attention(self) -> bool:
        return self._urgent

    def is_minimized(self) -> bool:
        return self._minimized

    def get_pid(self) -> int:
        return self._pid

    def activate(self, timestamp: int) -> None:
        self.activated_with.append(timestamp)

    def close(self, timestamp: int) -> None:
        self.closed_with.append(timestamp)

    def minimize(self) -> None:
        self.minimize_count += 1

    def unminimize(self, _timestamp: int) -> None:
        self.unminimize_count += 1
        self._minimized = False

    def connect(self, signal: str, callback) -> int:
        handler_id = self._next_handler_id
        self._next_handler_id += 1
        self.connections[handler_id] = (signal, callback)
        return handler_id

    def disconnect(self, handler_id: int) -> None:
        self.disconnected.append(handler_id)
        self.connections.pop(handler_id, None)

    def emit_state_changed(self, changed_mask: int, new_state: int) -> None:
        for signal, callback in list(self.connections.values()):
            if signal == "state-changed":
                callback(self, changed_mask, new_state)


class FakeScreen:
    def __init__(
        self,
        windows: list[FakeWindow],
        active_window: FakeWindow | None,
        active_workspace: object | None = None,
    ):
        self._windows = windows
        self._active_window = active_window
        self._active_workspace = active_workspace
        self.force_update_called = 0
        self.connections: list[str] = []

    def force_update(self) -> None:
        self.force_update_called += 1

    def connect(self, signal: str, _callback) -> None:
        self.connections.append(signal)

    def get_windows(self) -> list[FakeWindow]:
        return list(self._windows)

    def get_active_window(self) -> FakeWindow | None:
        return self._active_window

    def get_active_workspace(self) -> object | None:
        return self._active_workspace


def test_diagnostics_capture_real_matching_without_changing_running_state(tracker_env):
    tracker, model, registry = tracker_env
    known = FakeWindow(1, class_group="Firefox")
    unknown = FakeWindow(2, class_group="Unknown")
    empty = FakeWindow(3, class_group="")
    tracker._screen = FakeScreen([known, unknown, empty], known)
    assert tracker.diagnostic_snapshot().status == "pending"
    hint = WindowIdentityHint(
        "_GTK_APPLICATION_ID",
        IdentityHintStatus.PRESENT,
        "io.gitlab.news_flash.NewsFlash",
    )
    tracker._identity_hint_reader.read = MagicMock(return_value=(hint,))

    tracker._update_running()

    snapshot = tracker.diagnostic_snapshot()
    rows = {row.window_id: row for row in snapshot.windows}
    assert snapshot.registry_generation == registry.generation
    assert snapshot.application_discovery.generation == registry.generation
    assert rows["x11:1"].identity_hints == (hint,)
    assert rows["x11:2"].identity_hints == (hint,)
    assert rows["x11:3"].identity_hints == (hint,)
    assert tracker._identity_hint_reader.read.call_count == 3
    assert rows["x11:1"].outcome == "matched"
    assert rows["x11:1"].desktop_id == "firefox.desktop"
    assert rows["x11:1"].match_method == "visible-alias"
    assert rows["x11:2"].reason is WindowReason.NO_MATCH
    assert rows["x11:2"].identities[0] == ("wm-class", "Unknown")
    assert rows["x11:3"].reason is WindowReason.EMPTY_CLASS
    assert set(model.update_running.call_args.kwargs["running"]) == {"firefox.desktop"}
    model.reset_mock()
    assert tracker.diagnostic_snapshot() is snapshot
    model.update_running.assert_not_called()
    tracker._screen._windows = []
    tracker._update_running()
    assert tracker.diagnostic_snapshot().windows == ()
    assert snapshot.windows  # Earlier immutable capture remains unchanged.


def test_diagnostics_exclusions_do_not_query_shell_identities(tracker_env):
    import os

    tracker, _model, _registry = tracker_env
    tracker._identity_hint_reader.read = MagicMock(
        side_effect=AssertionError("No probes")
    )

    class ShellWindow(FakeWindow):
        def get_class_group_name(self):
            pytest.fail("Must not read identity on an excluded shell window")

    windows = [
        ShellWindow(1, window_type=1),
        ShellWindow(2, window_type=2),
        ShellWindow(3, skip_tasklist=True),
        ShellWindow(4, pid=os.getpid()),
    ]
    tracker._screen = FakeScreen(windows, None)
    tracker._update_running()
    assert {
        row.window_id: row.reason for row in tracker.diagnostic_snapshot().windows
    } == {
        "x11:1": WindowReason.DESKTOP_OR_DOCK,
        "x11:2": WindowReason.DESKTOP_OR_DOCK,
        "x11:3": WindowReason.SKIP_TASKLIST,
        "x11:4": WindowReason.OWN_PROCESS,
    }


def test_diagnostics_workspace_and_property_errors(tracker_env):
    tracker, _model, _registry = tracker_env
    tracker._config.current_workspace_only = True

    class OtherWorkspace(FakeWindow):
        def is_on_workspace(self, workspace):
            return False

    class BrokenClass(FakeWindow):
        def is_on_workspace(self, workspace):
            return True

        def get_class_group_name(self):
            raise TypeError("Failed read")

    tracker._screen = FakeScreen([OtherWorkspace(1), BrokenClass(2)], None, object())
    tracker._update_running()
    rows = {row.window_id: row for row in tracker.diagnostic_snapshot().windows}
    assert rows["x11:1"].reason is WindowReason.WORKSPACE
    assert rows["x11:2"].outcome == "error"
    assert rows["x11:2"].reason is WindowReason.CLASS_READ_FAILED
    assert rows["x11:2"].read_errors == ("wm-class",)


def test_diagnostics_record_failed_enumeration_without_publishing(tracker_env):
    tracker, model, _registry = tracker_env

    class BrokenScreen(FakeScreen):
        def get_windows(self):
            raise TypeError("PRIVATE-ERROR")

    tracker._screen = BrokenScreen([], None)
    with pytest.raises(TypeError):
        tracker._update_running()
    snapshot = tracker.diagnostic_snapshot()
    assert snapshot.status == "failed"
    assert snapshot.scanned_at is not None
    assert "PRIVATE-ERROR" not in repr(snapshot)
    model.update_running.assert_not_called()


def test_x11_window_service_stop_clears_scan(tracker_env):
    _tracker, model, _registry = tracker_env
    service = X11WindowService(model=model, config=Config(), **identity_services())
    service._screen = FakeScreen([FakeWindow(1, class_group="firefox")], None)
    service._update_running()
    assert service.diagnostic_snapshot().windows
    service.stop()
    assert service.diagnostic_snapshot().status == "stopped"
    assert service.diagnostic_snapshot().windows == ()
    assert service.diagnostic_snapshot().scanned_at is None


def _matched_desktop_id(matcher, window) -> str | None:
    result = matcher.match_result(window)
    return result.desktop_id if result is not None else None


@pytest.fixture
def tracker_env(monkeypatch):
    class WindowState(IntFlag):
        MINIMIZED = 1
        SKIP_TASKLIST = 8
        DEMANDS_ATTENTION = 512
        URGENT = 1024

    monkeypatch.setattr(
        window_tracker_mod.Wnck,
        "WindowType",
        SimpleNamespace(DESKTOP=1, DOCK=2),
        raising=False,
    )
    monkeypatch.setattr(
        window_tracker_mod.Wnck,
        "WindowState",
        WindowState,
        raising=False,
    )
    monkeypatch.setattr(window_tracker_mod.GLib, "idle_add", lambda _fn: 1)
    monkeypatch.setattr(window_tracker_mod.Gtk, "get_current_event_time", lambda: 123)

    model = MagicMock()
    model.tracked_items.return_value = [
        DockItem(desktop_id="firefox.desktop", wm_class="Firefox"),
        DockItem(desktop_id="code.desktop", wm_class="Code"),
        DockItem(desktop_id="no-class.desktop", wm_class=""),
    ]
    services = identity_services(
        application("firefox.desktop", wm_class="Firefox"),
        application("code.desktop", wm_class="Code"),
        application("no-class.desktop", wm_class="no-class"),
    )
    tracker = window_tracker_mod.WindowTracker(
        model=model,
        config=Config(),
        **services,
    )
    return tracker, model, services["application_registry"]


def _service_with_model(config):
    services = identity_services(
        application("firefox.desktop", wm_class="Firefox"),
        application("code.desktop", wm_class="Code"),
    )
    model = make_dock_model(
        config=config,
        applet_services=AppletServices(),
        recent_applications=RecentApplications(
            services["application_registry"], RecentApplicationsPersistence(config)
        ),
        application_registry=services["application_registry"],
        application_launcher=MagicMock(),
        icon_loader=MagicMock(),
        target_service=MagicMock(),
    )
    return X11WindowService(model=model, config=config, **services), model


class TestWindowTrackerInit:
    def test_hidden_application_alias_stays_matched(self, tracker_env):
        tracker, model, _launcher = tracker_env
        model.visible_items.return_value = []
        model.tracked_items.return_value = [
            DockItem(desktop_id="custom.desktop", wm_class="HiddenTool"),
        ]
        tracker._screen = FakeScreen(windows=[], active_window=None)
        tracker._update_running()

        assert (
            _matched_desktop_id(
                tracker._matcher,
                FakeWindow(50, class_group="HiddenTool"),
            )
            == "custom.desktop"
        )

    def test_syncs_window_matcher_on_init(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env
        firefox = FakeWindow(10, class_group="Firefox")
        code = FakeWindow(11, class_group="Code")
        # When
        # Then
        assert _matched_desktop_id(tracker._matcher, firefox) == "firefox.desktop"
        assert _matched_desktop_id(tracker._matcher, code) == "code.desktop"

    def test_init_screen_returns_false_when_screen_missing(
        self, tracker_env, monkeypatch
    ):
        # Given
        tracker, _model, _launcher = tracker_env
        monkeypatch.setattr(
            window_tracker_mod.Wnck.Screen,
            "get_default",
            lambda: None,
            raising=False,
        )
        # When
        # Then
        assert tracker._init_screen() is False

    def test_init_screen_connects_signals_and_scans(self, tracker_env, monkeypatch):
        # Given
        tracker, _model, _launcher = tracker_env
        screen = FakeScreen(windows=[], active_window=None)
        monkeypatch.setattr(
            window_tracker_mod.Wnck.Screen,
            "get_default",
            lambda: screen,
            raising=False,
        )
        tracker._update_running = MagicMock()

        # When
        result = tracker._init_screen()
        # Then
        assert result is False
        assert screen.force_update_called == 1
        assert screen.connections == [
            "window-opened",
            "window-closed",
            "active-window-changed",
        ]
        tracker._update_running.assert_called_once()

    def test_init_screen_is_idempotent(self, tracker_env, monkeypatch):
        # Given
        tracker, _model, _launcher = tracker_env
        screen = FakeScreen(windows=[], active_window=None)
        monkeypatch.setattr(
            window_tracker_mod.Wnck.Screen,
            "get_default",
            lambda: screen,
            raising=False,
        )
        tracker._update_running = MagicMock()

        # When
        assert tracker._init_screen() is False
        assert tracker._init_screen() is False

        # Then
        assert screen.force_update_called == 1
        assert screen.connections == [
            "window-opened",
            "window-closed",
            "active-window-changed",
        ]
        tracker._update_running.assert_called_once()


class TestWindowTrackerRunningAggregation:
    def test_attention_state_changes_refresh_urgency(self, tracker_env):
        tracker, model, _launcher = tracker_env
        window = FakeWindow(1, class_group="Firefox")
        tracker._screen = FakeScreen(windows=[window], active_window=None)
        tracker._matcher.match_result = MagicMock(
            return_value=_match("firefox.desktop")
        )
        tracker._update_running()
        model.update_running.reset_mock()

        window._urgent = True
        window.emit_state_changed(
            window_tracker_mod.Wnck.WindowState.DEMANDS_ATTENTION,
            window_tracker_mod.Wnck.WindowState.DEMANDS_ATTENTION,
        )

        running = model.update_running.call_args.kwargs["running"]
        assert running["firefox.desktop"].urgent is True

        window._urgent = False
        window.emit_state_changed(
            window_tracker_mod.Wnck.WindowState.URGENT,
            window_tracker_mod.Wnck.WindowState(0),
        )

        running = model.update_running.call_args.kwargs["running"]
        assert running["firefox.desktop"].urgent is False

    def test_unrelated_window_state_change_does_not_rescan(self, tracker_env):
        tracker, model, _launcher = tracker_env
        window = FakeWindow(1, class_group="Firefox")
        tracker._screen = FakeScreen(windows=[window], active_window=None)
        tracker._matcher.match_result = MagicMock(
            return_value=_match("firefox.desktop")
        )
        tracker._update_running()
        model.update_running.reset_mock()

        window.emit_state_changed(
            window_tracker_mod.Wnck.WindowState.MINIMIZED,
            window_tracker_mod.Wnck.WindowState.MINIMIZED,
        )

        model.update_running.assert_not_called()

    def test_window_state_handlers_follow_live_windows(self, tracker_env):
        tracker, _model, _launcher = tracker_env
        first = FakeWindow(1, class_group="Firefox")
        second = FakeWindow(2, class_group="Firefox")
        skipped = FakeWindow(3, class_group="Firefox", skip_tasklist=True)
        screen = FakeScreen(
            windows=[first, second, skipped],
            active_window=None,
        )
        tracker._screen = screen
        tracker._matcher.match_result = MagicMock(
            return_value=_match("firefox.desktop")
        )

        tracker._update_running()

        assert set(tracker._window_state_signal_ids) == {1, 2, 3}
        assert len(skipped.connections) == 1

        screen._windows = [second]
        tracker._update_running()

        assert set(tracker._window_state_signal_ids) == {2}
        assert first.disconnected == [1]
        assert skipped.disconnected == [1]
        assert len(second.connections) == 1

        replacement = FakeWindow(2, class_group="Firefox")
        screen._windows = [replacement]
        tracker._update_running()

        assert second.disconnected == [1]
        assert len(replacement.connections) == 1

    def test_update_running_aggregates_windows(self, tracker_env):
        # Given
        tracker, model, _launcher = tracker_env
        w_desktop = FakeWindow(
            100, window_type=window_tracker_mod.Wnck.WindowType.DESKTOP
        )
        w_skip = FakeWindow(200, skip_tasklist=True)
        w1 = FakeWindow(1, class_group="Firefox")
        w2 = FakeWindow(2, class_group="Firefox", urgent=True)
        w3 = FakeWindow(3, class_group="Code")
        tracker._screen = FakeScreen(
            windows=[w_desktop, w_skip, w1, w2, w3],
            active_window=w2,
        )

        mapping = {w1: "firefox.desktop", w2: "firefox.desktop", w3: "code.desktop"}
        tracker._matcher.match_result = MagicMock(
            side_effect=lambda window, identity_hints: (
                _match(mapping[window]) if window in mapping else None
            )
        )
        # When
        tracker._update_running()

        # Then
        model.update_running.assert_called_once()
        running = model.update_running.call_args.kwargs["running"]
        assert running["firefox.desktop"].count == 2
        assert running["firefox.desktop"].active is True
        assert running["firefox.desktop"].urgent is True
        assert running["firefox.desktop"].xids == (1, 2)
        assert running["firefox.desktop"].window_ids == (
            WindowId.x11(1),
            WindowId.x11(2),
        )
        assert running["code.desktop"].count == 1
        assert running["code.desktop"].window_ids == (WindowId.x11(3),)
        assert tracker._running_xids_by_desktop == {
            "firefox.desktop": [1, 2],
            "code.desktop": [3],
        }

    def test_update_running_publishes_runtime_only_identity(
        self, tracker_env, tmp_path, monkeypatch
    ):
        tracker, model, _launcher = tracker_env
        pinned = tmp_path / "tool-v1" / "bin" / "tool"
        running = tmp_path / "tool-v2" / "bin" / "tool"
        pinned.parent.mkdir(parents=True)
        running.parent.mkdir(parents=True)
        pinned.write_bytes(b"\x7fELF")
        running.write_bytes(b"\x7fELF")
        model.tracked_items.return_value = [
            DockItem(
                desktop_id="tool-v1.desktop",
                name="Shared Tool",
                wm_class="SharedTool",
                exec_line=str(pinned),
            )
        ]
        window = FakeWindow(20, class_group="SharedTool", pid=4243)
        tracker._screen = FakeScreen(windows=[window], active_window=window)
        monkeypatch.setattr(
            tracker._matcher._app_matcher._process_identity_service,
            "identity_for_pid",
            lambda pid: ProcessIdentity(
                pid=pid,
                executable_path=running.resolve(),
            ),
        )

        tracker._update_running()

        published = model.update_running.call_args.kwargs["running"]
        assert "tool-v1.desktop" not in published
        runtime_info = next(iter(published.values()))
        assert runtime_info.runtime_app is not None
        assert runtime_info.runtime_app.executable_path == running.resolve()

    def test_workspace_preference_refreshes_model_and_preview_immediately(
        self, tracker_env
    ):
        _tracker, _, _registry = tracker_env
        config = Config(pinned=[], show_recent_apps=True)
        service, model = _service_with_model(config)
        active_workspace = object()

        class WorkspaceWindow(FakeWindow):
            def __init__(self, xid, name, on_active_workspace):
                super().__init__(xid, class_group=name)
                self._on_active_workspace = on_active_workspace

            def is_on_workspace(self, workspace):
                assert workspace is active_workspace
                return self._on_active_workspace

        current = WorkspaceWindow(1, "Code", True)
        other = WorkspaceWindow(2, "Firefox", False)
        service._screen = FakeScreen([current, other], current, active_workspace)
        runtime = DockRuntime(
            SimpleNamespace(
                surface_service=MagicMock(),
                window_tracker=service,
                queue_redraw=MagicMock(),
            ),
            update_checker=MagicMock(),
        )

        service._update_running()
        for enabled, expected in [(True, []), (False, [WindowId.x11(2)])]:
            config.current_workspace_only = enabled
            runtime.set_current_workspace_only(enabled)
            assert [
                row.id for row in service.list_preview_windows("firefox.desktop")
            ] == expected
            assert [
                row.id for row in service.list_windows("firefox.desktop")
            ] == expected
            assert {
                item.desktop_id for item in model.visible_items() if item.is_running
            } == ({"code.desktop"} if enabled else {"code.desktop", "firefox.desktop"})
            assert config.recent_apps == []

    def test_skip_tasklist_updates_counts_without_recording_a_closure(
        self, tracker_env
    ):
        config = Config(pinned=[], show_recent_apps=True)
        config.save()
        service, model = _service_with_model(config)
        window = FakeWindow(1, class_group="Firefox")
        skipped = FakeWindow(2, class_group="Firefox", skip_tasklist=True)
        screen = FakeScreen([window, skipped], None)
        service._screen = screen
        service._update_running()

        def running_count():
            return sum(
                item.instance_count for item in model.visible_items() if item.is_running
            )

        def set_skipped(window, skip):
            window._skip_tasklist = skip
            state = window_tracker_mod.Wnck.WindowState.SKIP_TASKLIST
            window.emit_state_changed(state, state if skip else 0)

        assert running_count() == 1
        set_skipped(window, True)
        assert running_count() == 0
        assert config.recent_apps == Config.load(config._path).recent_apps == []
        set_skipped(skipped, False)
        assert running_count() == 1
        set_skipped(window, False)
        assert running_count() == 2

        set_skipped(window, True)
        set_skipped(skipped, True)
        screen._windows = []
        service._on_window_changed(screen)
        assert [
            entry["desktop_id"] for entry in Config.load(config._path).recent_apps
        ] == ["firefox.desktop"]

    def test_internal_get_windows_for_uses_cached_xids_and_filters(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env
        tracker._running_xids_by_desktop = {"firefox.desktop": [1, 2, 3]}
        w1 = FakeWindow(1)
        w2 = FakeWindow(2, window_type=window_tracker_mod.Wnck.WindowType.DOCK)
        w3 = FakeWindow(3, skip_tasklist=True)
        tracker._screen = FakeScreen(windows=[w1, w2, w3], active_window=None)

        # When
        windows = tracker._get_windows_for("firefox.desktop")
        # Then
        assert windows == [w1]

    def test_internal_get_windows_for_skips_broken_xid_windows(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env
        tracker._running_xids_by_desktop = {"firefox.desktop": [1]}

        class BrokenXidWindow(FakeWindow):
            def get_xid(self) -> int:  # type: ignore[override]
                raise TypeError("stale xid")

        tracker._screen = FakeScreen(
            windows=[BrokenXidWindow(99), FakeWindow(1)],
            active_window=None,
        )
        # When
        windows = tracker._get_windows_for("firefox.desktop")
        # Then
        assert [w.get_xid() for w in windows] == [1]

    def test_list_preview_windows_preserves_cached_xids_across_workspaces(
        self, tracker_env
    ):
        tracker, _model, _launcher = tracker_env
        tracker._config = SimpleNamespace(current_workspace_only=True)
        active_workspace = object()
        tracker._running_xids_by_desktop = {"firefox.desktop": [1, 2]}

        class WorkspaceWindow(FakeWindow):
            def __init__(self, xid: int, *, on_active_workspace: bool) -> None:
                super().__init__(xid=xid, class_group="Firefox")
                self._on_active_workspace = on_active_workspace

            def is_on_workspace(self, workspace: object) -> bool:
                assert workspace is active_workspace
                return self._on_active_workspace

        current_workspace_window = WorkspaceWindow(1, on_active_workspace=True)
        other_workspace_window = WorkspaceWindow(2, on_active_workspace=False)
        tracker._screen = FakeScreen(
            windows=[current_workspace_window, other_workspace_window],
            active_window=None,
            active_workspace=active_workspace,
        )

        assert tracker._get_windows_for("firefox.desktop") == [current_workspace_window]

        snapshots = tracker.list_preview_windows("firefox.desktop")

        assert [snapshot.id for snapshot in snapshots] == [
            WindowId.x11(1),
            WindowId.x11(2),
        ]

    def test_list_preview_windows_keeps_stale_cached_xids(self, tracker_env):
        tracker, _model, _launcher = tracker_env
        tracker._running_xids_by_desktop = {"firefox.desktop": [1, 99]}
        tracker._screen = FakeScreen(windows=[FakeWindow(1)], active_window=None)

        snapshots = tracker.list_preview_windows("firefox.desktop")

        assert [snapshot.id for snapshot in snapshots] == [
            WindowId.x11(1),
            WindowId.x11(99),
        ]
        assert snapshots[1].title == "Window"

    def test_update_running_skips_broken_windows(self, tracker_env):
        # Given
        tracker, model, _launcher = tracker_env

        class BrokenWindow:
            def get_window_type(self):
                raise TypeError("stale window object")

        good = FakeWindow(10, class_group="Firefox")
        tracker._screen = FakeScreen(windows=[BrokenWindow(), good], active_window=good)
        tracker._matcher.match_result = MagicMock(
            side_effect=lambda window, identity_hints: (
                _match("firefox.desktop") if window is good else None
            )
        )
        # When
        tracker._update_running()
        # Then
        model.update_running.assert_called_once()
        running = model.update_running.call_args.kwargs["running"]
        assert running["firefox.desktop"].xids == (10,)
        assert running["firefox.desktop"].window_ids == (WindowId.x11(10),)

    def test_update_running_preserves_matched_app_when_xid_read_fails(
        self, tracker_env
    ):
        tracker, model, _launcher = tracker_env

        class BrokenXidWindow(FakeWindow):
            def get_xid(self) -> int:  # type: ignore[override]
                raise TypeError("stale xid")

        broken = BrokenXidWindow(10, class_group="Firefox")
        tracker._screen = FakeScreen(windows=[broken], active_window=None)
        tracker._matcher.match_result = MagicMock(
            return_value=_match("firefox.desktop")
        )

        tracker._update_running()

        running = model.update_running.call_args.kwargs["running"]
        assert running["firefox.desktop"].count == 0
        assert running["firefox.desktop"].xids == ()
        assert running["firefox.desktop"].window_ids == ()


class TestWindowMatching:
    def test_match_uses_direct_class_map(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env
        win = FakeWindow(10, class_group="Firefox")
        # When
        # Then
        assert _matched_desktop_id(tracker._matcher, win) == "firefox.desktop"

    def test_match_separates_same_class_with_different_direct_exec(
        self, tracker_env, tmp_path, monkeypatch
    ):
        tracker, _model, _launcher = tracker_env
        pinned = tmp_path / "tool-v1" / "bin" / "tool"
        running = tmp_path / "tool-v2" / "bin" / "tool"
        pinned.parent.mkdir(parents=True)
        running.parent.mkdir(parents=True)
        pinned.write_bytes(b"\x7fELF")
        running.write_bytes(b"\x7fELF")
        tracker._matcher.sync_visible_items(
            [
                DockItem(
                    desktop_id="tool-v1.desktop",
                    name="Shared Tool",
                    wm_class="SharedTool",
                    exec_line=str(pinned),
                )
            ]
        )
        monkeypatch.setattr(
            tracker._matcher._app_matcher._process_identity_service,
            "identity_for_pid",
            lambda pid: ProcessIdentity(
                pid=pid,
                executable_path=running.resolve(),
            ),
        )
        window = FakeWindow(
            19,
            class_group="SharedTool",
            class_instance="SharedTool",
            pid=4242,
        )

        match = tracker._matcher.match_result(window)

        assert match is not None
        assert match.desktop_id != "tool-v1.desktop"
        assert match.runtime_app is not None
        assert match.runtime_app.executable_path == running.resolve()

    def test_match_uses_class_instance_map(self, tracker_env):
        # Given
        tracker, _model, registry = tracker_env
        registry.publish(
            application("firefox.desktop", wm_class="Firefox-Bin"),
        )
        tracker._matcher.sync_visible_items(
            [
                DockItem(
                    desktop_id="firefox.desktop",
                    kind="app",
                    wm_class="Firefox-Bin",
                )
            ]
        )
        win = FakeWindow(11, class_group="Unknown", class_instance="Firefox-Bin")
        # When
        # Then
        assert _matched_desktop_id(tracker._matcher, win) == "firefox.desktop"

    def test_match_prefers_wine_exe_instance_over_generic_wine(self, tracker_env):
        tracker, _model, registry = tracker_env
        registry.publish(
            application("wine-program.desktop", wm_class="tool.exe"),
        )
        win = FakeWindow(17, class_group="Wine", class_instance="C:\\App\\Tool.exe")

        assert _matched_desktop_id(tracker._matcher, win) == "wine-program.desktop"

    def test_match_uses_registry_candidates(self, tracker_env):
        # Given
        tracker, _model, registry = tracker_env
        registry.publish(
            application("mongodb-compass.desktop", wm_class="MongoDB Compass"),
        )
        win = FakeWindow(12, class_group="MongoDB Compass")

        # When
        # Then
        assert _matched_desktop_id(tracker._matcher, win) == "mongodb-compass.desktop"

    def test_match_uses_gnome_prefix_fallback(self, tracker_env):
        # Given
        tracker, _model, registry = tracker_env
        registry.publish(
            application("org.gnome.Terminal.desktop", wm_class="Terminal"),
        )
        win = FakeWindow(13, class_group="Terminal")

        # When
        # Then
        assert (
            _matched_desktop_id(tracker._matcher, win) == "org.gnome.Terminal.desktop"
        )

    def test_match_defers_reverse_wm_class_until_after_direct_candidates(
        self, tracker_env
    ):
        tracker, _model, registry = tracker_env
        registry.publish(
            application("org.gnome.Terminal.desktop", wm_class="Terminal"),
            application("terminal-wm-class.desktop", wm_class="terminal"),
        )
        win = FakeWindow(18, class_group="Terminal")

        assert (
            _matched_desktop_id(tracker._matcher, win) == "org.gnome.Terminal.desktop"
        )

    def test_match_returns_none_for_empty_class_group(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env
        win = FakeWindow(14, class_group="")
        # When
        # Then
        assert _matched_desktop_id(tracker._matcher, win) is None

    def test_match_returns_none_when_class_group_lookup_raises(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env

        class BrokenClassWindow(FakeWindow):
            def get_class_group_name(self):  # type: ignore[override]
                raise TypeError("invalid pointer")

        win = BrokenClassWindow(15, class_group="Firefox")
        # When
        # Then
        assert _matched_desktop_id(tracker._matcher, win) is None

    def test_match_uses_reverse_wm_class_lookup_for_unpinned_apps(self, tracker_env):
        tracker, _model, registry = tracker_env
        registry.publish(
            application(
                "org.gnome.Calculator.desktop",
                wm_class="gnome-calculator",
            )
        )
        win = FakeWindow(16, class_group="gnome-calculator")

        assert (
            _matched_desktop_id(tracker._matcher, win) == "org.gnome.Calculator.desktop"
        )


class TestWindowActions:
    def test_toggle_focus_minimizes_when_one_window_is_active(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env
        w1 = FakeWindow(1)
        w2 = FakeWindow(2)
        tracker._running_xids_by_desktop = {"firefox.desktop": [1, 2]}
        tracker._screen = FakeScreen(windows=[w1, w2], active_window=w2)

        # When
        tracker.toggle_focus("firefox.desktop")
        # Then
        assert w1.minimize_count == 1
        assert w2.minimize_count == 1

    def test_toggle_focus_activates_first_window_when_not_active(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env
        w1 = FakeWindow(1)
        w2 = FakeWindow(2)
        other = FakeWindow(99)
        tracker._running_xids_by_desktop = {"firefox.desktop": [1, 2]}
        tracker._screen = FakeScreen(windows=[w1, w2, other], active_window=other)

        # When
        tracker.toggle_focus("firefox.desktop")
        # Then
        assert w1.activated_with == [123]
        assert w2.activated_with == []

    def test_close_all_closes_all_matching_windows(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env
        w1 = FakeWindow(1)
        w2 = FakeWindow(2)
        tracker._running_xids_by_desktop = {"firefox.desktop": [1, 2]}
        tracker._screen = FakeScreen(windows=[w1, w2], active_window=None)

        # When
        tracker.close_all("firefox.desktop")
        # Then
        assert w1.closed_with == [123]
        assert w2.closed_with == [123]

    def test_close_uses_window_id_only_matching_window(self, tracker_env):
        tracker, _model, _launcher = tracker_env
        w1 = FakeWindow(1)
        w2 = FakeWindow(2)
        tracker._screen = FakeScreen(windows=[w1, w2], active_window=None)

        tracker.close(WindowId.x11(2))

        assert w1.closed_with == []
        assert w2.closed_with == [123]

    def test_activate_uses_window_id(self, tracker_env):
        tracker, _model, _launcher = tracker_env
        w1 = FakeWindow(1)
        w2 = FakeWindow(2)
        tracker._screen = FakeScreen(windows=[w1, w2], active_window=None)

        result = tracker.activate(WindowId.x11(2))

        assert result is ActionResult.OK
        assert w1.activated_with == []
        assert w2.activated_with == [123]

    def test_activate_rejects_non_x11_window_id(self, tracker_env):
        tracker, _model, _launcher = tracker_env

        result = tracker.activate(WindowId(backend=DisplayServer.WAYLAND, value="1"))

        assert result is ActionResult.UNSUPPORTED

    def test_close_uses_window_id(self, tracker_env):
        tracker, _model, _launcher = tracker_env
        w1 = FakeWindow(1)
        w2 = FakeWindow(2)
        tracker._screen = FakeScreen(windows=[w1, w2], active_window=None)

        result = tracker.close(WindowId.x11(2))

        assert result is ActionResult.OK
        assert w1.closed_with == []
        assert w2.closed_with == [123]

    def test_activate_window_handles_broken_native_calls(self, tracker_env):
        # Given
        _tracker, _model, _launcher = tracker_env

        class BrokenActivateWindow(FakeWindow):
            def activate(self, timestamp: int) -> None:  # type: ignore[override]
                raise TypeError(f"bad activate {timestamp}")

        win = BrokenActivateWindow(30)
        # When
        window_tracker_mod.WindowTracker.activate_window(win)
        # Then
        assert win.unminimize_count == 0

    def test_list_windows_handles_title_error(self, tracker_env):
        # Given
        tracker, _model, _launcher = tracker_env

        class BrokenTitleWindow(FakeWindow):
            def get_name(self) -> str:  # type: ignore[override]
                raise TypeError("bad name")

        bad = BrokenTitleWindow(40, class_group="Broken")
        tracker._running_xids_by_desktop = {"broken.desktop": [40]}
        tracker._screen = FakeScreen(windows=[bad], active_window=None)
        # When
        snapshots = tracker.list_windows("broken.desktop")
        # Then
        assert snapshots[0].title == "Window"

    def test_icon_name_for_desktop_uses_model_item_icon(self, tracker_env):
        # Given
        tracker, model, _launcher = tracker_env
        model.tracked_items.return_value = [
            DockItem(desktop_id="firefox.desktop", icon_name="firefox"),
            DockItem(desktop_id="code.desktop", icon_name="code"),
        ]
        # When
        icon_name = tracker.icon_name_for_desktop("code.desktop")
        # Then
        assert icon_name == "code"
