import json
import os
import stat

import pytest

from conftest import INAPP_HEADER, LOCAL_HEADER, MCP_PATH, inapp_token, set_policy

CODE = "launcher-code-0123456789abcdef"
NO_WINDOW = "No formencoder window is open"


def _rpc(client, method, params=None, headers=None, rid=1):
    r = client.post(MCP_PATH, json={"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}, headers=headers or {})
    assert r.status_code == 200, r.text
    return r.json()


def call(client, name, args, headers=None, agent="standard-test-agent"):
    _rpc(client, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": agent, "version": "1"}}, headers)
    return _rpc(client, "tools/call", {"name": name, "arguments": args}, headers, rid=2)["result"]


def said(result):
    return " ".join(c.get("text", "") for c in result.get("content", []) if isinstance(c, dict))


@pytest.fixture(autouse=True)
def fresh_consent(monkeypatch):
    from app.agent import approvals, consent

    monkeypatch.setattr(approvals, "WAIT", 0.05)

    for name in ("ALWAYS_TOOLS", "_declined"):
        if hasattr(consent, name):
            getattr(consent, name).clear()
    set_policy("ask")
    yield
    for name in ("ALWAYS_TOOLS", "_declined"):
        if hasattr(consent, name):
            getattr(consent, name).clear()
    set_policy("ask")


def with_window(monkeypatch, answer):
    from app.engine.host import host

    asked = []

    async def ask_window(message, timeout=0):
        asked.append(dict(message, timeout=timeout))
        return answer

    monkeypatch.setattr(host.bus, "windows", lambda: ["window"])
    monkeypatch.setattr(host.bus, "ask_window", ask_window)
    return asked


def agent_headers():
    from app.core import window_key

    return {getattr(window_key, "AGENT_HEADER", "x-formencoder-agent-key"): getattr(window_key, "AGENT_KEY", "none")}


@pytest.fixture
def agent(app, client):
    from fastapi.testclient import TestClient

    from conftest import own_origin

    return TestClient(app, base_url=own_origin(), headers=agent_headers())


# The guard: deny by default, signed URLs open element reads only


@pytest.mark.parametrize("path", ["/api/fs/file?path=/etc/hosts", "/api/fs/list?path=/", "/api/fs/roots", "/api/system", "/api/terminal/status",
                                  "/api/terminal/sessions", "/api/agents/status", "/api/agents/consent", "/api/notices", "/api/extensions"])
def test_api_reads_need_the_window(bare, path):
    assert bare.get(path).status_code == 403


def test_health_version_and_the_window_page_stay_open(bare):
    assert bare.get("/api/health").status_code == 200
    assert bare.get("/api/version").status_code == 200
    assert bare.get("/api/extensions/files/none/0/x.js").status_code != 403


def _canonical(query: str) -> str:
    from urllib.parse import parse_qsl

    pairs = sorted([k, v] for k, v in parse_qsl(query, keep_blank_values=True) if k not in ("fex", "fes"))
    return json.dumps(pairs, ensure_ascii=False, separators=(",", ":"))


def signed(path: str, exp: int | None = None, sign_as: str | None = None, key: bytes | None = None) -> str:
    import base64
    import hashlib
    import hmac as hm
    import time
    from urllib.parse import unquote

    from app.core import window_key

    exp = int(time.time()) + 300 if exp is None else exp
    bare_path, _, query = path.partition("?")
    signing = key if key is not None else window_key.SIGNING_KEY
    digest = hm.new(signing, f"{exp}\n{unquote(sign_as or bare_path)}\n{_canonical(query)}".encode(), hashlib.sha256).digest()
    sig = base64.urlsafe_b64encode(digest).decode().rstrip("=")
    return f"{bare_path}?{query + '&' if query else ''}fex={exp}&fes={sig}"


def test_the_window_has_no_cookie_any_more(client, bare, tmp_path):
    made = client.post("/api/window/cookie", headers={LOCAL_HEADER: "1"})
    assert made.status_code in (404, 405) and "set-cookie" not in made.headers
    picture = f"/api/fs/thumb?path={tmp_path / 'none.mp4'}"
    assert bare.get(picture, headers={"cookie": "formencoder-window=x", "sec-fetch-site": "same-origin"}).status_code == 403


def test_the_signing_key_is_given_only_to_the_window(bare, client):
    assert bare.post("/api/window/signing-key", headers={LOCAL_HEADER: "1"}).status_code == 403
    r = client.post("/api/window/signing-key", headers={LOCAL_HEADER: "1"})
    assert r.status_code == 200 and len(r.json()["key"]) >= 40


def test_a_signed_url_lets_thumbnails_and_previews_load(bare, tmp_path):
    for path in (f"/api/fs/thumb?path={tmp_path / 'none.mp4'}&at=1&width=200", "/api/preview.png?output=none&time=1.00&width=320"):
        assert bare.get(path).status_code == 403
        assert bare.get(signed(path)).status_code != 403


@pytest.mark.parametrize("path", ["/api/system", "/api/fs/file?path=/etc/hosts", "/api/fs/list?path=/", "/api/agents/status", "/api/notices"])
def test_a_signed_url_never_opens_other_reads(bare, path):
    assert bare.get(signed(path)).status_code == 403


def test_a_signature_is_bound_to_its_path_and_query(bare, tmp_path):
    url = signed(f"/api/fs/thumb?path={tmp_path / 'a.mp4'}&width=200")
    assert bare.get(url).status_code != 403
    assert bare.get(url.replace("a.mp4", "b.mp4")).status_code == 403
    assert bare.get(url + "&at=9").status_code == 403
    assert bare.get(signed("/api/preview.png?output=x", sign_as="/api/fs/thumb")).status_code == 403


def test_a_signed_url_expires_and_cannot_be_made_long_lived(bare):
    import time

    from app.core import window_key

    now = int(time.time())
    assert bare.get(signed("/api/preview.png?output=x", exp=now - 1)).status_code == 403
    assert bare.get(signed("/api/preview.png?output=x", exp=now + window_key.SIGNED_MAX + 60)).status_code == 403


def test_a_signature_with_odd_characters_is_refused_not_an_error(bare):
    import time

    assert bare.get(f"/api/preview.png?output=x&fex={int(time.time()) + 300}&fes=%C3%A9").status_code == 403


def test_a_signed_url_never_unlocks_a_write(bare, tmp_path):
    assert bare.post(signed("/api/fs/mkdir"), json={"path": str(tmp_path / "x")}, headers={LOCAL_HEADER: "1"}).status_code == 403


def test_the_signing_key_is_per_boot_and_not_the_window_key():
    from app.core import window_key

    assert len(window_key.SIGNING_KEY) == 32 and window_key.SIGNING_KEY not in window_key.KEY.encode()


def test_the_access_log_never_shows_a_signature():
    import logging

    from app.core import window_key

    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                               ("127.0.0.1:1", "GET", "/api/preview.png?output=x&fex=1&fes=SECRETSIG", "1.1", 200), None)
    window_key.HideSignatures().filter(record)
    assert "SECRETSIG" not in record.getMessage()


def test_the_server_signature_matches_the_window(tmp_path):
    import shutil
    import subprocess
    from pathlib import Path

    from app.core import window_key

    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    source = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "engine" / "signed-url.ts").read_text(encoding="utf-8")
    source = source.replace("import { signingKey } from './window-key';", "const signingKey = (): Uint8Array | null => (globalThis as any).__key;")
    module = tmp_path / "signed-url.ts"
    module.write_text(source, encoding="utf-8")
    url = "/api/fs/thumb?path=%2Ftmp%2Fa%20b%C3%A9.mp4&width=200&at=1&q=x+y"
    script = (f"import {{ signedUrl }} from {json.dumps(module.as_uri())};\n"
              f"(globalThis as any).__key = Uint8Array.from({json.dumps(list(window_key.SIGNING_KEY))});\n"
              f"console.log(signedUrl({json.dumps(url)}));\n")
    runner = tmp_path / "run.ts"
    runner.write_text(script, encoding="utf-8")
    out = subprocess.run([node, str(runner)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = out.stdout.strip()
    path, _, query = got.partition("?")
    assert window_key._signed_read({"method": "GET", "path": "/api/fs/thumb", "query_string": query.encode()}) is True


def test_a_claim_code_is_forgotten_once_the_engine_answers():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "engine" / "window-key.ts").read_text(encoding="utf-8")
    assert "removeItem(CLAIM_STORE)" in source


# The agent key: its own credential, scoped to /mcp and the command line route


def test_mcp_and_the_command_route_need_a_key(bare, agent):
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}}}
    assert bare.post(MCP_PATH, json=body).status_code == 403
    assert bare.post(MCP_PATH, json=body, headers={"x-formencoder-agent-key": "not-the-key"}).status_code == 403
    assert agent.post(MCP_PATH, json=body).status_code == 200
    rpc = {"jsonrpc": "2.0", "id": 1, "method": "command.list", "params": {}}
    assert bare.post("/api/rpc", json=rpc, headers={LOCAL_HEADER: "1"}).status_code == 403
    assert agent.post("/api/rpc", json=rpc, headers={LOCAL_HEADER: "1"}).status_code == 200


