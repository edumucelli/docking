"""Integration-style tests for DnDHandler."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, MagicMock

import pytest

from docking.platform.applications.implementations.unix import entries as native_entries
from tests.platform_factories import (
    make_application_launcher,
    make_application_registry,
)

try:
    import gi  # noqa: F401
except ModuleNotFoundError:  # pragma: no cover
    gi_mock = MagicMock()
    gi_mock.require_version = MagicMock()
    sys.modules.setdefault("gi", gi_mock)
    sys.modules.setdefault("gi.repository", gi_mock.repository)

import docking.platform.applications.implementations.unix.launch as desktop_launch_mod
import docking.ui.dnd as dnd_mod
from docking.core.config import Config, PinnedEntry
from docking.core.items import APP_KIND, APPLET_KIND, FILE_KIND, FOLDER_KIND
from docking.core.position import Position
from docking.core.theme import Theme
from docking.platform.applications.drag import (
    APPLICATION_DRAG_INFO,
    APPLICATION_DRAG_MIME,
)
from docking.platform.applications.identity import LaunchProvenanceStore
from docking.platform.applications.implementations.unix.registration import (
    UnixExecutableRegistrationBackend,
)
from docking.platform.applications.types import (
    ApplicationInfo,
    ApplicationLocation,
    ApplicationOrigin,
)
from docking.platform.model import DockItem
from docking.platform.targets import TargetService
from docking.ui.geometry import Rect, build_geometry_frame
from tests.platform.application_fakes import ApplicationRegistryStub


def _frame(*, item_index: int = -1, insert_index: int = 0, count: int = 1):
    item_geometries = [
        SimpleNamespace(
            item=DockItem(desktop_id=f"item{i}.desktop", kind=APP_KIND),
            draw_rect=Rect(i * 70, 0, 48, 48),
        )
        for i in range(count)
    ]
    return SimpleNamespace(
        cursor_rect=Rect(0, 0, 400, 60),
        item_geometries=item_geometries,
        item_index_at_point=MagicMock(return_value=item_index),
        item_at_point=MagicMock(return_value=None),
        insertion_index_for_main=MagicMock(return_value=insert_index),
    )


def _application(
    desktop_id: str,
    *,
    name: str = "Application",
    icon_name: str = "application-x-executable",
    wm_class: str = "application",
    exec_line: str = "/usr/bin/application",
    desktop_file=None,
    location: ApplicationLocation = ApplicationLocation.SANDBOX,
) -> ApplicationInfo:
    return ApplicationInfo(
        desktop_id=desktop_id,
        name=name,
        declared_icon=icon_name,
        wm_class=wm_class,
        exec_line=exec_line,
        origin=ApplicationOrigin.INSTALLED,
        location=location,
        desktop_file=desktop_file,
        executable_path=None,
        aliases=(),
        visible=True,
        has_gio_source=True,
    )


@pytest.mark.parametrize(
    "identifier", ["Microsoft.WindowsNotepad_8wekyb3d8bbwe!App", "windows:résumé"]
)
@pytest.mark.parametrize("delivery", ["id", "file"])
def test_application_id_drop_pins_registry_identity_and_never_opens_or_generates_files(
    monkeypatch, tmp_path, identifier, delivery
):
    handler = _make_handler(monkeypatch)
    application = _application(identifier)
    handler._application_registry.get.return_value = application
    handler._try_drop_on_applet = MagicMock()
    handler._try_open_with_launcher = MagicMock()
    handler.drop_insert_index = 2
    handler._model.pinned_index_before.return_value = 2
    selection = MagicMock()
    selection.get_data.return_value = identifier.encode("utf-8")
    info = APPLICATION_DRAG_INFO
    if delivery == "file":
        path = tmp_path / "Export résumé 日本語.lnk"
        selection.get_uris.return_value = [path.as_uri()]
        handler._application_registry.resolve_by_export_file.return_value = application
        info = 1
    finish = MagicMock()
    monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)
    handler._on_drag_data_received(
        handler._drawing_area, MagicMock(), 20, 8, selection, info, 1
    )
    handler._model.insert_pinned_application.assert_called_once_with(
        desktop_id=identifier, index=2
    )
    handler._try_drop_on_applet.assert_not_called()
    handler._try_open_with_launcher.assert_not_called()
    if delivery == "id":
        selection.get_uris.assert_not_called()
    else:
        handler._application_registry.resolve_by_export_file.assert_called_once_with(
            path
        )
        selection.get_data.assert_not_called()
    handler._application_registry.register_executable.assert_not_called()
    assert handler.drop_insert_index == -1 and not handler._drop_committed
    assert finish.call_args.args[1] is True


@pytest.mark.parametrize("state", ["missing", "hidden", "invalid"])
def test_unavailable_or_invalid_application_id_drop_is_rejected(monkeypatch, state):
    handler = _make_handler(monkeypatch)
    application = _application("app")
    if state == "hidden":
        from dataclasses import replace

        application = replace(application, visible=False)
    handler._application_registry.get.return_value = (
        None if state == "missing" else application
    )
    selection = MagicMock()
    selection.get_data.return_value = b"\xff" if state == "invalid" else b"app"
    finish = MagicMock()
    monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)
    handler._on_drag_data_received(
        handler._drawing_area, MagicMock(), 20, 8, selection, APPLICATION_DRAG_INFO, 1
    )
    handler._model.insert_pinned_application.assert_not_called()
    assert finish.call_args.args[1] is False


def test_application_id_motion_does_not_offer_file_open_or_trash_target(monkeypatch):
    handler = _make_handler(monkeypatch)
    handler._model.get_applet.return_value = SimpleNamespace(
        accepts_drop_uris=lambda: True
    )
    applet = DockItem("applet://trash", kind=APPLET_KIND)
    frame = _frame()
    frame.item_geometries[0].item = applet
    frame.insertion_index_for_main.return_value = -1
    handler._geometry_builder = SimpleNamespace(build_frame=lambda **_kwargs: frame)
    context = MagicMock()
    context.list_targets.return_value = [
        SimpleNamespace(name=lambda: APPLICATION_DRAG_MIME)
    ]
    monkeypatch.setattr(dnd_mod.Gdk, "drag_status", lambda *_args: None)
    handler._on_drag_motion(handler._drawing_area, context, 20, 8, 1)
    assert handler.drop_target_id == ""


def _make_handler(
    monkeypatch,
    lock_icons: bool = False,
    *,
    application_registry=None,
    application_launcher=None,
    icon_loader=None,
    target_service=None,
):
    drawing_area = MagicMock()
    default_frame = _frame()

    model = MagicMock()
    model.find_by_desktop_id.return_value = None
    model.pinned_index_before.return_value = 0
    model.finish_drag_reorder.return_value = True
    config = SimpleNamespace(
        lock_icons=lock_icons,
        pos=Position.BOTTOM,
        icon_size=48,
        zoom_percent=2.0,
        scaled_icon_size=96,
        pinned=[],
        save=MagicMock(),
    )

    def insert_pinned_item(*, item: DockItem, index: int) -> bool:
        if model.find_by_desktop_id(item.desktop_id) is not None:
            return False
        item.is_pinned = True
        model.pinned_items.insert(index, item)
        config.pinned.insert(index, PinnedEntry(kind=item.kind, target=item.target))
        config.save()
        model.notify()
        return True

    model.insert_pinned_item.side_effect = insert_pinned_item

    def insert_pinned_application(*, desktop_id: str, index: int) -> bool:
        return insert_pinned_item(
            item=DockItem(
                desktop_id=desktop_id,
                kind=APP_KIND,
                target=desktop_id,
                is_pinned=True,
            ),
            index=index,
        )

    model.insert_pinned_application.side_effect = insert_pinned_application
    renderer = SimpleNamespace(slide_offsets={}, prev_positions={})
    theme = SimpleNamespace(item_padding=8, horizontal_padding=10)
    if application_registry is None:
        application_registry = MagicMock()
        application_registry.registrations = UnixExecutableRegistrationBackend()
        application_registry.get.return_value = None
        application_registry.register_executable.return_value = None
        application_registry.resolve_by_desktop_file.return_value = None
        application_registry.resolve_by_export_file.return_value = None
    application_launcher = application_launcher or MagicMock()
    icon_loader = icon_loader or MagicMock()
    if target_service is None:
        target_service = MagicMock()
        target_service.resolve_file.return_value = None
    autohide = SimpleNamespace(
        enabled=True,
        set_disabled=MagicMock(),
        set_hovered=MagicMock(),
        on_mouse_enter=MagicMock(),
        on_mouse_leave=MagicMock(),
    )
    pointer = MagicMock()
    pointer.get_position.return_value = (None, 0, 0)
    seat = MagicMock()
    seat.get_pointer.return_value = pointer
    display = MagicMock()
    display.get_default_seat.return_value = seat
    window = SimpleNamespace(
        cursor_x=20.0,
        cursor_y=8.0,
        invalidate_current_geometry_frame=MagicMock(),
        autohide=autohide,
        is_pointer_inside_dock=MagicMock(return_value=False),
        get_display=MagicMock(return_value=display),
        get_position=MagicMock(return_value=(0, 0)),
        get_size=MagicMock(return_value=(400, 60)),
    )
    folder_stack = MagicMock()
    folder_stack.open_item_id.return_value = None
    monkeypatch.setattr(dnd_mod, "show_poof", MagicMock())
    handler = dnd_mod.DnDHandler(
        drawing_area,
        window,
        model,
        config,
        renderer,
        theme,
        geometry_builder=SimpleNamespace(build_frame=lambda **_kwargs: default_frame),
        folder_stack=folder_stack,
        application_registry=application_registry,
        application_launcher=application_launcher,
        icon_loader=icon_loader,
        target_service=target_service,
    )
    handler._test_folder_stack = folder_stack
    return handler


def test_selected_app_uri_drop_uses_shared_application_launcher(monkeypatch):
    application_launcher = MagicMock()
    application_launcher.launch_app_uris.return_value = True
    handler = _make_handler(
        monkeypatch,
        application_launcher=application_launcher,
    )
    handler.drop_insert_index = -1
    frame = _frame(count=1)
    handler._geometry_builder = SimpleNamespace(
        build_frame=lambda **_kwargs: frame,
    )

    assert handler._try_open_with_launcher(
        x=10,
        y=10,
        uris=["file:///tmp/document.txt", "file:///tmp/ignored.desktop"],
    )

    application_launcher.launch_app_uris.assert_called_once_with(
        "item0.desktop",
        ["file:///tmp/document.txt"],
    )


@pytest.mark.parametrize("launch_fails", [False, True], ids=["success", "failure"])
@pytest.mark.skipif(sys.platform == "win32", reason="Flatpak uses POSIX host paths")
def test_host_uri_drop_flows_through_real_launcher_without_pinning(
    monkeypatch, tmp_path, launch_fails
):
    application = _application(
        "viewer.desktop",
        desktop_file=Path("/run/host/usr/share/applications/viewer.desktop"),
        location=ApplicationLocation.HOST,
    )
    registry = ApplicationRegistryStub((application,))
    popen = MagicMock()
    if launch_fails:
        popen.side_effect = OSError("host launch failed")
    launcher = make_application_launcher(
        registry,  # type: ignore[arg-type]
        LaunchProvenanceStore(),
        popen=popen,
    )
    monkeypatch.setattr(desktop_launch_mod, "is_flatpak", lambda: True)
    monkeypatch.setattr(
        desktop_launch_mod.flatpak,
        "host_command",
        lambda argv: ["flatpak-spawn", "--host", *argv],
    )
    handler = _make_handler(
        monkeypatch,
        application_registry=registry,
        application_launcher=launcher,
    )
    handler._drag_from = -1
    handler._drop_committed = True
    handler.drop_insert_index = -1
    app_item = DockItem("viewer.desktop", kind=APP_KIND)
    handler._geometry_builder = SimpleNamespace(
        build_frame=lambda **_kwargs: SimpleNamespace(
            cursor_rect=Rect(0, 0, 400, 60),
            item_geometries=(
                SimpleNamespace(item=app_item, draw_rect=Rect(0, 0, 48, 48)),
            ),
        )
    )
    uris = [
        (tmp_path / "one file.txt").as_uri(),
        (tmp_path / "two.txt").as_uri(),
    ]
    selection = MagicMock()
    selection.get_uris.return_value = uris
    finish = MagicMock()
    monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

    handler._on_drag_data_received(
        handler._drawing_area,
        MagicMock(),
        10,
        10,
        selection,
        1,
        77,
    )

    assert popen.call_args.args[0] == [
        "flatpak-spawn",
        "--host",
        "gio",
        "launch",
        "/usr/share/applications/viewer.desktop",
        *uris,
    ]
    handler._model.insert_pinned_item.assert_not_called()
    handler._model.insert_pinned_application.assert_not_called()
    handler._target_service.resolve_file.assert_not_called()
    finish.assert_called_once_with(ANY, not launch_fails, False, 77)


def _handler_with_live_layout(monkeypatch, path, config, applications):
    from docking.applets.services import AppletServices
    from docking.platform.applications.recents import (
        RecentApplications,
        RecentApplicationsPersistence,
    )
    from tests.platform_factories import make_dock_model

    config.save(path)
    config = Config.load(path)
    handler = _make_handler(monkeypatch)
    registry = handler._application_registry
    registry.initial_discovery_pending = False
    registry.get.side_effect = applications.get
    handler._icon_loader.load_icon.return_value = None
    handler._icon_loader.load_desktop_icon.return_value = None
    handler._target_service.resolve_file.side_effect = lambda *, target, size: (
        SimpleNamespace(
            target=target,
            name=target,
            icon_name="text-x-generic",
            icon=None,
            is_dir=False,
        )
    )
    model = make_dock_model(
        config=config,
        applet_services=AppletServices(),
        recent_applications=RecentApplications(
            registry, RecentApplicationsPersistence(config)
        ),
        application_registry=registry,
        application_launcher=handler._application_launcher,
        icon_loader=handler._icon_loader,
        target_service=handler._target_service,
    )
    handler._model = model
    handler._config = config
    handler._theme = Theme()
    handler._geometry_builder = SimpleNamespace(
        build_frame=lambda **kwargs: build_geometry_frame(
            items=model.visible_items(),
            config=config,
            theme=handler._theme,
            window_w=480,
            window_h=80,
            cursor_main=kwargs.get("main_cursor", -1.0),
            autohide_state=None,
            drop_insert_index=kwargs.get("drop_insert_index", -1),
        )
    )
    monkeypatch.setattr(dnd_mod.Gdk, "drag_status", MagicMock())
    monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", MagicMock())
    return handler


@pytest.mark.parametrize(
    "outcome", ["escape", "inside-drop", "drag-off", "layout-changed"]
)
def test_drag_reorder_stages_runtime_promotion_until_drop(
    monkeypatch, tmp_path, outcome
):
    from dataclasses import replace

    from docking.platform.applications.running import RunningAppInfo

    path = tmp_path / "dock.json"
    app = "a.desktop"
    portable = "runtime.desktop"
    other = "other.desktop"
    installed = _application(portable)
    runtime = replace(
        installed,
        origin=ApplicationOrigin.RUNTIME,
        executable_path=tmp_path / "portable",
        has_gio_source=False,
    )
    handler = _handler_with_live_layout(
        monkeypatch,
        path,
        Config(pinned=[PinnedEntry(APP_KIND, app)]),
        {app: _application(app), other: _application(other)},
    )
    model = handler._model
    registry = handler._application_registry

    def register_executable(*_args, **_kwargs):
        registry.get.side_effect = {
            app: _application(app),
            portable: installed,
            other: _application(other),
        }.get
        return installed

    registry.register_executable.side_effect = register_executable
    model.update_running({portable: RunningAppInfo(count=1, runtime_app=runtime)})
    shown = model.visible_items()
    temporary = shown[1]
    frame = handler._geometry_builder.build_frame()
    source, destination = [entry.draw_rect for entry in frame.item_geometries]
    handler._window.cursor_x = source.x + source.w / 2
    handler._window.cursor_y = source.y + source.h / 2
    widget, context = handler._drawing_area, MagicMock()
    handler._on_drag_begin(widget, context)
    handler._on_drag_motion(
        widget,
        context,
        int(destination.x + destination.w - 1),
        int(destination.y + 3),
        1,
    )

    assert [item.desktop_id for item in model.visible_items()] == [portable, app]
    assert model.pinned_items == [shown[0]]
    assert not temporary.is_pinned and temporary.application_info is runtime
    registry.register_executable.assert_not_called()
    assert Config.load(path).pinned == [app]

    if outcome == "layout-changed":
        assert model.pin_application(other)
    if outcome in {"inside-drop", "layout-changed"}:
        handler._on_drag_drop(widget, context, 0, 0, 2)
        handler._on_drag_data_received(widget, context, 0, 0, MagicMock(), 0, 2)
        assert dnd_mod.Gtk.drag_finish.call_args.args[1] is (outcome == "inside-drop")
    else:
        handler._on_drag_leave(widget, context, 2)
        monkeypatch.setattr(
            dnd_mod,
            "get_pointer_position",
            lambda _display: SimpleNamespace(x=200, y=0),
        )
        monkeypatch.setattr(
            dnd_mod,
            "window_screen_position",
            lambda _window: SimpleNamespace(x=0, y=200),
        )
        handler._on_drag_failed(
            widget,
            context,
            dnd_mod.Gtk.DragResult.NO_TARGET
            if outcome == "drag-off"
            else dnd_mod.Gtk.DragResult.USER_CANCELLED,
        )
    handler._on_drag_end(widget, context)

    expected = {
        "escape": [app],
        "inside-drop": [portable, app],
        "drag-off": [],
        "layout-changed": [app, other],
    }[outcome]
    assert Config.load(path).pinned == expected
    assert [item.desktop_id for item in model.pinned_items] == expected
    if outcome == "inside-drop":
        assert model.pinned_items[0] is temporary and temporary.is_pinned
        registry.register_executable.assert_called_once()
    else:
        assert not temporary.is_pinned and temporary.application_info is runtime
        registry.register_executable.assert_not_called()


@pytest.mark.parametrize("drop", ["running-app", "between-files", "after-files"])
def test_anchored_external_gap_translates_to_saved_order(monkeypatch, tmp_path, drop):
    from docking.platform.applications.running import RunningAppInfo

    path = tmp_path / "dock.json"
    a, b, app = "a.desktop", "b.desktop", "new.desktop"
    f1, f2, f3, f4 = [(tmp_path / f"note{n}.txt").as_uri() for n in range(1, 5)]
    handler = _handler_with_live_layout(
        monkeypatch,
        path,
        Config(
            anchor_files=True,
            pinned=[
                PinnedEntry(FILE_KIND, f1),
                PinnedEntry(APP_KIND, a),
                PinnedEntry(FILE_KIND, f2),
                PinnedEntry(APP_KIND, b),
            ],
        ),
        {desktop_id: _application(desktop_id) for desktop_id in (a, b, app)},
    )
    model = handler._model
    widget, context, selection = handler._drawing_area, MagicMock(), MagicMock()
    info = 1
    if drop == "running-app":
        model.update_running({app: RunningAppInfo(count=1)})
        temporary = model.find_by_desktop_id(app)
        context.list_targets.return_value = [
            SimpleNamespace(name=lambda: APPLICATION_DRAG_MIME)
        ]
        selection.get_data.return_value = app.encode()
        info = APPLICATION_DRAG_INFO
    else:
        selection.get_uris.return_value = [f3, f4]
    geometries = handler._geometry_builder.build_frame().item_geometries
    index = (
        0
        if drop == "running-app"
        else len(geometries) - (2 if drop == "between-files" else 1)
    )
    left = geometries[index].draw_rect
    x = (
        int((left.x + left.w + geometries[index + 1].draw_rect.x) / 2)
        if index + 1 < len(geometries)
        else int(left.x + left.w)
    )
    y = int(left.y + left.h / 2)
    handler._on_drag_motion(widget, context, x, y, 1)
    handler._on_drag_data_received(widget, context, x, y, selection, info, 2)

    assert dnd_mod.Gtk.drag_finish.call_args.args[1] is True
    if drop == "running-app":
        assert model.find_by_desktop_id(app) is temporary and temporary.is_pinned
        assert [item.desktop_id for item in model.visible_items()] == [
            a,
            app,
            b,
            f1,
            f2,
        ]
        assert Config.load(path).pinned == [f1, a, f2, app, b]
    else:
        files = [f1, f3, f4, f2] if drop == "between-files" else [f1, f2, f3, f4]
        assert [item.desktop_id for item in model.visible_items()] == [a, b, *files]
        assert Config.load(path).pinned == (
            [f1, a, f3, f4, f2, b]
            if drop == "between-files"
            else [f1, a, f2, f3, f4, b]
        )


class _FakeResponseDialog:
    def __init__(self, response: int) -> None:
        self.response = response
        self.destroyed = False
        self.secondary_text = ""
        self.buttons: list[tuple[str, int]] = []

    def format_secondary_text(self, text: str) -> None:
        self.secondary_text = text

    def add_button(self, label: str, response: int) -> None:
        self.buttons.append((label, response))

    def set_default_response(self, _response: int) -> None:
        pass

    def run(self) -> int:
        return self.response

    def destroy(self) -> None:
        self.destroyed = True


class TestSetupAndToggle:
    def test_setup_enables_source_and_dest_when_unlocked(self, monkeypatch):
        # Given
        handler = _make_handler(monkeypatch, lock_icons=False)
        da = handler._drawing_area
        # Then
        # When
        da.drag_source_set.assert_called_once()
        da.drag_dest_set.assert_called_once()
        # drag handlers are always connected
        assert da.connect.call_count >= 6

    def test_set_locked_toggles_dnd(self, monkeypatch):
        # Given
        handler = _make_handler(monkeypatch)
        handler._disable_dnd = MagicMock()
        handler._enable_dnd = MagicMock()
        # When
        handler.set_locked(True)
        handler.set_locked(False)
        # Then
        handler._disable_dnd.assert_called_once()
        handler._enable_dnd.assert_called_once()


class TestDragBeginMotion:
    def test_drag_off_after_external_applet_drop_does_not_inherit_its_commit(
        self, monkeypatch
    ):
        handler = _make_handler(monkeypatch)
        context = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", MagicMock())
        handler._try_drop_on_applet = MagicMock(return_value=True)
        handler._on_drag_drop(handler._drawing_area, context, 20, 8, 1)
        selection = MagicMock()
        selection.get_uris.return_value = ["file:///tmp/owned.txt"]
        handler._on_drag_data_received(
            handler._drawing_area, context, 20, 8, selection, 0, 1
        )
        item = DockItem("applet://clock", kind=APPLET_KIND, is_pinned=True)
        handler._model.visible_items.return_value = [item]
        handler._geometry_builder = SimpleNamespace(
            build_frame=lambda **_kwargs: _frame(item_index=0, count=1)
        )
        handler._window.get_position.return_value = (0, 500)
        pointer = handler._window.get_display().get_default_seat().get_pointer()
        pointer.get_position.return_value = (None, 20, 100)
        handler._on_drag_begin(handler._drawing_area, context)
        handler._on_drag_leave(handler._drawing_area, context, 2)
        handler._on_drag_failed(
            handler._drawing_area, context, dnd_mod.Gtk.DragResult.NO_TARGET
        )
        handler._on_drag_end(handler._drawing_area, context)
        handler._model.unpin_item.assert_called_once_with("applet://clock")

    @pytest.mark.parametrize("position", list(Position))
    @pytest.mark.parametrize("kind", [APP_KIND, APPLET_KIND])
    def test_external_drop_stays_on_first_compatible_icon_with_real_geometry(
        self, monkeypatch, position, kind
    ):
        handler = _make_handler(monkeypatch)
        config = Config(position=position.value, icon_size=48)
        handler._application_launcher.launch_app_uris.return_value = True
        theme = Theme.load("default", 48)
        target = DockItem(
            "applet://trash" if kind == APPLET_KIND else "editor.desktop", kind=kind
        )
        items = [target, DockItem("applet://clock", kind=APPLET_KIND)]
        handler._config, handler._theme = config, theme
        handler._model.visible_items.return_value = items
        applet = SimpleNamespace(
            accepts_drop_uris=lambda: True, on_drop_uris=MagicMock(return_value=True)
        )
        handler._model.get_applet.return_value = applet

        def frame(*, main_cursor=-1.0, drop_insert_index=-1):
            horizontal = position in (Position.TOP, Position.BOTTOM)
            return build_geometry_frame(
                items=items,
                config=config,
                theme=theme,
                window_w=1280 if horizontal else 187,
                window_h=187 if horizontal else 800,
                cursor_main=main_cursor,
                autohide_state=None,
                drop_insert_index=drop_insert_index,
            )

        handler._geometry_builder = SimpleNamespace(build_frame=frame)
        rect = frame().item_geometries[0].draw_rect
        x, y = int(rect.x + rect.w / 2), int(rect.y + rect.h / 2)
        monkeypatch.setattr(dnd_mod.Gdk, "drag_status", lambda *_args: None)
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)
        for _ in range(3):
            handler._on_drag_motion(handler._drawing_area, MagicMock(), x, y, 1)
            assert handler.drop_target_id == target.desktop_id
        selection = MagicMock()
        selection.get_uris.return_value = ["file:///tmp/owned.txt"]
        handler._on_drag_data_received(
            handler._drawing_area, MagicMock(), x, y, selection, 0, 1
        )
        handler._model.insert_pinned_item.assert_not_called()
        if kind == APPLET_KIND:
            applet.on_drop_uris.assert_called_once_with(["file:///tmp/owned.txt"])
        else:
            handler._application_launcher.launch_app_uris.assert_called_once_with(
                "editor.desktop", ["file:///tmp/owned.txt"]
            )
        assert finish.call_args.args[1] is True

    def test_drag_begin_sets_drag_index_and_icon(self, monkeypatch):
        # Given
        handler = _make_handler(monkeypatch)
        icon = MagicMock()
        icon.scale_simple.return_value = object()
        handler._model.visible_items.return_value = [
            DockItem(desktop_id="firefox.desktop", name="Firefox", icon=icon)
        ]
        handler._geometry_builder = SimpleNamespace(
            build_frame=lambda **_kwargs: _frame(item_index=0, count=1)
        )
        icon_set = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_set_icon_pixbuf", icon_set)

        # When
        handler._on_drag_begin(handler._drawing_area, MagicMock())
        # Then
        assert handler._drag_from == 0
        assert handler.drag_index == 0
        assert handler._dragged_item is handler._model.visible_items.return_value[0]
        icon_set.assert_called_once()

    def test_drag_motion_external_updates_insert_gap(self, monkeypatch):
        # Given
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler.drop_insert_index = -1
        handler._model.visible_items.return_value = [
            DockItem("a.desktop"),
            DockItem("b.desktop"),
        ]
        rest_frame = _frame(insert_index=0, count=2)
        handler._geometry_builder = SimpleNamespace(
            build_frame=lambda **_kwargs: rest_frame
        )
        status_calls = []
        monkeypatch.setattr(
            dnd_mod.Gdk,
            "drag_status",
            lambda _ctx, action, _time: status_calls.append(action),
        )
        widget = handler._drawing_area

        # When
        handled = handler._on_drag_motion(widget, MagicMock(), x=20, y=5, time=1)
        # Then
        assert handled is True
        assert handler.drop_insert_index == 0
        handler._window.autohide.set_disabled.assert_called_once_with(
            True, reason="drag-motion"
        )
        handler._window.autohide.on_mouse_enter.assert_called_once()
        assert status_calls

    def test_drag_motion_external_clears_launcher_target_in_gap(self, monkeypatch):
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler.drop_target_id = "left.desktop"
        left = DockItem("left.desktop", kind=APP_KIND)
        right = DockItem("right.desktop", kind=APP_KIND)
        rest_frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 400, 60),
            item_geometries=(),
            insertion_index_for_main=MagicMock(return_value=1),
        )
        gap_frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 400, 60),
            item_geometries=(
                SimpleNamespace(item=left, draw_rect=Rect(0, 0, 48, 48)),
                SimpleNamespace(item=right, draw_rect=Rect(70, 0, 48, 48)),
            ),
        )

        def build_frame(**kwargs):
            if kwargs.get("drop_insert_index", -1) >= 0:
                return gap_frame
            return rest_frame

        handler._geometry_builder = SimpleNamespace(build_frame=build_frame)
        monkeypatch.setattr(dnd_mod.Gdk, "drag_status", lambda *_a, **_k: None)

        handled = handler._on_drag_motion(
            handler._drawing_area,
            MagicMock(),
            x=80,
            y=10,
            time=1,
        )

        assert handled is True
        assert handler.drop_insert_index == 1
        assert handler.drop_target_id == ""

    def test_drag_motion_external_marks_drop_aware_applet_target(self, monkeypatch):
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        applet_item = DockItem("applet://dragshare", kind=APPLET_KIND)
        applet = SimpleNamespace(accepts_drop_uris=MagicMock(return_value=True))
        handler._model.get_applet.return_value = applet
        rest_frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 400, 60),
            item_geometries=(),
            insertion_index_for_main=MagicMock(return_value=-1),
        )
        target_frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 400, 60),
            item_geometries=(
                SimpleNamespace(item=applet_item, draw_rect=Rect(0, 0, 48, 48)),
            ),
        )

        def build_frame(**kwargs):
            if "drop_insert_index" in kwargs:
                return target_frame
            return rest_frame

        handler._geometry_builder = SimpleNamespace(build_frame=build_frame)
        monkeypatch.setattr(dnd_mod.Gdk, "drag_status", lambda *_a, **_k: None)

        handled = handler._on_drag_motion(
            handler._drawing_area,
            MagicMock(),
            x=10,
            y=10,
            time=1,
        )

        assert handled is True
        assert handler.drop_target_id == "applet://dragshare"

    def test_drag_motion_internal_reorders(self, monkeypatch):
        # Given
        handler = _make_handler(monkeypatch)
        handler._drag_from = 0
        handler.drag_index = 0
        handler._model.visible_items.return_value = [
            DockItem("a.desktop"),
            DockItem("b.desktop"),
        ]
        handler._dragged_item = handler._model.visible_items.return_value[0]
        rest_frame = _frame(insert_index=2, count=2)
        handler._geometry_builder = SimpleNamespace(
            build_frame=lambda **_kwargs: rest_frame
        )
        monkeypatch.setattr(dnd_mod.Gdk, "drag_status", lambda *_a, **_k: None)

        # When
        handled = handler._on_drag_motion(handler._drawing_area, MagicMock(), 200, 5, 1)
        # Then
        assert handled is True
        handler._model.preview_drag_reorder.assert_called_once_with(0, 1)
        assert handler.drag_index == 0


class TestDropAndReceive:
    def test_unresolved_generated_launcher_does_not_fall_back_to_a_file_pin(
        self, monkeypatch, tmp_path
    ):
        handler = _make_handler(monkeypatch)
        handler._application_registry.register_executable.side_effect = OSError(
            "Catalog unavailable"
        )

        assert not handler._insert_pinned_uri(
            uri=(tmp_path / "app.exe").as_uri(), following=()
        )

        handler._target_service.resolve_file.assert_not_called()
        handler._model.insert_pinned_item.assert_not_called()
        handler._model.insert_pinned_application.assert_not_called()

    def test_drag_drop_requests_target_data(self, monkeypatch):
        # Given
        handler = _make_handler(monkeypatch)
        widget = handler._drawing_area
        widget.drag_dest_find_target.return_value = "text/uri-list"

        # When
        handled = handler._on_drag_drop(widget, MagicMock(), 0, 0, 7)
        # Then
        assert handled is True
        widget.drag_get_data.assert_called_once()

    def test_drag_drop_without_target_clears_gap(self, monkeypatch):
        # Given
        handler = _make_handler(monkeypatch)
        handler.drop_insert_index = 2
        widget = handler._drawing_area
        widget.drag_dest_find_target.return_value = None

        # When
        handled = handler._on_drag_drop(widget, MagicMock(), 0, 0, 7)
        # Then
        assert handled is False
        assert handler.drop_insert_index == -1
        widget.queue_draw.assert_called_once()

    def test_drag_data_received_internal_finishes_immediately(self, monkeypatch):
        # Given
        handler = _make_handler(monkeypatch)
        handler._drag_from = 0
        handler._drop_committed = True
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

        # When
        handler._on_drag_data_received(
            handler._drawing_area,
            MagicMock(),
            0,
            0,
            MagicMock(),
            0,
            123,
        )
        # Then
        handler._window.autohide.set_hovered.assert_called_once_with(False)
        handler._window.autohide.set_disabled.assert_called_once_with(
            False, reason="drag-data-received-outside"
        )
        handler._window.autohide.on_mouse_leave.assert_called_once()
        finish.assert_called_once_with(ANY, True, False, 123)

    def test_drag_data_received_external_adds_pinned_item(self, monkeypatch):
        # Given
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler._drop_committed = True
        handler.drop_insert_index = 0
        handler._renderer.slide_offsets = {"firefox.desktop": 12.0}
        handler._renderer.prev_positions = {"firefox.desktop": 320.0}
        handler._model.pinned_items = []
        handler._model.find_by_desktop_id.return_value = None
        resolved = _application(
            "firefox.desktop",
            name="Firefox",
            icon_name="firefox",
            wm_class="firefox",
        )
        handler._application_registry.get.return_value = resolved
        handler._icon_loader.load_desktop_icon.return_value = object()
        selection = MagicMock()
        selection.get_uris.return_value = [
            "file:///usr/share/applications/firefox.desktop"
        ]
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

        # When
        handler._on_drag_data_received(
            handler._drawing_area,
            MagicMock(),
            0,
            0,
            selection,
            1,
            77,
        )
        # Then
        assert [entry.target for entry in handler._config.pinned] == ["firefox.desktop"]
        assert len(handler._model.pinned_items) == 1
        handler._config.save.assert_called_once()
        handler._model.insert_pinned_application.assert_called_once_with(
            desktop_id="firefox.desktop",
            index=0,
        )
        assert handler._renderer.slide_offsets == {}
        assert handler._renderer.prev_positions == {}
        handler._model.notify.assert_called_once()
        handler._window.autohide.set_hovered.assert_called_once_with(False)
        handler._window.autohide.set_disabled.assert_called_once_with(
            False, reason="drag-data-received-outside"
        )
        handler._window.autohide.on_mouse_leave.assert_called_once()
        finish.assert_called_once_with(ANY, True, False, 77)

    def test_drag_data_received_between_apps_inserts_instead_of_launching(
        self, monkeypatch, tmp_path
    ):
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler._drop_committed = True
        handler.drop_insert_index = 1
        handler._model.pinned_items = []
        handler._model.find_by_desktop_id.return_value = None
        file_uri = (tmp_path / "notes.txt").as_uri()
        handler._target_service.resolve_file.return_value = SimpleNamespace(
            target=file_uri,
            name="notes.txt",
            icon_name="text-x-generic",
            icon=object(),
            is_dir=False,
        )
        left = DockItem("left.desktop", kind=APP_KIND)
        right = DockItem("right.desktop", kind=APP_KIND)
        gap_frame = SimpleNamespace(
            cursor_rect=Rect(0, 0, 400, 60),
            item_geometries=(
                SimpleNamespace(item=left, draw_rect=Rect(0, 0, 48, 48)),
                SimpleNamespace(item=right, draw_rect=Rect(70, 0, 48, 48)),
            ),
            insertion_index_for_main=MagicMock(return_value=1),
        )
        handler._geometry_builder = SimpleNamespace(
            build_frame=lambda **_kwargs: gap_frame
        )
        selection = MagicMock()
        selection.get_uris.return_value = [file_uri]
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

        handler._on_drag_data_received(
            handler._drawing_area,
            MagicMock(),
            80,
            10,
            selection,
            1,
            77,
        )

        handler._application_launcher.launch_app_uris.assert_not_called()
        assert [entry.target for entry in handler._config.pinned] == [file_uri]
        assert len(handler._model.pinned_items) == 1
        finish.assert_called_once_with(ANY, True, False, 77)

    def test_failed_open_with_does_not_fall_through_to_pinning(
        self, monkeypatch, tmp_path
    ):
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler._drop_committed = True
        handler.drop_insert_index = -1
        handler._application_launcher.launch_app_uris.return_value = False
        file_uri = (tmp_path / "notes.txt").as_uri()
        app_item = DockItem("viewer.desktop", kind=APP_KIND)
        handler._geometry_builder = SimpleNamespace(
            build_frame=lambda **_kwargs: SimpleNamespace(
                cursor_rect=Rect(0, 0, 400, 60),
                item_geometries=(
                    SimpleNamespace(item=app_item, draw_rect=Rect(0, 0, 48, 48)),
                ),
            )
        )
        selection = MagicMock()
        selection.get_uris.return_value = [file_uri]
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

        handler._on_drag_data_received(
            handler._drawing_area,
            MagicMock(),
            10,
            10,
            selection,
            1,
            77,
        )

        handler._application_launcher.launch_app_uris.assert_called_once_with(
            "viewer.desktop", [file_uri]
        )
        handler._model.insert_pinned_item.assert_not_called()
        handler._target_service.resolve_file.assert_not_called()
        finish.assert_called_once_with(ANY, False, False, 77)

    def test_drag_data_received_on_applet_dispatches_drop(self, monkeypatch, tmp_path):
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler.drop_insert_index = -1
        file_uri = (tmp_path / "notes.txt").as_uri()
        applet_item = DockItem("applet://dragshare", kind=APPLET_KIND)
        applet = SimpleNamespace(
            accepts_drop_uris=MagicMock(return_value=True),
            on_drop_uris=MagicMock(return_value=True),
        )
        handler._model.get_applet.return_value = applet
        handler._geometry_builder = SimpleNamespace(
            build_frame=lambda **_kwargs: SimpleNamespace(
                cursor_rect=Rect(0, 0, 400, 60),
                item_geometries=(
                    SimpleNamespace(item=applet_item, draw_rect=Rect(0, 0, 48, 48)),
                ),
            )
        )
        selection = MagicMock()
        selection.get_uris.return_value = [file_uri]
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

        handler._on_drag_data_received(
            handler._drawing_area,
            MagicMock(),
            10,
            10,
            selection,
            1,
            77,
        )

        applet.on_drop_uris.assert_called_once_with([file_uri])
        handler._model.find_by_desktop_id.assert_not_called()
        finish.assert_called_once_with(ANY, True, False, 77)

    def test_drag_data_received_on_applet_rejection_does_not_pin(
        self, monkeypatch, tmp_path
    ):
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler.drop_insert_index = -1
        file_uri = (tmp_path / "notes.txt").as_uri()
        applet_item = DockItem("applet://other", kind=APPLET_KIND)
        applet = SimpleNamespace(accepts_drop_uris=MagicMock(return_value=False))
        handler._model.get_applet.return_value = applet
        handler._geometry_builder = SimpleNamespace(
            build_frame=lambda **_kwargs: SimpleNamespace(
                cursor_rect=Rect(0, 0, 400, 60),
                item_geometries=(
                    SimpleNamespace(item=applet_item, draw_rect=Rect(0, 0, 48, 48)),
                ),
            )
        )
        selection = MagicMock()
        selection.get_uris.return_value = [file_uri]
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

        handler._on_drag_data_received(
            handler._drawing_area,
            MagicMock(),
            10,
            10,
            selection,
            1,
            77,
        )

        handler._model.find_by_desktop_id.assert_not_called()
        finish.assert_called_once_with(ANY, False, False, 77)

    def test_insert_pinned_uri_builds_folder_item(self, monkeypatch, tmp_path):
        handler = _make_handler(monkeypatch)
        folder_uri = tmp_path.as_uri()
        handler._target_service.resolve_file.return_value = SimpleNamespace(
            target=folder_uri,
            name=tmp_path.name,
            icon_name="folder",
            icon=object(),
            is_dir=True,
        )

        inserted = handler._insert_pinned_uri(uri=folder_uri, following=())

        assert inserted is True
        item = handler._model.insert_pinned_item.call_args.kwargs["item"]
        assert item.kind == FOLDER_KIND
        assert item.target == folder_uri

    def test_insert_pinned_uri_resolves_nested_desktop_path_through_registry(
        self, monkeypatch, tmp_path
    ):
        registry = MagicMock()
        registry.get.return_value = None
        nested_path = tmp_path / "applications" / "kde" / "org.kde.kwrite.desktop"
        application = _application(
            "kde-org.kde.kwrite.desktop",
            name="KWrite",
            icon_name="org.kde.kwrite",
            wm_class="kwrite",
            desktop_file=nested_path,
        )
        registry.resolve_by_desktop_file.return_value = application
        icon_loader = MagicMock()
        handler = _make_handler(
            monkeypatch,
            application_registry=registry,
            icon_loader=icon_loader,
        )

        inserted = handler._insert_pinned_uri(uri=nested_path.as_uri(), following=())

        assert inserted is True
        handler._model.insert_pinned_application.assert_called_once_with(
            desktop_id="kde-org.kde.kwrite.desktop",
            index=0,
        )
        registry.resolve_by_desktop_file.assert_called_once_with(nested_path)
        icon_loader.load_desktop_icon.assert_not_called()
        handler._target_service.resolve_file.assert_not_called()

    def test_insert_pinned_uri_builds_file_item(self, monkeypatch, tmp_path):
        handler = _make_handler(monkeypatch)
        file_uri = (tmp_path / "notes.txt").as_uri()
        handler._target_service.resolve_file.return_value = SimpleNamespace(
            target=file_uri,
            name="notes.txt",
            icon_name="text-x-generic",
            icon=object(),
            is_dir=False,
        )

        inserted = handler._insert_pinned_uri(uri=file_uri, following=())

        assert inserted is True
        item = handler._model.insert_pinned_item.call_args.kwargs["item"]
        assert item.kind == FILE_KIND
        assert item.target == file_uri

    def test_insert_pinned_uri_builds_generated_launcher_for_executable(
        self, monkeypatch, tmp_path
    ):
        handler = _make_handler(monkeypatch)
        binary = tmp_path / "tool"
        generated = native_entries.GeneratedDesktopEntry(
            desktop_id="docking-generated-tool-123.desktop",
            path=tmp_path / "docking-generated-tool-123.desktop",
            name="tool",
            icon_name="application-x-executable",
        )
        resolved = _application(
            generated.desktop_id,
            name="tool",
            icon_name="application-x-executable",
            wm_class="tool",
        )
        handler._application_registry.register_executable.return_value = resolved
        handler._application_registry.get.side_effect = lambda target: (
            resolved if target == generated.desktop_id else None
        )
        inserted = handler._insert_pinned_uri(uri=binary.as_uri(), following=())

        assert inserted is True
        handler._model.insert_pinned_application.assert_called_once_with(
            desktop_id=generated.desktop_id,
            index=0,
        )
        handler._application_registry.register_executable.assert_called_once_with(
            binary.as_uri()
        )
        handler._icon_loader.load_desktop_icon.assert_not_called()

    @pytest.mark.skipif(
        sys.platform == "win32", reason="AppImage requires POSIX mode bits"
    )
    def test_insert_pinned_uri_confirms_chmod_for_non_executable_appimage(
        self, monkeypatch, tmp_path
    ):
        appimage = tmp_path / "GIMP-3.2.4-x86_64.AppImage"
        appimage.write_text("#!/bin/sh\n", encoding="utf-8")
        appimage.chmod(0o644)
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
        monkeypatch.setattr(
            native_entries, "_refresh_desktop_database", lambda _d: None
        )
        dialog = _FakeResponseDialog(dnd_mod.Gtk.ResponseType.OK)
        monkeypatch.setattr(
            dnd_mod.Gtk,
            "MessageDialog",
            lambda **_kwargs: dialog,
        )
        registry = make_application_registry(
            application_source=lambda: (),
            desktop_directories_source=lambda: (
                native_entries.user_applications_dir(),
            ),
        )
        handler = _make_handler(monkeypatch, application_registry=registry)

        inserted = handler._insert_pinned_uri(uri=appimage.as_uri(), following=())

        assert inserted is True
        desktop_id = handler._model.insert_pinned_application.call_args.kwargs[
            "desktop_id"
        ]
        assert desktop_id.startswith("docking-generated-gimp-3-2-4-x86-64-")
        assert appimage.stat().st_mode & stat.S_IXUSR
        assert dialog.destroyed
        assert registry.get(desktop_id) is not None

    @pytest.mark.skipif(
        sys.platform == "win32", reason="AppImage requires POSIX mode bits"
    )
    def test_insert_pinned_uri_cancelled_appimage_permission_does_not_pin_file(
        self, monkeypatch, tmp_path
    ):
        handler = _make_handler(monkeypatch)
        appimage = tmp_path / "GIMP.AppImage"
        appimage.write_text("#!/bin/sh\n", encoding="utf-8")
        appimage.chmod(0o644)
        dialog = _FakeResponseDialog(dnd_mod.Gtk.ResponseType.CANCEL)
        monkeypatch.setattr(
            dnd_mod.Gtk,
            "MessageDialog",
            lambda **_kwargs: dialog,
        )

        inserted = handler._insert_pinned_uri(uri=appimage.as_uri(), following=())

        assert inserted is False
        assert not (appimage.stat().st_mode & stat.S_IXUSR)
        handler._target_service.resolve_file.assert_not_called()
        handler._application_registry.refresh.assert_not_called()

    def test_drag_data_received_pins_generated_launcher_for_executable(
        self, monkeypatch, tmp_path
    ):
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler._drop_committed = True
        handler.drop_insert_index = 0
        handler._model.pinned_items = []
        handler._model.find_by_desktop_id.return_value = None
        generated = native_entries.GeneratedDesktopEntry(
            desktop_id="docking-generated-tool-123.desktop",
            path=tmp_path / "docking-generated-tool-123.desktop",
            name="tool",
            icon_name="application-x-executable",
        )
        resolved = _application(
            generated.desktop_id,
            name="tool",
            icon_name="application-x-executable",
            wm_class="tool",
        )
        handler._application_registry.register_executable.return_value = resolved
        handler._application_registry.get.side_effect = lambda target: (
            resolved if target == generated.desktop_id else None
        )
        selection = MagicMock()
        selection.get_uris.return_value = [(tmp_path / "tool").as_uri()]
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

        handler._on_drag_data_received(
            handler._drawing_area,
            MagicMock(),
            0,
            0,
            selection,
            1,
            77,
        )

        assert [entry.kind for entry in handler._config.pinned] == [APP_KIND]
        assert [entry.target for entry in handler._config.pinned] == [
            generated.desktop_id
        ]
        assert [item.kind for item in handler._model.pinned_items] == [APP_KIND]
        assert [item.desktop_id for item in handler._model.pinned_items] == [
            generated.desktop_id
        ]
        handler._config.save.assert_called_once()
        handler._model.insert_pinned_application.assert_called_once_with(
            desktop_id=generated.desktop_id,
            index=0,
        )
        handler._model.notify.assert_called_once()
        finish.assert_called_once_with(ANY, True, False, 77)

    @pytest.mark.skipif(os.name != "posix", reason="requires POSIX byte filenames")
    def test_drag_data_received_pins_non_utf8_executable_as_file(
        self, monkeypatch, tmp_path
    ):
        filename = os.fsdecode(b"tool-\xff")
        if not filename.endswith("\udcff"):
            pytest.skip("requires an undecodable filename byte")
        executable = tmp_path / filename
        executable.touch(mode=0o700)
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
        registry = make_application_registry(
            application_source=lambda: (),
            desktop_directories_source=lambda: (
                native_entries.user_applications_dir(),
            ),
        )
        handler = _make_handler(
            monkeypatch,
            application_registry=registry,
            target_service=TargetService(
                icon_loader=MagicMock(), application_registry=registry
            ),
        )
        handler.drop_insert_index = 0
        handler._model.pinned_items = []
        selection = MagicMock()
        uri = executable.as_uri()
        selection.get_uris.return_value = [uri]
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

        handler._on_drag_data_received(
            handler._drawing_area, MagicMock(), 0, 0, selection, 1, 77
        )

        assert handler._config.pinned == [PinnedEntry(kind=FILE_KIND, target=uri)]
        assert not native_entries.user_applications_dir().exists()
        assert handler.drop_insert_index == -1
        finish.assert_called_once_with(ANY, True, False, 77)

    def test_drag_data_received_does_not_duplicate_generated_launcher(
        self, monkeypatch, tmp_path
    ):
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler._drop_committed = True
        handler.drop_insert_index = 0
        handler._model.pinned_items = []
        generated = native_entries.GeneratedDesktopEntry(
            desktop_id="docking-generated-tool-123.desktop",
            path=tmp_path / "docking-generated-tool-123.desktop",
            name="tool",
            icon_name="application-x-executable",
        )
        resolved = _application(
            generated.desktop_id,
            name="tool",
            icon_name="application-x-executable",
            wm_class="tool",
        )
        handler._application_registry.register_executable.return_value = resolved
        handler._application_registry.get.side_effect = lambda target: (
            resolved if target == generated.desktop_id else None
        )
        handler._model.find_by_desktop_id.return_value = DockItem(generated.desktop_id)
        selection = MagicMock()
        selection.get_uris.return_value = [(tmp_path / "tool").as_uri()]
        finish = MagicMock()
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", finish)

        handler._on_drag_data_received(
            handler._drawing_area,
            MagicMock(),
            0,
            0,
            selection,
            1,
            77,
        )

        assert handler._config.pinned == []
        assert handler._model.pinned_items == []
        finish.assert_called_once_with(ANY, False, False, 77)


class TestDragLeaveEnd:
    def test_drag_leave_schedules_deferred_clear_without_releasing_autohide(
        self, monkeypatch
    ):
        # Given
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler.drop_insert_index = 1
        timeout_calls = []
        monkeypatch.setattr(
            dnd_mod.GLib,
            "timeout_add",
            lambda delay, cb, widget: timeout_calls.append((delay, cb, widget)) or 1,
        )
        widget = handler._drawing_area

        # When
        handler._on_drag_leave(widget, MagicMock(), 0)
        # Then
        assert timeout_calls and timeout_calls[0][0] == 100
        handler._window.autohide.set_hovered.assert_not_called()
        widget.queue_draw.assert_called()

    def test_deferred_clear_drop_gap_releases_autohide_when_still_outside(
        self, monkeypatch
    ):
        # Given
        handler = _make_handler(monkeypatch)
        handler._drag_from = -1
        handler.drop_insert_index = 2
        widget = handler._drawing_area
        # Then
        # When
        assert handler._deferred_clear_drop_gap(widget) is False
        assert handler.drop_insert_index == -1
        handler._window.autohide.set_hovered.assert_called_once_with(False)
        handler._window.autohide.set_disabled.assert_called_once_with(
            False, reason="drag-leave-outside"
        )
        handler._window.autohide.on_mouse_leave.assert_called_once()
        widget.queue_draw.assert_called_once()

    @pytest.mark.parametrize("released", [True, False], ids=["release", "escape"])
    def test_drag_end_only_unpins_on_release_outside(self, monkeypatch, released):
        # Given
        handler = _make_handler(monkeypatch)
        handler._drag_from = 0
        handler._internal_drag_left_dock = True
        handler.drag_index = 0
        pinned = DockItem(desktop_id="firefox.desktop", is_pinned=True, name="Firefox")
        handler._model.visible_items.return_value = [pinned]
        handler._dragged_item = pinned
        pointer = handler._window.get_display.return_value.get_default_seat.return_value
        pointer.get_pointer.return_value.get_position.return_value = (None, 200, 50)
        handler._window.get_position.return_value = (100, 200)
        handler._window.get_size.return_value = (400, 60)
        widget = handler._drawing_area

        # When
        context = MagicMock()
        failure = next(
            call.args[1]
            for call in widget.connect.call_args_list
            if call.args[0] == "drag-failed"
        )
        failure(
            widget,
            context,
            dnd_mod.Gtk.DragResult.NO_TARGET
            if released
            else dnd_mod.Gtk.DragResult.USER_CANCELLED,
        )
        handler._on_drag_end(widget, context)
        # Then
        if released:
            handler._model.unpin_item.assert_called_once_with("firefox.desktop")
        else:
            handler._model.unpin_item.assert_not_called()
            dnd_mod.show_poof.assert_not_called()
        assert handler._renderer.slide_offsets == {}
        assert handler._renderer.prev_positions == {}
        handler._config.save.assert_not_called()
        handler._window.autohide.set_hovered.assert_called_once_with(False)
        handler._window.autohide.set_disabled.assert_called_once_with(
            False, reason="drag-end-outside"
        )
        handler._window.autohide.on_mouse_leave.assert_called_once()
        widget.queue_draw.assert_called()

    def test_drag_end_without_pointer_coordinates_keeps_pinned_item(self, monkeypatch):
        handler = _make_handler(monkeypatch)
        item = DockItem("source.desktop", is_pinned=True)
        handler._drag_from = handler.drag_index = 0
        handler._dragged_item = item
        handler._internal_drag_left_dock = True
        handler._model.visible_items.return_value = [item]
        handler._window.get_position.return_value = (100, 200)
        handler._window.get_size.return_value = (400, 60)
        monkeypatch.setattr(dnd_mod, "get_pointer_position", lambda _display: None)

        handler._on_drag_failed(
            handler._drawing_area, MagicMock(), dnd_mod.Gtk.DragResult.NO_TARGET
        )
        handler._on_drag_end(handler._drawing_area, MagicMock())

        handler._model.unpin_item.assert_not_called()
        dnd_mod.show_poof.assert_not_called()

    @pytest.mark.parametrize("source_still_visible", [True, False])
    def test_drag_off_never_unpins_the_item_at_a_stale_index(
        self, monkeypatch, source_still_visible
    ):
        handler = _make_handler(monkeypatch)
        source = DockItem("source.desktop", is_pinned=True)
        other = DockItem("other.desktop", is_pinned=True)
        handler._drag_from = handler.drag_index = 0
        handler._dragged_item = source
        handler._internal_drag_left_dock = True
        handler._model.visible_items.return_value = (
            [other, source] if source_still_visible else [other]
        )
        pointer = handler._window.get_display.return_value.get_default_seat.return_value
        pointer.get_pointer.return_value.get_position.return_value = (None, 200, 50)
        handler._window.get_position.return_value = (100, 200)
        handler._window.get_size.return_value = (400, 60)

        handler._on_drag_failed(
            handler._drawing_area, MagicMock(), dnd_mod.Gtk.DragResult.NO_TARGET
        )
        handler._on_drag_end(handler._drawing_area, MagicMock())

        if source_still_visible:
            handler._model.unpin_item.assert_called_once_with("source.desktop")
        else:
            handler._model.unpin_item.assert_not_called()

    def test_drag_end_does_not_unpin_reorder_when_global_position_looks_outside(
        self, monkeypatch
    ):
        handler = _make_handler(monkeypatch)
        handler._drag_from = 0
        handler.drag_index = 0
        pinned = DockItem(desktop_id="firefox.desktop", is_pinned=True, name="Firefox")
        handler._model.visible_items.return_value = [pinned]
        handler._dragged_item = pinned
        pointer = handler._window.get_display.return_value.get_default_seat.return_value
        pointer.get_pointer.return_value.get_position.return_value = (None, 200, 50)
        handler._window.get_position.return_value = (100, 200)
        handler._window.get_size.return_value = (400, 60)

        handler._on_drag_end(handler._drawing_area, MagicMock())

        handler._model.unpin_item.assert_not_called()
        dnd_mod.show_poof.assert_not_called()
        assert handler._internal_drag_left_dock is False

    def test_drag_end_does_not_unpin_after_committed_internal_drop(self, monkeypatch):
        handler = _make_handler(monkeypatch)
        handler._drag_from = 0
        handler._internal_drag_left_dock = True
        handler._drop_committed = True
        handler.drag_index = 0
        pinned = DockItem(desktop_id="firefox.desktop", is_pinned=True, name="Firefox")
        handler._model.visible_items.return_value = [pinned]
        handler._dragged_item = pinned
        pointer = handler._window.get_display.return_value.get_default_seat.return_value
        pointer.get_pointer.return_value.get_position.return_value = (None, 200, 50)
        handler._window.get_position.return_value = (100, 200)
        handler._window.get_size.return_value = (400, 60)

        handler._on_drag_end(handler._drawing_area, MagicMock())

        handler._model.unpin_item.assert_not_called()
        dnd_mod.show_poof.assert_not_called()

    def test_drag_end_closes_open_folder_stack_when_folder_unpinned(self, monkeypatch):
        handler = _make_handler(monkeypatch)
        handler._drag_from = 0
        handler._internal_drag_left_dock = True
        handler.drag_index = 0
        folder = DockItem(
            desktop_id="file:///tmp/docs",
            kind=FOLDER_KIND,
            is_pinned=True,
            name="Docs",
        )
        handler._model.visible_items.return_value = [folder]
        handler._dragged_item = folder
        pointer = handler._window.get_display.return_value.get_default_seat.return_value
        pointer.get_pointer.return_value.get_position.return_value = (None, 200, 50)
        handler._window.get_position.return_value = (100, 200)
        handler._window.get_size.return_value = (400, 60)
        handler._test_folder_stack.open_item_id.return_value = folder.desktop_id

        handler._on_drag_failed(
            handler._drawing_area, MagicMock(), dnd_mod.Gtk.DragResult.NO_TARGET
        )
        handler._on_drag_end(handler._drawing_area, MagicMock())

        handler._test_folder_stack.close.assert_called_once_with()
        handler._model.unpin_item.assert_called_once_with(folder.desktop_id)

    @pytest.mark.parametrize("reenter", [True, False])
    def test_external_drop_retains_slot_after_leaving(self, monkeypatch, reenter):
        handler = _make_handler(monkeypatch)
        handler._geometry_builder.build_frame().insertion_index_for_main.return_value = 2
        widget, context = handler._drawing_area, MagicMock()
        pending = {}
        monkeypatch.setattr(dnd_mod.Gdk, "drag_status", MagicMock())
        monkeypatch.setattr(dnd_mod.Gtk, "drag_finish", MagicMock())
        monkeypatch.setattr(
            dnd_mod.GLib,
            "timeout_add",
            lambda _ms, cb, *args: pending.update({1: (cb, args)}) or 1,
        )
        monkeypatch.setattr(dnd_mod.GLib, "source_remove", pending.pop)
        handler._application_registry.get.return_value = _application("tool.desktop")
        selection = MagicMock()
        selection.get_data.return_value = b"tool.desktop"

        handler._on_drag_motion(widget, context, 180, 8, 1)
        handler._on_drag_leave(widget, context, 2)
        assert pending
        if reenter:
            handler._on_drag_motion(widget, context, 180, 8, 3)
            assert not pending
        handler._on_drag_drop(widget, context, 180, 8, 4)
        handler._on_drag_leave(widget, context, 5)
        assert not pending
        handler._on_drag_data_received(
            widget, context, 180, 8, selection, APPLICATION_DRAG_INFO, 6
        )
        handler._model.insert_pinned_application.assert_called_once_with(
            desktop_id="tool.desktop", index=0
        )
