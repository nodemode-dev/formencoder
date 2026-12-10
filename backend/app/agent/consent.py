from __future__ import annotations

import asyncio
import contextlib
import json
import re
import secrets
import time

from ..core import config, seal
from ..engine.host import host
from . import paths

TOKENS: set[str] = set()
ALWAYS_TOOLS: set[str] = set()
_declined: dict[str, float] = {}
ANSWERS = ("deny", "once", "always")
ALWAYS_SCOPE = "all"
ASK_SECONDS = 90.0
DECLINE_COOLDOWN = 120.0
ASK_ARGS_MAX = 20_000
NO_ALWAYS = frozenset({
    "execute", "batch", "terminal_open", "terminal_send", "terminal_close", "extension_command",
    "command.execute", "command.batch", "batch of messages", "rpc", "plugin.run", "plugin_run", "extensions.run",
})
NO_ALWAYS_PREFIXES = ("terminal.", "terminal_")
BLOCKED = ("Outside agents are turned off (FORMENCODER_AGENTS=deny), and so are agents started inside formencoder. "
           "Only the person can change this, by starting formencoder without that setting.")
NO_WINDOW = ("No formencoder window is open to ask the person for permission. Open formencoder (./formencoder boot and the link it prints, "
             "or the desktop app) and retry, or start the agent from formencoder's Terminal panel.")
NO_ANSWER = "Nobody answered the permission request in the formencoder window within 90 seconds. Ask the person to answer it there, then retry."
DECLINED = "The person declined this call in formencoder's window. Ask them in chat what they want instead; do not retry unless they ask you to."
COOLING = "The person declined {tool} a moment ago. Ask them in chat before trying it again."
TOO_LONG = ("The arguments to {tool} are {size} characters, more than the {cap} formencoder shows the person when it asks; "
            "split the work into smaller calls.")
GONE = "The caller went away before the person answered."
SECRET_NAME = re.compile(r"(?i)(token|secret|password|passwd|passphrase|authorization|cookie|credential|api_?key|access_?key|private_?key)|^key$")
_INVISIBLE = re.compile(r"[\u0000-\u0008\u000b-\u001f\u007f​-‏‪-‮⁠-⁩﻿]")
_READ_RPC = {"command.list", "command.describe", "ui.state", "menu.bar", "frame.png", "encode.wait", "engine.info", "activity.list", "family.discover", "family.sources", "publish.destinations", "agents.approvals", "extensions.list"}


def issue() -> str:
    token = secrets.token_urlsafe(32)
    TOKENS.add(token)
    return token


def revoke(token: str | None) -> None:
    if token:
        TOKENS.discard(token)


def inapp(token: str | None) -> bool:
    return bool(token) and any(secrets.compare_digest(token, t) for t in list(TOKENS))


def forget_all() -> None:
    ALWAYS_TOOLS.clear()
    _declined.clear()


def query_command(command: str | None) -> bool:
    from ..engine.rpc import query_ids

    return bool(command) and command in query_ids()


def mutating_rpc(message) -> bool:
    if isinstance(message, list):
        return any(mutating_rpc(m) for m in message)
    if not isinstance(message, dict):
        return False
    method = message.get("method", "")
    if method in _READ_RPC:
        return False
    if method == "command.execute":
        return not query_command((message.get("params") or {}).get("command"))
    return True


def agent_name(source: str) -> str:
    return source.split(":", 1)[-1].strip()[:60] or "agent"


def may_always(tool: str) -> bool:
    return tool not in NO_ALWAYS and not tool.startswith(NO_ALWAYS_PREFIXES)


def state() -> dict:
    from . import approvals

    sealed = seal.summary([approvals.seal_state()])
    return {"policy": config.agents_policy(), "session": [], "always": sorted(ALWAYS_TOOLS), "seal": sealed, "sealBroken": sealed == "broken",
            "answers": list(ANSWERS), "alwaysScope": ALWAYS_SCOPE, "askSeconds": ASK_SECONDS, "blockedStopsTabs": True, "agentFolders": paths.granted()}


def _hidden(value):
    if isinstance(value, dict):
        return {k: "(hidden)" if SECRET_NAME.search(str(k)) and value[k] not in (None, "", [], {}) else _hidden(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_hidden(v) for v in value]
    return value


def hidden(args):
    return _hidden(args)


def _escaped(text: str) -> str:
    return _INVISIBLE.sub(lambda m: f"\\u{ord(m.group(0)):04x}", text)


def describe_args(tool: str, args) -> str:
    """Every argument in full, secret-named values hidden; refused (ValueError) rather than cut short."""
    text = json.dumps(_hidden(args if args is not None else {}), ensure_ascii=False, default=str, sort_keys=True)
    text = _INVISIBLE.sub(lambda m: f"\\u{ord(m.group(0)):04x}", text)
    if len(text) > ASK_ARGS_MAX:
        raise ValueError(TOO_LONG.format(tool=tool, size=len(text), cap=ASK_ARGS_MAX))
    return text


async def gate_for(request, source: str, token: str | None, mutating: bool, tool: str = "", args=None, outside: list[str] | None = None) -> str | None:
    asking = asyncio.ensure_future(gate(source, token, mutating, tool=tool, args=args, outside=outside))
    while True:
        done, _ = await asyncio.wait({asking}, timeout=1.0)
        if done:
            return asking.result()
        if await request.is_disconnected():
            asking.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await asking
            return GONE


async def gate(source: str, token: str | None, mutating: bool, tool: str = "", args=None, outside: list[str] | None = None) -> str | None:
    """Asks the window about one call of one tool. Outside agents only; agent tabs (their token) never ask.
    Paths outside the granted folders always ask, with deny and once only."""
    outside = list(outside or [])
    if not mutating and not outside:
        return None
    if config.agents_policy() == "deny":
        return BLOCKED
    if inapp(token):
        return None
    tool = tool or "rpc"
    if not outside and tool in ALWAYS_TOOLS and may_always(tool):
        return None
    if _declined.get(tool, 0) > time.monotonic():
        return COOLING.format(tool=tool)
    try:
        shown = describe_args(tool, args)
    except ValueError as exc:
        return str(exc)
    if not host.bus.windows():
        return NO_WINDOW
    offers = ["deny", "once"] + (["always"] if may_always(tool) and not outside else [])
    what = f"use {tool} with {shown}"
    outside = [_escaped(o) for o in outside]
    if outside:
        what += f"; it names files or folders outside the agent folders: {', '.join(outside)}"
    question = {"type": "consent", "client": source, "detail": tool, "tool": tool, "args": shown, "outside": outside, "agent": _escaped(agent_name(source)),
                "agentSelfReported": True, "what": what, "answers": offers, "alwaysScope": ALWAYS_SCOPE}
    reply = await host.bus.ask_window(question, timeout=ASK_SECONDS)
    if not reply:
        return NO_ANSWER
    if reply.get("allow"):
        if reply.get("remember") == "always" and not reply.get("once") and "always" in offers:
            ALWAYS_TOOLS.add(tool)
        return None
    _declined[tool] = time.monotonic() + DECLINE_COOLDOWN
    return DECLINED
