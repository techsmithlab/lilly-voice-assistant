"""Layered application configuration for Lilly AI.

Configuration is resolved from four sources, highest precedence first:

1. Explicit keyword arguments passed to ``Settings(...)`` (used by tests).
2. Environment variables prefixed with ``LILLY_`` (nested sections use a
   ``__`` delimiter, e.g. ``LILLY_BRAIN__DEFAULT_PROVIDER``).
3. A local ``.env`` file at the project root (never committed to VCS).
4. ``config/settings.yaml``, which holds the non-secret defaults and is
   safe to commit.

Access is mediated through the module-level ``get_settings()`` /
``get_vault()`` functions, which are backed by ``ConfigManager``, a
thread-safe Singleton (Design Rules: "Use Singleton Pattern only where
appropriate" - a single, consistent view of configuration for the entire
process is the textbook appropriate case).

Secrets that need to be persisted outside of environment variables (for
example, a key a user pastes into the GUI at runtime) are encrypted at rest
via ``SecureKeyVault``, which wraps the ``cryptography`` Fernet cipher.
"""

from __future__ import annotations

import logging
import os
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any, ClassVar

import yaml
from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

from .constants import (
    APP_NAME,
    APP_VERSION,
    CACHE_DIR,
    DATA_DIR,
    ENV_FILE_PATH,
    LOGS_DIR,
    MASTER_KEY_FILE_PATH,
    MODELS_DIR,
    PLUGINS_DIR,
    SETTINGS_YAML_PATH,
    AIProvider,
    Environment,
    PermissionLevel,
)

logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """Raised when configuration cannot be loaded, parsed, or validated.

    Kept local to this module for now to avoid a forward dependency on
    ``utils.exceptions`` (not yet implemented). When that module lands, it
    may re-export or subclass this exception, but this name and import
    path (``config.config.ConfigurationError``) will continue to work
    unchanged, per the project's "never change previous APIs without
    explanation" rule.
    """


# =============================================================================
# Nested settings models
# =============================================================================
class AppSettings(BaseModel):
    """Top-level application identity and runtime mode."""

    name: str = APP_NAME
    version: str = APP_VERSION
    environment: Environment = Environment.DEVELOPMENT
    debug: bool = False
    timezone: str = "UTC"


class WakeWordSettings(BaseModel):
    """Always-on wake word detection tuning."""

    enabled: bool = True
    keyword: str = "hey lilly"
    sensitivity: float = Field(0.6, ge=0.0, le=1.0)
    model_path: Path | None = None


class SpeechToTextSettings(BaseModel):
    """Speech-to-text engine configuration.

    ``language`` is the primary/preferred language passed to the STT engine
    as a hint. faster-whisper (the default engine) natively supports Tamil
    (``ta``) alongside English (``en``) and ~95 other languages, so no
    additional model is required for either language - only ``model_size``
    affects accuracy/speed, not which languages are available.
    """

    engine: str = "faster-whisper"
    model_size: str = "small"
    language: str = "en"
    auto_detect_language: bool = True
    device: str = "cpu"
    compute_type: str = "int8"


class TextToSpeechSettings(BaseModel):
    """Text-to-speech engine configuration.

    Piper (the default engine) requires a separate voice model per
    language. ``voice`` is the fallback/default voice; ``voices_by_language``
    maps a language code to the Piper voice model to use for that language
    so the TTS engine can switch models when the conversation language
    changes. The Tamil voice below (``ta_IN-Valluvar-medium``) is a
    community-trained Piper model (not in Piper's official voice list as of
    this writing) and must be downloaded separately - see
    https://huggingface.co/datasets/Jeyaram-K/piper-tamil-voice - and placed
    in ``models/``.
    """

    engine: str = "piper"
    voice: str = "en_US-lessac-medium"
    voices_by_language: dict[str, str] = Field(
        default_factory=lambda: {
            "en": "en_US-lessac-medium",
            "ta": "ta_IN-Valluvar-medium",
        }
    )
    speaking_rate: float = Field(1.0, gt=0.0, le=3.0)
    streaming: bool = True
    interruptible: bool = True


