"""Application-wide constants, enumerations, and filesystem paths for Lilly AI.

This module intentionally has zero third-party dependencies so that every
other module in the codebase - regardless of layer - can import from it
without risking a circular import or a heavy import chain.
"""

from __future__ import annotations

from enum import Enum, IntEnum
from pathlib import Path
from typing import Final

# -----------------------------------------------------------------------------
# Application metadata
# -----------------------------------------------------------------------------
APP_NAME: Final[str] = "Lilly AI"
APP_SLUG: Final[str] = "lilly"
APP_VERSION: Final[str] = "0.1.0"
APP_DESCRIPTION: Final[str] = (
    "A real-time, locally-first AI operating system assistant for Ubuntu 24.04 LTS."
)

# -----------------------------------------------------------------------------
# Filesystem layout
#
# BASE_DIR resolves to the project root (the directory containing this
# `config` package's parent, i.e. the `lilly/` directory), regardless of the
# current working directory the interpreter was launched from.
# -----------------------------------------------------------------------------
BASE_DIR: Final[Path] = Path(__file__).resolve().parent.parent
CONFIG_DIR: Final[Path] = BASE_DIR / "config"
CORE_DIR: Final[Path] = BASE_DIR / "core"
LOGS_DIR: Final[Path] = BASE_DIR / "logs"
DATA_DIR: Final[Path] = BASE_DIR / "data"
CACHE_DIR: Final[Path] = BASE_DIR / "cache"
MODELS_DIR: Final[Path] = BASE_DIR / "models"
ASSETS_DIR: Final[Path] = BASE_DIR / "assets"
PLUGINS_DIR: Final[Path] = BASE_DIR / "plugins"

SETTINGS_YAML_PATH: Final[Path] = CONFIG_DIR / "settings.yaml"
LOGGING_YAML_PATH: Final[Path] = CONFIG_DIR / "logging.yaml"
ENV_FILE_PATH: Final[Path] = BASE_DIR / ".env"
MASTER_KEY_FILE_PATH: Final[Path] = DATA_DIR / ".master.key"

# Runtime directories are created eagerly at import time. This is a
# deliberate, side-effect-bearing exception: every subsystem (logging,
# memory, cache, model downloads) assumes these directories already exist,
# and creating them here avoids repeating the same `mkdir -p` guard in a
# dozen unrelated modules.
for _directory in (LOGS_DIR, DATA_DIR, CACHE_DIR, MODELS_DIR):
    _directory.mkdir(parents=True, exist_ok=True)


# -----------------------------------------------------------------------------
# Enumerations
# -----------------------------------------------------------------------------
class Environment(str, Enum):
    """Deployment environment the application is running in."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class AIProvider(str, Enum):
    """Large language model providers supported by the brain subsystem."""

    OPENAI = "openai"
    CLAUDE = "claude"
    GEMINI = "gemini"
    DEEPSEEK = "deepseek"
    OLLAMA = "ollama"
    LM_STUDIO = "lm_studio"


class PermissionLevel(IntEnum):
    """Escalating levels of trust granted to a command, plugin, or API caller.

    Ordered so that ``PermissionLevel.ELEVATED >= PermissionLevel.STANDARD``
    comparisons behave as expected when enforcing access control.
    """

    NONE = 0
    READ_ONLY = 1
    STANDARD = 2
    ELEVATED = 3
    ADMIN = 4


class TaskPriority(IntEnum):
    """Priority levels understood by the scheduler and task queue."""

    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class TaskStatus(str, Enum):
    """Lifecycle states of a unit of work managed by ``core.task_manager``."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class EventType(str, Enum):
    """Canonical event names published on the internal async event bus.

    Every producer/consumer pair across subsystems (speech, brain, vision,
    automation, ...) should communicate through one of these well-known
    names rather than ad hoc strings, so the event bus stays a reliable
    integration point.
    """

    # Speech input
    WAKE_WORD_DETECTED = "wake_word.detected"
    SPEECH_RECOGNITION_STARTED = "speech.recognition.started"
    SPEECH_RECOGNIZED = "speech.recognized"
    SPEECH_RECOGNITION_FAILED = "speech.recognition.failed"

    # Speech output
    TTS_STARTED = "tts.started"
    TTS_FINISHED = "tts.finished"
    TTS_INTERRUPTED = "tts.interrupted"

    # Brain / reasoning
    LLM_REQUEST_STARTED = "llm.request.started"
    LLM_RESPONSE_RECEIVED = "llm.response.received"
    LLM_REQUEST_FAILED = "llm.request.failed"
    TOOL_CALL_REQUESTED = "tool.call.requested"
    TOOL_CALL_COMPLETED = "tool.call.completed"
    TOOL_CALL_FAILED = "tool.call.failed"

    # Task management
    TASK_CREATED = "task.created"
    TASK_STARTED = "task.started"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"

    # Plugins
    PLUGIN_LOADED = "plugin.loaded"
    PLUGIN_UNLOADED = "plugin.unloaded"
    PLUGIN_RELOADED = "plugin.reloaded"

    # System
    SYSTEM_ALERT = "system.alert"

    # Vision / screen
    CAMERA_FRAME_CAPTURED = "camera.frame.captured"
    FACE_DETECTED = "vision.face.detected"
    OBJECT_DETECTED = "vision.object.detected"
    SCREEN_CAPTURED = "screen.captured"

    # Assistant lifecycle
    ASSISTANT_STARTING = "assistant.starting"
    ASSISTANT_READY = "assistant.ready"
    ASSISTANT_SHUTTING_DOWN = "assistant.shutting_down"


