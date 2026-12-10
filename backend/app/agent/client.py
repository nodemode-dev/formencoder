from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from ..core import config, discovery, window_key

_started = False


def engine_url(autostart: bool = True) -> str | None:
    explicit = os.environ.get("FORMENCODER_URL", "").strip().rstrip("/")
    url = discovery.running_engine()
    if url:
        return url
    if explicit:
        return None
    if autostart and start_engine():
        return discovery.running_engine(timeout=2)
    return None


def start_engine() -> bool:
    global _started
    if _started or os.environ.get("FORMENCODER_AUTOSTART", "1") == "0":
        return False
    _started = True
    if getattr(sys, "frozen", False):
        command = [sys.executable, "--headless"]
        cwd = None
    else:
        root = Path(__file__).resolve().parents[3]
        launcher = root / ("formencoder.bat" if os.name == "nt" else "formencoder")
        if not launcher.is_file():
            return False
        built = (root / "frontend" / "dist" / "index.html").is_file()
        command = [str(launcher), "serve" if built else "backend"]
        cwd = str(root)
    log = open(os.path.join(tempfile.gettempdir(), "formencoder-engine.log"), "ab")
    print(f"[formencoder] starting the engine ({' '.join(command[-2:])}); log: {log.name}", file=sys.stderr, flush=True)
    kwargs = {"start_new_session": True} if os.name != "nt" else {"creationflags": 0x00000008}
    subprocess.Popen(command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **kwargs)
    for _ in range(240):
        time.sleep(0.5)
        if discovery.running_engine(timeout=1):
            return True
    return False


def headers(source: str | None = None) -> dict:
    h = {"Content-Type": "application/json", "Accept": "application/json", "x-formencoder-local": "1"}
    h["x-formencoder-source"] = source or os.environ.get("FORMENCODER_AGENT_NAME") or "cli"
    token = os.environ.get("FORMENCODER_AGENT_TOKEN")
    if token:
        h[window_key.TAB_HEADER] = token
    key = window_key.read_agent_key(config.data_dir())
    if key:
        h[window_key.AGENT_HEADER] = key
    return h


def rpc(method: str, params: dict | None = None, source: str | None = None, timeout: float = 3600) -> object:
    url = engine_url()
    if not url:
        raise SystemExit("[formencoder] no engine is running and it could not be started: run ./formencoder boot (or open the desktop app)")
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode()
    req = urllib.request.Request(f"{url}/api/rpc", data=body, method="POST", headers=headers(source))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            reply = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"[formencoder] engine refused the request ({exc.code}): {exc.read().decode()[:400]}") from None
    if "error" in reply:
        raise RuntimeError(reply["error"].get("message", "error"))
    return reply.get("result")
