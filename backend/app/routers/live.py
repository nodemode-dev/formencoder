import asyncio
import contextlib
import json
import secrets

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .. import __version__
from ..core import config, window_key
from ..engine import rpc
from ..engine.bus import Client
from ..engine.host import host

router = APIRouter(tags=["live"])
_SLOW = {"frame.png", "engine.info", "encode.wait", "family.discover", "family.sources", "family.add", "family.addLink", "family.send", "ffmpeg.fetch"}
ENGINE = secrets.token_hex(8)
SEND_SECONDS = 5.0
CLOSE_SECONDS = 1.0
GRACE_SECONDS = 30.0
TOO_SLOW = 4408
MAX_REPLIES = 512


class Calls:
    """One window's commands. They outlive its socket, so a window that replaces a dead link can send them again and each still runs once."""

    held: dict[str, "Calls"] = {}

    def __init__(self, name: str, client: Client) -> None:
        self.name = name
        self.client = client
        self.replies: dict[int, dict | None] = {}
        self.inbox: asyncio.Queue = asyncio.Queue()
        self.slow: set[asyncio.Task] = set()
        self.ending: asyncio.TimerHandle | None = None
        self.worker = asyncio.create_task(self._work())
        if name:
            self.held[name] = self

    @classmethod
    def of(cls, name: str, client: Client) -> "Calls":
        calls = cls.held.get(name)
        if calls is None:
            return cls(name, client)
        if calls.ending:
            calls.ending.cancel()
            calls.ending = None
        host.bus.leave(calls.client)
        calls.client.lost.set()
        calls.client = client
        return calls

    def take(self, message: dict) -> None:
        rid = message.get("id")
        if self.name and isinstance(rid, int):
            if rid in self.replies:
                if self.replies[rid]:
                    self.client.give(self.replies[rid])
                return
            self.replies[rid] = None
        self.inbox.put_nowait(message)

    def settle(self, waiting: object) -> None:
        if isinstance(waiting, list):
            self.replies = {rid: said for rid, said in self.replies.items() if said is None or rid in waiting}

    async def _work(self) -> None:
        while (message := await self.inbox.get()) is not None:
            if message.get("method") in _SLOW:
                task = asyncio.create_task(self._run(message))
                self.slow.add(task)
                task.add_done_callback(self.slow.discard)
            else:
                await self._run(message)

    async def _run(self, message: dict) -> None:
        rid = message.get("id")
        try:
            reply = await rpc.handle(message, "ui")
        except Exception as exc:
            reply = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": str(exc) or type(exc).__name__}}
        if not reply:
            return
        if self.name and isinstance(rid, int):
            self.replies[rid] = reply
            done = [r for r, said in self.replies.items() if said]
            for old in done[:-MAX_REPLIES]:
                del self.replies[old]
        self.client.give(reply)

    def leave(self, client: Client) -> None:
        if self.client is not client:
            return
        if self.name:
            self.ending = asyncio.get_running_loop().call_later(GRACE_SECONDS, self._end)
        else:
            self._end()

    def _end(self) -> None:
        self.held.pop(self.name, None)
        for task in self.slow:
            task.cancel()
        self.inbox.put_nowait(None)


@router.websocket("/api/live")
async def live(socket: WebSocket) -> None:
    window = socket.query_params.get("kind", "ui") == "ui" and window_key.spend(socket.query_params.get("ticket"))
    if config.on_android() and not window:
        await socket.close(4403)
        return
    await socket.accept()
    client = host.bus.join("ui" if window else "watch", socket.query_params.get("name", ""))

    async def pump() -> None:
        with contextlib.suppress(Exception):
            while True:
                message = await client.queue.get()
                await asyncio.wait_for(socket.send_text(json.dumps(message)), SEND_SECONDS)
        client.lost.set()

    async def watch(link: asyncio.Task) -> None:
        await client.lost.wait()
        link.cancel()

    asking = [m for m in host.bus.waiting() if m.get("type") == "consent"] if window else []
    client.give({"type": "hello", "version": __version__, "revision": host.revision, "running": host.running, "core": host.available, "error": host.error, "client": client.id, "engine": ENGINE, "asking": [m["id"] for m in asking]})
    for waiting in asking:
        client.give(waiting)
    calls = Calls.of(socket.query_params.get("session", "")[:64], client) if window else None

    async def read() -> None:
        while True:
            text = await socket.receive_text()
            try:
                message = json.loads(text)
            except ValueError:
                continue
            if not isinstance(message, dict):
                continue
            if message.get("type") == "ping":
                if calls:
                    calls.settle(message.get("open"))
                client.give({"type": "pong", "n": message.get("n")})
                continue
            if calls is None:
                if message.get("id") is not None:
                    client.give({"jsonrpc": "2.0", "id": message.get("id"), "error": {"code": -32003, "message": window_key.REFUSED}})
                continue
            if message.get("method") == "reply":
                params = message.get("params") or {}
                host.bus.answer(int(params.get("requestId") or 0), params.get("value") or {})
                continue
            calls.take(message)

    link = asyncio.current_task()
    parts = [asyncio.create_task(part) for part in (pump(), watch(link))]
    try:
        await read()
    except WebSocketDisconnect:
        return
    except asyncio.CancelledError:
        if not client.lost.is_set():
            raise
        link.uncancel()
    finally:
        host.bus.leave(client)
        if calls:
            calls.leave(client)
        for part in parts:
            part.cancel()
    with contextlib.suppress(Exception):
        await asyncio.wait_for(socket.close(TOO_SLOW), CLOSE_SECONDS)
