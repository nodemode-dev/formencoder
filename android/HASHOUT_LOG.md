# android · HASHOUT_LOG

Living record of decisions for the Android shell, newest first. Read before editing.

## LAME ships in the APK, so MP3 works · 0.20.0 (../setup/android_lame.py, ../setup/build_android, ../backend/formencoder_android.py, ../native/fencoder-io/src/tools.rs)

- Issue 41. The LGPL FFmpeg has no MP3 encoder on any system. The desktop app carries LAME for that and the APK carried nothing, so the MP3 format and both MP3 presets ended in "no MP3 encoder".
- `setup/android_lame.py` compiles the tarball `setup/install_tools.py` pins with the NDK (API 34, 16 KB pages) as a program, and `setup/build_android` stops when it cannot, since an APK without it would bring the issue back. It needs `make`.
- `tools::exe` is `lib<program>.so` on Android, and `FORMENCODER_TOOLS_DIR` is `nativeLibraryDir`. The engine keeps which encoders it found in `encoders.json` under a name that holds the list of outside encoders, so an updated app looks again by itself.
- The H.264 format offers MP3 sound wherever an MP3 encoder is found, and LAME could not serve a video until the same version (../native/HASHOUT_LOG.md).
- SourceForge turns builds away at times, so `fetch_tarball` tries Debian's copy of the same file second, for the desktop too. The SHA-256 decides, not the address.
- Checked on a computer: the whole engine built for Android, with the APK's FFmpeg and LAME, run on the loader and system libraries of Google's Android 14 image under emulation. MediaCodec does not exist there, so an H.264 video with MP3 sound was checked with another video encoder in its place. Not run on a device.

## A second source for what Maven Central holds, and the live channel · 0.19.3 (settings.gradle.kts, ../backend/app/routers/live.py)

- 0.19.2 has no APK: Gradle stopped in each of the release's three tries. Maven Central answers 429 to a busy address, and formcompiler's mirror script left out the group `com.google.android`, whose `annotations` 4.1.1.4 only Maven Central and its mirrors hold. The three tries run on one machine with one address, so trying again did not help.
- `settings.gradle.kts` names Google's mirror of Maven Central before Maven Central itself, for the plugins and for the app's own libraries. Gradle asks Maven Central only for what the mirror does not have. formcompiler's script is corrected too, for every app.
- Tried with a proxy that answers 429 for Maven Central and an empty Gradle cache: 0.19.2 stops as in the release, with either change alone the APK is made and Maven Central is not asked once.
- `/api/live` let a caller without a ticket watch, and a watcher hears about encodes with their file names. The window always brings a ticket, so on Android a socket without one is refused before it opens. On the desktop watching stays possible.

## The notices step takes the wheels this build makes · 0.19.1 (../setup/build_android)

- `setup/android_wheels.py` builds `fe_core` and pydantic-core against API 34 (`API`), so maturin names them `android_34_arm64_v8a`. The pip call that collects the packages for the notices accepted only android_24, 23 and 21, and pip takes a given platform by its exact name, so it answered "No matching distribution found for fe-core" right after building it, and no APK was made. The call names android_34 too. The lower names stay, for Chaquopy's own wheels.
- Both lines are from 0.17.0. None of the releases 0.17.0 to 0.18.1 has an APK at the address the other Form apps use. The other apps build against API 24, so their names match.
- `setup/build_android` was run from start to end on a computer and made the APK: signed with the debug key, arm64 only, fit for 16 KB pages, with fe_core, pydantic-core, FFmpeg and the window inside. It was not run on a device.

## A start that can be tried again, saves through Android's sheets, and settings that stay · 0.19.0 (app/src/main/, ../setup/android_start_check, ../setup/no_telemetry.py)

- The app could not start: FastAPI 0.142 needs `opentelemetry-api`, and Android installs only the packages `requirements_android.txt` lists. No FormEncoder code used it. FastAPI is 0.141.1 everywhere, and `setup/no_telemetry.py` refuses a telemetry package in any requirements file or lockfile, with everything they pull in.
- `Engine.kt` keeps only a good start. A failed start used to be kept until Android ended the process, so opening the app again showed the same failure. The screen now shows the engine's own reason with Try again. A turn number keeps an old start, stop or watcher from overwriting a newer one, and the engine stops only when the last window has gone.
- The bridge has `save(token, path, name, mime)` and the new `saveFolder(token, path)`. Each answers the name used, or '' when the person cancelled; on a failure the shell shows its own message first. The save sheet's type follows the name's ending, because Android adds a second ending when the two disagree.
- `Files.inside` no longer lets the page save or share FormEncoder's own state (`agent.key`, `secrets.sealed`, settings, databases, terminal tabs). Finished encodes can lie in any folder under `filesDir`, so folders stay allowed and state files are named instead.
- The engine's port can change between starts, and a WebView keeps settings by address. `window_script()` is added before `loadUrl` for each new WebView, so the page finds its settings before its first script runs.
- `form-resume` is sent in `onResume`: after a pause a WebView's socket can be dead without a close event. A pen or finger screen no longer counts as a mouse.
- `android.webkit.WebView.MetricsOptOut` is true: Google's WebView sends no usage statistics for this app.
- `setup/android_start_check` runs in CI and before the APK is built. It imitates Chaquopy, where a package with `__init__.py` is on disk only after it is imported, and starts the engine again after a stop and after a kill with a stale lock.
- Checked on imitated Android only (the listed packages on Python 3.13, the window in Chrome, the Kotlin compiled), not on a device.
- Left open: an encode running when the person leaves with Back stops with the engine, and there is no foreground service, so Android may end a long encode in the background. If Android drops the activity while a sheet is open, the answer is lost. Several films cannot be shared to the app at once.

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
