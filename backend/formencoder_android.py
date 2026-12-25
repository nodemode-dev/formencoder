import importlib
import logging
import os
import socket
import threading
import time
from pathlib import Path

START_LIMIT = 90.0
MCP_PATH = "/mcp"
_HELD: dict = {}


def _free_port(port: int = 0) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if port:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", port))
        return probe.getsockname()[1]


def _steady_port(data: Path) -> int:
    """The port of the last start when it is free, else a new one, kept for the next start: a WebView keeps settings by address."""
    kept = data / "window-port.txt"
    try:
        port = int(kept.read_text(encoding="utf-8"))
        if 1024 <= port <= 65535:
            return _free_port(port)
    except (OSError, ValueError):
        pass
    port = _free_port()
    try:
        kept.write_text(str(port), encoding="utf-8")
    except OSError:
        pass
    return port


def _staged(name: str) -> Path | None:
    try:
        return Path(importlib.import_module(name).__file__).resolve().parent
    except (ImportError, TypeError):
        return None


def _environment(home: str, native: str) -> Path:
    data = Path(home) / "FormEncoder"
    data.mkdir(parents=True, exist_ok=True)
    os.environ["HOME"] = home
    os.environ["FORMENCODER_DATA_DIR"] = str(data)
    os.environ["FORMENCODER_PLATFORM"] = "android"
    os.environ["FORMENCODER_DESKTOP"] = "1"
    os.environ["FORMENCODER_WINDOW_KEY_STDOUT"] = "1"
    os.environ["FORMENCODER_FFMPEG_AUTO"] = "0"
    os.environ.setdefault("TMPDIR", str(Path(home) / "tmp"))
    Path(os.environ["TMPDIR"]).mkdir(parents=True, exist_ok=True)
    dist = _staged("formencoder_dist")
    if dist is not None and (dist / "index.html").is_file():
        os.environ["FORMENCODER_DIST"] = str(dist)
        notices = dist.parent / "THIRD-PARTY-NOTICES.txt"
        if notices.is_file():
            os.environ["FORMENCODER_NOTICES"] = str(notices)
    if native and (Path(native) / "libffmpeg.so").is_file():
        os.environ["FORMENCODER_FFMPEG_DIR"] = native
    return data


def start(home: str, native: str, secrets_key) -> str:
    if _HELD.get("address"):
        return _HELD["address"]
    data = _environment(home, native)
    port = _steady_port(data)
    os.environ["FORMENCODER_PORT"] = str(port)
    from app.services import providers

    providers.use_android_key(bytes(secrets_key))

    import uvicorn

    from app.core import config, runtime, window_key
    from app.main import app

    config.PORT = port
    log = logging.getLogger("formencoder")
    runtime.start_logging(data)
    runtime.claim(data, os.getpid())
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, loop="asyncio", http="h11", ws="wsproto",
                                           lifespan="on", log_level="warning", access_log=False))
    failure: list[BaseException] = []

    def serve() -> None:
        try:
            server.run()
        except BaseException as err:
            failure.append(err)
            log.exception("the engine stopped on an error")
        finally:
            runtime.release(data)

    thread = threading.Thread(target=serve, name="formencoder-engine", daemon=True)
    thread.start()
    deadline = time.monotonic() + START_LIMIT
    while not server.started:
        if failure or not thread.is_alive():
            raise RuntimeError(f"the engine stopped before it served: {failure[0] if failure else 'no reason given'}")
        if time.monotonic() > deadline:
            raise RuntimeError(f"the engine did not start within {int(START_LIMIT)} seconds")
        time.sleep(0.05)
    log.info("android engine serving on 127.0.0.1:%s with data in %s", port, data)
    _HELD.update(server=server, thread=thread, address=f"http://127.0.0.1:{port}\n{window_key.KEY}\n{MCP_PATH}")
    return _HELD["address"]


def window_script() -> str:
    """A fresh document start script for the WebView the shell is about to open: it puts the kept settings back and sends changes."""
    if not _HELD.get("address"):
        return ""
    from app.core import config
    from app.services import window_store

    return window_store.script(config.data_dir(), _HELD["address"].split("\n", 1)[0])


def alive() -> bool:
    thread = _HELD.get("thread")
    server = _HELD.get("server")
    return bool(thread and thread.is_alive() and server and not server.should_exit)


def stop() -> None:
    server = _HELD.get("server")
    thread = _HELD.get("thread")
    if server is not None:
        server.should_exit = True
    if thread is not None:
        thread.join(10)
    _HELD.clear()
