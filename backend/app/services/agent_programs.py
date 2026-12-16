from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from ..core import config
from . import agent_extra, agent_lookup, providers

agent_extra.register(agent_lookup)
BINS = {"claude": "claude", "codex": "codex", "cursor": "cursor-agent", "antigravity": "agy", "grok": "grok", "opencode": "opencode", "ollama": "ollama"}
PROGRAMS = {kind: {"bin": BINS[kind], "title": agent_extra.TITLES[kind]} for kind in agent_extra.KINDS}
OVERRIDES = {kind: (f"FORMENCODER_{kind.upper()}_BIN",) for kind in agent_extra.KINDS}
OWN_FOLDER = ("antigravity", "grok", "opencode")
MCP_FILES = {"antigravity": (".agents", "mcp_config.json"), "grok": ("", ".mcp.json"), "opencode": ("", "opencode.json")}
SERVERS_KEY = {"opencode": "mcp"}
ENV_KEY = {"opencode": "environment"}
OPENCODE_SCHEMA = "https://opencode.ai/config.json"
GROK_PLAN = "Grok Build needs a SuperGrok or X Premium+ plan to sign in; formencoder works the same without it."
OLLAMA_WAIT = 15.0
OTHERWISE = ""
TAB_ENTRY = "formencoder_tab"
TAB_FOLDERS = "agent-tabs"
TAB_GUIDE = "AGENTS.md"
TOKEN_VAR = "FORMENCODER_AGENT_TOKEN"


def install(kind: str) -> str:
    return agent_lookup.install(kind)


def base_env() -> dict:
    return {k: v for k, v in os.environ.items() if not k.startswith("FORMENCODER_")}


def child_env(path: str | None = None, base: dict | None = None, front: tuple | list = (), extra: dict | None = None) -> dict:
    return agent_lookup.child_env(path, base=base_env() if base is None else base, front=front, extra=extra, shell_timeout=10.0)


def located(kind: str, fresh: bool = False) -> agent_lookup.Found:
    found = agent_lookup.find(kind, setting=None, override_vars=OVERRIDES.get(kind, ()), shell_timeout=10.0, fresh=fresh)
    return agent_lookup.check(found, child_env(found.path), 15.0, fresh)


def usable(kind: str) -> agent_lookup.Found:
    if config.on_android():
        return agent_lookup.Found(kind, PROGRAMS[kind]["title"], error=config.not_on_android(f"The {PROGRAMS[kind]['title']} program"))
    found = located(kind)
    return found if found.state == "runs" else located(kind, True)


def said(found: agent_lookup.Found) -> str:
    return agent_lookup.sentence(found, install(found.program), OTHERWISE)


def program(kind: str) -> str | None:
    if config.on_android():
        return None
    found = located(kind)
    return found.path if found.state == "runs" else None


def tab_folder(kind: str, tab: str) -> Path:
    return config.data_dir() / TAB_FOLDERS / kind / f"{os.getpid()}-{tab}"


def _mcp_file(folder: str | os.PathLike, kind: str = "antigravity") -> Path:
    sub, name = MCP_FILES[kind]
    return Path(folder) / sub / name


def _servers(path: Path, kind: str = "antigravity") -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}") if path.exists() else {}
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get(SERVERS_KEY.get(kind, "mcpServers"), {}), dict):
        raise OSError(f"{path} is not an MCP servers file formencoder can read, so it was left alone")
    return data


def _empty(kind: str) -> dict:
    return {"$schema": OPENCODE_SCHEMA, "mcp": {}} if kind == "opencode" else {"mcpServers": {}}


def _replace(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + f".part-{os.getpid()}")
    with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(json.dumps(data, indent=2) + "\n")
    os.replace(part, path)


def write_tab_entry(folder: str | os.PathLike, entry: dict, guide: str | os.PathLike | None = None, kind: str = "antigravity") -> None:
    path = _mcp_file(folder, kind)
    data = _servers(path, kind) or _empty(kind)
    data.setdefault(SERVERS_KEY.get(kind, "mcpServers"), {})[TAB_ENTRY] = entry
    _replace(path, data)
    if guide and Path(guide).is_file():
        (Path(folder) / TAB_GUIDE).write_text(Path(guide).read_text(encoding="utf-8"), encoding="utf-8")


def clear_tab_folder(folder: str | os.PathLike, guide: str | os.PathLike | None = None, kind: str = "antigravity") -> None:
    base = Path(folder)
    if base.parent.parent.name != TAB_FOLDERS:
        return
    path = _mcp_file(base, kind)
    try:
        if path.exists() and _servers(path, kind) == _empty(kind):
            path.unlink()
        if path.parent != base and path.parent.is_dir():
            path.parent.rmdir()
        copy = base / TAB_GUIDE
        if copy.is_file() and guide and Path(guide).is_file() and copy.read_text(encoding="utf-8") == Path(guide).read_text(encoding="utf-8"):
            copy.unlink()
        base.rmdir()
    except (OSError, ValueError):
        return


def remove_tab_entry(folder: str | os.PathLike, token: str | None, kind: str = "antigravity") -> None:
    if not token:
        return
    path = _mcp_file(folder, kind)
    servers = SERVERS_KEY.get(kind, "mcpServers")
    try:
        data = _servers(path, kind)
        entry = data.get(servers, {}).get(TAB_ENTRY)
        if not isinstance(entry, dict) or (entry.get(ENV_KEY.get(kind, "env")) or {}).get(TOKEN_VAR) != token:
            return
        del data[servers][TAB_ENTRY]
        _replace(path, data)
    except (OSError, ValueError):
        return


def status(kind: str, fresh: bool = False) -> dict:
    title = PROGRAMS[kind]["title"]
    if config.on_android():
        return {"installed": False, "version": None, "install": "", "signedIn": None, "title": title, "label": title, "program": PROGRAMS[kind]["bin"],
                "finding": "missing", "said": config.not_on_android(f"The {title} program", "Agents that run in Termux are in the Termux panel.")}
    found = located(kind, fresh)
    out = agent_lookup.answer(found, install(kind), OTHERWISE) | {"signedIn": None, "install": install(kind), "title": title, "label": title, "program": PROGRAMS[kind]["bin"]}
    if kind == "grok" and found.state != "runs":
        out["said"] = f"{out.get('said') or ''} {GROK_PLAN}".strip()
    if kind == "ollama":
        address = ollama_entry().get("base_url") or ""
        if address and providers.answers({"id": "ollama", "name": "Ollama", "kind": "preset", "base_url": address}):
            out["server"] = address
            if found.state != "runs":
                out["said"] = f"An Ollama server answers at {address}. Choose Ollama in Preferences, Providers to use its models in the Assistant."
    return out


def ollama_entry() -> dict:
    return providers.find(providers.normalised(providers.section("providers")), "ollama") or {}


def ollama_argv(path: str) -> list[str]:
    chosen = ollama_entry().get("model")
    if chosen:
        return [path, "run", chosen]
    try:
        out = agent_lookup.run([path, "list"], child_env(path), OLLAMA_WAIT)
        rows = [line.split()[0] for line in (out.stdout or "").splitlines()[1:] if line.strip()]
    except (OSError, ValueError, subprocess.SubprocessError):
        rows = []
    return [path, "run", rows[0]] if rows else [path, "list"]
