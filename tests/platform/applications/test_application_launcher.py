"""Tests for registry-backed selected-application launching."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import docking.platform.applications.implementations.unix.launch as launcher_mod
from docking.platform.applications.implementations.unix import discovery
from docking.platform.applications.launcher import ApplicationLauncher
from docking.platform.applications.types import (
    ActionSource,
    ApplicationAction,
    ApplicationInfo,
    ApplicationLocation,
    ApplicationOrigin,
)
from tests.platform_factories import make_application_launcher


class _Registry:
    def __init__(self, applications: list[ApplicationInfo]) -> None:
        self.applications = {
            application.desktop_id: application for application in applications
        }
        self.handles: dict[str, object] = {}
        self.listing_handles: dict[str, object] = {}

    def get(self, desktop_id: str) -> ApplicationInfo | None:
        return self.applications.get(desktop_id)

    def gio_handle_for(self, desktop_id: str) -> object | None:
        return self.handles.get(desktop_id)

    def gio_handle_for_unidentified(self, listing_key: str) -> object | None:
        return self.listing_handles.get(listing_key)


def _application(
    *,
    desktop_id: str = "example.desktop",
    exec_line: str = "/opt/example/bin/example %U",
    location: ApplicationLocation = ApplicationLocation.SANDBOX,
    has_gio_source: bool = True,
    actions: tuple[ApplicationAction, ...] = (),
) -> ApplicationInfo:
    return ApplicationInfo(
        desktop_id=desktop_id,
        name="Example",
        declared_icon="example",
        wm_class="Example",
        exec_line=exec_line,
        origin=ApplicationOrigin.INSTALLED,
        location=location,
        desktop_file=Path(f"/applications/{desktop_id}"),
        executable_path=Path("/opt/example/bin/example"),
        aliases=("example",),
        visible=True,
        has_gio_source=has_gio_source,
        actions=actions,
    )


def _launcher(
    application: ApplicationInfo,
    *,
    popen=None,
) -> tuple[ApplicationLauncher, _Registry, MagicMock]:
    registry = _Registry([application])
    store = MagicMock()
    return (
        make_application_launcher(
            registry,  # type: ignore[arg-type]
            store,
            popen=popen,
        ),
        registry,
        store,
    )


def test_quicklist_uses_gio_only_when_application_is_gio_backed():
    actions = (
        ApplicationAction(
            action_id="shared",
            name="Shared",
            sources=frozenset({ActionSource.GIO, ActionSource.DESKTOP_FILE}),
        ),
        ApplicationAction(
            action_id="file-only",
            name="File Only",
            sources=frozenset({ActionSource.DESKTOP_FILE}),
        ),
    )
    gio_launcher, _registry, _store = _launcher(_application(actions=actions))
    file_launcher, _registry, _store = _launcher(
        _application(has_gio_source=False, actions=actions)
    )

    assert gio_launcher.quicklist_actions("example.desktop") == [actions[0]]
    assert file_launcher.quicklist_actions("example.desktop") == [
        actions[0],
        actions[1],
    ]


def test_direct_launch_strips_field_codes_sets_flags_and_records_provenance():
    process = SimpleNamespace(pid=123, poll=lambda: None)
    popen = MagicMock(return_value=process)
    launcher, _registry, store = _launcher(
        _application(exec_line='"/opt/example/bin/example" --new-window "%u"'),
        popen=popen,
    )

    assert launcher.launch("example.desktop") is True

    popen.assert_called_once()
    assert popen.call_args.args[0] == [
        "/opt/example/bin/example",
        "--new-window",
    ]
    assert popen.call_args.kwargs["shell"] is False
    assert popen.call_args.kwargs["start_new_session"] is True
    store.record_launch.assert_called_once_with(
        process=process,
        desktop_id="example.desktop",
        executable_path=Path("/opt/example/bin/example"),
    )


@pytest.mark.parametrize("exec_line", ["", "true"])
def test_dbus_activatable_desktop_file_uses_its_retained_gio_handle(
    tmp_path, exec_line
):
    desktop = tmp_path / "org.example.App.desktop"
    desktop.write_text(
        "[Desktop Entry]\nType=Application\nName=App\nDBusActivatable=true\n"
        + (f"Exec={exec_line}\n" if exec_line else ""),
        encoding="utf-8",
    )
    handle = discovery.Gio.DesktopAppInfo.new_from_filename(str(desktop))
    assert handle is not None
    application = discovery.application_from_gio(
        desktop_id=desktop.name,
        app_info=handle,
        fallback_path=None,
        fallback_facts=None,
    )
    popen = MagicMock()
    launcher, registry, store = _launcher(application, popen=popen)
    launch_handle = MagicMock()
    registry.handles[desktop.name] = launch_handle

    for outcome in (True, False):
        launch_handle.launch.return_value = outcome
        assert launcher.launch(desktop.name) is outcome
        launch_handle.launch.assert_called_with([], None)

    popen.assert_not_called()
    store.record_launch.assert_not_called()


def test_dbus_activatable_desktop_file_disappears_before_launch(tmp_path):
    application = replace(
        _application(),
        dbus_activatable=True,
        desktop_file=tmp_path / "org.example.App.desktop",
    )
    popen = MagicMock()
    launcher, _registry, _store = _launcher(application, popen=popen)

    assert launcher.launch(application.desktop_id) is False
    popen.assert_not_called()


def test_host_dbus_activation_uses_host_desktop_file(monkeypatch, tmp_path):
    desktop = tmp_path / "org.example.App.desktop"
    desktop.write_text(
        "[Desktop Entry]\nType=Application\nName=App\nDBusActivatable=true\n",
        encoding="utf-8",
    )
    facts = discovery.file_facts(desktop)
    application = discovery._application_from_file(
        desktop_id=desktop.name,
        path=Path("/run/host/usr/share/applications") / desktop.name,
        facts=facts,
    )
    popen = MagicMock()
    launcher, _registry, store = _launcher(application, popen=popen)
    monkeypatch.setattr(
        launcher_mod.flatpak,
        "host_command",
        lambda argv: ["flatpak-spawn", "--host", *argv],
    )

    assert launcher.launch(application.desktop_id)
    assert popen.call_args.args[0] == [
        "flatpak-spawn",
        "--host",
        "gio",
        "launch",
        "/usr/share/applications/org.example.App.desktop",
    ]
    store.record_launch.assert_not_called()


def test_direct_launch_preserves_intentionally_empty_arguments():
    popen = MagicMock()
    launcher, _registry, _store = _launcher(
        _application(exec_line='/opt/example/bin/example "" "   " "100%%" "%u" tail'),
        popen=popen,
    )

    assert launcher.launch("example.desktop")
    assert popen.call_args.args[0] == [
        "/opt/example/bin/example",
        "",
        "   ",
        "100%",
        "tail",
    ]


@pytest.mark.parametrize("autostart_id", [None, "session-startup-id"])
def test_direct_launch_drops_autostart_id_without_changing_parent_environment(
    monkeypatch, autostart_id
):
    if autostart_id is None:
        monkeypatch.delenv("DESKTOP_AUTOSTART_ID", raising=False)
    else:
        monkeypatch.setenv("DESKTOP_AUTOSTART_ID", autostart_id)
    parent_env = dict(os.environ)
    popen = MagicMock()
    launcher, _registry, _store = _launcher(_application(), popen=popen)

    assert launcher.launch("example.desktop")

    child_env = popen.call_args.kwargs["env"]
    expected_env = parent_env.copy()
    expected_env.pop("DESKTOP_AUTOSTART_ID", None)
    assert "DESKTOP_AUTOSTART_ID" not in child_env
    assert child_env == expected_env
    assert dict(os.environ) == parent_env


def test_host_launch_routes_through_flatpak_spawn(monkeypatch):
    popen = MagicMock(return_value=SimpleNamespace(pid=123, poll=lambda: None))
    launcher, _registry, _store = _launcher(
        _application(location=ApplicationLocation.HOST),
        popen=popen,
    )
    monkeypatch.setattr(
        launcher_mod.flatpak,
        "host_command",
        lambda argv: ["flatpak-spawn", "--host", *argv],
    )

    assert launcher.launch("example.desktop") is True
    assert popen.call_args.args[0] == [
        "flatpak-spawn",
        "--host",
        "/opt/example/bin/example",
    ]


def test_gio_action_and_uri_launches_do_not_record_provenance():
    action = ApplicationAction(
        action_id="new-window",
        name="New Window",
        sources=frozenset({ActionSource.GIO}),
    )
    launcher, registry, store = _launcher(_application(actions=(action,)))
    handle = MagicMock()
    registry.handles["example.desktop"] = handle

    assert launcher.launch_action("example.desktop", "new-window") is True
    assert launcher.launch_app_uris(
        "example.desktop",
        ["file:///tmp/one", "file:///tmp/two"],
    )

    handle.launch_action.assert_called_once_with("new-window", None)
    handle.launch_uris.assert_called_once_with(
        ["file:///tmp/one", "file:///tmp/two"],
        None,
    )
    store.record_launch.assert_not_called()


def test_host_uri_launch_crosses_flatpak_boundary_without_using_sandbox_gio(
    monkeypatch,
):
    application = replace(
        _application(location=ApplicationLocation.HOST),
        desktop_file=Path("/run/host/usr/share/applications/example.desktop"),
    )
    popen = MagicMock()
    launcher, registry, store = _launcher(application, popen=popen)
    handle = MagicMock()
    registry.handles["example.desktop"] = handle
    host_command = MagicMock(return_value=["flatpak-spawn", "--host", "gio", "launch"])
    monkeypatch.setattr(launcher_mod, "is_flatpak", lambda: True)
    monkeypatch.setattr(launcher_mod.flatpak, "host_command", host_command)
    uris = ["file:///tmp/one file.txt", "file:///tmp/two.txt"]

    assert launcher.launch_app_uris("example.desktop", uris) is True

    host_command.assert_called_once_with(
        [
            "gio",
            "launch",
            "/usr/share/applications/example.desktop",
            *uris,
        ]
    )
    popen.assert_called_once()
    handle.launch_uris.assert_not_called()
    store.record_launch.assert_not_called()


def test_host_uri_launch_outside_flatpak_uses_native_gio(monkeypatch):
    launcher, registry, _store = _launcher(
        _application(location=ApplicationLocation.HOST)
    )
    handle = MagicMock()
    registry.handles["example.desktop"] = handle
    monkeypatch.setattr(launcher_mod, "is_flatpak", lambda: False)

    assert launcher.launch_app_uris("example.desktop", ["file:///tmp/document.txt"])

    handle.launch_uris.assert_called_once_with(["file:///tmp/document.txt"], None)


def test_host_uri_launch_fails_cleanly_when_host_command_is_unavailable(monkeypatch):
    popen = MagicMock()
    launcher, registry, _store = _launcher(
        _application(location=ApplicationLocation.HOST),
        popen=popen,
    )
    handle = MagicMock()
    registry.handles["example.desktop"] = handle
    monkeypatch.setattr(launcher_mod, "is_flatpak", lambda: True)
    monkeypatch.setattr(launcher_mod.flatpak, "host_command", lambda _argv: None)

    assert (
        launcher.launch_app_uris("example.desktop", ["file:///tmp/document.txt"])
        is False
    )
    popen.assert_not_called()
    handle.launch_uris.assert_not_called()


def test_gio_backed_file_only_merged_action_still_routes_through_gio():
    action = ApplicationAction(
        action_id="private",
        name="Private",
        sources=frozenset({ActionSource.DESKTOP_FILE}),
        file_exec_line="/opt/example/bin/example --private %U",
    )
    popen = MagicMock()
    launcher, registry, store = _launcher(
        _application(actions=(action,)),
        popen=popen,
    )
    handle = MagicMock()
    registry.handles["example.desktop"] = handle

    assert launcher.quicklist_actions("example.desktop") == []
    assert launcher.launch_action("example.desktop", "private") is True

    handle.launch_action.assert_called_once_with("private", None)
    popen.assert_not_called()
    store.record_launch.assert_not_called()


def test_host_file_only_action_uses_its_exec_fallback(monkeypatch):
    action = ApplicationAction(
        action_id="private",
        name="Private",
        sources=frozenset({ActionSource.DESKTOP_FILE}),
        file_exec_line="/opt/example/bin/example --private %U",
    )
    process = SimpleNamespace(pid=456, poll=lambda: None)
    popen = MagicMock(return_value=process)
    launcher, registry, store = _launcher(
        _application(location=ApplicationLocation.HOST, actions=(action,)),
        popen=popen,
    )
    handle = MagicMock()
    registry.handles["example.desktop"] = handle
    monkeypatch.setattr(
        launcher_mod.flatpak,
        "host_command",
        lambda argv: ["flatpak-spawn", "--host", *argv],
    )

    assert launcher.launch_action("example.desktop", "private") is True

    assert popen.call_args.args[0] == [
        "flatpak-spawn",
        "--host",
        "/opt/example/bin/example",
        "--private",
    ]
    handle.launch_action.assert_not_called()
    store.record_launch.assert_called_once()


def test_non_gio_file_only_action_uses_its_exec_fallback():
    action = ApplicationAction(
        action_id="private",
        name="Private",
        sources=frozenset({ActionSource.DESKTOP_FILE}),
        file_exec_line="/opt/example/bin/example --private %U",
    )
    process = SimpleNamespace(pid=456, poll=lambda: None)
    popen = MagicMock(return_value=process)
    launcher, registry, store = _launcher(
        _application(has_gio_source=False, actions=(action,)),
        popen=popen,
    )
    handle = MagicMock()
    registry.handles["example.desktop"] = handle

    assert launcher.launch_action("example.desktop", "private") is True

    assert popen.call_args.args[0] == [
        "/opt/example/bin/example",
        "--private",
    ]
    handle.launch_action.assert_not_called()
    store.record_launch.assert_called_once()


def test_new_window_falls_back_to_direct_launch_after_gio_error(monkeypatch):
    action = ApplicationAction(
        action_id="new-window",
        name="New Window",
        sources=frozenset({ActionSource.GIO}),
    )
    popen = MagicMock(return_value=SimpleNamespace(pid=12, poll=lambda: None))
    launcher, registry, store = _launcher(
        _application(actions=(action,)),
        popen=popen,
    )
    handle = MagicMock()
    handle.launch_action.side_effect = RuntimeError("gio failed")
    registry.handles["example.desktop"] = handle
    monkeypatch.setattr(launcher_mod.GLib, "Error", RuntimeError, raising=False)

    assert launcher.launch_new_window("example.desktop") is True
    popen.assert_called_once()
    store.record_launch.assert_called_once()


def test_uri_gio_error_returns_false_without_provenance(monkeypatch):
    launcher, registry, store = _launcher(_application())
    handle = MagicMock()
    handle.launch_uris.side_effect = RuntimeError("gio failed")
    registry.handles["example.desktop"] = handle
    monkeypatch.setattr(launcher_mod.GLib, "Error", RuntimeError, raising=False)

    assert (
        launcher.launch_app_uris(
            "example.desktop",
            ["file:///tmp/document.txt"],
        )
        is False
    )
    store.record_launch.assert_not_called()


def test_idless_listing_uses_opaque_token_without_exposing_handle():
    launcher, registry, store = _launcher(_application())
    handle = MagicMock()
    registry.listing_handles["gio-idless:0"] = handle

    assert launcher.launch_listing("gio-idless:0") is True
    assert launcher.launch_listing("missing") is False

    handle.launch.assert_called_once_with([], None)
    store.record_launch.assert_not_called()


def test_missing_app_empty_uris_and_spawn_errors_return_false():
    popen = MagicMock(side_effect=OSError("boom"))
    launcher, _registry, store = _launcher(_application(), popen=popen)

    assert launcher.launch("missing.desktop") is False
    assert launcher.launch_app_uris("example.desktop", []) is False
    assert launcher.launch("example.desktop") is False
    store.record_launch.assert_not_called()
