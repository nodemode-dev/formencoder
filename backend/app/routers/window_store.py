from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from ..core import config, window_key
from ..services import window_store

router = APIRouter(tags=["window"])


@router.put(window_store.ROUTE)
async def keep(request: Request) -> dict:
    window_key.require(request)
    if not config.on_android():
        raise HTTPException(404, "Not Found")
    try:
        body = await request.json()
    except ValueError:
        body = None
    body = body if isinstance(body, dict) else {}
    entries, page, n = body.get("entries"), body.get("page"), body.get("n")
    if not isinstance(entries, dict) or not isinstance(page, str) or not 0 < len(page) <= 64 or type(n) is not int or n < 1:
        raise HTTPException(400, "the window's settings are not in the expected form")
    try:
        kept = await run_in_threadpool(window_store.write, config.data_dir(), entries, page, n)
    except window_store.TooLarge as exc:
        raise HTTPException(413, str(exc)) from None
    return {"kept": kept}
