# Android

FormEncoder for Android is the desktop app's window and engine in a small Kotlin shell, built the way FormPDF's is. Chaquopy (Python 3.13) runs the engine service (`backend/app`, started by `backend/formencoder_android.py`) inside the app on `127.0.0.1`, with formencoder's own encoding engine (`native/fencoder-py`, imported as `fe_core`) built for `aarch64-linux-android`. An Android WebView shows the window. It needs Android 14 (API 34) or later, `arm64-v8a`. The app is **in testing**: new in v0.17.0, with its start, saving and touch layout fixed in v0.19.0 and its build in v0.19.1.

## Layout

| Path | What lives there |
| --- | --- |
| `android/app/src/main/java/ai/nodemode/formencoder/MainActivity.kt` | The WebView, the window key, shared files, and the `FormencoderAndroid` bridge: `save` (Android's save sheet), `saveFolder` (its folder sheet) and `share` |
| `android/app/src/main/java/ai/nodemode/formencoder/Engine.kt` | Starting and watching the engine; a failed start shows its reason and Try again |
| `android/app/src/main/java/ai/nodemode/formencoder/EngineProvider.kt` | Lets other Form apps signed with the same key find the engine (authority `dev.formai.formencoder.engine`) |
| `android/app/src/main/java/ai/nodemode/formencoder/Files.kt` | The data folder `filesDir/FormEncoder`, its Inbox, size caps |
| `android/app/src/main/java/ai/nodemode/formencoder/SecretKey.kt`, `Termux.kt` | The suite's key store key and Termux bridge |
| `android/README.md`, `android/HASHOUT_LOG.md` | What the shell does and why |
| `backend/formencoder_android.py`, `backend/requirements_android.txt` | The engine's Android entry and packages |
| `backend/app/routers/outbox.py`, `backend/app/services/outbox.py` | Files on their way to Android's sheets (`/api/android/outbox`) |
| `backend/app/routers/window_store.py`, `backend/app/services/window_store.py` | The window's settings, kept between starts (`/api/window/store`) |
| `setup/build_android` | The APK build |
| `setup/android_start_check` | Starts the engine as the app does, with only the app's packages; also after a stop and after a kill. Runs in CI and before the APK is built |
| `setup/no_telemetry.py` | Fails when a telemetry package is in a requirements file or lockfile |
| `setup/android_wheels.py` | Builds `fe_core` and pydantic-core with maturin; fetches the Chaquopy runtime from Maven Central or Google's mirror, checked against a pinned SHA-256 |
| `setup/android_binaries.py` | Fetches FFmpeg and ffprobe from formai-binaries' `aarch64-linux-android` release, checked against `src-tauri/binaries/ffmpeg-licence.json` |
| `setup/android_lame.py` | Builds LAME with the NDK from the tarball `setup/install_tools.py` pins, as `liblame.so` |
| `setup/notices_android.py` | The APK's third-party notices |
| `frontend/src/ui/android.ts`, `frontend/src/ui/termux.ts`, `frontend/src/styles/android.css` | The window side: form factor, the save and share bridge, the Termux tab |

## How the APK is built

`setup/build_android [VERSION]` writes `release-dist/formencoder-VERSION-android-arm64.apk`; VERSION defaults to the one in `src-tauri/tauri.conf.json`. It needs Java 17 or newer, the Android SDK (`ANDROID_SDK_ROOT` or `ANDROID_HOME`), Node 22, Python 3.13 as `python3.13` and Rust with the `aarch64-linux-android` target; the NDK is installed unless `NDK_HOME` names one. FFmpeg and ffprobe ship as `libffmpeg.so` and `libffprobe.so` in `jniLibs/arm64-v8a`, with FFmpeg's shared libraries beside them, and LAME as `liblame.so`, built there with the NDK and `make`; nothing is downloaded at run time. Without an Android FFmpeg release the build stops, unless `FORMAI_ANDROID_ALLOW_MISSING_BINARIES=1`, and then the app says encoding is not in this build.

The APK is signed with the family release key when `FORMAI_ANDROID_KEYSTORE`, `FORMAI_ANDROID_KEYSTORE_PASSWORD`, `FORMAI_ANDROID_KEY_ALIAS` and `FORMAI_ANDROID_KEY_PASSWORD` are set, and with the debug key otherwise. For releases, formcompiler's experimental `android` extra runs the build; its failure does not block the desktop release.

## What works and what does not

| Works on Android | Desktop only |
| --- | --- |
| The queue, presets, export settings, effects, captions read and written, metadata | x264 and x265 (the FFmpeg build is LGPL) and OpenH264 |
| H.264 and HEVC on the device's own encoders (`h264_mediacodec`, `hevc_mediacodec`) where it has them | The delivery tools: AS-10, AS-11, P2 and DCP packages, speech to text, Content Credentials |
| MP3, as files of its own and as the sound of an H.264 video, through LAME (from v0.20.0); VP9, Opus, AAC, FLAC, PCM, ProRes, DNxHD and the image formats in software | NVENC, VA-API, QSV, AMF and VideoToolbox |
| The Assistant with any provider | Terminal tabs and the desktop agent programs (they run in Termux) |
| Claude Code, Codex, OpenCode and Grok Build in Termux | Starting another Form app's engine (open that app and it is found) |

FormEncoder says so where each unavailable feature is asked for. The window takes the desktop layout on a window at least 1024dp wide with a mouse, a touch-sized one on tablets (600dp) and a single column on phones, with the full menu row on every size.

## Files and saving through ACTION_CREATE_DOCUMENT

Movies, audio, images, `.fequeue` and `.fepreset` shared or opened from other apps (`content:` only; 8 GiB for media, 16 MiB for queues and presets) are copied into the Inbox and queued, opened or imported. Outputs are written beside them in the app's storage. **Save** on a finished row, the save button in the queue's bar and **Save a Copy to This Device** in the row's menu go through Android's save sheet (`ACTION_CREATE_DOCUMENT`), so the person picks the folder and name. An output with several files, such as an image sequence or a film with its captions, and several outputs together go through the folder sheet (`ACTION_OPEN_DOCUMENT_TREE`). Save Queue, Export Preset, Convert Captions, the Media Browser's Save a Copy and an extension's save end in the same sheets. **Share** hands a file to another app (`ACTION_SEND`). All of them only ever hand out files under the app's own folder, never FormEncoder's keys and settings.

## The link and the settings

The page checks its link to the engine (`/api/live`) every 20 seconds, with each command and when the app is shown again (`form-resume`), and replaces a link that does not answer in 3 seconds. The engine's port can change between starts, so the window's settings are kept in `window-store.json` in the data folder and put back before the page's first script.

## Termux

The Terminal panel's Termux agents tab starts Claude Code, Codex, OpenCode or Grok Build inside Termux when Termux has them, or shows the two steps that let FormEncoder use Termux. Ollama is reached by its address in Preferences, Providers.

## Related

[[Desktop]] · [[Agents-and-MCP]] · [[Manual-Android-and-Touch]]