class SpeechSettings(BaseModel):
    """Everything related to audio capture, wake word, STT, and TTS.

    ``supported_languages`` is the set of languages Lilly will accept speech
    in and respond in. ``default_language`` must be one of them and is used
    whenever a language cannot be auto-detected from the user's speech.
    """

    wake_word: WakeWordSettings = Field(default_factory=WakeWordSettings)
    stt: SpeechToTextSettings = Field(default_factory=SpeechToTextSettings)
    tts: TextToSpeechSettings = Field(default_factory=TextToSpeechSettings)
    supported_languages: list[str] = Field(default_factory=lambda: ["en", "ta"])
    default_language: str = "en"
    input_device_index: int | None = None
    output_device_index: int | None = None
    sample_rate: int = 16000
    channels: int = Field(1, ge=1, le=2)
    vad_aggressiveness: int = Field(2, ge=0, le=3)

    @model_validator(mode="after")
    def _validate_language_configuration(self) -> "SpeechSettings":
        if not self.supported_languages:
            raise ValueError("speech.supported_languages must contain at least one language.")

        if self.default_language not in self.supported_languages:
            raise ValueError(
                f"speech.default_language '{self.default_language}' must be one of "
                f"speech.supported_languages {self.supported_languages}."
            )

        if self.stt.language not in self.supported_languages:
            raise ValueError(
                f"speech.stt.language '{self.stt.language}' must be one of "
                f"speech.supported_languages {self.supported_languages}."
            )

        missing_voices = [
            lang for lang in self.supported_languages if lang not in self.tts.voices_by_language
        ]
        if missing_voices:
            raise ValueError(
                f"speech.tts.voices_by_language is missing an entry for: {missing_voices}. "
                "Every supported language needs a corresponding TTS voice."
            )

        return self


class BrainSettings(BaseModel):
    """LLM provider selection, credentials, and generation parameters.

    Credential fields hold raw values sourced from the environment / .env
    file. They are intentionally flat (not a nested sub-model) so that the
    ``LILLY_BRAIN__OPENAI_API_KEY``-style environment variables documented
    in ``.env.example`` map directly onto this model.
    """

    default_provider: AIProvider = AIProvider.OLLAMA
    fallback_providers: list[AIProvider] = Field(
        default_factory=lambda: [AIProvider.OPENAI, AIProvider.CLAUDE]
    )
    openai_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None
    google_api_key: SecretStr | None = None
    deepseek_api_key: SecretStr | None = None
    ollama_host: str = "http://localhost:11434"
    lm_studio_host: str = "http://localhost:1234/v1"
    max_tokens: int = Field(4096, gt=0)
    temperature: float = Field(0.7, ge=0.0, le=2.0)
    request_timeout_seconds: int = Field(30, gt=0)
    max_retries: int = Field(3, ge=0, le=10)


class MemorySettings(BaseModel):
    """Conversation memory, vector store, and semantic search parameters."""

    sqlite_path: Path = Field(default_factory=lambda: DATA_DIR / "lilly.db")
    vector_store_path: Path = Field(default_factory=lambda: DATA_DIR / "vector_store")
    embedding_model: str = "all-MiniLM-L6-v2"
    max_conversation_history: int = Field(50, gt=0)
    semantic_search_top_k: int = Field(5, gt=0)


class VisionSettings(BaseModel):
    """Camera capture and computer vision model configuration."""

    enabled: bool = True
    camera_index: int = 0
    frame_width: int = Field(1280, gt=0)
    frame_height: int = Field(720, gt=0)
    fps: int = Field(15, gt=0, le=60)
    face_recognition_enabled: bool = True
    object_detection_model: str = "yolov8n.pt"
    detection_confidence: float = Field(0.5, ge=0.0, le=1.0)


class ScreenSettings(BaseModel):
    """Screenshot capture and screen-reading configuration."""

    enabled: bool = True
    screenshot_format: str = "png"
    ocr_language: str = "eng"
    max_capture_fps: int = Field(2, gt=0, le=30)


