# Engine Service

The engine service is the Python FastAPI program in `backend/app/` around the encoding engine. Only its host thread touches the one `fe_core` Engine, ticked every 0.1 seconds; slow work (family renders, publishing) runs on a bridge pool and answers the engine with a command. Every surface (the interface socket, the command line, MCP) goes through one JSON-RPC dispatcher, so they share commands, undo and approvals. It listens on 127.0.0.1:8270 when run from source; the desktop app starts it on a free port.

## Layout

| Path | What lives there |
| --- | --- |
| `backend/app/main.py`, `backend/app/native.py` | The app and its routers, loading `fe_core` |
| `backend/app/engine/host.py` | The host thread and the tick |
| `backend/app/engine/rpc.py` | `dispatch`: the one JSON-RPC surface |
| `backend/app/engine/bus.py` | Events to connected windows |
| `backend/app/engine/family.py`, `links.py` | Finding FormCut, FormVFX, FormWAV and FormVis, starting their engines headless, Live Link and formcut's signed webhooks |
| `backend/app/engine/publish.py` | Publish destinations: folder, FTP and FTPS, S3, webhook, YouTube, Vimeo, Facebook, family |
| `backend/app/engine/plugins.py` | Process plug-ins |
| `backend/app/routers/live.py`, `rpc.py`, `files.py`, `terminal.py`, `system.py`, `hooks.py`, `extensions.py`, `agents.py`, `assistant.py`, `mcp.py` | The HTTP and WebSocket surfaces |
| `backend/app/core/config.py` | Ports (8270 and 5270), `FORMENCODER_*` settings, the data folder `~/Formencoder` (`FORMENCODER_DATA_DIR`) |
| `backend/app/core/security.py`, `window_key.py`, `seal.py` | Loopback and origin checks, the window key, sealed settings |
| `backend/app/form_secrets.py`, `backend/app/services/providers.py` | Provider keys in the keychain or a sealed file; the provider list |
| `backend/app/ffmpeg_fetch.py`, `openh264_fetch.py`, `model_fetch.py` | Downloading the pinned FFmpeg, Cisco's OpenH264 and speech models |
| `backend/app/services/formext_host.py`, `formportal_paths.py`, `extensions.py` | Form extensions and FormPortal's folders |
| `backend/app/functions/` | Form functions, run headless with a private data folder |
| `backend/HASHOUT_LOG.md` | Why the service is the way it is |

## How it works

A request names a command and parameters. `rpc.dispatch` checks who is asking (the window key, a Terminal tab's token, or an outside agent's approval), queues the call on the host thread and returns the engine's result. The tick drains progress and finished outputs, starts publishing on the bridge pool and pushes events to the windows. Family sources are prepared by the other app's engine (started headless when it is not running) and reported back with an internal command.

## The contract

1. Nothing calls `fe_core` outside the host thread.
2. Every surface goes through `rpc.dispatch`; never add a route that changes the queue around it.
3. Encodes write to local files only; publishing is a separate, explicit step.
4. A route that changes anything checks the window key or agent approval, and stays on loopback.

## Gotchas

- `FORMENCODER_AGENTS=deny` refuses every agent change at the service level.
- On Android the same service runs inside the app (`backend/formencoder_android.py`); starting another Form app's engine is not available there.
- The FFmpeg fetch installs only files that match `src-tauri/binaries/ffmpeg-licence.json`.

## Related

[[Architecture]] · [[Encoding-Engine]] · [[Agents-and-MCP]] · [[Manual-Form-Family]]
