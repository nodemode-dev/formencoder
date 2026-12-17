# Encoding Engine

`native/` is formencoder's own encoding engine: a Cargo workspace of seven `fencoder-*` crates, built with maturin from `fencoder-py` into the `fe_core` Python extension that the engine service loads. It owns the queue and undo, every command with its parameter schema and MCP name, the export settings model and the 40 formats' field specs, the presets, the FFmpeg graph planner, the parallel runner, watch folders, ingest, analysis, plug-ins, previews and logs. FFmpeg and the delivery tools run as child processes and are never linked. [[Architecture]] has the full description; this page is the contract for changing it.

## Layout

| Path | What lives there |
| --- | --- |
| `native/fencoder-core/src/` | Paths, preferences, logs, text, metadata, colour, VR metadata, plug-in records |
| `native/fencoder-io/src/` | FFmpeg (`ffmpeg.rs`), encoder probing (`encoders.rs`), formats (`formats.rs`), the delivery tools (`tools.rs`, `wrap.rs`), captions, transcription, Content Credentials, camera raw, OpenH264 loading (`openh264.rs`) |
| `native/fencoder-plan/src/` | Export settings (`settings.rs`), presets (`presets.rs`), the graph planner (`pipeline.rs`), sidecars |
| `native/fencoder-run/src/runner.rs` | The parallel runner |
| `native/fencoder-engine/src/engine.rs` | The queue, undo, watch folders |
| `native/fencoder-commands/src/commands.rs`, `native/fencoder-commands/src/commands/` | The command registry (id, label, menu, parameters, undoable, shortcut, MCP name), one module per family |
| `native/fencoder-commands/src/execute.rs`, `preview.rs` | `execute` and `batch`, preview frames |
| `native/fencoder-py/src/` | The `fe_core` module: `Engine` and `PreviewJob` |
| `native/Cargo.toml`, `native/Cargo.lock` | The workspace and its version |
| `native/HASHOUT_LOG.md` | Why the engine is the way it is |
| `setup/build_native` | `./formencoder install-native [--dev]` |

## How it works

Each command is registered once in `fencoder-commands` with its menu, so menus, the command palette, the command line and MCP all come from the same table. On Start, the planner turns each output's settings into an FFmpeg graph (geometry, filters, effects, captions, encoder arguments, two pass, stitching, timecode), and the runner starts FFmpeg per output, several in parallel when Preferences allow. Encoders are probed, not assumed: each candidate (VideoToolbox, NVENC, QSV, AMF, VA-API, Media Foundation, MediaCodec on Android, then software) is tried once on a tiny frame and the result cached. Overlays and burnt-in captions are drawn by the engine's own glyph rasteriser, and HDR to SDR conform is a generated 3D LUT, so nothing needs GPL-only FFmpeg filters.

## The contract

1. Every capability is a registered command. Anything not in the registry does not exist for menus, agents or the command line.
2. FFmpeg and the delivery tools stay separate programs. Never link FFmpeg, and never add a GPL-only filter or encoder to the plan: the shipped FFmpeg is LGPL.
3. Cisco's OpenH264 is loaded only from Cisco's own download, never bundled.
4. A new format needs its field specs, a planner path and a verify path; a new system preset goes in `fencoder-plan`'s preset list, and `form-functions.json` is rebuilt (`python -m app.functions manifest --write`).
5. After any change to commands, formats or presets, run `./formencoder agents sync`.

## Gotchas

- CI compiles the workspace on Ubuntu, macOS and Windows with `cargo check --workspace --locked`; a platform-only import breaks one of them.
- The release bump changes the seven `fencoder-*` entries in `native/Cargo.lock` and `native/fencoder-py/pyproject.toml` too ([[Releasing]]).
- `backend/requirements_android.txt` pins `fe-core` at the app version; it changes in the release bump.

## Related

[[Architecture]] · [[Engine-Service]] · [[Manual-Encoding]]
