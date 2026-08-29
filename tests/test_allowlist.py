"""Tests for the local TELEGRAM_ALLOWED_CHATS patch.

Not upstream. If a rebase silently drops the guard in runtime._resolve(), the
last test here fails.
"""

import pytest
from telethon.tl.types import Channel

from telegram_mcp import allowlist, runtime


class FakeChannel:
    """Stands in for a Telethon Channel closely enough for utils.get_peer_id."""

    def __init__(self, channel_id, username=None):
        self.id = channel_id
        self.username = username
        self.broadcast = True
        self.megagroup = False


# Env isolation (including allowlist._ENV_PATH) is handled by the autouse
# _isolate_local_patch_env fixture in conftest.py.


def test_inactive_when_unset_passes_everything():
    assert not allowlist.is_active()
    entity = FakeChannel(777)
    assert allowlist.check(entity) is entity


def test_allows_listed_bare_id(monkeypatch):
    monkeypatch.setenv("TELEGRAM_ALLOWED_CHATS", "1234567890")
    entity = FakeChannel(1234567890)
    assert allowlist.check(entity) is entity


def real_channel(channel_id, username=None):
    """A genuine Telethon Channel, so utils.get_peer_id takes its real path."""
    return Channel(
        id=channel_id,
        title="Test",
        photo=None,
        date=None,
        broadcast=True,
        megagroup=False,
        username=username,
    )


@pytest.mark.parametrize("listed", ["-1001234567890", "1234567890"])
def test_marked_and_bare_ids_are_interchangeable(monkeypatch, listed):
    """A real Channel reports -100<id>; users paste either form."""
    monkeypatch.setenv("TELEGRAM_ALLOWED_CHATS", listed)
    entity = real_channel(1234567890)
    assert allowlist.check(entity) is entity


def test_denies_real_channel_not_listed(monkeypatch):
    monkeypatch.setenv("TELEGRAM_ALLOWED_CHATS", "-1001234567890")
    with pytest.raises(allowlist.ChatNotAllowed):
        allowlist.check(real_channel(9876543210))


def test_allows_username_case_insensitively(monkeypatch):
    monkeypatch.setenv("TELEGRAM_ALLOWED_CHATS", "@DurovsChannel")
    entity = FakeChannel(42, username="durovschannel")
    assert allowlist.check(entity) is entity


def test_denies_unlisted_chat(monkeypatch):
    monkeypatch.setenv("TELEGRAM_ALLOWED_CHATS", "1234567890, @news")
    with pytest.raises(allowlist.ChatNotAllowed):
        allowlist.check(FakeChannel(999, username="private_dm"))


def test_denies_when_only_other_entries_match(monkeypatch):
    """A populated allowlist is deny-by-default, not allow-if-any-match."""
    monkeypatch.setenv("TELEGRAM_ALLOWED_CHATS", "111 222 333")
    with pytest.raises(allowlist.ChatNotAllowed):
        allowlist.check(FakeChannel(444))


@pytest.mark.parametrize("raw", ["", "   ", None])
def test_blank_values_leave_guard_inactive(monkeypatch, raw):
    if raw is None:
        monkeypatch.delenv("TELEGRAM_ALLOWED_CHATS", raising=False)
    else:
        monkeypatch.setenv("TELEGRAM_ALLOWED_CHATS", raw)
    assert not allowlist.is_active()


@pytest.mark.asyncio
async def test_resolve_enforces_allowlist(monkeypatch):
    """The guard is wired into runtime._resolve(), not just importable."""
    monkeypatch.setenv("TELEGRAM_ALLOWED_CHATS", "1234567890")
    monkeypatch.setattr(runtime, "apply_alias", lambda value: value)

    async def fake_retries(getter, identifier, client, label, try_marked=True):
        return FakeChannel(identifier)

    monkeypatch.setattr(runtime, "_resolve_with_retries", fake_retries)

    allowed = await runtime._resolve("get_entity", 1234567890, object(), "entity")
    assert allowed.id == 1234567890

    with pytest.raises(allowlist.ChatNotAllowed):
        await runtime._resolve("get_entity", 999, object(), "entity")
