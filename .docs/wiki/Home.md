# formencoder

The media encoder of the form family, beside formcut (video), formvfx (motion graphics), formwav (audio) and formvis (images). A queue of sources with several outputs each, 93 encoding presets and 5 ingest presets, 40 formats from H.264, HEVC, AV1 and WebM to ProRes, DNxHR, XDCAM MXF, AS-10, AS-11, P2, Blu-ray and DCP, image sequences, GIF and audio, watch folders, card ingest with checksums, proxies, LUTs, HDR to SDR conform, overlays, Fit Tuning, loudness normalisation, captions with speech to text, metadata, Content Credentials, plug-ins and publishing to storage, YouTube, Vimeo and Facebook, on macOS, Windows, Linux and Android.

Every action in formencoder is a command with an id, so people and agents use the same tools: Claude Code, Codex, Cursor, Antigravity, Grok Build and OpenCode drive formencoder from its embedded terminal through MCP, with a skill that teaches them the workflow, and the Assistant panel works through any language model provider. The encoding engine is formencoder's own Rust workspace in `native/`, loaded by a Python FastAPI engine service; FFmpeg runs as a separate program and is never linked.

**Current version:** v0.20.0 · **Stack:** Rust with PyO3 (encoding engine), Python 3.12 and FastAPI (engine service), vanilla TypeScript and Vite (interface), Rust and Tauri 2 (desktop shell), Kotlin and Chaquopy (Android shell), the pinned LGPL FFmpeg 7.1.5-3 · **Platforms:** macOS, Windows, Linux, web (browser from source), Android 14 or later (arm64)

## Status at a glance

| Area | State |
| --- | --- |
| Encoding engine, queue, presets, export settings | Stable; compiled on macOS, Windows and Linux in CI, with a verified encode over MCP |
| Interface | Stable; a Playwright window smoke test runs in CI |
| MCP server, Terminal panel, command line | Stable; the skill references are checked against the engine in CI |
| Desktop app (macOS, Windows, Linux) | Released by formcompiler with the pinned FFmpeg |
| Android app | **In testing**: new in v0.17.0; v0.19.0 fixed its start and v0.19.1 its build, so v0.19.1 is the first version to use; v0.20.0 added MP3. The other delivery tools, x264, x265 and OpenH264 are desktop only · see [[Android]] |
| Delivery tools (AS-10, AS-11, P2, DCP, Kvazaar, LAME, whisper.cpp, c2patool) | Desktop only, except LAME, which the Android app has too; AVC-Intra is not available |
| Interface language | English only |
| Desktop update checks | **Off** until the updater public key in `src-tauri/tauri.conf.json` is set |

## Where to go

- New machine or new contributor: [[Getting-Started]]
- How the parts fit together: [[Architecture]]
- Using the app, the full user manual: [[User-Manual]] · [[Manual-Queue-and-Presets]] · [[Manual-Encoding]] · [[Manual-Form-Family]] · [[Manual-Extensions-and-Plug-ins]] · [[Manual-Agents-and-Assistant]] · [[Manual-Preferences-and-Shortcuts]] · [[Manual-Android-and-Touch]]
- Subsystems: [[Encoding-Engine]] · [[Engine-Service]] · [[Agents-and-MCP]] · [[Desktop]] · [[Android]]
- Conventions, CI and branches: [[Development-Workflow]]
- Building a release: [[Releasing]]
- Something broke: [[Troubleshooting]]
- [Parity](https://github.com/nodemode-dev/formencoder/blob/main/docs/PARITY.md): formencoder against Media Encoder, row by row

## Editing this wiki

The source of truth is the `.docs/wiki/` folder in this repository. Edit pages there on a `docs/*` branch and merge them through a pull request. The `wiki` workflow (`.github/workflows/wiki.yml`) publishes the folder to the GitHub wiki on every push to main that touches `.docs/wiki/`, and it can be run by hand. Direct edits in the GitHub wiki UI are overwritten by the next publish, so keep every change in the repository. The GitHub wiki must have one page created by hand once before the first publish; until then the workflow stops and says so.

Changing a subsystem's contract means updating its page in the same pull request.

Formatting rule for every page: no emoji anywhere, no em dash (use an interpunct `·`, a comma, a colon or parentheses), versions written `v1.2.3` with dots, times in US Eastern.
