"""Unit tests for config/constants.py."""

from __future__ import annotations

from pathlib import Path

from config import constants


class TestFilesystemLayout:
    def test_base_dir_is_project_root(self) -> None:
        assert constants.BASE_DIR == Path(__file__).resolve().parents[2]

    def test_runtime_directories_exist(self) -> None:
        for path in (
            constants.LOGS_DIR,
            constants.DATA_DIR,
            constants.CACHE_DIR,
            constants.MODELS_DIR,
        ):
            assert path.exists()
            assert path.is_dir()

    def test_derived_paths_are_children_of_base_dir(self) -> None:
        for path in (
            constants.CONFIG_DIR,
            constants.CORE_DIR,
            constants.ASSETS_DIR,
            constants.PLUGINS_DIR,
        ):
            assert constants.BASE_DIR in path.parents


class TestEnumerations:
    def test_ai_provider_values(self) -> None:
        assert constants.AIProvider.OLLAMA.value == "ollama"
        assert constants.AIProvider.CLAUDE.value == "claude"
        assert len(constants.AIProvider) == 6

    def test_permission_level_ordering(self) -> None:
        assert constants.PermissionLevel.NONE < constants.PermissionLevel.READ_ONLY
        assert constants.PermissionLevel.STANDARD < constants.PermissionLevel.ADMIN
        assert constants.PermissionLevel.ADMIN == 4

    def test_task_priority_is_int_enum(self) -> None:
        assert constants.TaskPriority.CRITICAL > constants.TaskPriority.LOW
        assert isinstance(constants.TaskPriority.HIGH.value, int)

    def test_event_type_is_unique(self) -> None:
        values = [member.value for member in constants.EventType]
        assert len(values) == len(set(values))


class TestMetadata:
    def test_app_metadata_is_non_empty(self) -> None:
        assert constants.APP_NAME
        assert constants.APP_VERSION
        assert constants.APP_SLUG.islower()

    def test_supported_python_version_matches_target(self) -> None:
        assert constants.SUPPORTED_PYTHON_VERSION == (3, 12)
