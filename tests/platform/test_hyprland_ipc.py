"""Tests for Hyprland IPC helpers and window service."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from docking.core.config import Config
from docking.platform.backends.base import ActionResult, DisplayServer, WindowId
from docking.platform.backends.wayland.hyprland_ipc import (
    HyprlandEvent,
    HyprlandIpcClient,
    HyprlandSocketPaths,
    HyprlandWindowService,
    HyprlandWorkspaceService,
    hyprland_socket_paths,
    parse_hyprland_event,
)
from tests.platform.application_fakes import identity_services
from tests.platform.application_fakes import window_model as _model


class FakeCommandSocket:
    def __init__(self, response: object) -> None:
        self.response = json.dumps(response).encode("utf-8")
        self.sent = b""
        self.connected_to: str | None = None
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        self.closed = True

    def settimeout(self, _timeout: float) -> None:
        return

    def connect(self, path: str) -> None:
        self.connected_to = path

    def sendall(self, data: bytes) -> None:
        self.sent += data

    def shutdown(self, _how: int) -> None:
        return

    def recv(self, _size: int) -> bytes:
        data = self.response
        self.response = b""
        return data


class FakeIpcClient:
    def __init__(self, snapshots: list[tuple[list[dict], dict]]) -> None:
        self.snapshots = snapshots
        self.query_index = 0
        self.dispatched: list[str] = []

    def query_json(self, command: str):
        if command == "monitors":
            return [{"activeWorkspace": {"id": 1}, "specialWorkspace": {"id": 0}}]
        clients, active = self.snapshots[self.query_index // 2]
        self.query_index += 1
        return clients if command == "clients" else active

    def dispatch(self, command: str) -> ActionResult:
        self.dispatched.append(command)
        return ActionResult.OK


class FakeEventStream:
    def __init__(self, callback) -> None:
        self.callback = callback
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def emit(self, name: str, data: str = "") -> None:
        pending = []
        with patch(
            "docking.platform.backends.wayland.hyprland_ipc.GLib.idle_add",
            side_effect=lambda callback: pending.append(callback) or 1,
        ):
            self.callback(HyprlandEvent(name=name, data=data))
        for callback in pending:
            callback()


def test_hyprland_socket_paths_from_environment():
    paths = hyprland_socket_paths(
        {
            "XDG_RUNTIME_DIR": "/run/user/1000",
            "HYPRLAND_INSTANCE_SIGNATURE": "abc123",
        }
    )

    assert paths == HyprlandSocketPaths(
        command=Path("/run/user/1000/hypr/abc123/.socket.sock"),
        events=Path("/run/user/1000/hypr/abc123/.socket2.sock"),
    )


def test_hyprland_socket_paths_missing_environment():
    assert hyprland_socket_paths({}) is None


def test_parse_hyprland_event_line():
    event = parse_hyprland_event("openwindow>>0xabc,1,Alacritty,Terminal\n")

    assert event is not None
    assert event.name == "openwindow"
    assert event.fields == ("0xabc", "1", "Alacritty", "Terminal")


def test_parse_hyprland_event_ignores_invalid_lines():
    assert parse_hyprland_event("") is None
    assert parse_hyprland_event("not-an-event") is None


def test_visible_workspaces_are_per_output_and_include_special_not_disabled():
    clients = [
        {
            "address": f"0x{index:x}",
            "class": "Alacritty",
            "workspace": {"id": workspace},
            "at": [0, 0],
            "size": [100, 100],
            **changes,
        }
        for index, (workspace, changes) in enumerate(
            [
                (1, {}),
                (2, {}),
                (-99, {}),
                (3, {}),
                (4, {"pinned": True}),
                (1, {"hidden": True}),
                (1, {"mapped": False}),
            ],
            start=1,
        )
    ]
    client = FakeIpcClient([(clients, {"address": "0x1"})])
    original = client.query_json
    client.query_json = lambda command: (
        [
            {"activeWorkspace": {"id": 1}, "specialWorkspace": {"id": -99}},
            {"activeWorkspace": {"id": 2}, "specialWorkspace": {"id": 0}},
            {"activeWorkspace": {"id": 3}, "disabled": True},
        ]
        if command == "monitors"
        else original(command)
    )
    service = HyprlandWindowService(
        model=_model(),
        **identity_services(),
        client=client,
        event_stream_factory=lambda _callback: None,
    )
    service.start()
    try:
        assert [row.visible for row in service.list_all_windows()] == [
            True,
            True,
            True,
            False,
            True,
            False,
            False,
        ]
        assert not service.list_all_windows()[0].can_minimize
        assert service.minimize_all("Alacritty.desktop") is ActionResult.UNSUPPORTED
        assert not client.dispatched
    finally:
        service.stop()


def test_hyprland_workspace_switch_uses_known_numeric_ids_not_names():
    client = SimpleNamespace(
        query_json=lambda command: (
            [
                {"id": -99, "name": "special:scratch"},
                {"id": 2, "name": "name; injected"},
                {"id": 1, "name": "one"},
            ]
            if command == "workspaces"
            else {"id": 2}
        ),
        dispatch=MagicMock(return_value=ActionResult.OK),
    )
    service = HyprlandWorkspaceService(windows=SimpleNamespace(client=client))
    assert [row.id for row in service.list_workspaces()] == ["1", "2"]
    assert service.active_workspace().id == "2"
    assert service.activate("2") is ActionResult.OK
    client.dispatch.assert_called_once_with("workspace 2")
    assert service.activate("2; closewindow") is ActionResult.NOT_FOUND


def test_hyprland_workspace_numbers_are_positions_not_ids():
    # Hyprland ids start at 1 and leave gaps when a workspace empties out;
    # consumers index the returned sequence, so it has to start at 0.
    client = SimpleNamespace(
        query_json=lambda command: (
            [
                {"id": -99, "name": "special:scratch"},
                {"id": 1, "name": "one"},
                {"id": 3, "name": "three"},
            ]
            if command == "workspaces"
            else {"id": 3}
        ),
        dispatch=MagicMock(return_value=ActionResult.OK),
    )
    service = HyprlandWorkspaceService(windows=SimpleNamespace(client=client))

    workspaces = service.list_workspaces()

    assert [workspace.id for workspace in workspaces] == ["1", "3"]
    assert [workspace.number for workspace in workspaces] == [0, 1]
    assert service.active_workspace() == workspaces[1]


@pytest.mark.parametrize(
    "mode,fullscreen,maximized", [(0, False, False), (1, False, True), (2, True, False)]
)
def test_hyprland_fullscreen_mode_is_not_a_boolean(mode, fullscreen, maximized):
    client = FakeIpcClient(
        [
            (
                [{"address": "0xabc", "class": "Alacritty", "fullscreen": mode}],
                {"address": "0xabc"},
            )
        ]
    )
    service = HyprlandWindowService(
        model=_model(),
        **identity_services(),
        client=client,
        event_stream_factory=lambda _callback: None,
    )
    service.start()
    try:
        row = service.list_all_windows()[0]
        assert row.fullscreen is fullscreen and row.maximized is maximized
        assert row.minimized is None
    finally:
        service.stop()


def test_ipc_client_uses_short_lived_command_socket():
    sockets: list[FakeCommandSocket] = []

    def socket_factory(_family: int, _type: int):
        sock = FakeCommandSocket([{"address": "0xabc"}])
        sockets.append(sock)
        return sock

    client = HyprlandIpcClient(
        paths=HyprlandSocketPaths(
            command=Path("/tmp/hypr/.socket.sock"),
            events=Path("/tmp/hypr/.socket2.sock"),
        ),
        socket_factory=socket_factory,
    )

    assert client.query_json("clients") == [{"address": "0xabc"}]
    assert sockets[0].connected_to == "/tmp/hypr/.socket.sock"
    assert sockets[0].sent == b"j/clients"
    assert sockets[0].closed is True


def test_hyprland_window_service_publishes_snapshot_and_actions():
    model = _model()
    client = FakeIpcClient(
        [
            (
                [
                    {
                        "address": "abc",
                        "class": "Alacritty",
                        "title": "Terminal",
                        "workspace": {"id": 2, "name": "code"},
                        "at": [10, 20],
                        "size": [800, 600],
                        "fullscreen": 0,
                        "minimized": False,
                    }
                ],
                {"address": "0xabc"},
            )
        ]
    )
    service = HyprlandWindowService(
        model=model,
        **identity_services(),
        client=client,
        event_stream_factory=lambda _callback: None,
    )

    service.start()

    windows = service.list_windows("Alacritty.desktop")
    assert len(windows) == 1
    assert windows[0].id == WindowId(DisplayServer.WAYLAND, "0xabc")
    assert windows[0].title == "Terminal"
    assert windows[0].active is True
    assert windows[0].geometry is not None
    assert windows[0].workspace_id == "2"
    model.update_running.assert_called()

    assert service.activate(windows[0].id) is ActionResult.OK
    assert service.close(windows[0].id) is ActionResult.OK
    assert client.dispatched == [
        "focuswindow address:0xabc",
        "closewindow address:0xabc",
    ]


def test_hyprland_scope_and_cycle_use_workspace_and_stable_window_ids():
    windows = [
        {"address": address, "class": "Alacritty", "workspace": {"id": workspace}}
        for address, workspace in (("0x3", 1), ("0x1", 1), ("0x2", 2))
    ]
    client = FakeIpcClient(
        [(windows, {"address": active}) for active in ("0x1", "0x3", "0x2")]
    )
    config = Config(current_workspace_only=True)
    model = _model()
    service = HyprlandWindowService(
        model=model,
        config=config,
        client=client,
        event_stream_factory=lambda _callback: None,
        **identity_services(),
    )
    service.start()
    desktop_id = "Alacritty.desktop"
    assert {row.id.value for row in service.list_windows(desktop_id)} == {"0x1", "0x3"}
    assert len(service.list_all_windows()) == 3
    assert model.update_running.call_args.kwargs["running"][desktop_id].count == 2
    assert service.cycle(desktop_id) is ActionResult.OK
    assert client.dispatched[-1] == "focuswindow address:0x3"

    config.current_workspace_only = False
    service.refresh()
    assert service.cycle(desktop_id) is ActionResult.OK
    assert client.dispatched[-1] == "focuswindow address:0x1"
    service.refresh()
    assert service.cycle(desktop_id) is ActionResult.OK
    assert client.dispatched[-1] == "focuswindow address:0x3"


def test_hyprland_most_recent_uses_rank_after_focus_moves_to_another_app():
    windows = [
        {
            "address": address,
            "class": "Alacritty",
            "workspace": {"id": workspace},
            "focusHistoryID": rank,
        }
        for address, workspace, rank in (("0x1", 1, -1), ("0x2", 1, 2), ("0x3", 2, 0))
    ]
    firefox = {"address": "0x4", "class": "firefox", "workspace": {"id": 1}}
    client = FakeIpcClient(
        [
            ([*windows, firefox], {"address": "0x1"}),
            ([*windows, firefox], {"address": "0x4"}),
            ([windows[0], firefox], {}),
        ]
    )
    config = Config(current_workspace_only=True)
    service = HyprlandWindowService(
        model=_model(),
        config=config,
        client=client,
        event_stream_factory=lambda _callback: None,
        **identity_services(),
    )
    service.start()
    app = "Alacritty.desktop"

    assert service.activate_most_recent(app) is ActionResult.OK
    assert client.dispatched[-1] == "focuswindow address:0x1"
    service.refresh()
    assert service.activate_most_recent(app) is ActionResult.OK
    assert client.dispatched[-1] == "focuswindow address:0x2"
    assert service.toggle_focus(app) is ActionResult.OK
    assert client.dispatched[-1] == "focuswindow address:0x1"
    config.current_workspace_only = False
    assert service.activate_most_recent(app) is ActionResult.OK
    assert client.dispatched[-1] == "focuswindow address:0x3"
    service.refresh()
    assert service.activate_most_recent(app) is ActionResult.OK
    assert client.dispatched[-1] == "focuswindow address:0x1"


def test_hyprland_window_service_resolves_preview_handle_from_companion_source():
    handle = object()
    source = SimpleNamespace(
        start=MagicMock(),
        stop=MagicMock(),
        protocol_handle_for_match=MagicMock(return_value=handle),
    )
    client = FakeIpcClient(
        [
            (
                [
                    {
                        "address": "0xabc",
                        "class": "Alacritty",
                        "title": "Terminal",
                    }
                ],
                {"address": "0xabc"},
            )
        ]
    )
    service = HyprlandWindowService(
        model=_model(),
        **identity_services(),
        client=client,
        preview_handle_source=source,
        event_stream_factory=lambda _callback: None,
    )

    service.start()
    window = service.list_windows("Alacritty.desktop")[0]

    assert window.can_preview is True
    assert service.protocol_handle_for_window_id(window.id) is handle
    source.protocol_handle_for_match.assert_called_with(
        desktop_id="Alacritty.desktop",
        app_id="Alacritty",
        title="Terminal",
    )

    service.stop()
    source.start.assert_called_once_with()
    source.stop.assert_called_once_with()


def test_hyprland_window_service_refreshes_on_taskbar_event():
    model = _model()
    streams: list[FakeEventStream] = []
    client = FakeIpcClient(
        [
            ([], {}),
            (
                [
                    {
                        "address": "0xdef",
                        "class": "firefox",
                        "title": "Firefox",
                        "workspace": {"id": 1},
                    }
                ],
                {"address": "0xdef"},
            ),
        ]
    )

    def stream_factory(callback):
        stream = FakeEventStream(callback)
        streams.append(stream)
        return stream

    service = HyprlandWindowService(
        model=model,
        **identity_services(),
        client=client,
        event_stream_factory=stream_factory,
    )

    service.start()
    assert streams[0].started is True
    assert service.list_windows("firefox.desktop") == ()

    streams[0].emit("openwindow", "0xdef,1,firefox,Firefox")

    windows = service.list_windows("firefox.desktop")
    assert len(windows) == 1
    assert windows[0].active is True

    service.stop()
    assert streams[0].stopped is True


def test_hyprland_window_service_ignores_other_backend_window_ids():
    client = FakeIpcClient([([], {})])
    service = HyprlandWindowService(
        model=_model(),
        **identity_services(),
        client=client,
        event_stream_factory=lambda _callback: None,
    )

    service.start()

    assert service.activate(WindowId.x11(1)) is ActionResult.NOT_FOUND
    assert service.close(WindowId.x11(1)) is ActionResult.NOT_FOUND
