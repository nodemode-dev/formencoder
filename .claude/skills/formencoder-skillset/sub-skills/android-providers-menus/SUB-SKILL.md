---
name: android-providers-menus
description: Changing formencoder for Android, its language model providers and Assistant, the agent dock's programs, and its menus and titlebar. Use for android/ (the Kotlin shell, Chaquopy, jniLibs, Termux.kt, EngineProvider.kt, SecretKey.kt), setup/build_android and its helpers, backend/formencoder_android.py, FFmpeg and MediaCodec on Android, backend/app/services/providers.py, form_secrets.py and the /api/providers and /api/assistant routes, the Assistant panel, OpenCode, Ollama and Grok Build in the dock, the Linux and Windows titlebar, the Linux desktop-titlebar setting and the macOS global menu.
---

# android-providers-menus

## Android (contract C5, group A)

- Shell: `android/app/src/main/java/ai/nodemode/formencoder/` (`MainActivity`, `Engine`, `Files`, `FormencoderApp`), applicationId `dev.formai.formencoder`, minSdk 34. `Termux.kt`, `EngineProvider.kt` and `SecretKey.kt` are the suite's shared files: copy new versions from the suite unchanged except the package line, never edit them here.
- Engine: `backend/formencoder_android.py` sets `FORMENCODER_PLATFORM=android`, the data folder `filesDir/FormEncoder`, `FORMENCODER_FFMPEG_DIR` to `nativeLibraryDir`, and returns address, window key and MCP path. `config.on_android()` and `config.not_on_android(what, instead)` are the only checks and the only wording for what Android lacks.
- `fe_core` for Android: `setup/android_wheels.py` builds `native/fencoder-py` with maturin against Chaquopy's libpython; `backend/requirements_android.txt` pins `fe-core` to the release version (a version site).
- FFmpeg: `setup/android_binaries.py` reads the `aarch64-linux-android` target of `src-tauri/binaries/ffmpeg-licence.json`, checks every file and packs `libffmpeg.so`, `libffprobe.so` and every shared library flat in `jniLibs/arm64-v8a`. A library the record does not list stops the build. Nothing is downloaded at run time on Android.
- LAME: `setup/android_lame.py` builds the desktop's pinned tarball with the NDK into `jniLibs/arm64-v8a/liblame.so`, 16 KB pages, its own program. `formencoder_android.py` sets `FORMENCODER_TOOLS_DIR` to `nativeLibraryDir` and `tools.rs` looks for `lib[program].so` on Android, so another delivery tool built the same way is found with no further change. Its notices come from `lame_section` in `setup/notices_android.py`.
- Hardware encoding: `h264_mediacodec` and `hevc_mediacodec` are in the encoder table and `_mediacodec` is a hardware suffix; the existing short test encode decides whether a device has them. Rate control is `-bitrate_mode cbr` or `vbr` with the target bitrate; there is no constant quality mode, and the plan says so in its notes.
- Not on Android, each said in the app's words: terminal tabs and desktop agent programs (Termux instead), delivery tools other than LAME (`tools::require` names the Android case), OpenH264, speech models, FFmpeg downloads, starting another app's engine.
- Window: `index.html`'s boot script sets `data-platform` and `data-form` from `window.__FORM_PLATFORM__` before the first paint; `styles/android.css` holds every Android rule. The full menu row shows on every form factor and scrolls sideways.
- Bridge `window.FormencoderAndroid`: `save(token, path, name, mime)`, `saveFolder(token, path)`, `share(token, path, name, mime)`, `home(token)`, `termuxProbe`, `termuxAllow`, `termuxStart`; answers reach `__formencoderAndroidDone(token, text)`, '' when cancelled. Every export goes through `saveOutputs`, `saveFiles` or `stage` with `saveStaged` in `ui/android.ts`; no notice before the answer, and it uses the answered name.
- Routes only on Android, behind the window key: `POST /api/android/outbox?name=`, `/api/android/outbox/gather`, `/api/android/outbox/drop`, `PUT /api/window/store`.
- `/api/live` takes `{"type":"ping","n"}` and answers a pong; the window names itself with `session` in the address, and the hello has `engine` and `asking`. The shell sends `form-resume` when the app is shown again.
- After any change to the start or the packages run `setup/android_start_check` with a Python 3.13 that has only `requirements_android.txt`, and `setup/no_telemetry.py`: nothing about a person or their use may leave the device.

## Providers and the Assistant (contract C2)

- `backend/app/services/providers.py` keeps the `providers` and `assistant` sections in `settings.json` in the data folder, written only through window-key routes (an agent reaches the engine's `prefs.set`, and a provider's address decides where its key goes, so these settings stay out of the engine's preferences).
- Keys go through `backend/app/form_secrets.py` only (the family's copy, unchanged). Never log a key, put one in an environment, or send it anywhere but its provider's address.
- The Assistant (`frontend/src/panels/assistant.ts`, `backend/app/routers/assistant.py`) offers every engine command except destructive and open-world ones and the `prefs`, `shortcuts`, `settings` and `plugin` families, run with source `assistant`, plus the window's own commands (panels, workspaces, zoom). It is off until the person turns it on.

## Agent dock (contract C3)

- The shared dock folder (`frontend/src/dock/`) and `backend/app/services/agent_lookup.py` are hash-locked. OpenCode and Ollama are added at run time by `backend/app/services/agent_extra.py` and the adapter's `t()` labels; Grok is labelled Grok Build through the adapter's `strings`.
- OpenCode tabs get their MCP entry in `opencode.json` in the tab's own folder (`mcp` key, `environment`), removed when the tab closes. Ollama tabs run `ollama run` with the model chosen for the Ollama provider.

## Menus and titlebar (contract C4)

- `src-tauri/src/titlebar.rs`: no decorations on Linux and Windows, the desktop's titlebar on Linux when `titlebar.json` says so (read before the window is built), macOS decorated. The page learns the mode from `window.__FORMENCODER_TITLEBAR`.
- `frontend/src/ui/titlebar.ts` draws minimise, maximise or restore and close, the drag region and the resize edges; `frontend/src/ui/native-menu.ts` builds the macOS menu bar from the same rows the in-window menu bar shows (`MenuBar.itemsFor`). On macOS no menu bar is drawn in the window, even when building the native one fails.
