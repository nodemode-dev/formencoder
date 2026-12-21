# Desktop

The desktop app is a Tauri 2 shell around the same interface, with the engine service frozen as the `formencoder-engine` sidecar and the pinned LGPL FFmpeg bundled. It adds the splash, file associations (media, `.fequeue`, `.fepreset`), FormEncoder's own title bar on Linux and Windows (the menus only in the system menu bar on macOS), the interface size as page zoom, and the AppImage's applications-menu entry.

## Layout

| Path | What lives there |
| --- | --- |
| `src-tauri/src/main.rs`, `engine_start.rs` | Single instance, the splash, starting the sidecar on a free loopback port, opening files |
| `src-tauri/src/titlebar.rs`, `ui_scale.rs`, `reveal.rs` | The title bar, the interface size, showing a window only when it is ready |
| `src-tauri/src/desktop_entry.rs`, `system_wayland.rs` | The AppImage's menu entry and the system's Wayland libraries |
| `src-tauri/src/win_job.rs` | On Windows, the engine ends with the app |
| `src-tauri/tauri.conf.json` | Version, bundles, file associations, the updater (public key empty) |
| `src-tauri/binaries/ffmpeg-licence.json` | The pinned FFmpeg record every fetch and bundle is checked against |
| `setup/bundle_ffmpeg.py`, `setup/freeze_backend`, `setup/desktop_build` | Staging FFmpeg, freezing the engine, the build |
| `setup/sign_resources.py`, `setup/check_freeze_bat.py` | Signing bundled resources on macOS; checking the Windows freeze command |
| `build_app`, `build_app.bat` | The whole desktop build in one step |

## Building

```bash
./formencoder install-desktop   # PyInstaller and the Tauri toolchain check (Linux also needs the webkit2gtk-4.1 packages)
./formencoder desktop dev       # the app, with the engine frozen as its sidecar
./formencoder desktop build     # bundles in src-tauri/target/release/bundle
```

`desktop build` builds the interface, freezes the engine service with `fe_core`, the interface, the agent templates, the skills and the bundled LUTs into the `formencoder-engine` sidecar, stages the pinned LGPL FFmpeg for the target into `src-tauri/ffmpeg` (every file checked against `src-tauri/binaries/ffmpeg-licence.json`), then runs `tauri build`.

From a fresh clone, `./build_app` (macOS and Linux) runs the whole chain in one go: it checks Python, Node and Rust (installing Rust with rustup when missing), installs the engine service, the encoding engine and the interface, installs the desktop packages, then does what `desktop build` does. On macOS it bundles the `.app` (ad-hoc signed unless `APPLE_SIGNING_IDENTITY` is set), packs a DMG and copies the app to Applications; on Linux it builds the `.deb`. Flags: `--no-install`, `--install` (Linux, apt), `--open`, `--clean`. The log is `build_app.log`. `build_app.bat` is the Windows equivalent, producing the MSI and setup `.exe`.

| OS | Bundles |
| --- | --- |
| macOS Apple silicon and Intel | `.app`, `.dmg` |
| Windows x64 | `.msi`, setup `.exe` |
| Linux x64 | `.deb`, `.rpm`, `.AppImage` |

On Windows the engine is one folder (`formencoder-engine.exe` with `formencoder-engine-files` beside it, `src-tauri/tauri.windows.conf.json`), so a start does not unpack it, and it settles its cache folders and the slow Windows lookups before it imports anything (`backend/engine_start.py`). On macOS and Linux it stays one file.

The app starts the sidecar on a free loopback port, shows the splash until the engine answers, then opens the interface. Files opened with the app (media, `.fequeue`, `.fepreset`) are queued, opened or imported. The sidecar exits with the app.

## The contract

1. The shell never edits the queue; it starts the engine and hosts the window.
2. The bundled FFmpeg must match `src-tauri/binaries/ffmpeg-licence.json`. Change it only by replacing that record, with its `LGPL-2.1.txt` and `THIRD-PARTY-NOTICES.txt`, in one commit (see `.docs/BRANCHING.md`).
3. `src-tauri/Cargo.toml` and `src-tauri/tauri.conf.json` change in every release bump ([[Releasing]]).

## Gotchas

- `cargo check` in `src-tauri/` needs `frontend/dist` and a sidecar file; CI makes placeholders.
- Update checks stay off until `plugins.updater.pubkey` holds the key matching formcompiler's `TAURI_SIGNING_PRIVATE_KEY`.
- The Windows installer ends a running engine before it replaces files (`backend/HASHOUT_LOG.md`, v0.15.0).

## Related

[[Architecture]] · [[Getting-Started]] · [[Releasing]]