def test_an_agent_tab_token_opens_mcp(bare):
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}}}
    assert bare.post(MCP_PATH, json=body, headers={INAPP_HEADER: inapp_token()}).status_code == 200


@pytest.mark.parametrize("method,path", [("GET", "/api/fs/file?path=/etc/hosts"), ("GET", "/api/agents/status"), ("POST", "/api/window/ticket"),
                                         ("POST", "/api/window/signing-key"), ("POST", "/api/agents/forget"), ("POST", "/api/agents/folders"), ("GET", "/api/system")])
def test_the_agent_key_reaches_nothing_else(agent, method, path):
    assert agent.request(method, path, json={}, headers={LOCAL_HEADER: "1"}).status_code == 403


def test_the_agent_key_file_is_for_this_user_and_differs_from_the_window_key(client):
    from app.core import config, window_key

    path = window_key.agent_key_path(config.data_dir())
    assert path.read_text(encoding="utf-8") == window_key.AGENT_KEY != window_key.KEY
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_withdrawing_leaves_another_engines_key(tmp_path):
    from app.core import window_key

    window_key.agent_key_path(tmp_path).write_text("another-engine", encoding="utf-8")
    window_key.withdraw_agent_key(tmp_path)
    assert window_key.agent_key_path(tmp_path).read_text(encoding="utf-8") == "another-engine"
    window_key.write_agent_key(tmp_path)
    window_key.withdraw_agent_key(tmp_path)
    assert not window_key.agent_key_path(tmp_path).exists()


