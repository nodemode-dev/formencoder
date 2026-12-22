from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from ..core import discovery
from . import client

_name = {"value": os.environ.get("FORMENCODER_AGENT_NAME", "")}
_profile = {"value": os.environ.get("FORMENCODER_MCP_PROFILE", "")}
_session = {"value": ""}
_inside = {"session": None, "hello": ""}


def _url() -> str | None:
    explicit = os.environ.get("FORMENCODER_MCP_URL", "").strip()
    if explicit:
        return explicit
    base = discovery.running_engine()
    return f"{base}/mcp" if base else None


def _started_url() -> str | None:
    base = client.engine_url()
    return f"{base}/mcp" if base else None


def _route():
    from fastapi import FastAPI

    from ..routers import mcp

    app = FastAPI()
    app.include_router(mcp.router)

    async def with_profile(scope, receive, send):
        scope["query_string"] = urllib.parse.urlencode({"profile": _profile["value"]}).encode() if _profile["value"] else b""
        await app(scope, receive, send)

    return with_profile


def _answer_inside(line: str, version: str) -> str | None:
    try:
        if _inside["session"] is None:
            import engine_mcp

            _inside["session"] = engine_mcp.Session("FormEncoder", _route, str, dict)
        _inside["session"].version = version
        return _inside["session"].ask_inside(line).strip()
    except ImportError:
        return None


def _headers(version: str) -> dict:
    h = client.headers(_name["value"] or "mcp:agent")
    h["MCP-Protocol-Version"] = version
    if _profile["value"]:
        h["x-formencoder-mcp-profile"] = _profile["value"]
    return h


def _join(url: str, version: str) -> None:
    hello, _inside["hello"] = _inside["hello"], ""
    if not hello:
        return
    req = urllib.request.Request(url, data=hello.encode(), method="POST", headers=_headers(version))
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            _session["value"] = r.headers.get("Mcp-Session-Id") or ""
    except (urllib.error.URLError, OSError):
        pass


def forward(line: str) -> str | None:
    try:
        msg = json.loads(line)
    except ValueError:
        return json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
    params = msg.get("params") or {}
    if msg.get("method") == "initialize" and not _name["value"]:
        _name["value"] = "mcp:" + str((params.get("clientInfo") or {}).get("name") or "agent")
    version = (params.get("_meta") or {}).get("io.modelcontextprotocol/protocolVersion") or params.get("protocolVersion") or "2025-11-25"
    url = _url()
    if not url and msg.get("id") is not None:
        answer = _answer_inside(line, version) if msg.get("method") != "tools/call" else None
        if answer:
            _inside["hello"] = line if msg.get("method") == "initialize" else _inside["hello"]
            return answer
        url = _started_url()
    if not url:
        if msg.get("id") is None:
            return None
        return json.dumps({"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32000, "message": "The formencoder engine is not running and could not be started: run ./formencoder boot in the formencoder folder (or open the desktop app), then retry."}})
    if msg.get("method") != "initialize":
        _join(url, version)
    h = _headers(version)
    if _session["value"] and msg.get("method") != "initialize":
        h["Mcp-Session-Id"] = _session["value"]
    req = urllib.request.Request(url, data=line.encode(), method="POST", headers=h)
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            body = r.read().decode()
            issued = r.headers.get("Mcp-Session-Id") if msg.get("method") == "initialize" else None
            if issued:
                _session["value"] = issued
    except urllib.error.HTTPError as exc:
        body = exc.read().decode() or ""
    except (urllib.error.URLError, OSError) as exc:
        print(f"[formencoder mcp] the engine is not answering at {url}: {exc}", file=sys.stderr, flush=True)
        if msg.get("id") is None:
            return None
        return json.dumps({"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32000, "message": f"The formencoder engine stopped answering ({exc}). Start it with ./formencoder boot and retry."}})
    if msg.get("id") is None:
        return None
    return body.strip() or None


def main() -> None:
    args = sys.argv[1:]
    if args and args[0] == "mcp":
        args = args[1:]
    for i, a in enumerate(args):
        if a == "--profile" and i + 1 < len(args):
            _profile["value"] = args[i + 1]
        elif a.startswith("--profile="):
            _profile["value"] = a.split("=", 1)[1]
    for line in sys.stdin:
        if not line.strip():
            continue
        out = forward(line)
        if out:
            sys.stdout.write(out + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
