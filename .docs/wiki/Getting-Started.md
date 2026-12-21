# Getting Started

## Download the app

The desktop app for macOS, Windows and Linux is built and released by formcompiler with the pinned LGPL FFmpeg; download it from formai.tools or install it with FormPortal. The Android app is the release file `formencoder-<version>-android-arm64.apk`: it installs on Android 14 or later, on 64-bit Arm devices only (see [[Android]]).

## Requirements to run from source

Node 20.19+ or 22.12+, Python 3.12+ and Rust 1.95+ (`https://rustup.rs`). `./formencoder doctor` checks them, FFmpeg and the ports. FFmpeg does not need to be installed: on first boot formencoder downloads its pinned LGPL build into your data folder.

## Install and run

```bash
./formencoder install   # engine venv, the Rust encoding engine, interface packages
./formencoder           # the engine on 127.0.0.1:8270 and the interface on http://localhost:5270
```

Windows: `formencoder.bat install`, then `formencoder.bat`. One process serving the built interface: `./formencoder serve` (http://127.0.0.1:8270). One-click installers: `formencoder_oc_install` and `formencoder_oc_install.bat`.

## Commands

| Command | What it does |
| --- | --- |
| `./formencoder` or `./formencoder boot` | engine and interface together |
| `./formencoder backend`, `./formencoder frontend` | one half only |
| `./formencoder install [--dev]`, `./formencoder install-native [--dev]` | install everything, or rebuild only the encoding engine |
| `./formencoder install-tools [TOOL...] [--stage]` | build bmx, asdcplib and OpenJPEG from pinned tags for AS-10, AS-11, P2 and DCP |
| `./formencoder build`, `./formencoder serve` | build the interface, serve it from the engine |
| `./formencoder install-desktop`, `./formencoder freeze`, `./formencoder desktop dev`, `./formencoder desktop build` | the desktop app ([[Desktop]]) |
| `./formencoder encode FILE... [--preset ID] [--folder DIR]` | queue files, encode them, wait and print the results |
| `./formencoder queue`, `exec`, `batch`, `commands`, `describe`, `presets`, `probe`, `frame`, `wait`, `extensions`, `extension` | drive the running app from a terminal ([[Agents-and-MCP]]) |
| `./formencoder run mcp`, `./formencoder agents install`, `sync`, `status` | agents |
| `./formencoder counts [--write or --check]` | the README's code sizes |
| `./formencoder doctor`, `./formencoder clean [--all]` | checks, cleanup |
| `./build_app` (Windows `build_app.bat`) | the desktop app from a fresh checkout in one step |
| `setup/build_android [VERSION]` | the Android APK (a bash script with no Windows launcher) |

## The first encode

1. Drag a clip into the Queue (or press Cmd or Ctrl+I). It gets one output from the default preset, Match Source, High bitrate.
2. Drag a preset from the Preset Browser onto the source to add another output, for example Social Media, YouTube 1080p.
3. Click an output's format or preset to open Export Settings: Source, Output and Compare views, every setting of the format, effects, captions, metadata and publish, with the estimated file size.
4. Press Start (Enter). The Encoding panel shows each output's frame, speed and time left; the queue row turns Done.

Cmd or Ctrl+K searches every command. Workspaces (Default, Encoding, Ingest, Agent, Minimal) are in the Window menu.

## Where things are kept

Presets, logs, the saved queue, LUTs and the downloaded FFmpeg live in the formencoder data folder (`~/Formencoder`, or `FORMENCODER_DATA_DIR`). Outputs go beside their source unless a folder is set (Preferences, Output).

Next: the [[User-Manual]] for using the app, and [[Architecture]] for how the parts fit.