def test_the_command_line_and_the_bridge_send_the_agent_key(monkeypatch, tmp_path):
    from app.agent import client as cli
    from app.core import window_key

    monkeypatch.setenv("FORMENCODER_DATA_DIR", str(tmp_path))
    window_key.write_agent_key(tmp_path)
    assert cli.headers("cli")[window_key.AGENT_HEADER] == window_key.AGENT_KEY


# The window key: claimed only with the launcher's code


@pytest.fixture
def claimable(monkeypatch):
    from app.core import window_key

    monkeypatch.setattr(window_key, "CLAIM_DIGEST", window_key._digest(CODE), raising=False)
    monkeypatch.setattr(window_key, "STATE", {"claimed": False, "secondClaim": False})
    monkeypatch.delenv(window_key.STDOUT_ENV, raising=False)
    return CODE


def test_no_first_come_claim(bare, claimable):
    from app.core import window_key

    for body in (None, {}, {"code": ""}, {"code": "wrong"}, {"code": CODE + "x"}):
        r = bare.post("/api/window/key", json=body, headers={LOCAL_HEADER: "1"})
        assert r.status_code == 403 and window_key.KEY not in r.text
    assert window_key.STATE["claimed"] is False
    r = bare.post("/api/window/key", json={"code": CODE}, headers={LOCAL_HEADER: "1"})
    assert r.status_code == 200 and r.json()["key"] == window_key.KEY
    assert bare.post("/api/window/key", json={"code": CODE}, headers={LOCAL_HEADER: "1"}).status_code == 409


def test_no_launcher_code_means_no_claim(bare, monkeypatch):
    from app.core import window_key

    monkeypatch.setattr(window_key, "CLAIM_DIGEST", "", raising=False)
    monkeypatch.setattr(window_key, "STATE", {"claimed": False, "secondClaim": False})
    assert bare.post("/api/window/key", json={"code": "anything"}, headers={LOCAL_HEADER: "1"}).status_code == 404


def test_the_desktop_handoff_closes_the_claim(bare, claimable, monkeypatch):
    monkeypatch.setenv("FORMENCODER_WINDOW_KEY_STDOUT", "1")
    assert bare.post("/api/window/key", json={"code": CODE}, headers={LOCAL_HEADER: "1"}).status_code == 404


def test_the_launcher_code_is_kept_only_as_a_digest():
    from app.core import window_key

    assert getattr(window_key, "CLAIM_ENV", "FORMENCODER_WINDOW_CLAIM") not in os.environ
    assert CODE not in json.dumps({k: str(v) for k, v in vars(window_key).items() if not k.startswith("__")})


# The tool contract


