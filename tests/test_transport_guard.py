"""Tests for the local stdio-only transport guard.

Not upstream. Guards against a network transport quietly serving a session with
full Telegram account authority to the LAN or the tailnet.
"""

import pytest

from telegram_mcp import runner


@pytest.fixture(autouse=True)
def clear_env(monkeypatch):
    for name in ("MCP_HOST", "MCP_PORT", "TELEGRAM_MCP_ALLOW_NETWORK"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.asyncio
@pytest.mark.parametrize("transport", ["http", "sse"])
async def test_network_transport_refused_by_default(monkeypatch, transport):
    async def fail(*args, **kwargs):
        raise AssertionError("server must not start on a network transport")

    monkeypatch.setattr(runner.mcp, "run_streamable_http_async", fail)
    monkeypatch.setattr(runner.mcp, "run_sse_async", fail)

    with pytest.raises(SystemExit) as excinfo:
        await runner._serve(transport)
    assert "stdio-only" in str(excinfo.value)


@pytest.mark.asyncio
async def test_non_loopback_bind_refused_even_when_opted_in(monkeypatch):
    """The opt-in unlocks HTTP, not exposure to the network."""
    monkeypatch.setenv("TELEGRAM_MCP_ALLOW_NETWORK", "1")
    monkeypatch.setenv("MCP_HOST", "0.0.0.0")

    async def fail(*args, **kwargs):
        raise AssertionError("server must not bind a non-loopback address")

    monkeypatch.setattr(runner.mcp, "run_streamable_http_async", fail)

    with pytest.raises(SystemExit) as excinfo:
        await runner._serve("http")
    assert "loopback" in str(excinfo.value)


@pytest.mark.asyncio
async def test_loopback_allowed_when_opted_in(monkeypatch):
    monkeypatch.setenv("TELEGRAM_MCP_ALLOW_NETWORK", "1")
    monkeypatch.setenv("MCP_HOST", "127.0.0.1")
    started = {}

    async def ok(*args, **kwargs):
        started["yes"] = True

    monkeypatch.setattr(runner.mcp, "run_streamable_http_async", ok)
    monkeypatch.setattr(runner, "_configure_transport_security", lambda: None)

    await runner._serve("http")
    assert started == {"yes": True}


@pytest.mark.asyncio
async def test_stdio_is_unaffected(monkeypatch):
    started = {}

    async def ok(*args, **kwargs):
        started["yes"] = True

    monkeypatch.setattr(runner.mcp, "run_stdio_async", ok)

    await runner._serve("stdio")
    assert started == {"yes": True}
