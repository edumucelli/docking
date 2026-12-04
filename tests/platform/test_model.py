"""Tests for the dock data model."""

import logging
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from docking.platform.applications.implementations.unix import entries as native_entries
from tests.platform_factories import make_application_registry, make_dock_model

try:
    import gi  # noqa: F401
except ModuleNotFoundError:  # pragma: no cover
    gi_mock = MagicMock()
    gi_mock.require_version = MagicMock()
    sys.modules.setdefault("gi", gi_mock)
    sys.modules.setdefault("gi.repository", gi_mock.repository)

import docking.platform.model as model_mod
from docking.applets.services import AppletServices
from docking.core.config import Config, PinnedEntry
from docking.core.icons import CUSTOM_ICON_PATH_KEY, ICON_SOURCE_PREF_KEY, IconSource
from docking.core.items import APP_KIND, APPLET_KIND, FILE_KIND, FOLDER_KIND
from docking.core.launcher_shortcuts import LauncherShortcut
from docking.platform.applications.implementations.unix.entries import (
    GeneratedDesktopEntry,
)
from docking.platform.applications.implementations.unix.registration import (
    UnixExecutableRegistrationBackend,
)
from docking.platform.applications.recents import (
    RecentApplications,
    RecentApplicationsPersistence,
)
from docking.platform.applications.registry import ApplicationRegistry
from docking.platform.applications.running import RunningAppInfo
from docking.platform.applications.types import (
    ApplicationInfo,
    ApplicationLocation,
    ApplicationOrigin,
)
from docking.platform.model import (
    DockItem,
    DockModel,
    LauncherEntryState,
    LayoutConflictError,
)
from docking.platform.targets import FileTargetInfo
from tests.platform.application_fakes import application


@dataclass(frozen=True)
class _ModelDependencies:
    application_registry: ApplicationRegistry
    application_launcher: MagicMock
    icon_loader: MagicMock
    target_service: MagicMock


def _make_dependencies(*desktop_ids: str) -> _ModelDependencies:
    """Create distinct model collaborators that resolve given desktop IDs."""
    registry = MagicMock(spec=ApplicationRegistry)
    registry.registrations = UnixExecutableRegistrationBackend()
    infos = {}
    for did in desktop_ids:
        stem = did.removesuffix(".desktop")
        infos[did] = ApplicationInfo(
            desktop_id=did,
            name=stem,
            declared_icon="test-icon",
            wm_class=stem,
            exec_line=stem,
            origin=ApplicationOrigin.INSTALLED,
            location=ApplicationLocation.SANDBOX,
            desktop_file=None,
            executable_path=None,
            aliases=(stem.casefold(),),
            visible=True,
            has_gio_source=False,
        )

    def get(desktop_id):
        return infos.get(desktop_id)

    registry.initial_discovery_pending = False
    registry.get.side_effect = get
    icon_loader = MagicMock()
    icon_loader.load_icon.return_value = MagicMock()  # fake pixbuf
    icon_loader.load_desktop_icon.return_value = MagicMock()
    icon_loader.load_icon_file.return_value = None
    return _ModelDependencies(
        application_registry=registry,
        application_launcher=MagicMock(),
        icon_loader=icon_loader,
        target_service=MagicMock(),
    )


def _make_model(
    config,
    dependencies: _ModelDependencies | None = None,
    applet_services: AppletServices | None = None,
    *,
    application_registry: ApplicationRegistry | None = None,
    application_launcher=None,
    icon_loader=None,
    target_service=None,
    recent_applications: RecentApplications | None = None,
) -> DockModel:
    """Compose a model explicitly while keeping individual tests concise."""
    if dependencies is not None:
        application_registry = dependencies.application_registry
        application_launcher = dependencies.application_launcher
        icon_loader = dependencies.icon_loader
        target_service = dependencies.target_service
    assert application_registry is not None
    assert application_launcher is not None
    assert icon_loader is not None
    assert target_service is not None
    if recent_applications is None:
        recent_applications = RecentApplications(
            application_registry,
            RecentApplicationsPersistence(config),
        )
    return make_dock_model(
        config=config,
        applet_services=applet_services or AppletServices(),
        application_registry=application_registry,
        application_launcher=application_launcher,
        icon_loader=icon_loader,
        target_service=target_service,
        recent_applications=recent_applications,
    )


def _make_config(pinned: list[str], *, show_recent_apps: bool = False):
    config = MagicMock()
    config.pinned = list(pinned)
    config.icon_size = 48
    config.scaled_icon_size = 48
    config.zoom_percent = 2.0
    config.anchor_applets = False
    config.pinned_only = False
    config.anchor_files = False
    config.item_prefs = {}
    config.show_launcher_badges = True
    config.show_launcher_progress = True
    config.show_recent_apps = show_recent_apps
    config.recent_apps_max = 5
    config.recent_apps_retention_days = 14
    config.recent_apps = []
    return config


def _drag_config(pinned, *, show_recent_apps=False):
    config = Config(pinned=pinned, show_recent_apps=show_recent_apps)
    config.save_replacement = MagicMock(wraps=config.save_replacement)
    config.save = MagicMock(wraps=config.save)
    return config


def _running(
    *, count: int = 1, active: bool = False, urgent: bool = False
) -> RunningAppInfo:
    return RunningAppInfo(count=count, active=active, urgent=urgent)


def _runtime_application(
    *,
    desktop_id: str,
    executable_path: Path,
) -> ApplicationInfo:
    return ApplicationInfo(
        desktop_id=desktop_id,
        name="Shared Tool",
        declared_icon="shared-tool",
        wm_class="SharedTool",
        exec_line=str(executable_path),
        origin=ApplicationOrigin.RUNTIME,
        location=ApplicationLocation.HOST,
        desktop_file=None,
        executable_path=executable_path,
        aliases=("sharedtool",),
        visible=True,
        has_gio_source=False,
        generic_name="Tool",
        description="Runtime metadata",
        categories=("Utility",),
        categories_raw="Utility;",
        keywords=("shared",),
    )