def test_every_tool_has_a_title_and_four_boolean_hints(client):
    tools = _rpc(client, "tools/list")["result"]["tools"]
    assert len(tools) > 29
    for t in tools:
        a = t["annotations"]
        assert t.get("title") and a.get("title") and t["title"] != t["name"], t["name"]
        for hint in ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"):
            assert isinstance(a.get(hint), bool), (t["name"], hint)
        assert not (a["readOnlyHint"] and a["destructiveHint"]), t["name"]
        assert t["inputSchema"].get("additionalProperties") is False, t["name"]


def test_the_hint_helper_refuses_incomplete_or_contradictory_hints():
    from app.agent import tools

    with pytest.raises(TypeError):
        tools._tool("x", "A tool", "d", {})
    with pytest.raises(TypeError):
        tools._tool("x", "A tool", "d", {}, readOnlyHint=True, destructiveHint=True, idempotentHint=True, openWorldHint=False)
    with pytest.raises(TypeError):
        tools._tool("x", "A tool", "d", {}, readOnlyHint=1, destructiveHint=False, idempotentHint=True, openWorldHint=False)
    with pytest.raises(TypeError):
        tools._tool("x", "x", "d", {}, readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
    with pytest.raises(TypeError):
        tools._tool("x", "A tool", "d", {}, ["missing"], readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


@pytest.mark.parametrize("name,destructive", [("execute", True), ("batch", True), ("encode", True), ("terminal_open", True), ("terminal_send", True),
                                              ("terminal_close", True), ("extension_command", True), ("queue", True), ("plugin_run", True),
                                              ("history", False), ("export_settings", False), ("status", False)])
def test_destructive_classification(client, name, destructive):
    tools = {t["name"]: t for t in _rpc(client, "tools/list")["result"]["tools"]}
    assert tools[name]["annotations"]["destructiveHint"] is destructive


def test_idempotent_is_not_just_read_only(client):
    tools = {t["name"]: t for t in _rpc(client, "tools/list")["result"]["tools"]}
    assert tools["export_settings"]["annotations"]["idempotentHint"] is True
    assert tools["export_settings"]["annotations"]["readOnlyHint"] is False


@pytest.mark.parametrize("args,word", [({"nonsense": 1}, "nonsense"), ({"limit": "ten"}, "limit"), ({"limit": True}, "limit")])
def test_wrong_arguments_are_a_tool_error_naming_what_it_takes(client, args, word):
    result = call(client, "list_commands", args)
    assert result.get("isError") and word in said(result) and "filter" in said(result)


def test_an_enum_value_outside_the_set_is_refused(client):
    result = call(client, "queue", {"action": "explode"})
    assert result.get("isError") and "action" in said(result)


def test_results_carry_structured_content(client):
    result = call(client, "status", {})
    assert not result.get("isError") and isinstance(result.get("structuredContent"), dict)


# Paths: granted folders, relative refused, outside asked with deny and once


def test_a_relative_path_is_refused(client):
    result = call(client, "probe", {"path": "clip.mp4"})
    assert result.get("isError") and "absolute" in said(result)


def test_a_path_outside_the_agent_folders_asks_even_to_read(client, tmp_path):
    result = call(client, "probe", {"path": str(tmp_path / "clip.mp4")})
    assert result.get("isError") and NO_WINDOW in said(result)


def test_a_path_question_offers_deny_and_once_and_shows_the_path(client, monkeypatch, tmp_path):
    asked = with_window(monkeypatch, {"allow": False})
    call(client, "probe", {"path": str(tmp_path / "clip.mp4"), "loudness": True})
    assert len(asked) == 1
    assert asked[0]["answers"] == ["deny", "once"]
    assert str(tmp_path / "clip.mp4") in asked[0]["what"] and '"loudness": true' in asked[0]["what"]


def test_the_agent_folder_needs_no_question(client):
    from app.agent import paths

    inside = str(paths.agent_dir() / "renders" / "clip.mp4")
    assert NO_WINDOW not in said(call(client, "probe", {"path": inside}))


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlink_out_of_a_granted_folder_is_outside(tmp_path):
    from app.agent import paths

    link = paths.agent_dir() / "way-out"
    if link.is_symlink():
        link.unlink()
    link.symlink_to(tmp_path)
    try:
        assert not paths.inside(str(link / "file.mp4"))
    finally:
        link.unlink()


def test_agent_folders_are_set_by_the_window_and_validated(client, tmp_path):
    from app.agent import paths

    assert client.post("/api/agents/folders", json={"agentFolders": ["relative/x"]}, headers={LOCAL_HEADER: "1"}).status_code == 400
    assert client.post("/api/agents/folders", json={"agentFolders": "not-a-list"}, headers={LOCAL_HEADER: "1"}).status_code == 400
    r = client.post("/api/agents/folders", json={"agentFolders": [str(tmp_path)]}, headers={LOCAL_HEADER: "1"})
    assert r.status_code == 200 and paths.inside(str(tmp_path / "a.mp4"))
    client.post("/api/agents/folders", json={"agentFolders": []}, headers={LOCAL_HEADER: "1"})


# Consent: per call and per tool, never per agent name


def test_always_is_per_tool_not_per_agent_name(client, monkeypatch):
    asked = with_window(monkeypatch, {"allow": True, "remember": "always"})
    assert not call(client, "history", {"action": "list"}, agent="agent-one").get("isError")
    assert not call(client, "history", {"action": "list"}, agent="someone-else").get("isError")
    assert len(asked) == 1
    call(client, "ui", {"action": "toast", "text": "hi"}, agent="agent-one")
    assert len(asked) == 2 and asked[1]["detail"] == "ui"


def test_always_is_not_written_to_disk(client, monkeypatch):
    from app.core import config

    with_window(monkeypatch, {"allow": True, "remember": "always"})
    call(client, "history", {"action": "list"})
    assert not (config.data_dir() / "agents.json").exists()


@pytest.mark.parametrize("name,args", [("execute", {"command": "queue.pause"}), ("terminal_send", {"session": "x", "text": "ls"}),
                                       ("batch", {"steps": [{"command": "queue.pause"}]})])
def test_commands_never_get_always(client, monkeypatch, name, args):
    asked = with_window(monkeypatch, {"allow": True, "remember": "always"})
    call(client, name, args)
    call(client, name, args)
    assert len(asked) == 2 and "always" not in asked[0]["answers"]


def test_the_question_shows_every_argument_in_full_and_waits_90_seconds(client, monkeypatch):
    asked = with_window(monkeypatch, {"allow": False})
    text = "x" * 5000
    call(client, "ui", {"action": "toast", "text": text})
    assert text in asked[0]["what"] and asked[0]["timeout"] == 90
    assert asked[0]["answers"] == ["deny", "once", "always"] and asked[0]["alwaysScope"] == "all"


def test_arguments_too_long_to_show_are_refused(client, monkeypatch):
    asked = with_window(monkeypatch, {"allow": True})
    result = call(client, "ui", {"action": "toast", "text": "y" * 25000})
    assert result.get("isError") and not asked and "split" in said(result)


def test_a_decline_cools_only_that_tool(client, monkeypatch):
    asked = with_window(monkeypatch, {"allow": False})
    assert call(client, "history", {"action": "list"}).get("isError")
    assert call(client, "history", {"action": "list"}).get("isError")
    assert len(asked) == 1
    call(client, "ui", {"action": "toast", "text": "x"})
    assert len(asked) == 2


def test_the_command_route_asks_per_command_with_its_arguments(agent, monkeypatch):
    asked = with_window(monkeypatch, {"allow": False})
    msg = {"jsonrpc": "2.0", "id": 1, "method": "command.execute", "params": {"command": "preset.newGroup", "params": {"name": "from the cli"}}}
    out = agent.post("/api/rpc", json=msg, headers={LOCAL_HEADER: "1"}).json()
    assert "error" in out and asked[0]["detail"] == "preset.newGroup" and "from the cli" in asked[0]["what"]


def test_the_agents_panel_lists_tools_not_agents(client, monkeypatch):
    with_window(monkeypatch, {"allow": True, "remember": "always"})
    call(client, "history", {"action": "list"}, agent="named-agent")
    state = client.get("/api/agents/status").json()["consent"]
    assert state["always"] == ["history"]
    client.post("/api/agents/forget", headers={LOCAL_HEADER: "1"})
    assert client.get("/api/agents/status").json()["consent"]["always"] == []


# Hardening from review


def test_a_result_reference_outside_an_id_is_refused(client, monkeypatch):
    asked = with_window(monkeypatch, {"allow": True})
    steps = [{"command": "settings.apply", "params": {}}, {"command": "prefs.set", "params": {"values": "$1.settings"}}]
    result = call(client, "batch", {"steps": steps})
    assert result.get("isError") and "$1.settings" in said(result) and not asked


def test_absolute_values_under_any_key_count_as_paths(client, monkeypatch, tmp_path):
    asked = with_window(monkeypatch, {"allow": False})
    call(client, "export_settings", {"output": "#1", "settings": {"effects.lut.path": str(tmp_path / "look.cube")}})
    assert asked and str(tmp_path / "look.cube") in asked[0]["what"] and asked[0]["answers"] == ["deny", "once"]


@pytest.mark.parametrize("value", [" /tmp/a.mp4", "~other/a.mp4"])
def test_oddly_written_paths_are_refused(client, value):
    result = call(client, "probe", {"path": value})
    assert result.get("isError") and "plain absolute path" in said(result)


def test_running_an_extension_over_the_command_route_never_gets_always():
    from app.agent import consent

    assert not consent.may_always("extensions.run")


def test_reading_a_terminal_this_agent_did_not_open_asks(client, monkeypatch):
    from types import SimpleNamespace

    from app.routers.terminal import hub

    monkeypatch.setitem(hub.terms, "t-person", SimpleNamespace(id="t-person", opener="ui"))
    asked = with_window(monkeypatch, {"allow": False})
    result = call(client, "terminal_read", {"session": "t-person"})
    assert result.get("isError") and len(asked) == 1 and "always" not in asked[0]["answers"]


def test_the_tools_folder_of_the_workspace_is_not_granted():
    from app.agent import paths

    assert not paths.inside(str(paths.agent_dir() / "bin" / "formencoder"))


# Terminal ownership is bound to a session the server issued, never to a name


def _session(client, agent="twin"):
    r = client.post(MCP_PATH, json={"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                    "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": agent, "version": "1"}}})
    assert r.status_code == 200
    return r.headers.get("mcp-session-id")


def _term(monkeypatch, tid, opener, session=None):
    from types import SimpleNamespace

    from app.routers.terminal import hub

    term = SimpleNamespace(id=tid, opener=opener, opener_session=session, window=False, exited=False, offset=3, read=lambda since=None: ("out", 3))
    monkeypatch.setitem(hub.terms, tid, term)
    return term


def test_an_agent_named_like_the_opener_is_still_asked_to_read_its_terminal(client, monkeypatch):
    _term(monkeypatch, "t-twin", "mcp:twin")
    asked = with_window(monkeypatch, {"allow": False})
    result = call(client, "terminal_read", {"session": "t-twin"}, headers={"x-formencoder-source": "mcp:twin"}, agent="twin")
    assert result.get("isError") and len(asked) == 1 and "always" not in asked[0]["answers"]


def test_initialize_issues_a_session_id(client):
    first, second = _session(client), _session(client)
    assert first and second and first != second and len(first) >= 32


def test_the_session_that_opened_a_terminal_reads_it_without_asking(client, monkeypatch):
    sid = _session(client)
    _term(monkeypatch, "t-own", "mcp:twin", sid)
    asked = with_window(monkeypatch, {"allow": False})
    out = _rpc(client, "tools/call", {"name": "terminal_read", "arguments": {"session": "t-own"}}, {"mcp-session-id": sid}, rid=2)["result"]
    assert not out.get("isError") and not asked


def test_a_session_id_the_server_did_not_issue_is_not_trusted(client, monkeypatch):
    _term(monkeypatch, "t-made-up", "mcp:twin", "made-up-session-id")
    asked = with_window(monkeypatch, {"allow": False})
    out = _rpc(client, "tools/call", {"name": "terminal_read", "arguments": {"session": "t-made-up"}}, {"mcp-session-id": "made-up-session-id"}, rid=2)["result"]
    assert out.get("isError") and len(asked) == 1


def test_the_stdio_bridge_echoes_the_session_id(monkeypatch):
    from app.agent import stdio

    sent = []

    class Reply:
        def __init__(self, headers):
            self.headers = headers

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b'{"jsonrpc": "2.0", "id": 1, "result": {}}'

    def urlopen(req, timeout=0):
        sent.append({k.lower(): v for k, v in req.header_items()})
        return Reply({"Mcp-Session-Id": "issued-by-the-engine"})

    monkeypatch.setattr(stdio, "_url", lambda: "http://127.0.0.1:1/mcp")
    monkeypatch.setattr(stdio.urllib.request, "urlopen", urlopen)
    monkeypatch.setitem(stdio._session, "value", "")
    stdio.forward(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"clientInfo": {"name": "x"}}}))
    stdio.forward(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}))
    assert "mcp-session-id" not in sent[0] and sent[1]["mcp-session-id"] == "issued-by-the-engine"


