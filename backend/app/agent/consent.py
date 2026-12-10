from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import re
import secrets
import time
import unicodedata

from ..core import config, seal
from ..engine.host import host
from . import paths

TOKENS: set[str] = set()
SESSIONS: dict[str, float] = {}
MAX_SESSIONS = 1000
ALWAYS_TOOLS: set[str] = set()
_declined: dict[str, float] = {}
ANSWERS = ("deny", "once", "always")
ALWAYS_SCOPE = "all"
ASK_SECONDS = 90.0
DECLINE_COOLDOWN = 120.0
ASK_ARGS_MAX = 20_000
MAX_WAITING = 4
_waiting = {"count": 0}
NO_ALWAYS = frozenset({
    "execute", "batch", "terminal_open", "terminal_send", "terminal_close", "extension_command",
    "command.execute", "command.batch", "batch of messages", "rpc", "plugin.run", "plugin_run", "extensions.run",
})
NO_ALWAYS_PREFIXES = ("terminal.", "terminal_")
NO_ALWAYS_COMMANDS = frozenset({"queue.autoEncodeWatch", "family.linkFormcut", "lut.install", "queue.setOutput", "queue.save", "preset.export",
                                "preset.import"})
NO_ALWAYS_COMMAND_PREFIXES = ("prefs.", "shortcuts.", "watch.", "plugin.", "terminal.", "extensions.", "agents.", "approvals.", "command.")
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
BUSY = f"{MAX_WAITING} permission questions are already waiting in the formencoder window. Wait for the person to answer them, then retry."
SECRET_WORDS = frozenset({"token", "tokens", "secret", "secrets", "password", "passwords", "passwd", "passphrase", "authorization",
                          "auth", "bearer", "cookie", "cookies", "credential", "credentials"})
SECRET_PAIRS = frozenset({"apikey", "accesskey", "secretkey", "privatekey", "signingkey"})
_WORDS = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Zl", "Zp", "Co", "Cs", "Cn"})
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


def new_session() -> str:
    """An MCP session id the server issues at initialize; ownership (a terminal an agent opened) is bound to it, never to a name."""
    sid = secrets.token_urlsafe(32)
    SESSIONS[sid] = time.monotonic()
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.pop(next(iter(SESSIONS)))
    return sid


def session_of(value: str | None) -> str | None:
    """The issued session id the caller echoed, or None for a missing or unknown one."""
    if not value:
        return None
    return next((sid for sid in list(SESSIONS) if secrets.compare_digest(value, sid)), None)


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
    return unicodedata.normalize("NFKC", source.split(":", 1)[-1]).strip()[:60] or "agent"


def no_always_command(command: str) -> bool:
    """Commands that run code, change settings or keys, schedule work, install things or write a caller-chosen file."""
    return command in NO_ALWAYS_COMMANDS or command.startswith(NO_ALWAYS_COMMAND_PREFIXES)


def may_always(tool: str, args=None) -> bool:
    """Decided by what the call does: the tool, and every command it would run with these arguments."""
    if tool in NO_ALWAYS or tool.startswith(NO_ALWAYS_PREFIXES) or no_always_command(tool):
        return False
    from . import tools

    return not any(no_always_command(c) for c in tools.command_ids(tool, args if isinstance(args, dict) else {}))


def state() -> dict:
    from . import approvals

    sealed = seal.summary([approvals.seal_state()])
    return {"policy": config.agents_policy(), "session": [], "always": sorted(ALWAYS_TOOLS), "seal": sealed, "sealBroken": sealed == "broken",
            "answers": list(ANSWERS), "alwaysScope": ALWAYS_SCOPE, "askSeconds": ASK_SECONDS, "blockedStopsTabs": True, "agentFolders": paths.granted()}


