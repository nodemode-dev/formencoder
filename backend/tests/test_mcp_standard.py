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


# The guard: deny by default, the cookie opens reads only


@pytest.mark.parametrize("path", ["/api/fs/file?path=/etc/hosts", "/api/fs/list?path=/", "/api/fs/roots", "/api/system", "/api/terminal/status",
                                  "/api/terminal/sessions", "/api/agents/status", "/api/agents/consent", "/api/notices", "/api/extensions"])
def test_api_reads_need_the_window(bare, path):
    assert bare.get(path).status_code == 403


def test_health_version_and_the_window_page_stay_open(bare):
    assert bare.get("/api/health").status_code == 200
    assert bare.get("/api/version").status_code == 200
    assert bare.get("/api/extensions/files/none/0/x.js").status_code != 403


def test_the_cookie_is_only_given_to_the_window(bare, client):
    assert bare.post("/api/window/cookie", headers={LOCAL_HEADER: "1"}).status_code == 403
    r = client.post("/api/window/cookie", headers={LOCAL_HEADER: "1"})
    assert r.status_code == 200
    assert "httponly" in r.headers["set-cookie"].lower() and "samesite=strict" in r.headers["set-cookie"].lower()


def test_the_cookie_opens_reads_only(bare, tmp_path):
    from app.core import window_key

    cookie = {"cookie": f"{window_key.COOKIE}={window_key.cookie_value()}"}
    picture = f"/api/fs/thumb?path={tmp_path / 'none.mp4'}"
    assert bare.get(picture, headers=cookie).status_code == 404
    assert bare.get(picture).status_code == 403
    assert bare.get(picture, headers={**cookie, "sec-fetch-site": "same-site"}).status_code == 403
    assert bare.get("/api/system", headers=cookie).status_code == 403
    assert bare.get("/api/fs/file?path=/etc/hosts", headers=cookie).status_code == 403
    assert bare.post("/api/fs/mkdir", json={"path": str(tmp_path / "x")}, headers={LOCAL_HEADER: "1", **cookie}).status_code == 403
    assert bare.get(picture, headers={"cookie": f"{window_key.COOKIE}=forged"}).status_code == 403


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
                                         ("POST", "/api/window/cookie"), ("POST", "/api/agents/forget"), ("POST", "/api/agents/folders"), ("GET", "/api/system")])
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


def test_secret_named_arguments_are_hidden(client, monkeypatch):
    asked = with_window(monkeypatch, {"allow": False})
    call(client, "execute", {"command": "prefs.set", "params": {"values": {"youtubeToken": "abc-secret-123"}}})
    assert "abc-secret-123" not in asked[0]["what"] and "(hidden)" in asked[0]["what"]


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
