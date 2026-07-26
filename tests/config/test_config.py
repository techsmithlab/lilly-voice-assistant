"""Unit tests for config/config.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from config.config import (
    AIProvider,
    ConfigManager,
    ConfigurationError,
    SecureKeyVault,
    Settings,
    get_settings,
    get_vault,
)


class TestSettingsDefaults:
    def test_loads_with_no_environment_configured(self) -> None:
        settings = Settings()
        assert settings.app.name == "Lilly AI"
        assert settings.brain.default_provider == AIProvider.OLLAMA

    def test_yaml_defaults_are_applied(self) -> None:
        # config/settings.yaml sets speech.wake_word.keyword to "hey lilly"
        settings = Settings()
        assert settings.speech.wake_word.keyword == "hey lilly"
        assert settings.vision.object_detection_model == "yolov8n.pt"

    def test_runtime_directories_are_created(self) -> None:
        settings = Settings()
        assert settings.memory.sqlite_path.parent.exists()
        assert settings.memory.vector_store_path.exists()
        assert settings.plugins.directory.exists()


class TestSpeechLanguageSupport:
    def test_default_supported_languages_are_english_and_tamil(self) -> None:
        settings = Settings()
        assert settings.speech.supported_languages == ["en", "ta"]
        assert settings.speech.default_language == "en"

    def test_every_supported_language_has_a_tts_voice(self) -> None:
        settings = Settings()
        for lang in settings.speech.supported_languages:
            assert lang in settings.speech.tts.voices_by_language
            assert settings.speech.tts.voices_by_language[lang]

    def test_tamil_voice_is_configured(self) -> None:
        settings = Settings()
        assert settings.speech.tts.voices_by_language["ta"] == "ta_IN-Valluvar-medium"

    def test_default_language_must_be_in_supported_languages(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("LILLY_SPEECH__DEFAULT_LANGUAGE", "fr")
        with pytest.raises(Exception):  # pydantic.ValidationError
            Settings()

    def test_stt_language_must_be_in_supported_languages(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("LILLY_SPEECH__STT__LANGUAGE", "de")
        with pytest.raises(Exception):  # pydantic.ValidationError
            Settings()

    def test_stt_language_can_be_switched_to_tamil(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("LILLY_SPEECH__STT__LANGUAGE", "ta")
        settings = Settings()
        assert settings.speech.stt.language == "ta"


class TestSettingsEnvironmentOverrides:
    def test_env_var_overrides_yaml_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LILLY_BRAIN__DEFAULT_PROVIDER", "openai")
        settings = Settings()
        assert settings.brain.default_provider == AIProvider.OPENAI

    def test_nested_env_var_overrides_wake_word_keyword(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("LILLY_SPEECH__WAKE_WORD__KEYWORD", "hey computer")
        settings = Settings()
        assert settings.speech.wake_word.keyword == "hey computer"

    def test_invalid_sensitivity_is_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LILLY_SPEECH__WAKE_WORD__SENSITIVITY", "5.0")
        with pytest.raises(Exception):  # pydantic.ValidationError
            Settings()


class TestConfigManagerSingleton:
    def test_get_settings_returns_same_instance(self, reset_config_singleton: None) -> None:
        first = get_settings()
        second = get_settings()
        assert first is second

    def test_reload_produces_fresh_settings_reflecting_env_change(
        self, reset_config_singleton: None, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from config.config import reload_settings

        original = get_settings()
        assert original.brain.default_provider == AIProvider.OLLAMA

        monkeypatch.setenv("LILLY_BRAIN__DEFAULT_PROVIDER", "claude")
        updated = reload_settings()
        assert updated.brain.default_provider == AIProvider.CLAUDE

    def test_singleton_is_shared_across_manager_instances(
        self, reset_config_singleton: None
    ) -> None:
        assert ConfigManager() is ConfigManager()


class TestSecureKeyVault:
    def test_encrypt_decrypt_round_trip(self, tmp_path: Path) -> None:
        settings = Settings()
        vault = SecureKeyVault(settings, key_path=tmp_path / "master.key")
        token = vault.encrypt("sk-super-secret-value")
        assert token != "sk-super-secret-value"
        assert vault.decrypt(token) == "sk-super-secret-value"

    def test_master_key_file_is_created_with_restrictive_permissions(
        self, tmp_path: Path
    ) -> None:
        settings = Settings()
        key_path = tmp_path / "master.key"
        SecureKeyVault(settings, key_path=key_path)
        assert key_path.exists()
        assert oct(key_path.stat().st_mode)[-3:] == "600"

    def test_decrypt_invalid_token_raises_configuration_error(self, tmp_path: Path) -> None:
        settings = Settings()
        vault = SecureKeyVault(settings, key_path=tmp_path / "master.key")
        with pytest.raises(ConfigurationError):
            vault.decrypt("not-a-real-token")

    def test_encrypt_empty_string_raises_value_error(self, tmp_path: Path) -> None:
        settings = Settings()
        vault = SecureKeyVault(settings, key_path=tmp_path / "master.key")
        with pytest.raises(ValueError):
            vault.encrypt("")

    def test_get_provider_key_returns_none_for_local_providers(self, tmp_path: Path) -> None:
        settings = Settings()
        vault = SecureKeyVault(settings, key_path=tmp_path / "master.key")
        assert vault.get_provider_key(AIProvider.OLLAMA, settings) is None
        assert vault.get_provider_key(AIProvider.LM_STUDIO, settings) is None

    def test_get_provider_key_returns_configured_key(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("LILLY_BRAIN__OPENAI_API_KEY", "sk-test-123")
        settings = Settings()
        vault = SecureKeyVault(settings, key_path=tmp_path / "master.key")
        assert vault.get_provider_key(AIProvider.OPENAI, settings) == "sk-test-123"


class TestGetVault:
    def test_get_vault_returns_singleton(self, reset_config_singleton: None) -> None:
        assert get_vault() is get_vault()
