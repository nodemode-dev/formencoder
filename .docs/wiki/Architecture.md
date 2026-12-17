# Architecture

```text
fe_core (native/: the encoding engine, seven fencoder Rust crates, built from fencoder-py as the PyO3 extension with Engine and PreviewJob)
  -> engine thread (backend/app/engine/host.py), one Engine, ticked every 0.1 s
    -> family and publish requests answered on a bridge pool
    -> rpc.dispatch (one JSON-RPC surface)
      -> /api/live socket  -> interface store, panels
      -> /api/rpc HTTP     -> command line (setup/fe.py)
      -> /mcp              -> MCP tools -> stdio relay -> agents
    -> /api/preview.png, /api/fs/*, /api/terminal
desktop shell (Tauri 2) -> frozen engine sidecar formencoder-engine + the pinned LGPL FFmpeg
android shell (Kotlin) -> the engine service under Chaquopy, fe_core built for Android, FFmpeg in jniLibs
```

## Top-level folders

| Path | What lives there |
| --- | --- |
| `native/` | The encoding engine: the seven `fencoder-*` crates and `native/HASHOUT_LOG.md` ([[Encoding-Engine]]) |
| `backend/app/` | The engine service: `main.py`, `core/`, `engine/`, `routers/`, `agent/`, `services/`, `functions/` ([[Engine-Service]]) |
| `backend/formencoder_engine.py`, `backend/formencoder_android.py` | The frozen engine's entry and the Android entry |
| `backend/tests/` | The pytest suites CI runs |
| `frontend/src/` | The interface: `app/`, `engine/` (client, store), `panels/`, `ui/`, `dock/`, `ext/`, `styles/` |
| `frontend/tests/window/` | The Playwright window smoke test |
| `src-tauri/` | The desktop shell, with `src-tauri/binaries/ffmpeg-licence.json`, the pinned FFmpeg record ([[Desktop]]) |
| `android/` | The Android shell ([[Android]]) |
| `setup/` | Install, boot, build, freeze, FFmpeg bundling, the delivery tools, the MCP stdio bridge, agent setup, notices and lint scripts |
| `agents/manifest.json` | The family agent manifest: MCP tools, two skills, dock tabs, extension API |
| `.claude/skills/` | `formencoder-harness` (mirrored to `.agents/skills/`) and `formencoder-skillset` |
| `form-functions.json` | The Form functions a NodeMode graph runs as nodes |
| `docs/` | `PARITY.md`, `PLUGINS.md`, `EXTENSIONS.md` |
| `third_party/licence-texts/`, `examples/plugins/` | Licence texts for what ships, and example process plug-ins |
| `demo/`, `demos/` | Offline browser demos |

## How one action flows

1. A person drags a clip into the Queue, or an agent calls `queue_add_source`. Both become the engine command `queue.addSource`.
2. The interface sends it over `/api/live`; the command line uses `/api/rpc`; an agent's tool call reaches `/mcp`, which asks for approval in the window when the agent has none. All three reach `rpc.dispatch` (`backend/app/engine/rpc.py`).
3. The host thread (`backend/app/engine/host.py`) runs it on the one `fe_core` Engine, which updates the queue and its undo history.
4. On Start, the planner builds an FFmpeg graph per output and the runner starts FFmpeg as a child process; progress, verification and publishing come back through the host's tick, and the interface's store redraws only the rows that changed.

## The encoding engine

`native/` is formencoder's engine, written in Rust as a Cargo workspace in the form family's shape: `fencoder-core` (paths, preferences, logs, text, metadata, colour), `fencoder-io` (FFmpeg, encoders, formats, the delivery tools, captions, packaging), `fencoder-plan` (settings, presets, the graph planner), `fencoder-run` (the runner), `fencoder-engine` (the queue, undo, watch folders), `fencoder-commands` (the registry, where each command carries its MCP name and annotations, with execute and batch) and `fencoder-py` (the `fe_core` module). It owns the queue and undo, the 96 commands with their parameter schemas, the export settings model and the 40 formats' field specs, the presets, the FFmpeg graph planner (geometry, filters, effects, captions, encoder arguments, two pass, stitching, timecode), the parallel runner, watch folders, ingest, analysis, plug-ins, previews and logs. FFmpeg runs as a child process and is never linked. So do the delivery tools (`tools.rs`): bmx wraps AS-10, AS-11 and P2, asdcplib and OpenJPEG make DCPs (`wrap.rs` writes the CPL, PKL and ASSETMAP), Kvazaar and LAME take raw video or WAV from FFmpeg for software HEVC and MP3, whisper.cpp transcribes and c2patool signs. Cisco's OpenH264 is the one library loaded in process, at run time from Cisco's own download (`openh264.rs`), so Cisco's patent licence covers it; it is never bundled. Overlays and burnt-in captions are rendered by the engine with its own glyph rasteriser, and HDR to SDR conform is a generated 3D LUT, so nothing depends on GPL-only FFmpeg filters. Encoders are probed rather than assumed: each candidate (VideoToolbox, NVENC, QSV, AMF, VA-API, Media Foundation, then software) is tried once on a tiny frame and the result cached.

## The engine service

FastAPI around the engine: the host thread, the live socket, JSON-RPC, file browsing and previews, the terminal, MCP, the family bridge (formcut, formvfx, formwav, formvis) and publish destinations (folder, FTP, S3, webhook, family). Only the host thread touches the engine; slow work answers it with a command.

## The interface

Vanilla TypeScript and Vite in the form family look shared with formvis, formcut and formvfx: a dock with saved workspaces, the Queue, Encoding, Watch Folders, Media Browser, Preset Browser, Family, Log, Info, Terminal and Agents panels, Export Settings as its own window, a command palette, and menus generated from the command table. Panels mount once and patch nodes in place, so nothing flashes while the queue encodes. The Assistant panel (`frontend/src/panels/assistant.ts`) and the Extensions panel (`frontend/src/panels/extensions.ts`) join them.

## Related

[[Encoding-Engine]] · [[Engine-Service]] · [[Agents-and-MCP]] · [[Desktop]] · [[Android]]
