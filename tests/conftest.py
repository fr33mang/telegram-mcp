"""Shared pytest setup for import-time Telegram configuration."""

import os

import pytest

from telegram_mcp import allowlist

os.environ.setdefault("TELEGRAM_API_ID", "12345")
os.environ.setdefault("TELEGRAM_API_HASH", "dummy_hash")
os.environ.setdefault("TELEGRAM_SESSION_NAME", "test_session")


@pytest.fixture(autouse=True)
def _isolate_local_patch_env(monkeypatch, tmp_path):
    """Keep the real .env out of the suite (local patch).

    runtime imports call load_dotenv(), so a populated TELEGRAM_ALLOWED_CHATS on
    this machine would otherwise make upstream resolver tests fail against a
    deployment-specific value. Tests that exercise the allowlist set it
    themselves via os.environ.

    allowlist._read_raw() also re-reads TELEGRAM_ALLOWED_CHATS straight off
    disk (so add_chat.py's edits apply without restarting the server) --
    point it at a path that doesn't exist so it falls back to os.environ,
    same as before that patch.
    """
    monkeypatch.delenv("TELEGRAM_ALLOWED_CHATS", raising=False)
    monkeypatch.setattr(allowlist, "_ENV_PATH", tmp_path / "missing.env")
    monkeypatch.setattr(allowlist, "_cache", (-1.0, None))