# Paths: every string is checked as given


@pytest.mark.parametrize("value", ["file:///etc/hosts", "concat:/a.mp4|/b.mp4", "pipe:0", "../../outside/look.cube", "a/../../b.mp4", "..\\..\\b.mp4",
                                   "subfile,,start,0,end,0,,:/etc/hosts", "data:image/png;base64,AAAA", "x:/etc/hosts", "f,/etc/hosts", "fd:3"])
def test_urls_and_parent_segments_under_any_key_are_refused(client, monkeypatch, value):
    asked = with_window(monkeypatch, {"allow": True})
    result = call(client, "export_settings", {"output": "#1", "settings": {"effects.overlay.image": value}})
    assert result.get("isError") and not asked and repr(value) in said(result)


def test_web_addresses_are_fine_in_url_arguments_and_free_text_is_not_a_path():
    from app.agent import paths

    assert paths.check({"settings": {"aspect": "16:9", "start": "00:00:05", "frames": "1,2,3"}}) == (None, [])
    assert paths.address_refusal({"path": "C:\\media\\a.mp4"}) is None and paths.address_refusal({"path": "C:/media/a.mp4"})

    assert paths.check({"publish": [{"type": "webhook", "url": "https://example.com/hook", "secret": "s"}]}) == (None, [])
    assert paths.check({"text": "see note: ../readme and file:x"}) == (None, [])


