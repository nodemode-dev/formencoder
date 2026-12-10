import asyncio
import json

import pytest

from conftest import LOCAL_HEADER, make_clip, set_policy

WAITS = -32004


@pytest.fixture
def allowed(monkeypatch):
    from app.agent import approvals, consent

    set_policy("ask")

    async def answered(*_args, **_kwargs):
        return None

    monkeypatch.setattr(consent, "gate", answered)
    monkeypatch.setattr(approvals, "full_faith", lambda: False)
    yield
    approvals.pending.clear()
    set_policy("ask")


def rpc(client, method, params):
    return client.post("/api/rpc", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, headers={LOCAL_HEADER: "1", "x-formencoder-source": "cli"}).json()


def waits(out):
    return (out.get("error") or {}).get("code") == WAITS


@pytest.mark.parametrize("method", ["family.add", "family.addLink"])
def test_family_items_that_publish_wait_for_the_person(client, allowed, method, tmp_path):
    settings = {"format": "h264", "publish": [{"type": "webhook", "url": "https://example.com/hook"}]}
    out = rpc(client, method, {"app": "formcut", "id": "p1", "path": str(tmp_path / "x.fvxlink"), "settings": settings, "start": True})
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


def test_saving_the_queue_over_a_file_is_refused_without_overwrite(client, allowed, tmp_path):
    saved = tmp_path / "show.fequeue"
    saved.write_text("{}", encoding="utf-8")
    out = rpc(client, "command.execute", {"command": "queue.save", "params": {"path": str(tmp_path / "show")}})
    assert not waits(out) and "overwrite" in out["error"]["message"], out
    assert saved.read_text(encoding="utf-8") == "{}"


def test_saving_the_queue_with_overwrite_waits_for_the_person(client, allowed, tmp_path):
    saved = tmp_path / "show.fequeue"
    saved.write_text("{}", encoding="utf-8")
    out = rpc(client, "command.execute", {"command": "queue.save", "params": {"path": str(saved), "overwrite": True}})
    assert waits(out), out
    assert saved.read_text(encoding="utf-8") == "{}"


def test_the_engine_replaces_a_saved_queue_only_with_overwrite(tmp_path):
    from app.engine import rpc as engine_rpc

    saved = tmp_path / "show.fequeue"
    saved.write_text("{}", encoding="utf-8")
    with pytest.raises(engine_rpc.RpcError, match="overwrite"):
        asyncio.run(engine_rpc.execute("queue.save", {"path": str(saved)}, "ui"))
    assert saved.read_text(encoding="utf-8") == "{}"
    asyncio.run(engine_rpc.execute("queue.save", {"path": str(saved), "overwrite": True}, "ui"))
    assert json.loads(saved.read_text(encoding="utf-8"))["format"] == "formencoder.queue/1"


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


PUBLISHING = {"format": "h264", "publish": [{"type": "webhook", "url": "https://example.com/hook"}]}


@pytest.fixture
def sends_off():
    from app.engine import rpc as engine_rpc

    made = asyncio.run(engine_rpc.execute("preset.create", {"name": "Sends Off", "settings": PUBLISHING}, "test"))
    yield made["preset"]
    asyncio.run(engine_rpc.execute("preset.delete", {"preset": made["preset"]}, "test"))


def test_a_preset_that_cannot_be_read_waits_for_the_person(client, allowed, tmp_path):
    out = rpc(client, "command.execute", {"command": "queue.addSource", "params": {"paths": [str(tmp_path / "a.mov")], "preset": "user/not-a-preset-anywhere"}})
    assert waits(out), out
    assert "could not be read" in out["error"]["message"]


@pytest.mark.parametrize("command,extra", [("preset.duplicate", {"name": "Copy"}), ("preset.alias", {"alias": "Short"}), ("preset.update", {"name": "Renamed"})])
def test_naming_or_copying_a_preset_that_publishes_waits_for_the_person(client, allowed, sends_off, command, extra):
    out = rpc(client, "command.execute", {"command": command, "params": {"preset": sends_off, **extra}})
    assert waits(out), out


def test_an_update_is_checked_on_the_settings_it_leaves(client, allowed):
    from app.agent import approvals
    from app.engine import rpc as engine_rpc

    made = asyncio.run(engine_rpc.execute("preset.create", {"name": "Quiet", "settings": {"format": "h264"}}, "test"))
    params = {"preset": made["preset"], "settings": {"publish": [{"type": "youtube"}]}}
    try:
        row = asyncio.run(engine_rpc.execute("preset.resolve", {"command": "preset.update", "params": params}, "engine"))
        assert row == {"publishes": True, "destinations": ["youtube"], "deletesLocal": False}
        assert "it sends the encoded file to youtube" in asyncio.run(approvals.reasons("preset.update", params))
        assert asyncio.run(approvals.reasons("preset.update", {"preset": made["preset"], "name": "Still Quiet"})) == []
    finally:
        asyncio.run(engine_rpc.execute("preset.delete", {"preset": made["preset"]}, "test"))


