import asyncio
import json

import pytest

from conftest import LOCAL_HEADER, make_clip, set_policy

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
        row = asyncio.run(engine_rpc.execute("preset.resolve", {"command": "preset.update", "params": params}, "test"))
        assert row["settings"]["format"] == "h264" and row["settings"]["publish"][0]["type"] == "youtube"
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
    row = asyncio.run(engine_rpc.execute("preset.resolve", {"command": "preset.import", "params": {"path": "~/Sends.fepreset"}}, "test"))
    assert row["settings"]["publish"][0]["type"] == "webhook"


def test_resolving_preset_settings_is_a_query():
    import fe_core

    rows = {r["id"]: r for r in json.loads(fe_core.Engine().command_list(None, False))}
    assert rows["preset.resolve"]["query"] is True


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
