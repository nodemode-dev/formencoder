import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from pathlib import Path

from fastapi import HTTPException, Request

HEADER = "x-formencoder-window-key"
AGENT_HEADER = "x-formencoder-agent-key"
TAB_HEADER = "x-formencoder-agent-token"
AGENT_ENV = "FORMENCODER_AGENT_KEY"
AGENT_FILE = "agent.key"
STDOUT_ENV = "FORMENCODER_WINDOW_KEY_STDOUT"
CLAIM_ENV = "FORMENCODER_WINDOW_CLAIM"
LINE = "formencoder-window-key: "
REFUSED = "Only the formencoder window can do this"
NO_AGENT_KEY = ("Outside agents reach formencoder through ./formencoder mcp (or the command line), which sends the agent key formencoder "
                "writes to its data folder at start; this call had no valid key")
CLAIM_REFUSED = "Open formencoder's window from the link its launcher printed in your terminal"
TICKET_LIFE = 30.0
READS = ("GET", "HEAD")
OPEN = ("/api/window/key", "/api/health", "/api/version", "/api/family/hooks/formcut")
OPEN_READ_PREFIXES = ("/api/extensions/files/",)
AGENT_PATHS = ("/mcp", "/api/rpc")
SIGNED_READS = (re.compile(r"/api/fs/thumb"), re.compile(r"/api/preview\.png"))
SIGNED_MAX = 1860
SIGNATURE_PARAMS = ("fex", "fes")
CALLER = "formencoder_caller"
KEY = secrets.token_urlsafe(32)
AGENT_KEY = secrets.token_urlsafe(32)
STATE = {"claimed": False, "secondClaim": False}
TICKETS: dict[str, float] = {}


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


_KEY_DIGEST = _digest(KEY)
_AGENT_DIGEST = _digest(AGENT_KEY)
SIGNING_KEY = secrets.token_bytes(32)
CLAIM_DIGEST = _digest(os.environ[CLAIM_ENV]) if os.environ.get(CLAIM_ENV) else ""
os.environ.pop(CLAIM_ENV, None)


def stdout_mode() -> bool:
    return os.environ.get(STDOUT_ENV) == "1"


def _same(value, digest: str) -> bool:
    return isinstance(value, str) and bool(value) and bool(digest) and hmac.compare_digest(_digest(value), digest)


def valid(value) -> bool:
    return _same(value, _KEY_DIGEST)


def agent_valid(value) -> bool:
    return _same(value, _AGENT_DIGEST)


def canonical_query(query: str) -> str:
    from urllib.parse import parse_qsl

    pairs = sorted([k, v] for k, v in parse_qsl(query, keep_blank_values=True) if k not in SIGNATURE_PARAMS)
    return json.dumps(pairs, ensure_ascii=False, separators=(",", ":"))


def sign(path: str, exp: int, query: str = "") -> str:
    """The window's signature for an element-loaded URL: HMAC-SHA-256 with the per-boot signing key over the expiry, the
    decoded path and the sorted query without the signature parameters."""
    message = f"{int(exp)}\n{path}\n{canonical_query(query)}".encode("utf-8")
    return base64.urlsafe_b64encode(hmac.new(SIGNING_KEY, message, hashlib.sha256).digest()).decode("ascii").rstrip("=")


def signing_key() -> str:
    return base64.urlsafe_b64encode(SIGNING_KEY).decode("ascii").rstrip("=")


def _signed_read(scope) -> bool:
    from urllib.parse import parse_qs

    path = str(scope.get("path", ""))
    if not any(rule.fullmatch(path) for rule in SIGNED_READS):
        return False
    raw = scope.get("query_string", b"").decode("latin-1")
    query = parse_qs(raw)
    try:
        exp = int((query.get("fex") or [""])[-1])
    except ValueError:
        return False
    given = (query.get("fes") or [""])[-1]
    now = time.time()
    if not (now <= exp <= now + SIGNED_MAX) or not given or not given.isascii():
        return False
    return hmac.compare_digest(sign(path, exp, raw).encode("ascii"), given.encode("ascii"))


class HideSignatures(logging.Filter):
    PATTERN = re.compile(r"([?&]fes=)[^&\s]*")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(self.PATTERN.sub(r"\1-", a) if isinstance(a, str) else a for a in record.args)
        return True


logging.getLogger("uvicorn.access").addFilter(HideSignatures())


def require(request: Request) -> None:
    if not valid(request.headers.get(HEADER)):
        raise HTTPException(403, REFUSED)


def claim_open() -> bool:
    return bool(CLAIM_DIGEST) and not stdout_mode()


def claim_code_ok(code) -> bool:
    return claim_open() and _same(code, CLAIM_DIGEST)


def claim() -> str | None:
    if STATE["claimed"]:
        STATE["secondClaim"] = True
        return None
    STATE["claimed"] = True
    return KEY


def ticket() -> str:
    now = time.monotonic()
    for old in [t for t, at in TICKETS.items() if now - at > TICKET_LIFE]:
        TICKETS.pop(old, None)
    value = secrets.token_urlsafe(24)
    TICKETS[value] = now
    return value


def spend(value) -> bool:
    if not isinstance(value, str) or not value:
        return False
    at = TICKETS.pop(value, None)
    return at is not None and time.monotonic() - at <= TICKET_LIFE


def agent_key_path(data: Path) -> Path:
    return Path(data) / AGENT_FILE


def write_agent_key(data: Path) -> Path:
    path = agent_key_path(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{AGENT_FILE}.{secrets.token_hex(6)}")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(AGENT_KEY)
    os.replace(temp, path)
    return path


def withdraw_agent_key(data: Path) -> None:
    path = agent_key_path(data)
    try:
        if agent_valid(path.read_text(encoding="utf-8").strip()):
            path.unlink()
    except OSError:
        pass


def read_agent_key(data: Path) -> str:
    given = os.environ.get(AGENT_ENV, "").strip()
    if given:
        return given
    try:
        return agent_key_path(data).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _headers(scope) -> dict[str, str]:
    return {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}


def _tab(token) -> bool:
    if not isinstance(token, str) or not token:
        return False
    from ..agent import consent

    return consent.inapp(token)


def is_agent_path(path: str) -> bool:
    return path in AGENT_PATHS or path.startswith("/mcp/")


def caller(scope) -> str | None:
    """Who may make this http request: window, agent, tab, open, or None when the guard refuses it."""
    method, path = scope.get("method"), str(scope.get("path", ""))
    headers = _headers(scope)
    if (method == "OPTIONS" and "access-control-request-method" in headers) or path in OPEN or (method in READS and path.startswith(OPEN_READ_PREFIXES)):
        return "open"
    if not (path.startswith("/api/") or path == "/api" or is_agent_path(path)):
        return "open"
    if valid(headers.get(HEADER)):
        return "window"
    if is_agent_path(path):
        if agent_valid(headers.get(AGENT_HEADER)):
            return "agent"
        if _tab(headers.get(TAB_HEADER)):
            return "tab"
        return None
    if method in READS and _signed_read(scope):
        return "signed"
    return None


class WindowKeyGuard:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        who = caller(scope)
        if who is not None:
            scope[CALLER] = who
            await self.app(scope, receive, send)
            return
        detail = NO_AGENT_KEY if is_agent_path(str(scope.get("path", ""))) else REFUSED
        body = json.dumps({"detail": detail}).encode("utf-8")
        await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})
