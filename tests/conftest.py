"""Shared pytest fixtures for the Lilly AI test suite."""

from __future__ import annotations

from collections.abc import Iterator

import pytest


@pytest.fixture(autouse=True)
def _isolated_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Strip any ``LILLY_*`` environment variables before each test.

    Prevents the developer's real shell environment (or a stray `.env`)
    from leaking into unit tests and causing non-deterministic failures.
    """
    for key in list(__import__("os").environ):
        if key.startswith("LILLY_"):
            monkeypatch.delenv(key, raising=False)
    yield


@pytest.fixture
def reset_config_singleton() -> Iterator[None]:
    """Clear the ``ConfigManager`` singleton cache before and after a test.

    Use this in any test that constructs configuration through
    ``config.config.get_settings()`` / ``get_vault()`` and needs a clean
    slate, since those helpers are backed by a process-wide Singleton.
    """
    from config.config import ConfigManager, SingletonMeta, _cached_manager

    SingletonMeta._reset_singleton(ConfigManager)
    _cached_manager.cache_clear()
    yield
    SingletonMeta._reset_singleton(ConfigManager)
    _cached_manager.cache_clear()
