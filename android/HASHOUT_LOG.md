# android · HASHOUT_LOG

Living record of decisions for the Android shell, newest first. Read before editing.

## The Chaquopy runtime has a second source and a pinned hash · 0.17.2 (../setup/android_wheels.py TARGET_URLS, target, runtime)

- In the first suite release run, 37 Android builds fetched the same Chaquopy runtime zip from Maven Central at once, and Maven Central answered 429 Too Many Requests, so FormEncoder's APK was not built. `target()` now tries Maven Central and then Google's mirror of it, which serves the identical file, and refuses either copy unless its SHA-256 matches the one pinned for Chaquopy's Python 3.13.16-0.

## The FFmpeg record names 7.1.5-3, with the Android build · 0.17.1 (../src-tauri/binaries/, ../THIRD-PARTY-NOTICES.txt)

- formai-binaries published `ffmpeg-7.1.5-3`: the four desktop archives of 7.1.5-2 byte for byte under new names, plus `aarch64-linux-android`. As `.docs/BRANCHING.md` says, `src-tauri/binaries/ffmpeg-licence.json` and `THIRD-PARTY-NOTICES.txt` are replaced by the release's own files (`LGPL-2.1.txt` was already the same). The record now pins the nine Android files, so `setup/android_binaries.py` packs FFmpeg instead of stopping with exit 2.
- The carried `THIRD-PARTY-NOTICES.txt` was still 7.1.5's; the release's adds libva, libdrm, nv-codec-headers and the AMF headers, which NOTICE.md already pointed to. Its copy in the top-level notices is updated by hand in the same three places `setup/notices.py` writes, since a full run needs every shipped package installed.
- Desktop pins are unchanged: the 7.1.5-3 desktop files are 7.1.5-2's, so a desktop install of either holds the same FFmpeg.

## The Android app · 0.17.0 (app/, ../setup/build_android, ../setup/android_wheels.py, ../setup/android_binaries.py, ../setup/notices_android.py, ../backend/formencoder_android.py)

- FormPDF's frame, as FormMark carries it: `MainActivity`, `Engine`, `Files` and `FormencoderApp` in `ai.nodemode.formencoder`, `applicationId` `dev.formai.formencoder` (formcompiler's `catalog.identifier`), minSdk 34, targetSdk and compileSdk 35, `arm64-v8a`, AGP 8.13.2, Kotlin 2.2.21, Chaquopy 17.2.0 with Python 3.13, Gradle 8.14.3.
- `Termux.kt`, `EngineProvider.kt` and `SecretKey.kt` are the suite's shared files, copied unchanged apart from the package line. The manifest has no custom permission; the provider is exported and answers only callers signed with the same key. `EngineProvider.clear()` runs when the engine stops, fails to start or ends on its own (the watch thread in `Engine`).
- `formencoder_android.start` returns three lines: the engine's address, the window key, the MCP path (`/mcp`); `EngineProvider.publish` gets all three. The window key reaches the page as `window.__FORMENCODER_WINDOW_KEY`, the same name the desktop shell uses, through a document-start script limited to the engine's origin.
- The engine's data folder is `filesDir/FormEncoder`; shared files land in its `Inbox` and outputs are written beside them, so Save a Copy and Share (the `FormencoderAndroid` bridge) only ever hand out files under `filesDir` (`Files.inside`).
- Size caps for shared files: 8 GiB for media (a phone's long recording is several GiB), 16 MiB for `.fequeue` and `.fepreset`. Only `content:` URIs are read; `file:` is refused with a toast.
- FFmpeg ships flat in `jniLibs/arm64-v8a` with `extractNativeLibs="true"` and legacy packaging, as formai-binaries' README maps it; `FORMENCODER_FFMPEG_DIR` points the engine at `nativeLibraryDir`, and the engine's FFmpeg finder knows the `lib<program>.so` names on Android only.
- `setup/android_binaries.py` reads the same record the desktop download uses (`src-tauri/binaries/ffmpeg-licence.json`). Until formai-binaries publishes the `aarch64-linux-android` archive and its record lands here, the build stops with exit 2 unless `FORMAI_ANDROID_ALLOW_MISSING_BINARIES=1`.
- The APK's notices take the engine crates' sections from the desktop `THIRD-PARTY-NOTICES.txt` (those used in `engine`), so the two never disagree about what `fe_core` carries.
