import asyncio
import logging
import mimetypes
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import __version__
from .agent import workspace
from .core import config, discovery, window_key
from .core.security import LocalOnly
from .core.window_key import WindowKeyGuard
from .engine import rpc as engine_rpc
from .engine.host import host
from .routers import agents, assistant, extensions, files, hooks, live, mcp, outbox as outbox_routes, rpc, system, terminal, window_store
from .services import outbox, providers

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")

ROUTERS = (system.router, rpc.router, live.router, files.router, terminal.router, mcp.router, agents.router, hooks.router, extensions.router, assistant.router, window_store.router, outbox_routes.router)


@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    window_key.write_agent_key(config.data_dir())
    try:
        providers.start_keys()
    except providers.ProviderError as exc:
        logging.getLogger("formencoder").warning("saved provider keys cannot be used: %s", exc)
    if config.on_android():
        await loop.run_in_executor(None, outbox.clear)
    await loop.run_in_executor(None, host.start, loop)
    await loop.run_in_executor(None, engine_rpc.query_ids)
    try:
        workspace.ensure()
    except OSError:
        pass
    opening = [p for p in os.environ.get("FORMENCODER_OPEN", "").split(os.pathsep) if p.strip()]
    if opening and host.available:
        queues = [p for p in opening if p.lower().endswith(".fequeue")]
        presets = [p for p in opening if p.lower().endswith(".fepreset")]
        media = [p for p in opening if p not in queues and p not in presets]
        steps = [("queue.open", {"path": p, "append": True}) for p in queues] + [("preset.import", {"path": p}) for p in presets]
        if media:
            steps.append(("queue.addSource", {"paths": media}))
        for command, params in steps:
            try:
                await engine_rpc.execute(command, params, "desktop")
            except Exception:
                pass
    if not config.DESKTOP:
        try:
            discovery.publish(f"http://127.0.0.1:{config.PORT}", __version__)
        except OSError:
            pass
    fetching = None
    if host.available and not config.on_android() and os.environ.get("FORMENCODER_FFMPEG_AUTO", "1") != "0" and await loop.run_in_executor(None, engine_rpc.ffmpeg_missing):
        fetching = asyncio.create_task(engine_rpc.fetch_ffmpeg())
        fetching.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)
    yield
    if fetching and not fetching.done():
        fetching.cancel()
    host.stop()
    from .engine import family as family_engines

    family_engines.stop_started()
    discovery.withdraw()
    window_key.withdraw_agent_key(config.data_dir())


app = FastAPI(title="formencoder engine", version=__version__, lifespan=lifespan)
app.add_middleware(WindowKeyGuard)
app.add_middleware(CORSMiddleware, allow_origins=config.cors_origins(), allow_credentials=False, allow_methods=["*"], allow_headers=["*"], expose_headers=["x-formencoder-preview"])
app.add_middleware(LocalOnly)
for r in ROUTERS:
    app.include_router(r)

_dist = config.dist_dir()
if _dist:
    app.mount("/", StaticFiles(directory=str(_dist), html=True), name="interface")
