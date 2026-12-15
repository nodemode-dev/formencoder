# android · HASHOUT_LOG

Living record of decisions for the Android shell, newest first. Read before editing.

## The Android app · 0.17.0 (app/, ../setup/build_android, ../setup/android_wheels.py, ../setup/android_binaries.py, ../setup/notices_android.py, ../backend/formencoder_android.py)

- FormPDF's frame, as FormMark carries it: `MainActivity`, `Engine`, `Files` and `FormencoderApp` in `ai.nodemode.formencoder`, `applicationId` `dev.formai.formencoder` (formcompiler's `catalog.identifier`), minSdk 34, targetSdk and compileSdk 35, `arm64-v8a`, AGP 8.13.2, Kotlin 2.2.21, Chaquopy 17.2.0 with Python 3.13, Gradle 8.14.3.
- `Termux.kt`, `EngineProvider.kt` and `SecretKey.kt` are the suite's shared files, copied unchanged apart from the package line. The manifest has no custom permission; the provider is exported and answers only callers signed with the same key. `EngineProvider.clear()` runs when the engine stops, fails to start or ends on its own (the watch thread in `Engine`).
- `formencoder_android.start` returns three lines: the engine's address, the window key, the MCP path (`/mcp`); `EngineProvider.publish` gets all three. The window key reaches the page as `window.__FORMENCODER_WINDOW_KEY`, the same name the desktop shell uses, through a document-start script limited to the engine's origin.
- The engine's data folder is `filesDir/FormEncoder`; shared files land in its `Inbox` and outputs are written beside them, so Save a Copy and Share (the `FormencoderAndroid` bridge) only ever hand out files under `filesDir` (`Files.inside`).
- Size caps for shared files: 8 GiB for media (a phone's long recording is several GiB), 16 MiB for `.fequeue` and `.fepreset`. Only `content:` URIs are read; `file:` is refused with a toast.
- FFmpeg ships flat in `jniLibs/arm64-v8a` with `extractNativeLibs="true"` and legacy packaging, as formai-binaries' README maps it; `FORMENCODER_FFMPEG_DIR` points the engine at `nativeLibraryDir`, and the engine's FFmpeg finder knows the `lib<program>.so` names on Android only.
- `setup/android_binaries.py` reads the same record the desktop download uses (`src-tauri/binaries/ffmpeg-licence.json`). Until formai-binaries publishes the `aarch64-linux-android` archive and its record lands here, the build stops with exit 2 unless `FORMAI_ANDROID_ALLOW_MISSING_BINARIES=1`.
- The APK's notices take the engine crates' sections from the desktop `THIRD-PARTY-NOTICES.txt` (those used in `engine`), so the two never disagree about what `fe_core` carries.
