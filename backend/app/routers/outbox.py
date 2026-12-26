import asyncio

from fastapi import APIRouter, HTTPException, Request

from ..core import config
from ..engine import rpc
from ..services import outbox

router = APIRouter(tags=["android"])


def _android() -> None:
    if not config.on_android():
        raise HTTPException(404, "Not Found")


def _strings(value) -> list[str]:
    return [v for v in value if isinstance(v, str) and v] if isinstance(value, list) else []


@router.post("/api/android/outbox")
async def receive(request: Request, name: str) -> dict:
    _android()
    try:
        return {"path": str(await outbox.put(name, request.stream()))}
    except outbox.TooBig:
        raise HTTPException(413, f"{name} is larger than {outbox.MAX_BYTES >> 20} MB") from None
    except OSError as exc:
        raise HTTPException(507, f"{name} could not be written: {exc.strerror or exc}") from None


@router.post("/api/android/outbox/gather")
async def gather(request: Request) -> dict:
    _android()
    body = await request.json()
    outputs, paths = _strings(body.get("outputs")), _strings(body.get("paths"))
    try:
        if outputs:
            rows = (await rpc.execute("encode.report", {"outputs": outputs}))["outputs"]
            groups = [outbox.output_files(r) for r in rows]
        else:
            groups = outbox.pick(paths)
        if not groups:
            raise ValueError("Nothing is chosen to save")
        return await asyncio.get_running_loop().run_in_executor(None, outbox.gather, groups)
    except (ValueError, rpc.RpcError) as exc:
        raise HTTPException(400, str(exc)) from None
    except OSError as exc:
        raise HTTPException(507, f"The files could not be made ready: {exc.strerror or exc}") from None


@router.post("/api/android/outbox/drop")
async def drop(request: Request) -> dict:
    _android()
    body = await request.json()
    await asyncio.get_running_loop().run_in_executor(None, outbox.drop, str(body.get("path") or ""))
    return {"ok": True}