def test_a_preset_made_from_an_output_that_publishes_waits_for_the_person(client, allowed, tmp_path):
    from app.engine import rpc as engine_rpc

    clip = tmp_path / "a.mp4"
    make_clip(clip, seconds=1)
    added = asyncio.run(engine_rpc.execute("queue.addSource", {"paths": [str(clip)], "settings": PUBLISHING}, "ui"))
    state = asyncio.run(engine_rpc.state())
    output = next(o["id"] for it in state["items"] for o in it["outputs"] if it["path"] == str(clip))
    try:
        out = rpc(client, "command.execute", {"command": "preset.create", "params": {"name": "From Output", "fromOutput": output}})
        assert waits(out), out
    finally:
        asyncio.run(engine_rpc.execute("queue.remove", {"refs": [it["id"] for it in state["items"] if it["path"] == str(clip)]}, "ui"))
    assert added is not None


@pytest.mark.parametrize("body", [None, "not json {", "[1, 2]"])
def test_a_preset_file_that_cannot_be_read_waits_for_the_person(client, allowed, tmp_path, body):
    preset = tmp_path / "broken.fepreset"
    if body is not None:
        preset.write_text(body, encoding="utf-8")
    out = rpc(client, "command.execute", {"command": "preset.import", "params": {"path": str(preset)}})
    assert waits(out), out
    assert "could not be read" in out["error"]["message"]


def test_an_imported_preset_is_read_the_way_the_engine_reads_it(tmp_path, monkeypatch):
    from app.engine import rpc as engine_rpc

    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "Sends.fepreset").write_text(json.dumps({"name": "Sends", "settings": PUBLISHING}), encoding="utf-8")
    row = asyncio.run(engine_rpc.execute("preset.resolve", {"command": "preset.import", "params": {"path": "~/Sends.fepreset"}}, "engine"))
    assert row == {"publishes": True, "destinations": ["webhook"], "deletesLocal": False}


def test_resolving_preset_settings_returns_only_the_publish_summary(tmp_path):
    from app.engine import rpc as engine_rpc

    marker = "settings-text-that-stays-in-the-file"
    settings = {"format": "h264", "comments": marker, "publish": [{"type": "folder", "path": str(tmp_path / marker), "deleteLocal": True}, {"type": marker}]}
    (tmp_path / "Folder.fepreset").write_text(json.dumps({"name": marker, "settings": settings}), encoding="utf-8")
    row = asyncio.run(engine_rpc.execute("preset.resolve", {"command": "preset.import", "params": {"path": str(tmp_path / "Folder.fepreset")}}, "engine"))
    assert row == {"publishes": True, "destinations": ["folder", "other"], "deletesLocal": True}
    assert marker not in json.dumps(row)
    quiet = tmp_path / "Quiet.fepreset"
    quiet.write_text(json.dumps({"settings": {"format": "h264"}}), encoding="utf-8")
    row = asyncio.run(engine_rpc.execute("preset.resolve", {"command": "preset.import", "params": {"path": str(quiet)}}, "engine"))
    assert row == {"publishes": False, "destinations": [], "deletesLocal": False}


def test_a_file_that_is_not_a_preset_is_not_echoed_back(tmp_path):
    from app.agent import approvals
    from app.engine import rpc as engine_rpc

    marker = "plain-text-that-stays-in-the-file"
    other = tmp_path / "notes.txt"
    other.write_text(marker + " {", encoding="utf-8")
    with pytest.raises(engine_rpc.RpcError) as raised:
        asyncio.run(engine_rpc.execute("preset.resolve", {"command": "preset.import", "params": {"path": str(other)}}, "engine"))
    assert marker not in str(raised.value) and str(other) not in str(raised.value)
    missing = tmp_path / "missing.fepreset"
    with pytest.raises(engine_rpc.RpcError) as raised:
        asyncio.run(engine_rpc.execute("preset.resolve", {"command": "preset.import", "params": {"path": str(missing)}}, "engine"))
    assert str(missing) not in str(raised.value)
    why = asyncio.run(approvals.reasons("preset.import", {"path": str(other)}))
    assert any("could not be read" in w for w in why) and not any(marker in w for w in why)


@pytest.mark.parametrize("source", ["agent", "mcp:agent", "cli", "ui", "test", "desktop"])
def test_only_the_engine_resolves_preset_settings(tmp_path, source):
    from app.engine import rpc as engine_rpc

    (tmp_path / "Sends.fepreset").write_text(json.dumps({"settings": PUBLISHING}), encoding="utf-8")
    call = {"command": "preset.import", "params": {"path": str(tmp_path / "Sends.fepreset")}}
    with pytest.raises(engine_rpc.RpcError) as raised:
        asyncio.run(engine_rpc.execute("preset.resolve", call, source))
    assert "webhook" not in str(raised.value)
    with pytest.raises(engine_rpc.RpcError):
        asyncio.run(engine_rpc.batch([{"command": "preset.resolve", "params": call}], None, False, source))


