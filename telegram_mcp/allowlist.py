"""Deny-by-default chat allowlist.

Local patch, not upstream. Upstream exposes read-only tools across the whole
account; this narrows them to an explicit set of chats so an agent cannot wander
into DMs it was never meant to see.

Enforcement is a guard inside ``runtime._resolve()``, the single chokepoint every
peer-addressed tool passes through. Set ``TELEGRAM_ALLOWED_CHATS`` to activate;
leaving it unset keeps upstream behaviour so auth can be tested on its own.

This constrains the MCP tool surface, not the session. The process still holds a
credential with full account authority -- see README, TELEGRAM_EXPOSED_TOOLS.
"""

from __future__ import annotations

import os
import re
from typing import Any, Optional

from telethon import utils

_ENV_VAR = "TELEGRAM_ALLOWED_CHATS"
_SPLIT = re.compile(r"[,\s;]+")


class ChatNotAllowed(PermissionError):
    """Raised when a tool addresses a chat outside the allowlist."""


def _parse(raw: Optional[str]) -> tuple[frozenset[int], frozenset[str]]:
    """Split the env value into numeric ids and lowercased usernames."""
    if not raw or not raw.strip():
        return frozenset(), frozenset()
    ids: set[int] = set()
    names: set[str] = set()
    for token in _SPLIT.split(raw.strip()):
        if not token:
            continue
        token = token.lstrip("@")
        try:
            value = int(token)
        except ValueError:
            names.add(token.lower())
            continue
        # Store every form the same chat can arrive as, so it does not matter
        # whether the user pasted -1001234567890 or 1234567890.
        ids.update(_id_forms(value))
    return frozenset(ids), frozenset(names)


def _id_forms(value: int) -> set[int]:
    """The bare and channel-marked (-100...) spellings of one chat id."""
    forms = {value}
    text = str(value)
    if text.startswith("-100"):
        forms.add(int(text[4:]))
    elif text.startswith("-"):
        forms.add(int(text[1:]))
    else:
        forms.add(int(f"-100{value}"))
        forms.add(-value)
    return forms


def _load() -> tuple[frozenset[int], frozenset[str]]:
    return _parse(os.getenv(_ENV_VAR))


def is_active() -> bool:
    ids, names = _load()
    return bool(ids or names)


def _candidate_ids(entity: Any) -> set[int]:
    """Every id form a chat legitimately answers to.

    Telethon hands back bare ids in some paths and marked ids (-100...) in
    others; both must match the same allowlist entry.
    """
    found: set[int] = set()
    try:
        found.update(_id_forms(utils.get_peer_id(entity)))
    except (TypeError, ValueError, AttributeError):
        # Not a peer Telethon recognises; the raw id below still identifies it.
        pass
    raw = getattr(entity, "id", None)
    if isinstance(raw, int):
        found.update(_id_forms(raw))
    return found


def _candidate_names(entity: Any) -> set[str]:
    names: set[str] = set()
    primary = getattr(entity, "username", None)
    if isinstance(primary, str):
        names.add(primary.lower())
    # Channels may carry additional usernames; any of them identifies the chat.
    for extra in getattr(entity, "usernames", None) or []:
        value = getattr(extra, "username", None)
        if isinstance(value, str):
            names.add(value.lower())
    return names


def check(entity: Any, identifier: Any = None) -> Any:
    """Return ``entity`` if it is allowed, else raise ChatNotAllowed.

    A pass-through so call sites read as ``return check(await ...)``.
    """
    allowed_ids, allowed_names = _load()
    if not (allowed_ids or allowed_names):
        return entity

    if _candidate_ids(entity) & allowed_ids:
        return entity
    if _candidate_names(entity) & allowed_names:
        return entity

    shown = identifier if identifier is not None else getattr(entity, "id", entity)
    raise ChatNotAllowed(
        f"Chat {shown!r} is not in {_ENV_VAR}. This server is restricted to an "
        f"explicit set of chats; the request was refused before reaching Telegram."
    )