class AutomationSettings(BaseModel):
    """Mouse, keyboard, browser, and shell automation configuration."""

    enabled: bool = True
    mouse_move_duration_seconds: float = Field(0.2, ge=0.0)
    keyboard_typing_interval_seconds: float = Field(0.02, ge=0.0)
    browser_engine: str = "chromium"
    headless_browser: bool = False
    require_confirmation_for_dangerous_actions: bool = True


class SystemMonitorSettings(BaseModel):
    """Polling intervals and alert thresholds for system telemetry."""

    poll_interval_seconds: float = Field(2.0, gt=0.0)
    cpu_alert_threshold_percent: float = Field(90.0, ge=0.0, le=100.0)
    ram_alert_threshold_percent: float = Field(90.0, ge=0.0, le=100.0)
    battery_alert_threshold_percent: float = Field(15.0, ge=0.0, le=100.0)
    disk_alert_threshold_percent: float = Field(90.0, ge=0.0, le=100.0)


class GUISettings(BaseModel):
    """Desktop GUI appearance and behavior."""

    enabled: bool = True
    theme: str = "dark-glass"
    always_on_top: bool = False
    start_minimized: bool = False
    show_camera_preview: bool = True


class APISettings(BaseModel):
    """REST/WebSocket API server configuration."""

    enabled: bool = True
    host: str = "127.0.0.1"
    port: int = Field(8765, ge=1, le=65535)
    jwt_secret: SecretStr | None = None
    jwt_expiry_minutes: int = Field(60, gt=0)
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost"])


class SecuritySettings(BaseModel):
    """Access control and command-safety configuration."""

    master_key: SecretStr | None = None
    permission_level_default: PermissionLevel = PermissionLevel.STANDARD
    dangerous_command_confirmation: bool = True
    allowed_shell_commands: list[str] = Field(default_factory=list)
    blocked_shell_commands: list[str] = Field(
        default_factory=lambda: ["rm -rf /", "mkfs", ":(){ :|:& };:"]
    )


class PluginSettings(BaseModel):
    """Plugin discovery and hot-reload behavior."""

    enabled: bool = True
    hot_reload: bool = True
    directory: Path = Field(default_factory=lambda: PLUGINS_DIR)


class LoggingSettings(BaseModel):
    """Pointer to the logging.yaml config and the effective root level."""

    config_path: Path = Field(
        default_factory=lambda: SETTINGS_YAML_PATH.parent / "logging.yaml"
    )
    level: str = "INFO"


# =============================================================================
# Custom pydantic-settings source: config/settings.yaml
# =============================================================================
class YamlSettingsSource(PydanticBaseSettingsSource):
    """Reads default values for ``Settings`` from a YAML file.

    Implements the ``PydanticBaseSettingsSource`` protocol so it can be
    slotted into ``Settings.settings_customise_sources`` alongside the
    built-in environment/.env/init sources.
    """

    def __init__(self, settings_cls: type[BaseSettings], yaml_path: Path) -> None:
        super().__init__(settings_cls)
        self._yaml_path = yaml_path
        self._data: dict[str, Any] = self._read_yaml()

    def _read_yaml(self) -> dict[str, Any]:
        if not self._yaml_path.exists():
            logger.warning("settings.yaml not found at %s; using model defaults only.", self._yaml_path)
            return {}
        try:
            with self._yaml_path.open("r", encoding="utf-8") as handle:
                loaded = yaml.safe_load(handle)
        except yaml.YAMLError as exc:
            raise ConfigurationError(f"Failed to parse {self._yaml_path}: {exc}") from exc
        return loaded or {}

    def get_field_value(self, field: Any, field_name: str) -> tuple[Any, str, bool]:
        return self._data.get(field_name), field_name, False

    def __call__(self) -> dict[str, Any]:
        return self._data