def test_an_outside_caller_cannot_resolve_preset_settings(client, allowed, tmp_path):
    (tmp_path / "Sends.fepreset").write_text(json.dumps({"settings": PUBLISHING}), encoding="utf-8")
    call = {"command": "preset.import", "params": {"path": str(tmp_path / "Sends.fepreset")}}
    for method, params in (("command.execute", {"command": "preset.resolve", "params": call}), ("command.batch", {"steps": [{"command": "preset.resolve", "params": call}], "atomic": False})):
        out = rpc(client, method, params)
        assert "error" in out and not waits(out), out
        assert "webhook" not in json.dumps(out)
    out = client.post("/api/rpc", json={"jsonrpc": "2.0", "id": 1, "method": "command.execute", "params": {"command": "preset.resolve", "params": call}},
                      headers={LOCAL_HEADER: "1", "x-formencoder-source": "engine"}).json()
    assert "error" in out and "webhook" not in json.dumps(out), out


SERVICE_ONLY = {"preset.resolve": "preset_resolve", "family.resolved": "family_resolved", "publish.result": "publish_result"}
SERVICE_CALLS = [("family.resolved", {"output": "o-none", "error": "x"}), ("publish.result", {"output": "o-none", "results": [{"ok": True}]})]


@pytest.mark.parametrize("command,params", SERVICE_CALLS)
@pytest.mark.parametrize("source", ["agent", "mcp:agent", "cli", "ui", "test", "desktop"])
def test_only_the_engine_hands_back_service_answers(command, params, source):
    from app.engine import rpc as engine_rpc

    with pytest.raises(engine_rpc.RpcError) as raised:
        asyncio.run(engine_rpc.execute(command, params, source))
    assert "internal to the engine" in str(raised.value)
    with pytest.raises(engine_rpc.RpcError):
        asyncio.run(engine_rpc.batch([{"command": command, "params": params}], None, False, source))


@pytest.mark.parametrize("command,params", SERVICE_CALLS)
def test_an_outside_caller_cannot_hand_back_service_answers(client, allowed, command, params):
    for method, body in (("command.execute", {"command": command, "params": params}), ("command.batch", {"steps": [{"command": command, "params": params}], "atomic": False})):
        for source in ("cli", "engine"):
            out = client.post("/api/rpc", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": body}, headers={LOCAL_HEADER: "1", "x-formencoder-source": source}).json()
            assert "error" in out and not waits(out), out
            assert "internal to the engine" in out["error"]["message"], out


def test_engine_service_commands_are_not_offered_to_agents():
    import fe_core

    from conftest import REPO, tool_catalogue

    engine = fe_core.Engine()
    listed = {r["id"] for r in json.loads(engine.command_list(None, False))}
    tools = {t["name"] for t in tool_catalogue()}
    manifest = json.loads((REPO / "agents" / "manifest.json").read_text(encoding="utf-8"))
    docs = [doc.read_text(encoding="utf-8") for doc in (REPO / ".claude" / "skills" / "formencoder-harness" / "references").glob("*.md")]
    for command, tool in SERVICE_ONLY.items():
        assert command not in listed and not engine.is_command(command), command
        with pytest.raises(ValueError):
            engine.describe(command)
        assert tool not in tools, tool
        assert not any(tool in v for v in manifest["mcp"].values() if isinstance(v, list)), tool
        assert not any(f"`{command}`" in d for d in docs), command


def test_a_formcut_link_keeps_the_preset_id_and_refuses_an_unknown_preset():
    from app.engine import rpc as engine_rpc

    row = asyncio.run(engine_rpc.execute("preset.get", {"preset": "system/youtube-1080p"}, "test"))
    assert asyncio.run(engine_rpc._preset_id(row["name"])) == row["id"]
    assert asyncio.run(engine_rpc._preset_id("")) is None
    with pytest.raises(engine_rpc.RpcError, match="no preset"):
        asyncio.run(engine_rpc.dispatch("family.linkFormcut", {"preset": "user/not-a-preset-anywhere"}, "ui"))


def test_a_formcut_export_for_a_preset_that_publishes_waits_for_the_person(client, allowed, sends_off):
    import hashlib
    import hmac
    import time

    from app.agent import approvals
    from app.engine import links

    kept = links.read()
    links._write({**kept, "formcut": {"hook": "h1", "secret": "s3cret", "formcutUrl": "http://127.0.0.1:1", "preset": sends_off, "folder": "", "start": True, "received": 0, "last": None}})
    data = b"exported"
    payload = json.dumps({"event": "export.finished", "export": {"name": "cut.mp4", "sha256": hashlib.sha256(data).hexdigest()}})
    stamp = str(int(time.time()))
    signature = "sha256=" + hmac.new(b"s3cret", stamp.encode() + b"." + payload.encode(), hashlib.sha256).hexdigest()
    try:
        r = client.post("/api/family/hooks/formcut", data={"payload": payload}, files={"file": ("cut.mp4", data, "video/mp4")},
                        headers={"x-formcut-timestamp": stamp, "x-formcut-signature": signature})
        got = r.json()
        assert r.status_code == 200, got
        assert got.get("pendingApproval") in approvals.pending, got
        assert "queued" not in got
    finally:
        links._write(kept)
