# Development Workflow

Encoding engine: `native/` (Rust, PyO3) loaded by `backend/` (FastAPI, Python 3.12, venv at `backend/venv`). Interface: `frontend/` (vanilla TypeScript and Vite on port 5270 with `host: false`, no framework). Desktop: `src-tauri/`. Android: `android/`. The `formencoder-skillset` skill in `.claude/skills/` maps the codebase for agents working on it, and `AGENTS.md` and `CLAUDE.md` hold the rules for agents.

## Conventions

- **Surgical edits.** Change one region at a time, by hand. No scripted rewrites, codemods, patch files or wholesale file rewrites.
- **No comments in code.** The reason behind a non-obvious decision goes in the HASHOUT log of the layer it touches (`native/HASHOUT_LOG.md`, `backend/HASHOUT_LOG.md`, `frontend/HASHOUT_LOG.md`, `android/HASHOUT_LOG.md`, `demo/HASHOUT_LOG.md`, `demos/broadcast/HASHOUT_LOG.md`, `demos/inspect/HASHOUT_LOG.md`), anchored by file and symbol, with the version. Read the log before changing that layer.
- **No emoji, no em dashes** in code, interface text or markdown.
- **Versions** are written with dots, `v0.17.2`, everywhere.
- **Commits** follow Conventional Commits with the version in the summary. nodemode-ai's own work is committed as `nodemode-ai <mackin@nodemode.ai>`; a contributor, and any chat or agent working for one, commits under the contributor's own name and GitHub email, and nobody else's commits are re-authored, re-signed, squashed or rebased.
- **Engine commands.** A change to the engine's commands, formats, presets or MCP tools is followed in the same commit by `./formencoder agents sync`.
- **FFmpeg** changes only by replacing `src-tauri/binaries/ffmpeg-licence.json` and its licence files in one commit.
- **Pull requests** merge into main with a merge commit through the owner's `fpush` or `formpr`. The branch model is in `.docs/BRANCHING.md`.

## What CI checks

`.github/workflows/ci.yml` runs on pushes to main and `compile_v*` branches and on every pull request. formcompiler releases a commit only when it passed on that exact commit.

| Job | What it runs |
| --- | --- |
| `interface` | `npm ci`, `npm audit --audit-level=low`, `npm run build` in `frontend/` |
| `engine-hosts` | `cargo check --workspace --locked` of the encoding engine on Ubuntu, macOS and Windows |
| `engine` | the engine venv and a dev build of the encoding engine, `python -m compileall`, `python formencoder_engine.py --selfcheck`, `./formencoder agents sync --check`, then boots the engine, encodes a test clip over MCP and verifies it |
| `test` | `python -m pytest tests` in `backend/` with the runner's FFmpeg, then `setup/notices.py --check` and `setup/no_telemetry.py` |
| `android-start` | `setup/android_start_check` on Python 3.13 with only the packages of `backend/requirements_android.txt` |
| `window` | builds the interface and runs the Playwright smoke test in `frontend/tests/window` |
| `scripts` | `bash -n` on the launchers and setup scripts, `setup/lint_text.py` (no pictographs or em dashes), `py_compile` of `setup/*.py`, and `setup/check_freeze_bat.py` (the Windows freeze command parses as PyInstaller reads it) |
| `desktop-shell` | `cargo check` of the Tauri shell with placeholder files |

## Related

[[Releasing]] · [[Architecture]] · [[Troubleshooting]]