# =============================================================================
# Top-level Settings
# =============================================================================
class Settings(BaseSettings):
    """Root configuration object for the entire application.

    Instantiate via :func:`get_settings` in application code rather than
    constructing this directly, so the process-wide Singleton and directory
    bootstrap behavior in :class:`ConfigManager` are respected. Direct
    construction remains fully supported and is the recommended way to
    build isolated instances in unit tests.
    """

    model_config = SettingsConfigDict(
        env_prefix="LILLY_",
        env_nested_delimiter="__",
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app: AppSettings = Field(default_factory=AppSettings)
    speech: SpeechSettings = Field(default_factory=SpeechSettings)
    brain: BrainSettings = Field(default_factory=BrainSettings)
    memory: MemorySettings = Field(default_factory=MemorySettings)
    vision: VisionSettings = Field(default_factory=VisionSettings)
    screen: ScreenSettings = Field(default_factory=ScreenSettings)
    automation: AutomationSettings = Field(default_factory=AutomationSettings)
    system_monitor: SystemMonitorSettings = Field(default_factory=SystemMonitorSettings)
    gui: GUISettings = Field(default_factory=GUISettings)
    api: APISettings = Field(default_factory=APISettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    plugins: PluginSettings = Field(default_factory=PluginSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Declare source precedence: init > env > .env > settings.yaml > secrets dir."""
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            YamlSettingsSource(settings_cls, SETTINGS_YAML_PATH),
            file_secret_settings,
        )

    @field_validator("app", mode="before")
    @classmethod
    def _coerce_app(cls, value: Any) -> Any:
        # Allows the YAML source to hand us a plain dict, same as any other
        # nested field - pydantic handles the dict -> model coercion, this
        # validator exists purely as a documented extension point for future
        # cross-field app-level checks.
        return value

    @model_validator(mode="after")
    def _ensure_runtime_directories(self) -> "Settings":
        for path in (
            self.memory.sqlite_path.parent,
            self.memory.vector_store_path,
            self.plugins.directory,
            LOGS_DIR,
            DATA_DIR,
            CACHE_DIR,
            MODELS_DIR,
        ):
            path.mkdir(parents=True, exist_ok=True)
        return self

    @model_validator(mode="after")
    def _warn_if_default_provider_unreachable(self) -> "Settings":
        provider = self.brain.default_provider
        key_by_provider = {
            AIProvider.OPENAI: self.brain.openai_api_key,
            AIProvider.CLAUDE: self.brain.anthropic_api_key,
            AIProvider.GEMINI: self.brain.google_api_key,
            AIProvider.DEEPSEEK: self.brain.deepseek_api_key,
        }
        if provider in key_by_provider and key_by_provider[provider] is None:
            logger.warning(
                "brain.default_provider is '%s' but no API key is configured for it. "
                "Set LILLY_BRAIN__%s_API_KEY in .env, or change brain.default_provider.",
                provider.value,
                provider.value.upper(),
            )
        return self


# =============================================================================
# Singleton pattern: process-wide configuration access
# =============================================================================
class SingletonMeta(type):
    """Thread-safe Singleton metaclass, reused wherever the design calls for
    exactly one process-wide instance (currently just ``ConfigManager``).
    """

    _instances: ClassVar[dict[type, Any]] = {}
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        if cls not in cls._instances:
            with cls._lock:
                if cls not in cls._instances:
                    cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]

    def _reset_singleton(cls) -> None:
        """Test-only hook to clear a cached instance so it can be rebuilt."""
        with cls._lock:
            cls._instances.pop(cls, None)


class SecureKeyVault:
    """Encrypts and decrypts sensitive strings at rest using Fernet.

    The master key is resolved in this order:

    1. ``settings.security.master_key`` (from ``LILLY_MASTER_KEY`` env var).
    2. A previously generated key file (``data/.master.key``).
    3. A freshly generated key, persisted to ``data/.master.key`` with
       ``0600`` permissions.

    ``key_path`` is injectable (Dependency Injection) so tests can point the
    vault at a temporary file instead of the real ``data/`` directory.
    """

    def __init__(self, settings: Settings, key_path: Path | None = None) -> None:
        self._key_path = key_path or MASTER_KEY_FILE_PATH
        self._fernet = Fernet(self._resolve_master_key(settings))

    def _resolve_master_key(self, settings: Settings) -> bytes:
        if settings.security.master_key is not None:
            return settings.security.master_key.get_secret_value().encode("utf-8")

        if self._key_path.exists():
            return self._key_path.read_bytes()

        logger.warning(
            "No LILLY_MASTER_KEY configured; generating a new local master key at %s. "
            "Back this file up - losing it makes previously encrypted secrets unrecoverable.",
            self._key_path,
        )
        key = Fernet.generate_key()
        self._key_path.parent.mkdir(parents=True, exist_ok=True)
        self._key_path.write_bytes(key)
        os.chmod(self._key_path, 0o600)
        return key

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a plaintext string, returning a URL-safe token."""
        if not plaintext:
            raise ValueError("Cannot encrypt an empty value.")
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, token: str) -> str:
        """Decrypt a token previously produced by :meth:`encrypt`."""
        try:
            return self._fernet.decrypt(token.encode("utf-8")).decode("utf-8")
        except InvalidToken as exc:
            raise ConfigurationError(
                "Failed to decrypt value: invalid token or master key mismatch."
            ) from exc

    _PROVIDER_KEY_ATTRS: ClassVar[dict[AIProvider, str]] = {
        AIProvider.OPENAI: "openai_api_key",
        AIProvider.CLAUDE: "anthropic_api_key",
        AIProvider.GEMINI: "google_api_key",
        AIProvider.DEEPSEEK: "deepseek_api_key",
    }

    def get_provider_key(self, provider: AIProvider, settings: Settings) -> str | None:
        """Return the plaintext API key configured for ``provider``, if any.

        Local providers (Ollama, LM Studio) never require a key and return
        ``None`` unconditionally.
        """
        attr = self._PROVIDER_KEY_ATTRS.get(provider)
        if attr is None:
            return None
        secret: SecretStr | None = getattr(settings.brain, attr)
        return secret.get_secret_value() if secret is not None else None


class ConfigManager(metaclass=SingletonMeta):
    """Process-wide Singleton owning the current :class:`Settings` and
    :class:`SecureKeyVault` instances.

    Application code should not construct this directly except to call
    :meth:`reload`; prefer the module-level :func:`get_settings` and
    :func:`get_vault` helpers.
    """

    def __init__(self) -> None:
        self._settings = self._load_settings()
        self._vault = SecureKeyVault(self._settings)
        logger.info(
            "Loaded configuration for %s v%s (environment=%s)",
            self._settings.app.name,
            self._settings.app.version,
            self._settings.app.environment.value,
        )

    @staticmethod
    def _load_settings() -> Settings:
        return Settings()

    @property
    def settings(self) -> Settings:
        return self._settings

    @property
    def vault(self) -> SecureKeyVault:
        return self._vault

    def reload(self) -> Settings:
        """Re-read environment variables, ``.env``, and ``settings.yaml``.

        Useful after the GUI or API writes new values to ``.env`` at
        runtime, or in tests that mutate ``os.environ``.
        """
        self._settings = self._load_settings()
        self._vault = SecureKeyVault(self._settings)
        logger.info("Configuration reloaded.")
        return self._settings


@lru_cache(maxsize=1)
def _cached_manager() -> ConfigManager:
    return ConfigManager()


def get_settings() -> Settings:
    """Return the process-wide :class:`Settings` singleton."""
    return _cached_manager().settings


def get_vault() -> SecureKeyVault:
    """Return the process-wide :class:`SecureKeyVault` singleton."""
    return _cached_manager().vault


def reload_settings() -> Settings:
    """Force a full reload of configuration from all sources."""
    manager = _cached_manager()
    return manager.reload()


__all__ = [
    "ConfigurationError",
    "AppSettings",
    "WakeWordSettings",
    "SpeechToTextSettings",
    "TextToSpeechSettings",
    "SpeechSettings",
    "BrainSettings",
    "MemorySettings",
    "VisionSettings",
    "ScreenSettings",
    "AutomationSettings",
    "SystemMonitorSettings",
    "GUISettings",
    "APISettings",
    "SecuritySettings",
    "PluginSettings",
    "LoggingSettings",
    "Settings",
    "SingletonMeta",
    "SecureKeyVault",
    "ConfigManager",
    "get_settings",
    "get_vault",
    "reload_settings",
]
