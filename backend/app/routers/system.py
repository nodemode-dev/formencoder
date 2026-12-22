import os
import platform

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse

from .. import __version__, native
from ..core import config, window_flags, window_key
from ..engine.host import host

router = APIRouter(tags=["system"])


@router.get("/api/health")
def health() -> dict:
    return {"status": "ok", "name": "formencoder", "version": __version__, "core": host.available, "error": host.error}


@router.get("/api/version")
def version() -> dict:
    ok, core = native.available()
    return {"version": __version__, "core": core if ok else None}


NOTICES_CAP = 16 * 1024 * 1024


@router.get("/api/notices", response_class=PlainTextResponse)
def notices() -> PlainTextResponse:
    try:
        with open(config.notices_path(), encoding="utf-8") as handle:
            text = handle.read(NOTICES_CAP + 1)
    except OSError:
        raise HTTPException(404, "The third-party notices are not in this build") from None
    if len(text) > NOTICES_CAP:
        raise HTTPException(500, "The third-party notices file is larger than expected")
    return PlainTextResponse(text, headers={"Cache-Control": "no-store"})


@router.get("/api/window/flags")
def flags() -> dict:
    return window_flags.read()


@router.post("/api/window/flags")
def keep_flags(values: dict) -> dict:
    return window_flags.write(values)


@router.post("/api/window/key")
async def claim_window_key(request: Request) -> dict:
    if not window_key.claim_open():
        raise HTTPException(404, "Not Found")
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if not window_key.claim_code_ok(body.get("code") if isinstance(body, dict) else None):
        raise HTTPException(403, window_key.CLAIM_REFUSED)
    key = window_key.claim()
    if key is None:
        raise HTTPException(409, "Another window already holds this engine's window key; use that window, or restart formencoder")
    return {"key": key}


@router.post("/api/window/signing-key")
def window_signing_key(request: Request) -> dict:
    window_key.require(request)
    return {"key": window_key.signing_key()}


@router.post("/api/window/ticket")
def window_ticket(request: Request) -> dict:
    window_key.require(request)
    return {"ticket": window_key.ticket()}


@router.get("/api/system")
def system() -> dict:
    return {
        "version": __version__,
        "platform": platform.system().lower(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "desktop": config.DESKTOP,
        "frozen": config.FROZEN,
        "dataDir": str(config.data_dir()),
        "home": os.path.expanduser("~"),
        "core": host.available,
        "error": host.error,
        "revision": host.revision,
        "running": host.running,
        "windows": len(host.bus.windows()),
        "agentsPolicy": config.agents_policy(),
        "secondWindowClaim": window_key.STATE["secondClaim"],
    }