@pytest.mark.parametrize("folders", [[" /tmp/a"], ["/tmp/a "], ["/tmp/a/../b"]])
def test_agent_folders_are_refused_not_tidied(folders):
    from app.agent import paths

    with pytest.raises(ValueError):
        paths.choose(folders)


# Secrets: the person sees that one is there, never approves blind


def test_a_secret_shows_its_length_and_fingerprint_not_its_value(client, monkeypatch):
    import hashlib

    asked = with_window(monkeypatch, {"allow": False})
    call(client, "execute", {"command": "prefs.set", "params": {"values": {"youtubeToken": "abc-secret-123"}}})
    what = asked[0]["what"]
    assert "abc-secret-123" not in what and "14 characters" in what and hashlib.sha256(b"abc-secret-123").hexdigest()[:8] in what


def test_content_nested_under_a_secret_name_stays_visible():
    from app.agent import consent

    shown = consent.describe_args("x", {"credentials": {"region": "eu-west", "secretKey": "xyz-123"}, "command": "queue.pause"})
    assert "eu-west" in shown and "queue.pause" in shown and "xyz-123" not in shown


def test_a_call_carrying_a_secret_never_gets_always(client, monkeypatch):
    from app.agent import consent, paths

    consent.ALWAYS_TOOLS.add("encode")
    asked = with_window(monkeypatch, {"allow": False})
    source = str(paths.agent_dir() / "in.mp4")
    call(client, "encode", {"paths": [source], "settings": {"publish": [{"type": "webhook", "url": "https://example.com/hook", "secret": "hook-secret-1"}]}})
    assert len(asked) == 1 and "always" not in asked[0]["answers"] and "hook-secret-1" not in asked[0]["what"]