# -----------------------------------------------------------------------------
# Networking / timeouts / retries
# -----------------------------------------------------------------------------
DEFAULT_HTTP_TIMEOUT_SECONDS: Final[float] = 30.0
DEFAULT_LLM_TIMEOUT_SECONDS: Final[float] = 60.0
DEFAULT_RETRY_ATTEMPTS: Final[int] = 3
DEFAULT_RETRY_BACKOFF_SECONDS: Final[float] = 1.5

# -----------------------------------------------------------------------------
# Audio defaults
# -----------------------------------------------------------------------------
DEFAULT_SAMPLE_RATE_HZ: Final[int] = 16000
DEFAULT_AUDIO_CHANNELS: Final[int] = 1
DEFAULT_AUDIO_CHUNK_SIZE: Final[int] = 1024
DEFAULT_WAKE_WORD_SENSITIVITY: Final[float] = 0.6

# -----------------------------------------------------------------------------
# Platform support matrix
# -----------------------------------------------------------------------------
SUPPORTED_UBUNTU_VERSION: Final[str] = "24.04"
SUPPORTED_PYTHON_VERSION: Final[tuple[int, int]] = (3, 12)

__all__ = [
    "APP_NAME",
    "APP_SLUG",
    "APP_VERSION",
    "APP_DESCRIPTION",
    "BASE_DIR",
    "CONFIG_DIR",
    "CORE_DIR",
    "LOGS_DIR",
    "DATA_DIR",
    "CACHE_DIR",
    "MODELS_DIR",
    "ASSETS_DIR",
    "PLUGINS_DIR",
    "SETTINGS_YAML_PATH",
    "LOGGING_YAML_PATH",
    "ENV_FILE_PATH",
    "MASTER_KEY_FILE_PATH",
    "Environment",
    "AIProvider",
    "PermissionLevel",
    "TaskPriority",
    "TaskStatus",
    "EventType",
    "DEFAULT_HTTP_TIMEOUT_SECONDS",
    "DEFAULT_LLM_TIMEOUT_SECONDS",
    "DEFAULT_RETRY_ATTEMPTS",
    "DEFAULT_RETRY_BACKOFF_SECONDS",
    "DEFAULT_SAMPLE_RATE_HZ",
    "DEFAULT_AUDIO_CHANNELS",
    "DEFAULT_AUDIO_CHUNK_SIZE",
    "DEFAULT_WAKE_WORD_SENSITIVITY",
    "SUPPORTED_UBUNTU_VERSION",
    "SUPPORTED_PYTHON_VERSION",
]
