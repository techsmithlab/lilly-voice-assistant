# Lilly AI

A real-time, locally-first AI operating system assistant for **Ubuntu 24.04 LTS**.

Lilly continuously listens for a wake word, transcribes and understands speech,
reasons using pluggable LLM providers (local or cloud), sees the desktop and
camera, automates the Linux desktop, remembers past interactions, and can be
extended through hot-reloadable plugins.

> **Status**: under active, incremental construction. See [Build status](#build-status)
> below for exactly which subsystems are implemented so far.

## Architecture

Lilly follows Clean Architecture with strict separation of concerns:

| Layer | Package | Responsibility |
|---|---|---|
| Configuration | `config/` | Layered settings (YAML defaults + `.env` + env vars), secrets encryption |
| Core | `core/` | Async event bus, scheduler, task manager, plugin loader, DI container, lifecycle |
| Speech | `speech/` | Wake word, mic capture, STT, TTS, VAD |
| Brain | `brain/` | LLM abstraction, reasoning/planning, conversation state, tool routing |
| Memory | `memory/` | SQLite conversation store, vector store, semantic search, embeddings |
| Vision | `vision/` | Camera, face detection/recognition, object detection, OCR, QR/barcode |
| Screen | `screen/` | Screenshots, screen/window/UI understanding |
| Automation | `automation/` | Mouse, keyboard, clipboard, browser, terminal, app control |
| System | `system/` | CPU/RAM/GPU/disk/battery/network/process telemetry |
| Skills | `skills/` | User-facing capabilities (weather, reminders, calendar, coding, ROS2, ...) |
| Plugins | `plugins/` | Drop-in, hot-reloadable third-party extensions |
| GUI | `gui/` | PySide6 desktop dashboard |
| API | `api/` | REST + WebSocket interface, authentication |
| Utils | `utils/` | Logging, validation, decorators, retries, shared exceptions |

Cross-cutting design rules applied throughout: SOLID, dependency injection,
repository pattern for persistence, factory pattern for provider/engine
selection (LLMs, STT/TTS engines, vision backends), the observer pattern via
the async event bus, and a Singleton only where a single process-wide
instance is genuinely correct (currently: configuration).

## Requirements

- Ubuntu 24.04 LTS (or compatible)
- Python 3.12
- A working microphone and speaker for voice features
- Optional: a webcam for vision features, an NVIDIA GPU for faster local
  inference/vision models

## Installation

```bash
git clone <this-repo> lilly
cd lilly
./install.sh
```

`install.sh` installs required system packages (audio, OCR, browser
automation, DBus, etc.), creates a `.venv`, installs Python dependencies,
installs Playwright's Chromium binary, generates a `.env` file from
`.env.example`, and optionally registers a `systemd --user` service so Lilly
starts on login.

## Configuration

Configuration is layered, highest precedence first:

1. Explicit constructor kwargs (used by tests only)
2. Environment variables (`LILLY_<SECTION>__<FIELD>`)
3. `.env` (secrets - never committed)
4. `config/settings.yaml` (non-secret defaults - safe to commit)

See `.env.example` for every recognized environment variable and
`config/settings.yaml` for the full set of tunable defaults. API keys and
other secrets can additionally be encrypted at rest via
`config.config.SecureKeyVault`, backed by a locally generated Fernet key at
`data/.master.key` (0600 permissions).

## Running

```bash
source .venv/bin/activate
python launcher.py
```

(`launcher.py` and `assistant.py` will be implemented once the `core/`
subsystem they depend on exists - see Build status.)

## Testing

```bash
source .venv/bin/activate
pytest
```

## Updating / Uninstalling

```bash
./update.sh      # pull latest source, refresh dependencies, restart service
./uninstall.sh    # remove the venv and systemd service; data is preserved by default
```

## Build status

This project is being generated module by module, in dependency order
(lowest-level packages first), so that every module that lands is fully
functional and independently testable rather than a stub waiting on
something that doesn't exist yet.

- [x] Project scaffold (`requirements.txt`, `pyproject.toml`, `.env.example`,
      `install.sh`, `uninstall.sh`, `update.sh`, `README.md`)
- [x] `config/` - settings, secrets vault, constants, logging schema
- [ ] `core/` - event bus, DI container, scheduler, task manager, plugin loader, lifecycle
- [ ] `speech/`
- [ ] `brain/`
- [ ] `memory/`
- [ ] `vision/`
- [ ] `screen/`
- [ ] `automation/`
- [ ] `system/`
- [ ] `skills/`
- [ ] `gui/`
- [ ] `api/`
- [ ] `utils/`
- [ ] `assistant.py` / `launcher.py` (composition root, wired last)

## License

MIT