def test_logs_mask_secrets_fully():
    from app.agent import consent

    logged = json.dumps(consent.hidden({"password": "pw-123", "nested": {"accessToken": "tok-456"}}))
    assert "pw-123" not in logged and "tok-456" not in logged and "(hidden)" in logged


def test_an_approval_request_never_holds_a_secret_value(monkeypatch):
    import asyncio

    from app.agent import approvals

    async def run():
        return None

    async def go():
        request, _ = approvals._register("mcp:x", "encode", ["why"], {"publish": [{"type": "ftp", "password": "ftp-pw-789"}]}, run)
        approvals.pending.pop(request["id"], None)
        return request

    request = asyncio.run(go())
    assert "ftp-pw-789" not in json.dumps(request) and "secret supplied" in json.dumps(request)


RISKY = ("prefs.", "shortcuts.", "watch.", "plugin.", "terminal.", "extensions.", "queue.autoEncodeWatch", "family.linkFormcut", "lut.install",
         "queue.setOutput", "queue.save", "preset.export", "preset.import")


def test_no_catalogue_command_that_changes_settings_schedules_installs_or_runs_code_can_get_always(client):
    import fe_core

    from app.agent import consent

    _rpc(client, "tools/list")
    rows = json.loads(fe_core.Engine().command_list(None, True))
    risky = [r for r in rows if r.get("mcpName") and str(r["id"]).startswith(RISKY)]
    assert len(risky) > 10
    assert [r["mcpName"] for r in risky if consent.may_always(r["mcpName"], {})] == []
    assert [r["id"] for r in risky if consent.may_always("execute", {"command": r["id"]})] == []


