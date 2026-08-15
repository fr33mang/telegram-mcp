"""Shared pytest setup for import-time Telegram configuration."""

import os

import pytest

os.environ.setdefault("TELEGRAM_API_ID", "12345")
os.environ.setdefault("TELEGRAM_API_HASH", "dummy_hash")
os.environ.setdefault("TELEGRAM_SESSION_NAME", "test_session")


@pytest.fixture(autouse=True)
def _isolate_local_patch_env(monkeypatch):
    """Keep the real .env out of the suite (local patch).

    runtime imports call load_dotenv(), so a populated TELEGRAM_ALLOWED_CHATS on
    this machine would otherwise make upstream resolver tests fail against a
    deployment-specific value. Tests that exercise the allowlist set it
    themselves.
    """
    monkeypatch.delenv("TELEGRAM_ALLOWED_CHATS", raising=False)
