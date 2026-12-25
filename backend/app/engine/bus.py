from __future__ import annotations

import asyncio
import itertools
import time
from dataclasses import dataclass, field


@dataclass(eq=False)
class Client:
    kind: str
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=2000))
    name: str = ""
    id: int = 0
    lost: asyncio.Event = field(default_factory=asyncio.Event)

    def give(self, message: dict) -> None:
        try:
            self.queue.put_nowait(message)
        except asyncio.QueueFull:
            if self.kind == "ui":
                self.lost.set()


class Bus:
    def __init__(self) -> None:
        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: set[Client] = set()
        self._ids = itertools.count(1)
        self._replies: dict[int, asyncio.Future] = {}
        self._asking: dict[int, dict] = {}

    def waiting(self) -> list[dict]:
        return list(self._asking.values())

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def join(self, kind: str, name: str = "") -> Client:
        c = Client(kind=kind, name=name, id=next(self._ids))
        self.clients.add(c)
        return c

    def leave(self, c: Client) -> None:
        self.clients.discard(c)

    def windows(self) -> list[Client]:
        return [c for c in self.clients if c.kind == "ui"]

    def _deliver(self, message: dict, kinds: tuple[str, ...] | None) -> None:
        for c in list(self.clients):
            if kinds and c.kind not in kinds:
                continue
            c.give(message)

    def publish(self, message: dict, kinds: tuple[str, ...] | None = None) -> None:
        loop = self.loop
        if loop is None:
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            self._deliver(message, kinds)
        else:
            loop.call_soon_threadsafe(self._deliver, message, kinds)

    async def ask_window(self, message: dict, timeout: float, first: bool = False) -> dict | None:
        windows = self.windows()
        if not windows:
            return None
        if first:
            windows = [max(windows, key=lambda c: c.id)]
        rid = next(self._ids)
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self._replies[rid] = fut
        payload = {"id": str(rid), **message, "requestId": rid, "expiresIn": timeout, "expiresAt": time.time() + timeout}
        if not first:
            self._asking[rid] = payload
        for w in windows:
            w.give(payload)
        reason = "cancelled"
        try:
            reply = await asyncio.wait_for(fut, timeout)
            reason = "answered"
            return reply
        except asyncio.TimeoutError:
            reason = "expired"
            return None
        finally:
            self._replies.pop(rid, None)
            self._asking.pop(rid, None)
            self._deliver({"type": "withdrawn", "requestId": rid, "id": str(rid), "of": message.get("type"), "reason": reason}, ("ui",))

    def answer(self, rid: int, value: dict) -> bool:
        fut = self._replies.get(rid)
        if fut and not fut.done():
            fut.set_result(value)
            return True
        return False