def secret_name(name) -> bool:
    """Fails closed: a name, split on _, - and camelCase, is a secret when any part is token, secret, password, auth, bearer,
    cookie, credential and the like, any two neighbouring parts are api key, access key, secret key, private key or signing
    key, or the whole name is key (api_token, token_expiry_raw, password_hint, access_key, key). One rule for the question
    (length and fingerprint), for always and for the logs (masked)."""
    words = [w.lower() for w in _WORDS.findall(str(name))]
    if words == ["key"]:
        return True
    return any(w in SECRET_WORDS for w in words) or any(a + b in SECRET_PAIRS for a, b in zip(words, words[1:]))


def _empty(value) -> bool:
    return value in (None, "", [], {})


def _hidden(value):
    if isinstance(value, dict):
        return {k: "(hidden)" if secret_name(k) and not _empty(v) else _hidden(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_hidden(v) for v in value]
    return value


def hidden(args):
    """For logs: every secret-named value masked in full."""
    return _hidden(args)


def _supplied(value):
    if isinstance(value, dict):
        return _shown(value)
    if _empty(value):
        return value
    raw = json.dumps(value, ensure_ascii=False, default=str) if isinstance(value, list) else str(value)
    return f"(secret supplied: {len(raw)} characters, sha256 {hashlib.sha256(raw.encode('utf-8', 'surrogatepass')).hexdigest()[:8]})"


def _shown(value):
    """For the question: a secret-named value shows its length and a short fingerprint; everything else, nested
    content under a secret name included, is shown as it is."""
    if isinstance(value, dict):
        return {k: _supplied(v) if secret_name(k) else _shown(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_shown(v) for v in value]
    return value


def shown(args):
    return _shown(args)


def carries_secret(value) -> bool:
    if isinstance(value, dict):
        return any((secret_name(k) and _has_value(v)) or carries_secret(v) for k, v in value.items())
    if isinstance(value, list):
        return any(carries_secret(v) for v in value)
    return False


def _has_value(value) -> bool:
    if isinstance(value, dict):
        return carries_secret(value)
    return not _empty(value)


def _escaped(text: str, marks: bool = False) -> str:
    """Characters that do not show, or that change how text around them shows, written as \\u escapes (combining marks
    too in paths)."""
    hidden = _HIDDEN_CATEGORIES | ({"Mn"} if marks else set())
    return "".join(f"\\u{ord(c):04x}" if unicodedata.category(c) in hidden else c for c in text)


def describe_args(tool: str, args) -> str:
    """Every argument in full, secret-named values as their length and fingerprint; refused (ValueError) rather than cut short."""
    text = json.dumps(_shown(args if args is not None else {}), ensure_ascii=False, default=str, sort_keys=True)
    text = _escaped(text)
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
    secret = carries_secret(args)
    if not outside and not secret and tool in ALWAYS_TOOLS and may_always(tool, args):
        return None
    if _declined.get(tool, 0) > time.monotonic():
        return COOLING.format(tool=tool)
    try:
        shown = describe_args(tool, args)
    except ValueError as exc:
        return str(exc)
    if not host.bus.windows():
        return NO_WINDOW
    offers = ["deny", "once"] + (["always"] if may_always(tool, args) and not outside and not secret else [])
    what = f"use {tool} with {shown}"
    if secret:
        what += "; it carries a secret value, shown by its length and fingerprint"
    outside = [_escaped(o, marks=True) for o in outside]
    if outside:
        what += f"; it names files or folders outside the agent folders: {', '.join(outside)}"
    question = {"type": "consent", "client": source, "detail": tool, "tool": tool, "args": shown, "outside": outside, "agent": _escaped(agent_name(source)),
                "agentSelfReported": True, "secret": secret, "what": what, "answers": offers, "alwaysScope": ALWAYS_SCOPE}
    if _waiting["count"] >= MAX_WAITING:
        return BUSY
    _waiting["count"] += 1
    try:
        reply = await host.bus.ask_window(question, timeout=ASK_SECONDS)
    finally:
        _waiting["count"] -= 1
    if not reply:
        return NO_ANSWER
    if reply.get("allow"):
        if reply.get("remember") == "always" and not reply.get("once") and "always" in offers:
            ALWAYS_TOOLS.add(tool)
        return None
    _declined[tool] = time.monotonic() + DECLINE_COOLDOWN
    return DECLINED