@pytest.mark.parametrize("name,args", [("queue", {"action": "setOutput"}), ("presets", {"action": "export"}), ("watch_folder", {"action": "scan"}),
                                       ("family", {"action": "linkFormcut"})])
def test_curated_tools_get_no_always_for_risky_actions(client, name, args):
    from app.agent import consent

    assert not consent.may_always(name, args)
    assert consent.may_always("history", {"action": "undo"}) and consent.may_always("queue", {"action": "pause"})


def test_the_question_escapes_characters_that_do_not_show(client, monkeypatch):
    asked = with_window(monkeypatch, {"allow": False})
    call(client, "ui", {"action": "toast", "text": "ok‮gnp.exe⁦"}, agent="ｆｕｌｌ​width")
    what = asked[0]["what"]
    assert "‮" not in what and "\\u202e" in what and "⁦" not in what and "\\u2066" in what


def test_at_most_four_questions_wait_at_once(monkeypatch):
    import asyncio

    from app.agent import consent
    from app.engine.host import host

    release = asyncio.Event

    async def go():
        gate_open = release()

        async def ask_window(message, timeout=0):
            await gate_open.wait()
            return {"allow": False}

        monkeypatch.setattr(host.bus, "windows", lambda: ["window"])
        monkeypatch.setattr(host.bus, "ask_window", ask_window)
        waiting = [asyncio.ensure_future(consent.gate("mcp:x", None, True, tool=f"tool{i}", args={})) for i in range(4)]
        await asyncio.sleep(0.05)
        fifth = await consent.gate("mcp:x", None, True, tool="tool5", args={})
        gate_open.set()
        await asyncio.gather(*waiting)
        return fifth

    assert "already waiting" in asyncio.run(go())


@pytest.mark.parametrize("name", ["api_token", "github_password", "stripe-secret", "access_key", "apiKey", "x-api-key", "privateKey", "client_secret",
                                  "youtubeToken", "basic_auth", "bearer", "session_cookie", "aws_credentials", "passwd", "Authorization"])
def test_secret_names_by_their_last_parts(name):
    from app.agent import consent

    assert consent.secret_name(name)
    shown = consent.describe_args("x", {name: "s3cret-value-9"})
    assert "s3cret-value-9" not in shown and "14 characters" in shown
    assert "s3cret-value-9" not in json.dumps(consent.hidden({name: "s3cret-value-9"}))
    assert consent.carries_secret({"outer": [{name: "s3cret-value-9"}]})


@pytest.mark.parametrize("name", ["keys", "secretary", "author", "monkey", "keyframe", "region"])
def test_names_that_are_not_secrets(name):
    from app.agent import consent

    assert not consent.secret_name(name)
    assert "plain-value-7" in consent.describe_args("x", {name: "plain-value-7"})
    assert "plain-value-7" in json.dumps(consent.hidden({name: "plain-value-7"}))


@pytest.mark.parametrize("name", ["token_expiry_raw", "password_hint", "tokenCount", "api_key_id", "AuthHeaderValue", "secret_key_file"])
def test_a_secret_word_anywhere_in_the_name_fails_closed(name):
    from app.agent import consent

    assert consent.secret_name(name)
    assert "s3cret-value-9" not in json.dumps(consent.hidden({name: "s3cret-value-9"}))
    shown = consent.describe_args("x", {name: "s3cret-value-9"})
    assert "s3cret-value-9" not in shown and "14 characters" in shown
    assert consent.carries_secret({name: "s3cret-value-9"})


def test_a_bare_key_is_masked_in_logs_and_shown_by_fingerprint_in_the_question():
    from app.agent import consent

    assert "k-value-5" not in json.dumps(consent.hidden({"key": "k-value-5"}))
    shown = consent.describe_args("x", {"key": "k-value-5"})
    assert "k-value-5" not in shown and "9 characters" in shown


def test_a_list_under_a_secret_name_is_hidden_whole_and_a_dict_shows_its_keys():
    from app.agent import consent

    shown = consent.describe_args("x", {"tokens": ["t-one-1", "t-two-2"], "auth": {"user": "ana", "password": "pw-3"}})
    assert "t-one-1" not in shown and "t-two-2" not in shown and "secret supplied" in shown
    assert '"user": "ana"' in shown and "pw-3" not in shown
    assert consent.carries_secret({"tokens": ["t"]}) and not consent.carries_secret({"auth": {"user": "ana"}}) and not consent.carries_secret({"tokens": []})
