<p align="center"><img src="assets/app-icon/formencoder-256.png" width="128" height="128" alt="FormEncoder icon: a dark rounded square with two violet bars and a gradient play triangle"></p>

<h1 align="center">FormEncoder</h1>

<p align="center">
  <b>Media encoding; a queue of sources with several outputs each.</b><br>
  Presets, formats, effects, captions and delivery,<br>
  in one window, on your machine. Offline, and yours.
</p>

<p align="center">
  <img alt="version 0.20.0" src="https://img.shields.io/badge/version-0.20.0-eef0f4?style=flat-square">
  <img alt="Rust" src="https://img.shields.io/badge/Rust-engine-b7410e?style=flat-square&logo=rust&logoColor=white">
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-interface-3178c6?style=flat-square">
  <img alt="macOS, Windows, Linux, Android" src="https://img.shields.io/badge/macOS%20%C2%B7%20Windows%20%C2%B7%20Linux%20%C2%B7%20Android-native-2f7bf5?style=flat-square">
  <img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-3a3a3a?style=flat-square">
  <img alt="Status: Live - v0.20.0" src="https://img.shields.io/badge/status-Live%20--%20v0.20.0-2ea043?style=flat-square">
</p>

<p align="center">
  <a href="https://formencoder.formai.tools/"><b>Download FormEncoder on formai.tools</b></a> ·
  <a href="#run-it-from-source">Run it from source</a>
</p>

<br>

<p align="center">
  <img src="docs/images/formencoder-hero.jpg" alt="FormEncoder encoding one source to three outputs: the Preset Browser, a queue with YouTube 1080p, TikTok 1080x1920 and animated GIF outputs, and the Encoding panel with progress and a live preview" width="100%">
  <br>
  <sub>One source, three outputs: YouTube 1080p, TikTok 1080x1920 and an animated GIF, encoding with a live preview.</sub>
</p>

<p align="center">
  <a href="#features">Features</a> ·
  <a href="#everything-in-the-box">In the box</a> ·
  <a href="#built-for-agents">Agents</a> ·
  <a href="#under-the-hood">Under the hood</a> ·
  <a href="#download">Download</a> ·
  <a href="#run-it-from-source">Run from source</a>
</p>

<table>
  <tr>
    <td width="25%" valign="top"><h3>Many outputs per source</h3>Drag presets onto a source to add outputs, and the queue encodes them in parallel.</td>
    <td width="25%" valign="top"><h3>Presets for every delivery</h3>93 encoding presets from web and social to broadcast, cinema, DVD and Blu-ray, plus 5 ingest presets.</td>
    <td width="25%" valign="top"><h3>Own Rust engine</h3>The encoding engine is written for FormEncoder and drives a pinned LGPL FFmpeg as a separate program.</td>
    <td width="25%" valign="top"><h3>Agent-ready</h3>The UI, the command line and an MCP server run the same 94 commands, so agents can drive the queue.</td>
  </tr>
</table>

## Features

<table>
  <tr>
    <td width="33%" valign="top">
      <img src="docs/images/formencoder-encoding.png" alt="FormEncoder queue with three sources and five outputs, three done and one encoding at 34 percent with a preview frame" width="100%">
      <br><sub>Three sources, five outputs, with progress and a preview.</sub>
      <h3>A queue that runs itself</h3>
      Each output shows status, speed and time left. Watch folders start encodes as files arrive.
    </td>
    <td width="33%" valign="top">
      <img src="docs/images/formencoder-settings.png" alt="Export Settings dialog for a TikTok 1080x1920 H.264 output with a preview and video settings" width="100%">
      <br><sub>Export Settings for a TikTok 1080x1920 output.</sub>
      <h3>Every setting, one dialog</h3>
      Source, Output and Compare views, then effects, video, audio, captions, publish and metadata.
    </td>
    <td width="33%" valign="top">
      <img src="docs/images/formencoder-agents.png" alt="The Agents panel with set-up buttons for Claude Code, Codex and Cursor, the MCP endpoints, permissions and recent agent activity" width="100%">
      <br><sub>The Agents panel: set-up, permissions and an activity log.</sub>
      <h3>Agents that change the queue</h3>
      An agent adds sources and outputs live, every change undoable. Permissions are yours to set.
    </td>
  </tr>