class TestDockModelInit:
    def test_loads_pinned_items(self):
        # Given
        config = _make_config(["a.desktop", "b.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        # When
        model = _make_model(config, dependencies, AppletServices())
        items = model.visible_items()
        # Then
        assert len(items) == 2
        assert items[0].desktop_id == "a.desktop"
        assert items[1].desktop_id == "b.desktop"
        assert all(it.is_pinned for it in items)

    def test_skips_unresolvable_desktop_ids(self):
        # Given
        config = _make_config(["a.desktop", "missing.desktop"])
        dependencies = _make_dependencies("a.desktop")
        # When
        model = _make_model(config, dependencies, AppletServices())
        # Then
        assert len(model.visible_items()) == 1

    def test_empty_pinned(self):
        # Given
        config = _make_config([])
        dependencies = _make_dependencies()
        # When
        model = _make_model(config, dependencies, AppletServices())
        # Then
        assert model.visible_items() == []

    def test_uses_injected_recent_applications_instance(self):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        dependencies = _make_dependencies("a.desktop")
        recent_applications = MagicMock()
        recent_applications.snapshot.return_value = ()

        _make_model(
            config,
            dependencies,
            AppletServices(),
            recent_applications=recent_applications,
        )

        recent_applications.load.assert_called_once_with(pinned_ids={"a.desktop"})


class TestApplicationCatalogUpdates:
    @pytest.mark.parametrize("resolves", [True, False])
    def test_saved_recent_history_survives_until_discovery_finishes(self, resolves):
        config = _make_config([], show_recent_apps=True)
        config.recent_apps = [
            {"desktop_id": "Native.Recent", "last_closed": 9_999_999_999}
        ]
        saved = list(config.recent_apps)
        dependencies = _make_dependencies()
        registry = dependencies.application_registry
        registry.initial_discovery_pending = True
        model = _make_model(config, dependencies)
        assert config.recent_apps == saved
        item = model.visible_items()[0]
        assert item.is_recent
        if resolves:
            registry.get.side_effect = lambda _id: application("Native.Recent")
        registry.initial_discovery_pending = False

        model.refresh_applications()

        if resolves:
            assert model.visible_items() == [item]
            assert item.application_info is not None
            assert item.name == "Native.Recent"
            assert config.recent_apps == saved
        else:
            assert model.visible_items() == []
            assert config.recent_apps == []
        config.save.assert_not_called()

    def test_pending_pins_keep_order_and_running_state_when_catalog_arrives(self):
        config = _drag_config(["Native.One", "known.desktop", "Native.Two"])
        dependencies = _make_dependencies("known.desktop")
        registry = dependencies.application_registry
        known = registry.get("known.desktop")
        available = {"known.desktop": known}
        registry.get.side_effect = available.get
        registry.initial_discovery_pending = True
        model = _make_model(config, dependencies)

        assert [item.desktop_id for item in model.pinned_items] == [
            "Native.One",
            "known.desktop",
            "Native.Two",
        ]
        original = {item.desktop_id: item for item in model.pinned_items}
        assert original["Native.One"].application_info is None
        model.update_running({"Native.One": _running(count=2, active=True)})
        original["Native.One"].progress = 0.6
        model.preview_drag_reorder(2, 0)
        assert model.finish_drag_reorder(commit=True)
        saved = list(config.pinned)
        config.save.reset_mock()
        changed = MagicMock()
        model.add_change_listener(changed)
        available.update(
            {
                "Native.One": replace(application("Native.One"), name="First program"),
                "Native.Two": replace(application("Native.Two"), name="Second program"),
            }
        )
        registry.initial_discovery_pending = False

        model.refresh_applications()

        assert [item.desktop_id for item in model.pinned_items] == [
            "Native.Two",
            "Native.One",
            "known.desktop",
        ]
        assert all(item is original[item.desktop_id] for item in model.pinned_items)
        first = original["Native.One"]
        assert first.name == "First program"
        assert first.is_pinned and first.is_running and first.is_active
        assert first.instance_count == 2 and first.progress == 0.6
        assert config.pinned == saved
        config.save.assert_not_called()
        changed.assert_called_once_with()
        model.refresh_applications()
        changed.assert_called_once_with()

    def test_empty_complete_catalog_removes_loading_pin_but_preserves_config(self):
        config = _make_config(["Native.Missing", "known.desktop"])
        dependencies = _make_dependencies("known.desktop")
        registry = dependencies.application_registry
        known = registry.get("known.desktop")
        available = {"known.desktop": known}
        registry.get.side_effect = available.get
        registry.initial_discovery_pending = True
        model = _make_model(config, dependencies)
        assert len(model.pinned_items) == 2
        saved = list(config.pinned)

        registry.initial_discovery_pending = False
        model.refresh_applications()

        assert [item.desktop_id for item in model.pinned_items] == ["known.desktop"]
        assert config.pinned == saved
        available["Native.Missing"] = application("Native.Missing")
        model.refresh_applications()
        assert [item.desktop_id for item in model.pinned_items] == [
            "Native.Missing",
            "known.desktop",
        ]
        config.save.assert_not_called()

    def test_late_pin_reuses_a_running_transient_without_duplicate_items(
        self, tmp_path
    ):
        config = _make_config(["Native.One"])
        dependencies = _make_dependencies()
        registry = dependencies.application_registry
        model = _make_model(config, dependencies)
        assert not model.pinned_items
        runtime = _runtime_application(
            desktop_id="Native.One", executable_path=tmp_path / "program.exe"
        )
        model.update_running(
            {"Native.One": RunningAppInfo(count=2, active=True, runtime_app=runtime)}
        )
        item = model.visible_items()[0]
        assert item.runtime_executable == str(runtime.executable_path)
        registry.get.side_effect = lambda _id: application("Native.One")

        model.refresh_applications()

        assert model.pinned_items == [item]
        assert model.visible_items() == [item]
        assert item.is_pinned and item.is_running and item.is_active
        assert item.instance_count == 2
        assert item.runtime_executable == ""
        assert not model._transient
        config.save.assert_not_called()

    def test_unresolved_loading_pin_keeps_its_running_window_after_discovery(self):
        config = _make_config(["Native.One"])
        dependencies = _make_dependencies()
        registry = dependencies.application_registry
        registry.initial_discovery_pending = True
        model = _make_model(config, dependencies)
        item = model.pinned_items[0]
        model.update_running({"Native.One": _running(count=2, active=True)})
        saved = list(config.pinned)

        registry.initial_discovery_pending = False
        model.refresh_applications()

        assert not model.pinned_items
        assert model.visible_items() == [item]
        assert not item.is_pinned and item.is_running and item.is_active
        assert item.instance_count == 2
        assert item.name == "Native.One"
        assert config.pinned == saved
        config.save.assert_not_called()

    def test_catalog_metadata_refresh_keeps_custom_icon_and_item_identity(
        self, tmp_path
    ):
        config = _make_config(["Native.One"])
        custom = tmp_path / "custom.png"
        config.item_prefs = {
            "Native.One": {
                ICON_SOURCE_PREF_KEY: IconSource.CUSTOM.value,
                CUSTOM_ICON_PATH_KEY: str(custom),
            }
        }
        dependencies = _make_dependencies("Native.One")
        dependencies.icon_loader.load_icon_file.return_value = object()
        model = _make_model(config, dependencies)
        item = model.pinned_items[0]
        icon = item.icon
        updated = replace(
            item.application_info,
            name="Updated program",
            declared_icon="updated-icon",
            wm_class="UpdatedProgram",
            exec_line="updated-program",
        )
        dependencies.application_registry.get.side_effect = lambda _id: updated

        model.refresh_applications()

        assert model.pinned_items[0] is item
        assert item.application_info is updated
        assert item.name == "Updated program" and item.wm_class == "UpdatedProgram"
        assert item.exec_line == "updated-program"
        assert item.icon is icon and item.icon_name == "custom.png"
        config.save.assert_not_called()

    def test_catalog_refresh_keeps_live_applet_instances(self, monkeypatch):
        config = _make_config(["Native.One", "applet://clock"])
        dependencies = _make_dependencies()
        dependencies.application_registry.initial_discovery_pending = True
        applet = MagicMock()
        applet.item = DockItem(desktop_id="applet://clock", name="Clock")
        loader = MagicMock(return_value=lambda icon_size, config: applet)
        monkeypatch.setattr(model_mod.applets, "load_applet_class", loader)
        model = _make_model(config, dependencies)
        dependencies.application_registry.get.side_effect = lambda _id: application(
            "Native.One"
        )
        dependencies.application_registry.initial_discovery_pending = False

        model.refresh_applications()

        assert model.pinned_items[1] is applet.item
        assert model.get_applet("applet://clock") is applet
        loader.assert_called_once_with("clock")
        applet.stop.assert_not_called()
        config.save.assert_not_called()


class TestUpdateRunning:
    def test_marks_pinned_as_running(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # When
        model.update_running({"a.desktop": _running(count=2, active=True)})
        # Then
        item = model.visible_items()[0]
        assert item.is_running
        assert item.is_active
        assert item.instance_count == 2

    def test_adds_transient_for_unknown_running(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # When
        model.update_running(
            {
                "a.desktop": _running(),
                "b.desktop": _running(active=True),
            }
        )
        # Then
        items = model.visible_items()
        assert len(items) == 2
        assert items[1].desktop_id == "b.desktop"
        assert not items[1].is_pinned
        assert items[1].is_running

    def test_runtime_identity_builds_launchable_transient(self, tmp_path):
        executable = tmp_path / "tool-v2" / "bin" / "tool"
        executable.parent.mkdir(parents=True)
        executable.write_bytes(b"\x7fELF")
        runtime = _runtime_application(
            desktop_id="docking-generated-tool-runtime.desktop",
            executable_path=executable,
        )
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())

        model.update_running(
            {
                runtime.desktop_id: RunningAppInfo(
                    count=1,
                    runtime_app=runtime,
                )
            }
        )

        item = model.visible_items()[0]
        assert item.desktop_id == runtime.desktop_id
        assert item.name == "Shared Tool"
        assert item.wm_class == "SharedTool"
        assert item.runtime_executable == str(executable)

    def test_removes_transient_when_no_longer_running(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"b.desktop": _running()})
        assert len(model.visible_items()) == 2
        # When
        model.update_running({})
        # Then
        items = model.visible_items()
        assert len(items) == 1
        assert items[0].desktop_id == "a.desktop"

    def test_resets_running_state_on_update(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"a.desktop": _running(active=True)})
        assert model.visible_items()[0].is_running
        # When
        model.update_running({})
        # Then
        assert not model.visible_items()[0].is_running


class TestPinUnpin:
    def test_pin_transient_item(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"b.desktop": _running()})
        # When
        model.pin_item("b.desktop")
        # Then
        items = model.visible_items()
        assert len(items) == 2
        assert items[1].is_pinned
        assert "b.desktop" in config.pinned
        config.save.assert_called_once()

    def test_pin_runtime_transient_generates_persistent_launcher(
        self, tmp_path, monkeypatch
    ):
        executable = tmp_path / "tool"
        executable.write_bytes(b"\x7fELF")
        runtime_id = native_entries.generated_desktop_id_for_path(executable)
        runtime = _runtime_application(
            desktop_id=runtime_id,
            executable_path=executable,
        )
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        model.update_running(
            {
                runtime_id: RunningAppInfo(
                    count=1,
                    runtime_app=runtime,
                )
            }
        )
        generated = GeneratedDesktopEntry(
            desktop_id=runtime_id,
            path=tmp_path / runtime_id,
            name="tool",
            icon_name="application-x-executable",
        )
        resolved = ApplicationInfo(
            desktop_id=runtime_id,
            name="tool",
            declared_icon="application-x-executable",
            wm_class="tool",
            exec_line=str(executable),
            origin=ApplicationOrigin.GENERATED,
            location=ApplicationLocation.SANDBOX,
            desktop_file=generated.path,
            executable_path=executable,
            aliases=tuple(
                native_entries.match_aliases(
                    desktop_id=runtime_id,
                    wm_class="tool",
                    exec_line=str(executable),
                )
            ),
            visible=True,
            has_gio_source=False,
        )
        dependencies.application_registry.register_executable.return_value = resolved
        dependencies.application_registry.get.side_effect = lambda desktop_id: (
            resolved if desktop_id == runtime_id else None
        )

        model.pin_item(runtime_id)

        item = model.visible_items()[0]
        assert item.is_pinned
        assert item.runtime_executable == ""
        assert item.target == runtime_id
        assert isinstance(item.application_info, ApplicationInfo)
        assert item.application_info.origin is ApplicationOrigin.GENERATED
        assert item.application_info.aliases == tuple(
            native_entries.match_aliases(
                desktop_id=runtime_id,
                wm_class="tool",
                exec_line=str(executable),
            )
        )
        dependencies.application_registry.register_executable.assert_called_once_with(
            str(executable),
            startup_wm_class="SharedTool",
        )
        config.save.assert_called_once_with()

    @pytest.mark.parametrize(
        "registered", [None, application("different"), OSError("Catalog unavailable")]
    )
    def test_failed_runtime_registration_preserves_the_running_transient(
        self, registered
    ):
        dependencies = _make_dependencies()
        config = _make_config([])
        model = _make_model(config, dependencies, AppletServices())
        runtime = _runtime_application(
            desktop_id="runtime", executable_path=Path("tool")
        )
        model.update_running({"runtime": RunningAppInfo(count=1, runtime_app=runtime)})
        item = model.visible_items()[0]
        if isinstance(registered, OSError):
            dependencies.application_registry.register_executable.side_effect = (
                registered
            )
        else:
            dependencies.application_registry.register_executable.return_value = (
                registered
            )

        model.pin_item("runtime")

        assert model.visible_items() == [item]
        assert not item.is_pinned and item.is_running
        assert item.runtime_executable
        config.save.assert_not_called()

    @pytest.mark.skipif(
        sys.platform == "win32", reason="Unix desktop-entry persistence"
    )
    def test_unix_runtime_pin_uses_generated_metadata_stably_across_restart(
        self,
        tmp_path,
        monkeypatch,
    ):
        executable = tmp_path / "tool"
        executable.write_bytes(b"\x7fELF")
        executable.chmod(0o755)
        runtime_id = native_entries.generated_desktop_id_for_path(executable)
        runtime = _runtime_application(
            desktop_id=runtime_id,
            executable_path=executable,
        )
        applications_dir = tmp_path / "applications"
        monkeypatch.setattr(
            native_entries,
            "user_applications_dir",
            lambda: applications_dir,
        )
        monkeypatch.setattr(
            native_entries,
            "_refresh_desktop_database",
            lambda _directory: None,
        )
        registry = make_application_registry(
            application_source=lambda: (),
            desktop_directories_source=lambda: (applications_dir,),
        )
        config = _make_config([])
        icon_loader = MagicMock()
        model = _make_model(
            config,
            applet_services=AppletServices(),
            application_registry=registry,
            application_launcher=MagicMock(),
            icon_loader=icon_loader,
            target_service=MagicMock(),
        )
        running = {
            runtime_id: RunningAppInfo(
                count=1,
                runtime_app=runtime,
            )
        }
        model.update_running(running)

        model.pin_item(runtime_id)
        model.update_running(running)

        promoted = model.visible_items()[0]
        promoted_application = promoted.application_info
        assert promoted.is_pinned
        assert promoted.runtime_executable == ""
        assert promoted_application is registry.get(runtime_id)
        assert promoted_application is not None
        assert promoted_application.origin is ApplicationOrigin.GENERATED
        assert promoted.name == promoted_application.name
        assert promoted.icon_name == promoted_application.declared_icon
        assert promoted_application.description != runtime.description

        fresh_registry = make_application_registry(
            application_source=lambda: (),
            desktop_directories_source=lambda: (applications_dir,),
        )
        fresh_registry.refresh()
        fresh_model = _make_model(
            config,
            applet_services=AppletServices(),
            application_registry=fresh_registry,
            application_launcher=MagicMock(),
            icon_loader=MagicMock(),
            target_service=MagicMock(),
        )
        restarted = fresh_model.visible_items()[0]

        assert restarted.application_info == promoted_application
        assert restarted.name == promoted.name
        assert restarted.icon_name == promoted.icon_name
        assert restarted.wm_class == promoted.wm_class
        assert restarted.exec_line == promoted.exec_line

    def test_unpin_running_becomes_transient(self):
        # Given
        config = _make_config(["a.desktop"])
        config.launcher_shortcuts = {"a.desktop": LauncherShortcut.create("CTRL+ALT+a")}
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"a.desktop": _running()})
        # When
        model.unpin_item("a.desktop")
        # Then
        items = model.visible_items()
        assert len(items) == 1
        assert not items[0].is_pinned
        assert "a.desktop" not in config.pinned
        assert not config.launcher_shortcuts
        config.save.assert_called_once()

    @pytest.mark.parametrize(
        ("desktop_id", "show_recent_apps", "failed_save"),
        [
            ("a.desktop", False, 1),
            ("a.desktop", True, 1),
            ("a.desktop", True, 2),
            ("applet://session", False, 1),
        ],
    )
    def test_unpin_notifies_listeners_when_saving_fails(
        self, monkeypatch, desktop_id, show_recent_apps, failed_save
    ):
        config = _make_config([desktop_id], show_recent_apps=show_recent_apps)
        config.launcher_shortcuts = {desktop_id: LauncherShortcut.create("CTRL+ALT+a")}
        if desktop_id.startswith("applet://"):
            applet = MagicMock(item=DockItem(desktop_id))
            monkeypatch.setattr(
                "docking.applets.load_applet_class", lambda _id: lambda **_: applet
            )
        model = _make_model(config, _make_dependencies("a.desktop"))
        changes = MagicMock()
        model.add_change_listener(lambda: changes(config.launcher_shortcuts.copy()))
        config.save.side_effect = [None] * (failed_save - 1) + [OSError("disk full")]

        with pytest.raises(OSError, match="disk full"):
            model.unpin_item(desktop_id)

        changes.assert_called_once_with({})
        assert not model.pinned_items
        assert not config.pinned
        assert not config.launcher_shortcuts
        if show_recent_apps:
            assert model.find_by_desktop_id(desktop_id).is_recent

    def test_unpin_not_running_removes(self, monotonic_clock):
        # Given
        config = _make_config(["a.desktop", "b.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # When
        model.unpin_item("b.desktop")
        monotonic_clock.now_us = model_mod.ITEM_ANIMATION_DURATION_MS * 1000
        tick = model.tick_animations()
        # Then
        assert tick.changed is True
        assert tick.active is False
        assert len(model.visible_items()) == 1
        config.save.assert_called_once()

    def test_item_animation_uses_elapsed_time(self, monotonic_clock):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        item = model.pinned_items[0]
        item.insert_factor = 0.0
        model._start_item_animation(item)

        monotonic_clock.now_us = model_mod.ITEM_ANIMATION_DURATION_MS * 500
        halfway = model.tick_animations()

        assert halfway.changed is True
        assert halfway.active is True
        assert item.insert_factor == 0.5

        monotonic_clock.now_us = model_mod.ITEM_ANIMATION_DURATION_MS * 1000
        complete = model.tick_animations()

        assert complete.changed is True
        assert complete.active is False
        assert item.insert_factor == 1.0

    def test_delayed_first_frame_completes_item_animation(self, monotonic_clock):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        item = model.pinned_items[0]
        item.insert_factor = 0.0
        model._start_item_animation(item)

        monotonic_clock.now_us = 500_000
        tick = model.tick_animations()

        assert tick.changed is True
        assert tick.active is False
        assert item.insert_factor == 1.0

    def test_removal_reverses_insertion_without_jump(self, monotonic_clock):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        item = model.pinned_items[0]
        item.insert_factor = 0.0
        model._start_item_animation(item)
        monotonic_clock.now_us = model_mod.ITEM_ANIMATION_DURATION_MS * 500
        model.tick_animations()

        model.unpin_item("a.desktop")
        monotonic_clock.now_us += model_mod.ITEM_ANIMATION_DURATION_MS * 250
        tick = model.tick_animations()

        assert tick.changed is True
        assert tick.active is True
        assert item.insert_factor == 0.25


class TestCustomIcons:
    def test_pinned_app_applies_custom_icon_on_load(self, tmp_path):
        config = _make_config(["a.desktop"])
        path = tmp_path / "a.png"
        config.item_prefs = {
            "a.desktop": {
                ICON_SOURCE_PREF_KEY: IconSource.CUSTOM.value,
                CUSTOM_ICON_PATH_KEY: str(path),
            }
        }
        dependencies = _make_dependencies("a.desktop")
        custom_icon = object()
        dependencies.icon_loader.load_icon_file.return_value = custom_icon

        model = _make_model(config, dependencies, AppletServices())

        item = model.visible_items()[0]
        assert item.icon is custom_icon
        assert item.icon_name == "a.png"
        dependencies.icon_loader.load_icon_file.assert_called_once_with(
            path=path,
            size=48,
        )

    def test_set_custom_icon_persists_and_refreshes_matching_items(self, tmp_path):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        pinned = model.visible_items()[0]
        recent = DockItem(
            desktop_id="a.desktop",
            kind=APP_KIND,
            target="a.desktop",
            is_recent=True,
            icon=object(),
        )
        model._recent_apps.append(recent)
        custom_path = tmp_path / "custom.png"
        custom_path.write_bytes(b"not actually decoded in this unit test")
        custom_icon = object()
        dependencies.icon_loader.load_icon_file.return_value = custom_icon
        callback = MagicMock()
        model.add_change_listener(callback)

        assert model.set_custom_icon(pinned, custom_path)

        assert config.item_prefs["a.desktop"] == {
            ICON_SOURCE_PREF_KEY: IconSource.CUSTOM.value,
            CUSTOM_ICON_PATH_KEY: str(custom_path),
        }
        assert pinned.icon is custom_icon
        assert recent.icon is custom_icon
        config.save.assert_called_once()
        callback.assert_called_once()

    def test_refresh_item_icons_preserves_runtime_state(self, tmp_path):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        item = model.visible_items()[0]
        item.is_running = True
        item.instance_count = 2
        item.badge_count = 7
        item.progress_visible = True
        item.window_urgent = True
        item.insert_factor = 0.5
        config.item_prefs = {
            "a.desktop": {
                ICON_SOURCE_PREF_KEY: IconSource.CUSTOM.value,
                CUSTOM_ICON_PATH_KEY: str(tmp_path / "custom.png"),
            }
        }
        custom_icon = object()
        dependencies.icon_loader.load_icon_file.return_value = custom_icon

        model.refresh_item_icons(item)

        assert item.icon is custom_icon
        assert item.is_running is True
        assert item.instance_count == 2
        assert item.badge_count == 7
        assert item.progress_visible is True
        assert item.window_urgent is True
        assert item.insert_factor == 0.5

    def test_insert_pinned_item_applies_override_and_persists(self, tmp_path):
        config = _make_config([])
        path = tmp_path / "tool.png"
        config.item_prefs = {
            "tool.desktop": {
                ICON_SOURCE_PREF_KEY: IconSource.CUSTOM.value,
                CUSTOM_ICON_PATH_KEY: str(path),
            }
        }
        dependencies = _make_dependencies("tool.desktop")
        custom_icon = object()
        dependencies.icon_loader.load_icon_file.return_value = custom_icon
        model = _make_model(config, dependencies, AppletServices())
        item = DockItem(
            desktop_id="tool.desktop",
            kind=APP_KIND,
            target="tool.desktop",
            is_pinned=True,
            icon=object(),
        )

        assert model.insert_pinned_item(item=item, index=0)

        assert model.pinned_items == [item]
        assert item.icon is custom_icon
        assert config.pinned == [PinnedEntry(kind=APP_KIND, target="tool.desktop")]
        config.save.assert_called_once()

    def test_insert_pinned_application_materializes_inside_model(self):
        config = _make_config([])
        dependencies = _make_dependencies("tool.desktop")
        model = _make_model(config, dependencies, AppletServices())

        assert model.insert_pinned_application(desktop_id="tool.desktop", index=0)

        assert len(model.pinned_items) == 1
        item = model.pinned_items[0]
        assert item.desktop_id == "tool.desktop"
        assert item.kind == APP_KIND
        assert item.application_info is dependencies.application_registry.get(
            "tool.desktop"
        )
        assert config.pinned == [PinnedEntry(kind=APP_KIND, target="tool.desktop")]
        config.save.assert_called_once()

    @pytest.mark.parametrize("recent", [False, True], ids=["running", "recent"])
    def test_insert_pinned_application_promotes_an_existing_temporary_item(
        self, tmp_path, recent
    ):
        path = tmp_path / "dock.json"
        other, tool = "other.desktop", "tool.desktop"
        Config(pinned=[PinnedEntry(APP_KIND, other)], show_recent_apps=True).save(path)
        config = Config.load(path)
        model = _make_model(config, _make_dependencies(other, tool))
        model.update_running({tool: _running(count=2)})
        if recent:
            model.update_running({})
        existing = model.find_by_desktop_id(tool)
        assert existing is not None and not existing.is_pinned

        assert model.insert_pinned_application(desktop_id=tool, index=0)
        assert [entry.id for entry in Config.load(path).pinned] == [tool, other]
        assert model.pinned_items[0] is existing
        assert sum(item.desktop_id == tool for item in model.visible_items()) == 1
        assert existing.instance_count == (0 if recent else 2)

        assert not model.insert_pinned_application(desktop_id=tool, index=1)
        assert [entry.id for entry in Config.load(path).pinned] == [tool, other]


class TestPinnedOnly:
    def test_hides_running_and_overlay_apps_without_losing_live_state(self):
        config = _make_config(["pinned.desktop"])
        config.pinned_only = True
        model = _make_model(
            config,
            _make_dependencies(
                "pinned.desktop",
                "running.desktop",
                "overlay.desktop",
            ),
        )
        model.update_running(
            {
                "pinned.desktop": _running(count=2, active=True),
                "running.desktop": _running(count=3, urgent=True),
            }
        )
        for desktop_id in ("pinned.desktop", "overlay.desktop"):
            state = LauncherEntryState(
                sender_name=f":1.{7 if desktop_id == 'pinned.desktop' else 8}",
                desktop_id=desktop_id,
                badge_count=7,
                badge_visible=True,
            )
            assert model.apply_launcher_entry(
                state=state,
                create_transient=True,
            )

        (pinned,) = model.visible_items()
        assert pinned.desktop_id == "pinned.desktop"
        assert pinned.instance_count == 2
        assert pinned.is_active
        assert pinned.badge_count == 7
        hidden = model.find_by_desktop_id("running.desktop")
        assert hidden is not None and hidden.instance_count == 3 and hidden.is_urgent
        tracked = model.tracked_items()
        assert {item.desktop_id for item in tracked} == {
            "pinned.desktop",
            "running.desktop",
            "overlay.desktop",
        }
        config.pinned_only = False
        assert model.visible_items() == tracked
        assert model.find_by_desktop_id("running.desktop") is hidden

    @pytest.mark.parametrize("anchored", [False, True])
    def test_keeps_non_app_items_and_outgoing_slots(self, anchored):
        config = _make_config(["pinned.desktop"], show_recent_apps=True)
        config.pinned_only = True
        config.anchor_applets = anchored
        config.anchor_files = anchored
        model = _make_model(config, _make_dependencies("pinned.desktop"))
        file = DockItem("file:///tmp/report.txt", kind=FILE_KIND, is_pinned=True)
        folder = DockItem("file:///tmp/folder", kind=FOLDER_KIND, is_pinned=True)
        applet = DockItem("applet://separator", kind=APPLET_KIND, is_pinned=True)
        model.pinned_items.extend([file, folder, applet])
        model._recent_apps.append(DockItem("recent.desktop", is_recent=True))
        outgoing_file = DockItem(
            "file:///tmp/removed.txt",
            kind=FILE_KIND,
            removal_index=1,
        )
        outgoing_app = DockItem("removed.desktop", removal_index=0)
        model._animating_out.extend([outgoing_app, outgoing_file])

        assert model.visible_items() == [
            model.pinned_items[0],
            outgoing_file,
            file,
            folder,
            applet,
        ]
        assert outgoing_app in model.tracked_items()

    def test_hidden_apps_can_be_pinned_and_unpinned_and_visible_indices_reorder(self):
        config = _drag_config(["a.desktop", "b.desktop"])
        config.pinned_only = True
        model = _make_model(
            config,
            _make_dependencies(
                "a.desktop",
                "b.desktop",
                "hidden.desktop",
            ),
        )
        model.update_running({"hidden.desktop": _running()})
        hidden = model.find_by_desktop_id("hidden.desktop")
        model.preview_drag_reorder(1, 0)
        assert model.finish_drag_reorder(commit=True)
        assert [item.desktop_id for item in model.visible_items()] == [
            "b.desktop",
            "a.desktop",
        ]
        model.pin_item("hidden.desktop")
        assert model.visible_items()[-1] is hidden
        model.unpin_item("hidden.desktop")
        assert hidden not in model.visible_items()
        assert model.find_by_desktop_id("hidden.desktop") is hidden
        assert hidden.is_running


class TestReorderVisible:
    @pytest.mark.parametrize(("source", "target"), [(1, 0), (0, 1)])
    def test_reorder_does_not_resurrect_an_outgoing_item(self, source, target):
        config = _make_config(["a.desktop", "b.desktop"])
        model = _make_model(config, _make_dependencies("a.desktop", "b.desktop"))
        outgoing = DockItem("removed.desktop", insert_factor=0.5, removal_index=1)
        model._animating_out.append(outgoing)

        model.preview_drag_reorder(source, target)
        assert model.finish_drag_reorder(commit=True)

        assert [item.desktop_id for item in model.pinned_items] == [
            "a.desktop",
            "b.desktop",
        ]
        assert len(model.visible_items()) == 3
        assert not outgoing.is_pinned
        config.save.assert_not_called()

    def test_pinned_items_list_accessible(self):
        # Given
        config = _make_config(["a.desktop", "b.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        # When
        model = _make_model(config, dependencies, AppletServices())
        # Then
        assert isinstance(model.pinned_items, list)
        assert all(isinstance(it, DockItem) for it in model.pinned_items)
        assert len(model.pinned_items) == 2

    def test_sync_and_notify(self):
        # Given
        config = _make_config(["a.desktop", "b.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        callback = MagicMock()
        model.add_change_listener(callback)
        # When
        model.pinned_items.reverse()
        model.sync_pinned_to_config()
        model.notify()
        # Then
        assert config.pinned == ["b.desktop", "a.desktop"]
        callback.assert_called_once()

    def test_reorder_pinned_items(self):
        # Given
        config = _drag_config(["a.desktop", "b.desktop", "c.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop", "c.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # When
        model.preview_drag_reorder(0, 2)
        assert model.finish_drag_reorder(commit=True)
        # Then
        ids = [it.desktop_id for it in model.visible_items()]
        assert ids == ["b.desktop", "c.desktop", "a.desktop"]
        config.save_replacement.assert_called_once()

    def test_reorder_auto_pins_transient(self):
        # Given
        config = _drag_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"b.desktop": _running()})
        assert len(model.visible_items()) == 2
        assert not model.visible_items()[1].is_pinned
        # When
        model.preview_drag_reorder(1, 0)
        assert model.finish_drag_reorder(commit=True)
        # Then
        items = model.visible_items()
        assert items[0].desktop_id == "b.desktop"
        assert items[0].is_pinned
        assert "b.desktop" in config.pinned
        config.save_replacement.assert_called_once()

    @pytest.mark.parametrize("source, target", [(0, 1), (1, 0)])
    def test_reorder_both_transients(self, source, target):
        # Given
        config = _drag_config([])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running(
            {
                "a.desktop": _running(),
                "b.desktop": _running(),
            }
        )
        assert len(model.visible_items()) == 2
        # When
        assert model.preview_drag_reorder(source, target)
        assert [item.desktop_id for item in model.visible_items()] == [
            "b.desktop",
            "a.desktop",
        ]
        assert model.finish_drag_reorder(commit=True)
        # Then
        items = model.visible_items()
        assert all(it.is_pinned for it in items)
        assert config.pinned == ["b.desktop", "a.desktop"]
        config.save_replacement.assert_called_once()

    def test_reorder_visible_out_of_bounds_noop(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # When
        model.preview_drag_reorder(0, 5)
        assert model.finish_drag_reorder(commit=True)
        # Then
        assert len(model.visible_items()) == 1
        config.save.assert_not_called()

    def test_anchor_files_moves_files_and_folders_after_apps(self):
        config = _make_config([])
        config.pinned = [
            PinnedEntry(kind=FILE_KIND, target="file:///tmp/readme.txt"),
            PinnedEntry(kind=APP_KIND, target="a.desktop"),
            PinnedEntry(kind=FOLDER_KIND, target="file:///tmp/docs"),
        ]
        config.anchor_files = True
        dependencies = _make_dependencies("a.desktop")
        dependencies.target_service.resolve_file.side_effect = [
            MagicMock(
                target="file:///tmp/readme.txt",
                name="readme.txt",
                icon_name="text-x-generic",
                icon=MagicMock(),
                is_dir=False,
            ),
            MagicMock(
                target="file:///tmp/docs",
                name="docs",
                icon_name="folder",
                icon=MagicMock(),
                is_dir=True,
            ),
        ]

        model = _make_model(config, dependencies, AppletServices())

        assert [item.kind for item in model.visible_items()] == [
            APP_KIND,
            FILE_KIND,
            FOLDER_KIND,
        ]


class TestCallbacks:
    def test_change_listener_fires(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        callback = MagicMock()
        model.add_change_listener(callback)
        # When
        model.update_running({"a.desktop": _running()})
        # Then
        callback.assert_called_once()

    def test_removed_change_listener_does_not_fire(self):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        callback = MagicMock()
        model.add_change_listener(callback)
        model.remove_change_listener(callback)

        model.notify()

        callback.assert_not_called()

    def test_change_listeners_fire_in_registration_order(self):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        calls: list[str] = []

        model.add_change_listener(lambda: calls.append("first"))
        model.add_change_listener(lambda: calls.append("second"))

        model.notify()

        assert calls == ["first", "second"]

    def test_failing_change_listener_does_not_block_later_listener(self):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        good = MagicMock()

        def bad() -> None:
            raise RuntimeError("listener failed")

        model.add_change_listener(bad)
        model.add_change_listener(good)

        model.notify()

        good.assert_called_once()

    def test_multiple_failing_change_listeners_do_not_block_later_listener(self):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        good = MagicMock()

        def first_bad() -> None:
            raise RuntimeError("first failed")

        def second_bad() -> None:
            raise RuntimeError("second failed")

        model.add_change_listener(first_bad)
        model.add_change_listener(second_bad)
        model.add_change_listener(good)

        model.notify()

        good.assert_called_once()

    def test_listener_can_remove_itself_during_notify(self):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        calls: list[str] = []

        def first() -> None:
            calls.append("first")
            model.remove_change_listener(first)

        def second() -> None:
            calls.append("second")

        model.add_change_listener(first)
        model.add_change_listener(second)

        model.notify()
        model.notify()

        assert calls == ["first", "second", "second"]


class TestPinnedOrderPreview:
    def test_only_retained_positions_are_previewed_and_cancel_restores_order(
        self, tmp_path
    ):
        first, middle, last, added = (
            PinnedEntry(APP_KIND, f"{name}.desktop")
            for name in ("first", "middle", "last", "added")
        )
        path = tmp_path / "dock.json"
        Config(pinned=[first, middle, last]).save(path)
        config = Config.load(path)
        model = _make_model(
            config, _make_dependencies(first.id, middle.id, last.id, added.id)
        )
        original = tuple(config.pinned)
        live = model.pinned_items[:]
        listener = MagicMock()
        model.add_change_listener(listener)

        model.preview_pinned_order(
            [last, added, first],
            expected_pins=original,
            expected_anchors=(False, False),
        )

        assert model.visible_items() == [live[2], live[1], live[0]]
        assert model.pinned_items == model.tracked_items() == live
        assert tuple(config.pinned) == original
        assert tuple(Config.load(path).pinned) == original
        assert listener.call_count == 1

        model.clear_pinned_order_preview()
        assert model.visible_items() == live
        assert listener.call_count == 2

    def test_preview_yields_to_changed_anchors_and_committed_pins(self, tmp_path):
        first, last, external = (
            PinnedEntry(APP_KIND, f"{name}.desktop")
            for name in ("first", "last", "external")
        )
        path = tmp_path / "dock.json"
        Config(pinned=[first, last], anchor_applets=True).save(path)
        config = Config.load(path)
        model = _make_model(config, _make_dependencies(first.id, last.id, external.id))
        model.preview_pinned_order(
            [last, first], expected_pins=(first, last), expected_anchors=(False, True)
        )
        assert [item.desktop_id for item in model.visible_items()] == [
            last.id,
            first.id,
        ]

        config.anchor_applets = False
        assert [item.desktop_id for item in model.visible_items()] == [
            first.id,
            last.id,
        ]

        model.preview_pinned_order(
            [last, first], expected_pins=(first, last), expected_anchors=(False, False)
        )
        assert model.pin_application(external.id)
        assert [item.desktop_id for item in model.visible_items()] == [
            first.id,
            last.id,
            external.id,
        ]
        assert Config.load(path).pinned == [first, last, external]


class TestApplyPinnedLayout:
    def test_applet_initialization_does_not_overwrite_the_previous_layout_backup(
        self, tmp_path
    ):
        clock = PinnedEntry(APPLET_KIND, "applet://clock")
        path = tmp_path / "dock.json"
        Config(pinned=[], applet_prefs={"clock": {"alarm_target": 1}}).save(path)
        config = Config.load(path)
        model = _make_model(config, _make_dependencies())
        try:
            assert (
                model.apply_pinned_layout(
                    [clock], expected_pins=(), expected_anchors=(False, False)
                )
                == ()
            )
            assert config.applet_prefs["clock"]["alarm_target"] is None
            assert Config.load(path).pinned == [clock]
            assert Config.load(path.with_suffix(".json.bak")).pinned == []
            config.save()
            assert Config.load(path).applet_prefs["clock"]["alarm_target"] is None
        finally:
            model.stop_applets()

    def test_adds_typed_files_and_folders_and_rejects_unavailable_new_paths(
        self, tmp_path
    ):
        file = PinnedEntry(FILE_KIND, (tmp_path / "note.txt").as_uri())
        folder = PinnedEntry(FOLDER_KIND, (tmp_path / "docs").as_uri())
        missing = PinnedEntry(FILE_KIND, (tmp_path / "missing.txt").as_uri())
        path = tmp_path / "dock.json"
        Config(pinned=[]).save(path)
        config = Config.load(path)
        deps = _make_dependencies()
        available = {
            file.id: FileTargetInfo(
                file.target, "note.txt", "text-x-generic", None, False
            ),
            folder.id: FileTargetInfo(folder.target, "docs", "folder", None, True),
        }
        deps.target_service.resolve_file.side_effect = lambda *, target, size: (
            available.get(target)
        )
        model = _make_model(config, deps)

        with pytest.raises(ValueError, match="file or folder is unavailable"):
            model.apply_pinned_layout(
                [file, missing], expected_pins=(), expected_anchors=(False, False)
            )

        assert config.pinned == model.pinned_items == []
        assert (
            model.apply_pinned_layout(
                [folder, file], expected_pins=(), expected_anchors=(False, False)
            )
            == ()
        )
        assert [item.kind for item in model.pinned_items] == [FOLDER_KIND, FILE_KIND]
        assert Config.load(path).pinned == [folder, file]

    def test_saves_once_and_preserves_retained_and_running_items(
        self, tmp_path, monkeypatch
    ):
        old = PinnedEntry(APP_KIND, "old.desktop")
        kept = PinnedEntry(APPLET_KIND, "applet://separator#0")
        new = PinnedEntry(APP_KIND, "new.desktop")
        path = tmp_path / "dock.json"
        Config(pinned=[old, kept]).save(path)
        config = Config.load(path)
        model = _make_model(config, _make_dependencies(old.id, new.id))
        model.update_running({old.id: _running(active=True), new.id: _running()})
        old_item = model.find_by_desktop_id(old.id)
        new_item = model.find_by_desktop_id(new.id)
        kept_applet = model.get_applet(kept.id)
        save = MagicMock(wraps=config.save_replacement)
        listener = MagicMock()
        monkeypatch.setattr(config, "save_replacement", save)
        model.add_change_listener(listener)
        config.icon_size = 72

        assert (
            model.apply_pinned_layout(
                [new, kept], expected_pins=(old, kept), expected_anchors=(False, False)
            )
            == ()
        )

        save.assert_called_once()
        listener.assert_called_once_with()
        assert model.pinned_items[0] is new_item
        assert model.get_applet(kept.id) is kept_applet
        assert model.find_by_desktop_id(old.id) is old_item
        assert old_item is not None and old_item.is_running and not old_item.is_pinned
        assert old_item.is_active
        saved = Config.load(path)
        assert saved.pinned == [new, kept]
        assert saved.icon_size == 72

    @pytest.mark.parametrize("problem", ["conflict", "anchors", "duplicate", "save"])
    def test_failed_apply_preserves_live_and_saved_state(
        self, tmp_path, monkeypatch, problem
    ):
        old = PinnedEntry(APP_KIND, "old.desktop")
        path = tmp_path / "dock.json"
        Config(pinned=[old]).save(path)
        config = Config.load(path)
        model = _make_model(config, _make_dependencies(old.id))
        original = model.pinned_items[0]
        listener = MagicMock()
        model.add_change_listener(listener)
        save = MagicMock(side_effect=OSError("disk full"))
        monkeypatch.setattr(config, "save_replacement", save)
        expected = () if problem == "conflict" else (old,)
        anchors = (False, problem == "anchors")
        entries = [old, old] if problem == "duplicate" else []
        error = {
            "conflict": LayoutConflictError,
            "anchors": LayoutConflictError,
            "duplicate": ValueError,
            "save": OSError,
        }[problem]

        with pytest.raises(error):
            model.apply_pinned_layout(
                entries, expected_pins=expected, expected_anchors=anchors
            )

        assert model.pinned_items[0] is original
        assert config.pinned == [old]
        assert Config.load(path).pinned == [old]
        assert save.call_count == int(problem == "save")
        listener.assert_not_called()

    def test_unavailable_applet_survives_ordinary_edits_and_can_be_removed(
        self, tmp_path, monkeypatch
    ):
        first = PinnedEntry(APP_KIND, "first.desktop")
        failed = PinnedEntry(APPLET_KIND, "applet://separator#0")
        second = PinnedEntry(APP_KIND, "second.desktop")
        path = tmp_path / "dock.json"
        Config(pinned=[first]).save(path)
        config = Config.load(path)
        model = _make_model(config, _make_dependencies(first.id, second.id))
        monkeypatch.setattr(model, "_start_applet", MagicMock(return_value=False))

        assert model.apply_pinned_layout(
            [first, failed], expected_pins=(first,), expected_anchors=(False, False)
        ) == (failed,)
        assert model.get_applet(failed.id) is None
        assert model.pin_application(second.id)
        model.unpin_item(first.id)
        assert Config.load(path).pinned == [second, failed]

        assert (
            model.apply_pinned_layout(
                [], expected_pins=tuple(config.pinned), expected_anchors=(False, False)
            )
            == ()
        )
        assert model.pinned_items == []
        assert Config.load(path).pinned == []


class TestAppletLifecycleIntegration:
    def test_disabled_reddit_keeps_saved_pin_and_preferences(self, tmp_path):
        reddit = PinnedEntry(APPLET_KIND, "applet://reddit")
        prefs = {"reddit": {"subreddits": ["python"]}}
        path = tmp_path / "dock.json"
        Config(pinned=[reddit], applet_prefs=prefs).save(path)
        config = Config.load(path)
        model = _make_model(config, _make_dependencies("browser.desktop"))

        assert model.pinned_items == []
        model.add_applet("reddit")
        assert model.get_applet(reddit.id) is None
        assert model.pin_application("browser.desktop")
        saved = Config.load(path)
        assert saved.pinned == [reddit, PinnedEntry(APP_KIND, "browser.desktop")]
        assert saved.applet_prefs == prefs

    def test_import_starts_only_new_applets_and_reuses_existing_items(
        self, monkeypatch
    ):
        original = PinnedEntry("applet", "applet://separator#0")
        config = Config(pinned=[original])
        model = _make_model(config, _make_dependencies("browser.desktop"))
        first_item = model.pinned_items[0]
        additions = [
            PinnedEntry("app", "browser.desktop"),
            PinnedEntry("applet", "applet://separator#1"),
        ]
        config.pinned.extend(additions)
        start = MagicMock(return_value=True)
        monkeypatch.setattr(model, "_start_applet", start)
        monkeypatch.setattr(config, "save", MagicMock())

        assert model.append_imported_pins(additions) == []

        assert model.pinned_items[0] is first_item
        assert [item.desktop_id for item in model.pinned_items] == [
            "applet://separator#0",
            "browser.desktop",
            "applet://separator#1",
        ]
        start.assert_called_once_with(
            desktop_id="applet://separator#1",
            applet=model.get_applet("applet://separator#1"),
        )
        config.save.assert_not_called()

    @pytest.mark.parametrize("construction_fails", [False, True])
    def test_failed_applet_import_is_reported_and_can_be_retried(
        self, monkeypatch, construction_fails
    ):
        config = Config(pinned=[])
        model = _make_model(config, _make_dependencies())
        entry = PinnedEntry("applet", "applet://separator#0")
        instantiate = model._instantiate_applet
        stop = MagicMock()

        def fail_to_construct(**_kwargs):
            raise RuntimeError("Applet constructor failed")

        if construction_fails:
            monkeypatch.setattr(model, "_instantiate_applet", fail_to_construct)
        monkeypatch.setattr(
            model, "_start_applet", MagicMock(return_value=construction_fails)
        )
        monkeypatch.setattr(model, "_stop_applet", stop)

        assert model.append_imported_pins([entry]) == [entry]
        assert model.get_applet(entry.id) is None
        assert not model.pinned_items
        assert stop.call_count == int(not construction_fails)

        monkeypatch.setattr(model, "_instantiate_applet", instantiate)
        monkeypatch.setattr(model, "_start_applet", MagicMock(return_value=True))
        assert model.append_imported_pins([entry]) == []
        assert [item.desktop_id for item in model.pinned_items] == [entry.id]

    @pytest.mark.parametrize("applet_id", ["applications", "runcommand", "music"])
    def test_constructs_application_applets_with_application_and_platform_services(
        self, monkeypatch, applet_id
    ):
        from docking.applets import load_applet_class
        from docking.applets.music.state import unavailable_state

        config = Config()
        monkeypatch.setattr(config, "save", MagicMock())
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        backend = MagicMock()
        backend.poll.return_value = unavailable_state()
        monkeypatch.setattr(model._applet_platform.backends, "music", lambda: backend)
        cls = load_applet_class(applet_id)
        assert cls is not None

        applet = model._instantiate_applet(cls=cls, icon_size=48)
        try:
            assert applet._platform is model._applet_platform
            assert applet._application_registry is dependencies.application_registry
            assert applet._application_launcher is dependencies.application_launcher
            if applet_id == "music":
                backend.poll.assert_called_once_with()
        finally:
            applet.stop()

    def test_loads_pinned_applet_via_lazy_loader(self, monkeypatch, caplog):
        config = MagicMock()
        config.pinned = [PinnedEntry(kind="applet", target="applet://session")]
        config.icon_size = 48
        config.zoom_percent = 2.0
        config.anchor_applets = False
        config.anchor_files = False
        config.item_prefs = {}
        dependencies = _make_dependencies()

        fake_item = DockItem(desktop_id="applet://session", name="Session")
        fake_applet = MagicMock()
        fake_applet.item = fake_item

        import docking.applets as applets_mod

        loader = MagicMock(return_value=lambda icon_size, config: fake_applet)
        monkeypatch.setattr(applets_mod, "load_applet_class", loader)

        services = AppletServices()
        with caplog.at_level(logging.INFO, logger="docking.model"):
            model = _make_model(config, dependencies, services)

        assert "Loaded applet session" in caplog.messages
        loader.assert_called_once_with("session")
        fake_applet.set_services.assert_called_once_with(services)
        assert model.pinned_items == [fake_item]
        assert model.get_applet("applet://session") is fake_applet

    def test_add_applet_and_remove_applet_updates_config_and_notifies(
        self, monkeypatch
    ):
        # Given
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        callback = MagicMock()
        model.add_change_listener(callback)

        fake_item = DockItem(desktop_id="applet://session", name="Session")
        fake_applet = MagicMock()
        fake_applet.item = fake_item

        class FakeAppletClass:
            def __new__(cls, icon_size, config):
                return fake_applet

        import docking.applets as applets_mod

        monkeypatch.setattr(
            applets_mod,
            "load_applet_class",
            lambda applet_id: FakeAppletClass if applet_id == "session" else None,
        )
        # When
        model.add_applet("session")
        # Then
        fake_applet.set_services.assert_called_once_with(model._applet_services)
        assert fake_applet.start.called
        assert "applet://session" in config.pinned
        assert config.save.called
        assert callback.called

        # Given
        callback.reset_mock()
        # When
        model.remove_applet("applet://session")
        # Then
        fake_applet.stop.assert_called_once()
        assert "applet://session" not in config.pinned
        assert callback.called

    def test_add_separator_assigns_instance_and_inserts_at_index(self, monkeypatch):
        # Given
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())

        import docking.applets as applets_mod

        created: list[MagicMock] = []

        class FakeSeparatorClass:
            def __new__(cls, icon_size, config):
                app = MagicMock()
                app.item = DockItem(desktop_id="applet://separator", name="Separator")
                created.append(app)
                return app

        monkeypatch.setattr(
            applets_mod,
            "load_applet_class",
            lambda applet_id: FakeSeparatorClass if applet_id == "separator" else None,
        )
        # When
        model.add_separator(index=0)
        # Then
        created[0].set_services.assert_called_once_with(model._applet_services)
        assert len(model.pinned_items) == 1
        assert model.pinned_items[0].desktop_id.startswith("applet://separator#")
        created[0].apply_prefs.assert_called_once()
        assert created[0].start.called
        assert config.save.called

    def test_removed_separator_keeps_former_visible_position_while_animating(
        self, monkeypatch
    ):
        config = _make_config(["a.desktop", "b.desktop"])
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())

        import docking.applets as applets_mod

        class FakeSeparatorClass:
            def __new__(cls, icon_size, config):
                app = MagicMock()
                app.item = DockItem(desktop_id="applet://separator", name="Separator")
                return app

        monkeypatch.setattr(
            applets_mod,
            "load_applet_class",
            lambda applet_id: FakeSeparatorClass if applet_id == "separator" else None,
        )

        model.add_separator(index=1)
        separator_id = model.pinned_items[1].desktop_id

        model.remove_applet(separator_id)

        assert [item.desktop_id for item in model.visible_items()] == [
            "a.desktop",
            separator_id,
            "b.desktop",
        ]

    def test_start_stop_applets_and_get_applet(self):
        # Given
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        applet = MagicMock()
        applet.item = DockItem(desktop_id="applet://x", name="X")
        model._applets["applet://x"] = applet
        # When
        model.start_applets()
        model.stop_applets()
        found = model.get_applet("applet://x")
        # Then
        applet.start.assert_called_once()
        applet.stop.assert_called_once()
        assert found is applet

    def test_start_applets_continues_after_failure(self):
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        failing = MagicMock()
        failing.item = DockItem(desktop_id="applet://bad", name="Bad")
        failing.start.side_effect = RuntimeError("boom")
        working = MagicMock()
        working.item = DockItem(desktop_id="applet://good", name="Good")
        model._applets["applet://bad"] = failing
        model._applets["applet://good"] = working

        model.start_applets()

        failing.start.assert_called_once()
        working.start.assert_called_once()

    def test_stop_applets_continues_after_failure(self):
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        failing = MagicMock()
        failing.item = DockItem(desktop_id="applet://bad", name="Bad")
        failing.stop.side_effect = RuntimeError("boom")
        working = MagicMock()
        working.item = DockItem(desktop_id="applet://good", name="Good")
        model._applets["applet://bad"] = failing
        model._applets["applet://good"] = working

        model.stop_applets()

        failing.stop.assert_called_once()
        working.stop.assert_called_once()

    def test_add_applet_start_failure_rolls_back_without_persisting(self, monkeypatch):
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        fake_item = DockItem(desktop_id="applet://session", name="Session")
        fake_applet = MagicMock()
        fake_applet.item = fake_item
        fake_applet.start.side_effect = RuntimeError("boom")

        class FakeAppletClass:
            def __new__(cls, icon_size, config):
                return fake_applet

        import docking.applets as applets_mod

        monkeypatch.setattr(
            applets_mod,
            "get_applet_catalog",
            lambda: {"session": object()},
        )
        monkeypatch.setattr(
            applets_mod,
            "load_applet_class",
            lambda applet_id: FakeAppletClass if applet_id == "session" else None,
        )

        model.add_applet("session")

        fake_applet.start.assert_called_once()
        fake_applet.stop.assert_called_once()
        assert model.get_applet("applet://session") is None
        assert model.pinned_items == []
        config.save.assert_not_called()

    def test_add_applet_service_attachment_failure_never_registers(self, monkeypatch):
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        fake_applet = MagicMock()
        fake_applet.item = DockItem(desktop_id="applet://session", name="Session")
        fake_applet.set_services.side_effect = RuntimeError("attachment failed")

        class FakeAppletClass:
            def __new__(cls, icon_size, config):
                return fake_applet

        import docking.applets as applets_mod

        monkeypatch.setattr(
            applets_mod,
            "get_applet_catalog",
            lambda: {"session": object()},
        )
        monkeypatch.setattr(
            applets_mod,
            "load_applet_class",
            lambda applet_id: FakeAppletClass if applet_id == "session" else None,
        )

        model.add_applet("session")

        fake_applet.set_services.assert_called_once_with(model._applet_services)
        fake_applet.start.assert_not_called()
        assert model.get_applet("applet://session") is None
        assert model.pinned_items == []
        config.save.assert_not_called()

    def test_add_separator_start_failure_rolls_back_without_persisting(
        self, monkeypatch
    ):
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        fake_item = DockItem(desktop_id="applet://separator", name="Separator")
        fake_applet = MagicMock()
        fake_applet.item = fake_item
        fake_applet.start.side_effect = RuntimeError("boom")

        class FakeSeparatorClass:
            def __new__(cls, icon_size, config):
                return fake_applet

        import docking.applets as applets_mod

        monkeypatch.setattr(
            applets_mod,
            "load_applet_class",
            lambda applet_id: FakeSeparatorClass if applet_id == "separator" else None,
        )

        model.add_separator(index=0)

        fake_applet.start.assert_called_once()
        fake_applet.stop.assert_called_once()
        assert model.pinned_items == []
        assert model._applets == {}
        config.save.assert_not_called()

    def test_remove_applet_continues_when_stop_fails(self):
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        callback = MagicMock()
        model.add_change_listener(callback)
        applet = MagicMock()
        applet.item = DockItem(desktop_id="applet://bad", name="Bad")
        applet.stop.side_effect = RuntimeError("boom")
        model._applets["applet://bad"] = applet
        model.pinned_items.append(applet.item)

        model.remove_applet("applet://bad")

        applet.stop.assert_called_once()
        assert model.get_applet("applet://bad") is None
        assert applet.item not in model.pinned_items
        config.save.assert_called_once()
        callback.assert_called_once()

    def test_start_applets_passes_notify_callback(self):
        # Given
        config = _make_config([])
        dependencies = _make_dependencies()
        model = _make_model(config, dependencies, AppletServices())
        callback = MagicMock()
        model.add_change_listener(callback)
        applet_callback = MagicMock()
        model.add_applet_change_listener(applet_callback)

        class StrictApplet:
            def __init__(self):
                self.item = DockItem(desktop_id="applet://strict", name="Strict")
                self.start_calls = 0
                self.stop_calls = 0

            def start(self, notify):
                self.start_calls += 1
                notify()

            def stop(self):
                self.stop_calls += 1

        applet = StrictApplet()
        model._applets["applet://strict"] = applet

        # When
        model.start_applets()

        # Then
        assert applet.start_calls == 1
        callback.assert_called_once()
        applet_callback.assert_called_once_with("applet://strict")

    def test_find_by_desktop_id_and_unpin_applet_route(self, monkeypatch):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        item = model.find_by_desktop_id("a.desktop")
        # Then
        assert item is not None

        # Given
        remove = MagicMock()
        monkeypatch.setattr(model, "remove_applet", remove)
        # When
        model.unpin_item("applet://session")
        # Then
        remove.assert_called_once_with(desktop_id="applet://session")


class TestLauncherEntryState:
    def test_apply_launcher_entry_updates_existing_item(self):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())

        applied = model.apply_launcher_entry(
            state=LauncherEntryState(
                sender_name=":1.7",
                desktop_id="a.desktop",
                badge_count=4,
                badge_visible=True,
                progress=0.6,
                progress_visible=True,
                urgent=True,
            ),
            create_transient=False,
        )

        item = model.visible_items()[0]
        assert applied is True
        assert item.badge_count == 4
        assert item.badge_visible is True
        assert item.progress == 0.6
        assert item.progress_visible is True
        assert item.launcher_entry_urgent is True
        assert item.is_urgent is True

    def test_hidden_badge_retains_count_on_existing_item(self):
        config = _make_config(["a.desktop"])
        config.show_launcher_badges = False
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())

        model.apply_launcher_entry(
            state=LauncherEntryState(
                sender_name=":1.7",
                desktop_id="a.desktop",
                badge_count=4,
                badge_visible=True,
            ),
            create_transient=False,
        )

        item = model.visible_items()[0]
        assert item.badge_count == 4
        assert item.badge_visible is False

    def test_hidden_progress_retains_value_on_existing_item(self):
        config = _make_config(["a.desktop"])
        config.show_launcher_progress = False
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())

        model.apply_launcher_entry(
            state=LauncherEntryState(
                sender_name=":1.7",
                desktop_id="a.desktop",
                progress=0.6,
                progress_visible=True,
            ),
            create_transient=False,
        )

        item = model.visible_items()[0]
        assert item.progress == 0.6
        assert item.progress_visible is False

    def test_hidden_overlay_does_not_create_launcher_only_transient(self):
        config = _make_config([])
        config.show_launcher_badges = False
        config.show_launcher_progress = False
        dependencies = _make_dependencies("mail.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.9",
            desktop_id="mail.desktop",
            badge_count=7,
            badge_visible=True,
            progress=0.5,
            progress_visible=True,
        )

        applied = model.apply_launcher_entry(
            state=state,
            create_transient=True,
        )

        assert applied is False
        assert model.visible_items() == []

        config.show_launcher_badges = True
        model.refresh_launcher_overlay_visibility()

        items = model.visible_items()
        assert len(items) == 1
        assert items[0].desktop_id == "mail.desktop"
        assert items[0].badge_count == 7
        assert items[0].badge_visible is True
        assert items[0].progress == 0.5
        assert items[0].progress_visible is False

    def test_zero_count_badge_does_not_create_launcher_only_transient(self):
        config = _make_config([])
        dependencies = _make_dependencies("mail.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.9",
            desktop_id="mail.desktop",
            badge_count=0,
            badge_visible=True,
        )

        applied = model.apply_launcher_entry(
            state=state,
            create_transient=True,
        )

        assert applied is False
        assert model.visible_items() == []

    def test_refresh_hides_transient_and_reenabling_restores_cached_state(self):
        config = _make_config([])
        dependencies = _make_dependencies("mail.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.9",
            desktop_id="mail.desktop",
            badge_count=7,
            badge_visible=True,
        )
        model.apply_launcher_entry(
            state=state,
            create_transient=True,
        )

        config.show_launcher_badges = False
        model.refresh_launcher_overlay_visibility()

        assert model.visible_items() == []

        config.show_launcher_badges = True
        model.refresh_launcher_overlay_visibility()

        items = model.visible_items()
        assert len(items) == 1
        assert items[0].desktop_id == "mail.desktop"
        assert items[0].badge_count == 7
        assert items[0].badge_visible is True

    def test_refresh_keeps_urgent_transient_when_visual_overlays_are_hidden(self):
        config = _make_config([])
        dependencies = _make_dependencies("mail.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.9",
            desktop_id="mail.desktop",
            badge_count=7,
            badge_visible=True,
            urgent=True,
        )
        model.apply_launcher_entry(
            state=state,
            create_transient=True,
        )

        config.show_launcher_badges = False
        config.show_launcher_progress = False
        model.refresh_launcher_overlay_visibility()

        items = model.visible_items()
        assert len(items) == 1
        assert items[0].badge_visible is False
        assert items[0].launcher_entry_urgent is True
        assert items[0].is_urgent is True

    def test_refresh_preserves_latest_sender_urgency(self):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        urgent_state = LauncherEntryState(
            sender_name=":1.7",
            desktop_id="a.desktop",
            urgent=True,
        )
        badge_state = LauncherEntryState(
            sender_name=":1.8",
            desktop_id="a.desktop",
            badge_count=4,
            badge_visible=True,
        )
        model.apply_launcher_entry(
            state=urgent_state,
            create_transient=False,
        )
        model.apply_launcher_entry(
            state=badge_state,
            create_transient=False,
        )
        model.apply_launcher_entry(
            state=urgent_state,
            create_transient=False,
        )
        assert model.visible_items()[0].launcher_entry_urgent is True

        config.show_launcher_badges = False
        model.refresh_launcher_overlay_visibility()

        item = model.visible_items()[0]
        assert item.badge_visible is False
        assert item.launcher_entry_urgent is True
        assert item.is_urgent is True

    def test_launcher_entry_urgent_survives_running_rescan(self):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.apply_launcher_entry(
            state=LauncherEntryState(
                sender_name=":1.7",
                desktop_id="a.desktop",
                urgent=True,
            ),
            create_transient=False,
        )

        model.update_running({"a.desktop": _running(urgent=False)})

        item = model.visible_items()[0]
        assert item.window_urgent is False
        assert item.launcher_entry_urgent is True
        assert item.is_urgent is True

    def test_apply_launcher_entry_creates_transient_after_retry_phase(self):
        config = _make_config([])
        dependencies = _make_dependencies("mail.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.9",
            desktop_id="mail.desktop",
            badge_count=7,
            badge_visible=True,
        )

        first = model.apply_launcher_entry(
            state=state,
            create_transient=False,
        )
        second = model.apply_launcher_entry(
            state=state,
            create_transient=True,
        )

        assert first is False
        assert second is True
        items = model.visible_items()
        assert len(items) == 1
        assert items[0].desktop_id == "mail.desktop"
        assert items[0].is_pinned is False
        assert items[0].is_running is False
        assert items[0].badge_count == 7

    def test_apply_launcher_entry_creates_urgent_only_transient(self):
        config = _make_config([])
        dependencies = _make_dependencies("mail.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.9",
            desktop_id="mail.desktop",
            urgent=True,
        )

        applied = model.apply_launcher_entry(
            state=state,
            create_transient=True,
        )

        assert applied is True
        items = model.visible_items()
        assert len(items) == 1
        assert items[0].desktop_id == "mail.desktop"
        assert items[0].is_running is False
        assert items[0].is_urgent is True
        assert items[0].launcher_entry_urgent is True

    def test_remove_launcher_entry_drops_launcher_only_transient(self):
        config = _make_config([])
        dependencies = _make_dependencies("mail.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.9",
            desktop_id="mail.desktop",
            badge_count=7,
            badge_visible=True,
        )
        model.apply_launcher_entry(
            state=state,
            create_transient=True,
        )

        model.remove_launcher_entry(sender_name=":1.9")

        assert model.visible_items() == []

    def test_update_running_preserves_launcher_only_transient(self):
        config = _make_config([])
        dependencies = _make_dependencies("mail.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.9",
            desktop_id="mail.desktop",
            badge_count=3,
            badge_visible=True,
        )
        model.apply_launcher_entry(
            state=state,
            create_transient=True,
        )

        model.update_running({})

        items = model.visible_items()
        assert len(items) == 1
        assert items[0].desktop_id == "mail.desktop"
        assert items[0].badge_count == 3
        assert items[0].is_running is False

    def test_update_running_preserves_urgent_only_launcher_transient(self):
        config = _make_config([])
        dependencies = _make_dependencies("mail.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.9",
            desktop_id="mail.desktop",
            urgent=True,
        )
        model.apply_launcher_entry(
            state=state,
            create_transient=True,
        )

        model.update_running({})

        items = model.visible_items()
        assert len(items) == 1
        assert items[0].desktop_id == "mail.desktop"
        assert items[0].is_running is False
        assert items[0].is_urgent is True

    def test_unpin_with_launcher_overlay_becomes_transient(self):
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        state = LauncherEntryState(
            sender_name=":1.7",
            desktop_id="a.desktop",
            badge_count=2,
            badge_visible=True,
        )
        model.apply_launcher_entry(
            state=state,
            create_transient=False,
        )

        model.unpin_item("a.desktop")

        items = model.visible_items()
        assert len(items) == 1
        assert items[0].desktop_id == "a.desktop"
        assert items[0].is_pinned is False
        assert items[0].badge_count == 2


class TestStatusNotifierOverlayState:
    def test_invisible_launcher_count_does_not_override_visible_notifier(self):
        model = _make_model(
            _make_config(["a.desktop"]), _make_dependencies("a.desktop")
        )
        model.apply_status_notifier_overlay(
            source_id="tray", desktop_id="a.desktop", badge_count=2
        )
        model.apply_launcher_entry(
            state=LauncherEntryState(
                sender_name=":1.7",
                desktop_id="a.desktop",
                badge_count=99,
                badge_visible=False,
            ),
            create_transient=False,
        )

        item = model.visible_items()[0]
        assert item.badge_visible
        assert item.badge_count == 2
        assert item.launcher_entry_badge_count == 99

    def test_applies_badge_and_urgency_to_pinned_item(self, monkeypatch):
        config = _make_config(["slack.desktop"])
        dependencies = _make_dependencies("slack.desktop")
        model = _make_model(config, dependencies, AppletServices())
        monkeypatch.setattr(
            "docking.platform.model.GLib.get_monotonic_time",
            lambda: 100,
        )

        applied = model.apply_status_notifier_overlay(
            source_id=":1.20/StatusNotifierItem",
            desktop_id="slack.desktop",
            badge_count=3,
        )

        item = model.visible_items()[0]
        assert applied is True
        assert item.badge_count == 3
        assert item.badge_visible is True
        assert item.status_notifier_badge_count == 3
        assert item.status_notifier_urgent is True
        assert item.is_urgent is True
        assert item.last_urgent == 100

    def test_count_increase_retriggers_urgent_timestamp(self, monkeypatch):
        config = _make_config(["slack.desktop"])
        dependencies = _make_dependencies("slack.desktop")
        model = _make_model(config, dependencies, AppletServices())
        timestamps = iter((100, 200))
        monkeypatch.setattr(
            "docking.platform.model.GLib.get_monotonic_time",
            lambda: next(timestamps),
        )

        model.apply_status_notifier_overlay(
            source_id="slack-item",
            desktop_id="slack.desktop",
            badge_count=1,
        )
        item = model.visible_items()[0]
        assert item.last_urgent == 100

        model.apply_status_notifier_overlay(
            source_id="slack-item",
            desktop_id="slack.desktop",
            badge_count=1,
        )
        assert item.last_urgent == 100

        model.apply_status_notifier_overlay(
            source_id="slack-item",
            desktop_id="slack.desktop",
            badge_count=2,
        )
        assert item.last_urgent == 200

    def test_zero_count_clears_badge_and_status_notifier_urgency(self):
        config = _make_config(["slack.desktop"])
        dependencies = _make_dependencies("slack.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.apply_status_notifier_overlay(
            source_id="slack-item",
            desktop_id="slack.desktop",
            badge_count=2,
        )

        model.apply_status_notifier_overlay(
            source_id="slack-item",
            desktop_id="slack.desktop",
            badge_count=0,
        )

        item = model.visible_items()[0]
        assert item.badge_count == 0
        assert item.badge_visible is False
        assert item.status_notifier_urgent is False
        assert item.is_urgent is False

    def test_unity_and_status_notifier_badges_do_not_overwrite_each_other(self):
        config = _make_config(["slack.desktop"])
        dependencies = _make_dependencies("slack.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.apply_status_notifier_overlay(
            source_id="slack-item",
            desktop_id="slack.desktop",
            badge_count=5,
        )
        model.apply_launcher_entry(
            state=LauncherEntryState(
                sender_name=":1.7",
                desktop_id="slack.desktop",
                badge_count=2,
                badge_visible=True,
            ),
            create_transient=False,
        )

        item = model.visible_items()[0]
        assert item.launcher_entry_badge_count == 2
        assert item.status_notifier_badge_count == 5
        assert item.badge_count == 5

        model.remove_launcher_entry(sender_name=":1.7")
        assert item.badge_count == 5
        assert item.badge_visible is True

        model.remove_status_notifier_overlay(source_id="slack-item")
        assert item.badge_count == 0
        assert item.badge_visible is False

    def test_multiple_tray_sources_use_highest_count_and_fall_back(self):
        config = _make_config(["slack.desktop"])
        dependencies = _make_dependencies("slack.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.apply_status_notifier_overlay(
            source_id="slack-one",
            desktop_id="slack.desktop",
            badge_count=2,
        )
        model.apply_status_notifier_overlay(
            source_id="slack-two",
            desktop_id="slack.desktop",
            badge_count=7,
        )

        item = model.visible_items()[0]
        assert item.badge_count == 7

        assert model.remove_status_notifier_overlay(source_id="slack-two")
        assert item.badge_count == 2
        assert item.is_urgent is True

        assert model.remove_status_notifier_overlay(source_id="slack-one")
        assert item.badge_count == 0
        assert item.is_urgent is False

    def test_badge_preference_hides_but_retains_status_notifier_count(self):
        config = _make_config(["slack.desktop"])
        config.show_launcher_badges = False
        dependencies = _make_dependencies("slack.desktop")
        model = _make_model(config, dependencies, AppletServices())

        model.apply_status_notifier_overlay(
            source_id="slack-item",
            desktop_id="slack.desktop",
            badge_count=4,
        )

        item = model.visible_items()[0]
        assert item.badge_count == 4
        assert item.badge_visible is False
        assert item.status_notifier_urgent is True


class TestDockItemAnimationFields:
    def test_default_timestamps_zero(self):
        # Given / When
        item = DockItem(desktop_id="test.desktop")
        # Then
        assert item.last_clicked == 0
        assert item.last_launched == 0
        assert item.last_urgent == 0
        assert item.is_urgent is False

    def test_urgent_state_tracked(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # When
        model.update_running({"a.desktop": _running(urgent=True)})
        # Then
        item = model.visible_items()[0]
        assert item.is_urgent is True
        assert item.last_urgent != 0  # timestamp was set

    def test_urgent_timestamp_set_only_on_transition(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # When
        model.update_running({"a.desktop": _running(urgent=True)})
        first_ts = model.visible_items()[0].last_urgent
        # When
        model.update_running({"a.desktop": _running(urgent=True)})
        second_ts = model.visible_items()[0].last_urgent
        # Then
        assert second_ts is first_ts

    def test_urgent_clears(self):
        # Given
        config = _make_config(["a.desktop"])
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"a.desktop": _running(urgent=True)})
        # When
        model.update_running({"a.desktop": _running(urgent=False)})
        # Then
        assert model.visible_items()[0].is_urgent is False

    def test_click_and_launch_timestamps_independent(self):
        # Given
        item = DockItem(desktop_id="test.desktop")
        # When
        item.last_clicked = 12345
        # Then
        assert item.last_launched == 0
        # When
        item.last_launched = 67890
        # Then
        assert item.last_clicked == 12345


class TestRecentAppsIntegration:
    """Integration tests for the recent apps section of DockModel."""

    def test_recent_apps_disabled_no_section_appears(self):
        config = _make_config(["a.desktop"], show_recent_apps=False)
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # No recent apps in visible items
        items = model.visible_items()
        assert all(not item.is_recent for item in items)

    def test_recent_apps_enabled_empty_by_default(self):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # Only pinned items, no recent section because no apps closed
        items = model.visible_items()
        assert all(not item.is_recent for item in items)

    def test_app_closed_appears_in_recent(self):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # App b is running
        model.update_running({"b.desktop": _running()})
        items_before = model.visible_items()
        b_before = next(i for i in items_before if i.desktop_id == "b.desktop")
        assert b_before.is_running
        assert not b_before.is_recent
        # App b closes
        model.update_running({})
        items_after = model.visible_items()
        # b.desktop should now be marked as recent
        b_items = [
            i for i in items_after if i.desktop_id == "b.desktop" and i.is_recent
        ]
        assert len(b_items) >= 1
        assert b_items[0].last_closed > 0

    def test_simultaneous_closes_are_saved_one_at_a_time(self):
        config = _make_config([], show_recent_apps=True)
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        saved_orders: list[list[str]] = []
        config.save.side_effect = lambda: saved_orders.append(
            [entry["desktop_id"] for entry in config.recent_apps]
        )
        listener = MagicMock()
        model.add_change_listener(listener)

        model.update_running(
            {
                "a.desktop": _running(),
                "b.desktop": _running(),
            }
        )
        config.save.assert_not_called()
        listener.reset_mock()

        model.update_running({})

        assert config.save.call_count == 2
        listener.assert_called_once_with()
        assert [len(order) for order in saved_orders] == [1, 2]
        assert set(saved_orders[-1]) == {"a.desktop", "b.desktop"}
        assert saved_orders[-1][1:] == saved_orders[0]
        assert [
            item.desktop_id for item in model.visible_items() if item.is_recent
        ] == saved_orders[-1]

    def test_close_saves_before_applying_the_maximum(self):
        config = _make_config([], show_recent_apps=True)
        config.recent_apps_max = 1
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"a.desktop": _running()})
        model.update_running({})
        model.update_running({"b.desktop": _running()})
        config.save.reset_mock()
        saved_orders: list[list[str]] = []
        config.save.side_effect = lambda: saved_orders.append(
            [entry["desktop_id"] for entry in config.recent_apps]
        )

        model.update_running({})

        assert saved_orders == [["b.desktop", "a.desktop"]]
        assert [
            item.desktop_id for item in model.visible_items() if item.is_recent
        ] == ["b.desktop"]
        assert [entry["desktop_id"] for entry in config.recent_apps] == saved_orders[-1]

    def test_recent_app_not_duplicated_when_pinned(self):
        config = _make_config(["firefox.desktop"], show_recent_apps=True)
        dependencies = _make_dependencies("firefox.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"firefox.desktop": _running()})
        model.update_running({})
        items = model.visible_items()
        # Firefox is pinned, should not appear as recent
        recent_ids = [i.desktop_id for i in items if i.is_recent]
        assert "firefox.desktop" not in recent_ids

    def test_pin_recent_item_moves_it_to_pinned(self):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"b.desktop": _running()})
        model.update_running({})
        # b.desktop should be in recent
        items_before = model.visible_items()
        recent_before = [i for i in items_before if i.is_recent]
        assert any(i.desktop_id == "b.desktop" for i in recent_before)
        # Pin it
        model.pin_item("b.desktop")
        # Should now be pinned
        items = model.visible_items()
        pinned_ids = [i.desktop_id for i in items if i.is_pinned]
        assert "b.desktop" in pinned_ids

    def test_explicit_pin_removes_recent_before_saving_pinned_order(self):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"b.desktop": _running()})
        model.update_running({})
        recent_item = model.find_by_desktop_id("b.desktop")
        assert recent_item is not None
        listener = MagicMock()
        model.add_change_listener(listener)
        config.save.reset_mock()
        saved_recent_ids: list[list[str]] = []
        config.save.side_effect = lambda: saved_recent_ids.append(
            [entry["desktop_id"] for entry in config.recent_apps]
        )

        model.pin_item("b.desktop")

        assert saved_recent_ids == [[]]
        listener.assert_called_once_with()
        assert model._recent_apps == []
        assert [entry.target for entry in config.pinned] == [
            "a.desktop",
            "b.desktop",
        ]
        matching = [
            item for item in model.visible_items() if item.desktop_id == "b.desktop"
        ]
        assert matching == [recent_item]
        assert recent_item.is_pinned is True

    def test_unpin_inserts_at_front_and_saves_recent_before_pinned_order(self):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        config.recent_apps = [{"desktop_id": "b.desktop", "last_closed": 9_999_999_999}]
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        unpinned_item = model.find_by_desktop_id("a.desktop")
        assert unpinned_item is not None
        saved_states: list[tuple[list[str], list[str]]] = []
        config.save.side_effect = lambda: saved_states.append(
            (
                [entry["desktop_id"] for entry in config.recent_apps],
                [entry.target for entry in config.pinned],
            )
        )

        model.unpin_item("a.desktop")

        assert saved_states == [
            (["a.desktop", "b.desktop"], ["a.desktop"]),
            (["a.desktop", "b.desktop"], []),
        ]
        assert [
            item.desktop_id for item in model.visible_items() if item.is_recent
        ] == ["a.desktop", "b.desktop"]
        assert model.find_by_desktop_id("a.desktop") is unpinned_item
        assert unpinned_item.last_closed == float(config.recent_apps[0]["last_closed"])
        assert unpinned_item.last_closed > 0
        assert model.pinned_items == []

    def test_recent_app_max_limit(self):
        config = _make_config(["pinned.desktop"], show_recent_apps=True)
        config.recent_apps_max = 2
        dependencies = _make_dependencies(
            "pinned.desktop", "a.desktop", "b.desktop", "c.desktop"
        )
        model = _make_model(config, dependencies, AppletServices())
        # Close three apps
        for did in ["a.desktop", "b.desktop", "c.desktop"]:
            model.update_running({did: _running()})
        model.update_running({})
        recent = [i for i in model.visible_items() if i.is_recent]
        assert len(recent) <= 2

    def test_recent_app_running_not_in_recent_section(self):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # b closes
        model.update_running({"b.desktop": _running()})
        model.update_running({})
        # b should be recent
        assert any(
            i.desktop_id == "b.desktop" and i.is_recent for i in model.visible_items()
        )
        # b starts again
        model.update_running({"b.desktop": _running()})
        # b should now be transient (running but not pinned)
        items = model.visible_items()
        b_item = next(i for i in items if i.desktop_id == "b.desktop")
        assert not b_item.is_recent
        assert b_item.is_running

    def test_running_recent_removal_updates_config_without_saving(self):
        config = _make_config([], show_recent_apps=True)
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())
        model.update_running({"a.desktop": _running()})
        model.update_running({})
        assert [entry["desktop_id"] for entry in config.recent_apps] == ["a.desktop"]
        config.save.reset_mock()

        model.update_running({"a.desktop": _running()})

        assert config.recent_apps == []
        assert all(item.is_recent is False for item in model.visible_items())
        config.save.assert_not_called()

    def test_running_state_is_remembered_while_recent_apps_are_disabled(self):
        config = _make_config([], show_recent_apps=False)
        dependencies = _make_dependencies("a.desktop")
        model = _make_model(config, dependencies, AppletServices())

        model.update_running({"a.desktop": _running()})
        config.show_recent_apps = True
        model.update_running({})

        recent = [item for item in model.visible_items() if item.is_recent]
        assert [item.desktop_id for item in recent] == ["a.desktop"]
        config.save.assert_called_once()

    def test_rebuild_recent_apps_public_method(self):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        config.recent_apps = [{"desktop_id": "b.desktop", "last_closed": 9999999999}]
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        listener = MagicMock()
        model.add_change_listener(listener)
        # Clear via rebuild
        config.show_recent_apps = False
        model.rebuild_recent_apps()
        assert all(not i.is_recent for i in model.visible_items())
        listener.assert_called_once_with()
        # Re-enable
        listener.reset_mock()
        config.show_recent_apps = True
        config.recent_apps = [{"desktop_id": "b.desktop", "last_closed": 9999999999}]
        model.rebuild_recent_apps()
        recent = [i for i in model.visible_items() if i.is_recent]
        listener.assert_called_once_with()
        # b.desktop should be in recent (from config list)
        assert any(i.desktop_id == "b.desktop" for i in recent)

    def test_find_by_desktop_id_searches_recent(self):
        config = _make_config(["a.desktop"], show_recent_apps=True)
        config.recent_apps = [{"desktop_id": "b.desktop", "last_closed": 9999999999}]
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # Find recent item
        item = model.find_by_desktop_id("b.desktop")
        assert item is not None
        assert item.is_recent

    def test_recent_app_retention_days_pruning(self):
        import time

        config = _make_config(["a.desktop"], show_recent_apps=True)
        config.recent_apps_retention_days = 1
        config.recent_apps_max = 10
        dependencies = _make_dependencies("a.desktop", "old.desktop", "new.desktop")
        model = _make_model(config, dependencies, AppletServices())
        # Close an app with old timestamp
        model.update_running({"old.desktop": _running()})
        model.update_running({})
        # Manually set the last_closed to be old
        for item in model.visible_items():
            if item.desktop_id == "old.desktop" and item.is_recent:
                item.last_closed = time.time() - (2 * 86400)  # 2 days ago
        # Now close a new app
        model.update_running({"new.desktop": _running()})
        model.update_running({})
        recent = [i for i in model.visible_items() if i.is_recent]
        # old.desktop should be pruned (older than 1 day), new.desktop should remain
        recent_ids = [i.desktop_id for i in recent]
        assert "new.desktop" in recent_ids

    def test_reorder_recent_auto_pins_without_duplicate_recent_placement(self):
        config = _drag_config(["a.desktop"], show_recent_apps=True)
        config.recent_apps = [{"desktop_id": "b.desktop", "last_closed": 9_999_999_999}]
        dependencies = _make_dependencies("a.desktop", "b.desktop")
        model = _make_model(config, dependencies, AppletServices())
        recent_item = model.find_by_desktop_id("b.desktop")
        assert recent_item is not None

        model.preview_drag_reorder(1, 0)
        assert model.finish_drag_reorder(commit=True)

        items = model.visible_items()
        assert [item.desktop_id for item in items] == ["b.desktop", "a.desktop"]
        assert items[0] is recent_item
        assert recent_item.is_pinned is True
        assert recent_item.is_recent is False
        assert [entry.target for entry in config.pinned] == [
            "b.desktop",
            "a.desktop",
        ]
        assert config.recent_apps == []
        config.save_replacement.assert_called_once()
