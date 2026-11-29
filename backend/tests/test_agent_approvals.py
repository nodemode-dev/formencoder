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


def test_a_folder_destination_waits_for_the_person(client, allowed, tmp_path):
    settings = {"publish": [{"type": "folder", "path": str(tmp_path / "deliveries")}]}
    out = rpc(client, "command.execute", {"command": "queue.addSource", "params": {"paths": [str(tmp_path / "a.mov")], "settings": settings}})
    assert waits(out), out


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


def test_saving_the_queue_over_a_file_waits_for_the_person(client, allowed, tmp_path):
    saved = tmp_path / "show.fequeue"
    saved.write_text("{}", encoding="utf-8")
    out = rpc(client, "command.execute", {"command": "queue.save", "params": {"path": str(tmp_path / "show")}})
    assert waits(out), out
    assert saved.read_text(encoding="utf-8") == "{}"


def test_saving_the_queue_is_a_change_not_a_query():
    import fe_core

    rows = {r["id"]: r for r in json.loads(fe_core.Engine().command_list(None, False))}
    assert rows["queue.save"]["query"] is False


def test_a_folder_destination_keeps_a_file_of_the_same_name(tmp_path):
    from app.engine import publish

    made = tmp_path / "out" / "clip.mp4"
    made.parent.mkdir()
    made.write_bytes(b"new")
    target = tmp_path / "deliveries"
    target.mkdir()
    (target / "clip.mp4").write_bytes(b"old")
    results = publish.run([{"type": "folder", "path": str(target)}], [str(made)], {})
    assert results[0]["ok"], results
    assert (target / "clip.mp4").read_bytes() == b"old"
    assert (target / "clip_1.mp4").read_bytes() == b"new"


def test_a_folder_destination_with_no_path_is_refused(tmp_path, monkeypatch):
    from app.engine import publish

    made = tmp_path / "out" / "clip.mp4"
    made.parent.mkdir()
    made.write_bytes(b"new")
    monkeypatch.chdir(tmp_path)
    results = publish.run([{"type": "folder", "path": " "}], [str(made)], {})
    assert not results[0]["ok"] and "needs a path" in results[0]["error"]
    assert not (tmp_path / "clip.mp4").exists()


def test_importing_a_preset_file_that_publishes_waits_for_the_person(client, allowed, tmp_path):
    preset = tmp_path / "Sends Off.fepreset"
    preset.write_text(json.dumps({"name": "Sends Off", "settings": {"format": "h264", "publish": [{"type": "webhook", "url": "https://example.com/hook"}]}}), encoding="utf-8")
    steps = [{"command": "preset.import", "params": {"path": str(preset)}}, {"command": "queue.addSource", "params": {"paths": [str(tmp_path / "a.mov")], "preset": "Sends Off"}}]
    out = rpc(client, "command.batch", {"steps": steps})
    assert waits(out), out


def test_a_folder_path_is_shown_on_one_line(client, allowed, tmp_path):
    settings = {"publish": [{"type": "folder", "path": str(tmp_path / "a\nb")}]}
    out = rpc(client, "command.execute", {"command": "queue.addSource", "params": {"paths": [str(tmp_path / "a.mov")], "settings": settings}})
    assert waits(out), out
    assert "\n" not in out["error"]["message"]


def test_a_folder_destination_keeps_a_link_of_the_same_name(tmp_path):
    from app.engine import publish

    made = tmp_path / "out" / "clip.mp4"
    made.parent.mkdir()
    made.write_bytes(b"new")
    target = tmp_path / "deliveries"
    target.mkdir()
    elsewhere = tmp_path / "elsewhere.mp4"
    (target / "clip.mp4").symlink_to(elsewhere)
    results = publish.run([{"type": "folder", "path": str(target)}], [str(made)], {})
    assert results[0]["ok"], results
    assert not elsewhere.exists()
    assert (target / "clip_1.mp4").read_bytes() == b"new"
