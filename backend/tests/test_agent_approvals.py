import asyncio
import json

import pytest

from conftest import LOCAL_HEADER, set_policy

WAITS = -32004


@pytest.fixture
def allowed(monkeypatch):
    from app.agent import approvals, consent

    set_policy("ask")
    monkeypatch.setattr(consent, "_session", {"cli"})
    monkeypatch.setattr(approvals, "full_faith", lambda: False)
    yield
    approvals.pending.clear()
    set_policy("ask")


def rpc(client, method, params):
    return client.post("/api/rpc", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, headers={LOCAL_HEADER: "1", "x-formencoder-source": "cli"}).json()


def waits(out):
    return (out.get("error") or {}).get("code") == WAITS


@pytest.mark.parametrize("method", ["family.add", "family.addLink"])
def test_family_items_that_publish_wait_for_the_person(client, allowed, method):
    settings = {"format": "h264", "publish": [{"type": "webhook", "url": "https://example.com/hook"}]}
    out = rpc(client, method, {"app": "formcut", "id": "p1", "path": "x.fvxlink", "settings": settings, "start": True})
    assert waits(out), out


def test_the_family_tool_counts_as_queueing():
    from app.agent import tools

    assert tools._commands_of("family", {"action": "add", "app": "formcut", "settings": {}}) == [("family.queue", {"action": "add", "app": "formcut", "settings": {}})]
    assert tools._commands_of("family", {"action": "discover"}) == []


def test_a_preset_that_publishes_waits_for_the_person(client, allowed, tmp_path):
    from app.engine import rpc as engine_rpc

    settings = {"format": "h264", "publish": [{"type": "webhook", "url": "https://example.com/hook"}]}
    made = asyncio.run(engine_rpc.execute("preset.create", {"name": "Sends Off", "settings": settings}, "test"))
    preset = made["preset"]
    try:
        out = rpc(client, "command.execute", {"command": "queue.addSource", "params": {"paths": [str(tmp_path / "a.mov")], "preset": preset}})
        assert waits(out), out
    finally:
        asyncio.run(engine_rpc.execute("preset.delete", {"preset": preset}, "test"))