</table>

## Everything in the box

<table>
  <tr>
    <td width="33%" valign="top"><h4>94 commands</h4>Queue with undo · Export settings · Presets · Watch folders · Ingest with checksums · Media analysis · Previews · Logs</td>
    <td width="33%" valign="top"><h4>Effects and delivery</h4>LUTs · HDR to SDR conform · Overlays · Fit Tuning · Loudness normalisation · Captions · Speech to text · Metadata and XMP · Content Credentials · Publish to folders, FTP, S3, webhooks, YouTube, Vimeo, Facebook</td>
    <td width="33%" valign="top"><h4>40 formats</h4>H.264 · HEVC · AV1 · WebM · ProRes · DNxHR · CineForm · XDCAM · JPEG 2000 MXF · AS-10 · AS-11 · P2 · DCP · DPX · OpenEXR · GIF · audio</td>
  </tr>
</table>

## Built for agents

The window, the command line and the MCP server call the same 94 commands.

```sh
./formencoder encode clip.mov --preset system/youtube-1080p   # queue, encode and print results
./formencoder queue                                           # every output and its status
./formencoder probe clip.mov                                  # media information
./formencoder run mcp                                         # MCP server on stdio for Claude Code, Codex, OpenCode, Grok Build, Cursor and Antigravity; --check prints the version and the number of tools
```

`.mcp.json`, `.codex/config.toml` and `.cursor/mcp.json` are already wired in this repo. See [`AGENTS.md`](AGENTS.md).

In the window, the Terminal panel starts Claude Code, Codex, OpenCode, Grok Build, Cursor or Antigravity in a tab of its own that already knows FormEncoder's tools, and Ollama with the model you chose for it. A program that is not on the computer gets an Install button there, which runs its maker's own installer in a new tab with the command shown, then opens the program.

### Providers and the Assistant

Preferences, Providers sets a language model provider: OpenCode (`https://opencode.ai/inference/openai/v1`; a setting saved with the older `https://opencode.ai/zen/v1` keeps working), OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama, LM Studio, or your own OpenAI-compatible address with a key and a model typed or picked from its list. For OpenCode the endpoint follows the model: `/responses` for GPT models, Anthropic's Messages API for the models its list marks as Anthropic-compatible, chat completions for the rest. Keys go to the system keychain; where there is none, to an AES-GCM encrypted file readable only by you, its key kept outside the data folder (on Android, wrapped by the Android Keystore). A key is sent only to its own provider's address.

The Assistant panel (Window, Assistant) runs FormEncoder's own commands through the chosen model's tool calls: you ask in words and watch each change land in the queue, where you can undo it. Deleting, clearing, publishing and preferences stay with you. It is off until you turn it on in Preferences, Providers.

### Menus and the titlebar

On Linux and Windows FormEncoder draws its own titlebar: the mark, the menus, the title, the run status, the tools, then minimise, maximise or restore and close, with resize edges on every side. On Linux, Preferences, General has "Use the desktop's titlebar", which brings back your desktop's own titlebar with the menus in a row under it. On macOS the menus are only in the menu bar at the top of the screen, built from the same command list, and none is drawn in the window.

## Android

FormEncoder for Android is the same window and the same engine, for Android 14 (API 34) and newer on arm64 tablets, phones and desktop-mode devices:

- On a wide window with a mouse or touchpad you get the desktop layout; tablets get a touch-sized version of it and phones a single column. The full menu row is at the top on every device and scrolls sideways when the window is narrow.
- Share or open movies, audio, images, `.fequeue` queues and `.fepreset` presets from other apps, or pick them from the device in Add Source. Save on a finished output opens Android's own sheet, where you pick the place and the name; the output's menu has Share too.
- FFmpeg ships inside the app (LGPL, as separate programs, with its source offer in the app's notices). H.264 and HEVC use the device's own hardware encoders when MediaCodec offers them through FFmpeg; VP9, Opus, AAC, FLAC, ProRes, DNxHD and the image formats are software encoders, and MP3 is written by LAME, which ships inside the app the same way.
- Not on Android: x264 and x265, OpenH264, the other delivery tools (so AS-10, AS-11, P2 and DCP packages, speech to text and Content Credentials), the terminal tabs, and starting another Form app's engine. Each says so where you would use it.
- Agents: the Termux agents tab starts Claude Code, Codex, OpenCode or Grok Build inside Termux when Termux has them, or shows the two steps to set Termux up. Ollama is reached by its address, on the device or on another computer. The Assistant works with any provider.

Build it with `setup/build_android`; the APK is `release-dist/formencoder-VERSION-android-arm64.apk`. [`android/README.md`](android/README.md) has the details.

## Extensions

FormEncoder loads extensions made to the Form Extension Contract (API 1): FormPortal installs them, form.ext makes them and runs them from a folder while you work on one. They show in the Extensions menu, the Extensions panel (name, version, source, permissions, state) and the command palette; their panels dock beside FormEncoder's own or open as dialogs. Each runs in a sandboxed frame, asks once per version for what it needs, and changes the queue only through FormEncoder's own commands, one undo step at a time. Agents reach them with the `extensions_list` and `extension_command` MCP tools or `./formencoder extensions`. What an extension can read and change here is in [`docs/EXTENSIONS.md`](docs/EXTENSIONS.md); FormEncoder's older process plug-ins are in [`docs/PLUGINS.md`](docs/PLUGINS.md).

## Under the hood

Version 0.20.0 · Apache-2.0 · Rust encoding engine, Python service, TypeScript interface, Tauri 2 shell

- **Engine:** seven `fencoder` Rust crates in `native/`, loaded by the Python service as the `fe_core` extension.
- **FFmpeg:** a pinned LGPL build, run as a separate program and never linked.
- **Encoders:** hardware first (VideoToolbox, Media Foundation, NVENC, QSV, AMF, VA-API, and MediaCodec on Android), found by a test encode on each machine.
- **Capabilities:** [`docs/PARITY.md`](docs/PARITY.md) traces 84 capability rows: 82 Full, 2 Partial.
- **Tested:** backend tests (engine boot, MCP, consent, captions, versions) and a browser window test.

## Demo

Three offline demos open in Chrome or Edge with no install, engine or network, each on real, credited media and each showing a different side of the app, with a link row to move between them:

- [`demo/index.html`](demo/index.html), the Queue: the interface on a browser-side engine that probes your video or audio file, measures its loudness, and encodes it to WebM, GIF, WAV, AIFF, Ogg Opus or a still, with the Preset Browser and Export Settings. It opens on three sea clips and a public-domain reading ([`demo/CREDITS.md`](demo/CREDITS.md), [`demo/README.md`](demo/README.md)).
- [`demos/broadcast/index.html`](demos/broadcast/index.html), delivery specs: loudness against EBU R128, ATSC A/85 and other standards, captions as a sidecar or burned in, timecode and name overlays, a profile per destination and a verify report on the rendered file ([`demos/broadcast/CREDITS.md`](demos/broadcast/CREDITS.md), [`demos/broadcast/README.md`](demos/broadcast/README.md)).
- [`demos/inspect/index.html`](demos/inspect/index.html), inspect and convert: probe and compare sources, step frames exactly, put two encodes side by side, make a numbered image sequence, a GIF or a proxy, and check copies with MD5 ([`demos/inspect/CREDITS.md`](demos/inspect/CREDITS.md), [`demos/inspect/README.md`](demos/inspect/README.md)).

The same three open inside the app: from the Demos cards of an empty Queue or from Help > Demos. Each comes in as a new queue with its media and its outputs on the real engine, ready to encode; one Undo brings back what was queued before.

<!-- formbench:start -->
## FormBench

<p>
  <a href="https://formai.tools/benchmarks/formencoder/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://formai.tools/benchmarks/formencoder/score-dark.svg">
      <img src="https://formai.tools/benchmarks/formencoder/score.svg" alt="FormEncoder's current FormBench scores: Parity and Beyond" width="720">
    </picture>
  </a>
</p>

How FormEncoder compares with what it replaces and with its open rivals, check by check: [formai.tools/benchmarks/formencoder](https://formai.tools/benchmarks/formencoder/). The picture always shows the newest scores.
<!-- formbench:end -->

## Download

| Platform | Download | Release |
|---|---|---|
| macOS | [Download FormEncoder for macOS](https://formai.tools/get/formencoder/macos) | [FormEncoder releases on FormCompiler](https://github.com/nodemode-dev/formcompiler/releases?q=formencoder-v&expanded=true) |
| Windows | [Download FormEncoder for Windows](https://formai.tools/get/formencoder/windows) | [FormEncoder releases on FormCompiler](https://github.com/nodemode-dev/formcompiler/releases?q=formencoder-v&expanded=true) |
| Linux | [Download FormEncoder for Linux](https://formai.tools/get/formencoder/linux) | [FormEncoder releases on FormCompiler](https://github.com/nodemode-dev/formcompiler/releases?q=formencoder-v&expanded=true) |

All FormEncoder builds are compiled and released from [FormCompiler](https://github.com/nodemode-dev/formcompiler); this repo holds the source.

## Run it from source

Prefer it in your browser, or want to contribute? Run the web UI straight from this repo.

**Requires:** Node 20.19+ or 22.12+, Python 3.12+ and Rust 1.95+. `./formencoder doctor` checks them. FFmpeg is downloaded on first boot.

```sh
git clone git@github.com:nodemode-dev/formencoder.git
cd formencoder
./formencoder install   # engine venv, the Rust encoding engine, interface packages
./formencoder           # web UI at http://localhost:5270, engine on 127.0.0.1:8270
```

`./formencoder desktop dev` opens the desktop window instead (run `./formencoder install-desktop` first). On Windows use `formencoder.bat install`, then `formencoder.bat`.

Ports: interface 5270, engine 8270 (`FORMENCODER_PORT`). `FORMENCODER_AGENTS=deny` refuses every change from every agent, the Terminal panel's included; no value of it skips the agent permission prompt, which only the person can answer in the formencoder window.

> [!IMPORTANT]
> **Status:** Live. FormEncoder is built and released for macOS, Windows and Linux. AVC-Intra and vendor camera raw (R3D, ARRIRAW, X-OCN, Canon RAW, BRAW) are Partial, see [`docs/PARITY.md`](docs/PARITY.md).

**Contributing:** branch from `main`, keep changes to source here, and leave packaging and releases to FormCompiler. See [`.docs/BRANCHING.md`](.docs/BRANCHING.md) and [`AGENTS.md`](AGENTS.md).

## Repository

| Path | What it is |
|---|---|
| `native/` | The encoding engine: the fencoder Rust crates |
| `backend/` | FastAPI engine service, MCP server, terminal, family bridge, publish |
| `frontend/` | TypeScript and Vite interface |
| `src-tauri/` | Tauri 2 desktop shell |
| `setup/` | Scripts behind `./formencoder` |

Docs: [`.docs/wiki`](.docs/wiki) · Agents: [`CLAUDE.md`](CLAUDE.md), [`AGENTS.md`](AGENTS.md)

---

## Maintainers

| Maintainer | Role |
|---|---|
| [@nodemode-ai](https://github.com/nodemode-ai) | Owner |
| [@gbarnai](https://github.com/gbarnai) | Co-owner |

Code owners are set in [`.github/CODEOWNERS`](.github/CODEOWNERS).

## License

FormEncoder is licensed under Apache-2.0 ([`LICENSE`](LICENSE), SPDX `Apache-2.0`). Copyright 2026 NodeAgentc, Inc. Third-party notices: [`NOTICE.md`](NOTICE.md). FFmpeg is LGPL-2.1-or-later and runs as a separate program. OpenH264 Video Codec provided by Cisco Systems, Inc.

<sub>Screenshot content: CC0 photos from Poly Haven, used as video clips.</sub>

<sub>Adobe, Media Encoder and Premiere are trademarks of Adobe. Apple and ProRes are trademarks of Apple Inc. They are named only to identify file formats and compatibility. FormEncoder is an independent project and is not affiliated with or endorsed by them.</sub>
