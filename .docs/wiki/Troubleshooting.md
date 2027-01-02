# Troubleshooting

Real failure modes, taken from the CHANGELOG, the HASHOUT logs and the README, each with its fix.

## Running from source

| Symptom | Cause and fix |
| --- | --- |
| No FFmpeg | formencoder downloads its pinned LGPL build into the data folder on first boot; `./formencoder doctor` checks it. Help > Download formencoder's FFmpeg (LGPL) fetches it again. Only files that match `src-tauri/binaries/ffmpeg-licence.json` are installed |
| An H.264 preset fails on a computer without a hardware encoder | Software H.264 is Cisco's OpenH264, downloaded from Cisco in Preferences, Delivery Tools. VP9 presets such as `system/webm-vp9-1080p` work everywhere |
| AS-10, AS-11, P2 or DCP outputs fail from source | Build the delivery tools with `./formencoder install-tools`; the desktop app ships them |
| A change in `native/` does not show up | Run `./formencoder install-native` (or `--dev`) and restart the engine |
| `./formencoder agents sync --check` fails in CI | Commands, formats, presets or tools changed without a sync. Run `./formencoder agents sync`; rebuild `form-functions.json` with `python -m app.functions manifest --write` in `backend` |
| The engine stops or refuses to start | Read `logs/formencoder-engine.log` in the data folder (`~/Formencoder`) |

## Agents

| Symptom | Cause and fix |
| --- | --- |
| An outside agent's change is refused | No window is open to ask, or `FORMENCODER_AGENTS=deny` is set. Open formencoder, or start the agent from the Terminal panel |
| Windows: a program installed by npm does not start, or a first message is refused | Fixed in v0.15.0: npm programs start directly, and a first message the command interpreter would refuse is typed into the tab once it is ready |
| Grok Build is not found | Set `FORMENCODER_GROK_BIN` to the program |

## Desktop

| Symptom | Cause and fix |
| --- | --- |
| Linux AppImage crashes at start on Wayland | Fixed: it uses the system's Wayland libraries; `FORMENCODER_BUNDLED_WAYLAND=1` keeps the bundled ones for testing |
| macOS: a new start waits and is refused after an earlier engine ended | Fixed: an ended engine counts as gone. Update |
| The Windows build stopped while packaging the engine | A slip in the PyInstaller command; CI now runs `setup/check_freeze_bat.py` on it |
| No update offered | Update checks are off while the updater public key in `src-tauri/tauri.conf.json` is empty |

## Family

| Symptom | Cause and fix |
| --- | --- |
| A family source stays on Preparing | The other app's engine is starting headless or never answered; one that never answers is stopped. Open that app to check it renders |
| FormWAV or FormVis sources not found | They are found at their own port or through their discovery records; FormCut, FormVFX, FormWAV and FormVis installed by FormPortal are found in FormPortal's apps folder |

## Android

| Symptom | Cause and fix |
| --- | --- |
| FormEncoder does not start on Android: `No module named 'opentelemetry'` | Fixed in v0.19.0: a library had begun to need a package the app does not carry. Update |
| The app opens a second time and nothing answers | Fixed in v0.19.0: the encoding engine did not start again while Android kept the app in memory. Update |
| The theme and panel sizes are gone after a restart on Android | Fixed in v0.19.0. Update |
| Encoding is not available on Android | The APK was built without FFmpeg; v0.17.1 and later carry it. Update |
| The Android build stops fetching Python's runtime | Fixed in v0.17.2: the build tries a second source and checks both against a pinned SHA-256 |
| A delivery format is missing on Android | AS-10, AS-11, P2, DCP, speech to text and Content Credentials are desktop only |
| MP3 is not available on Android | The app carries LAME, which writes MP3, from v0.20.0; update it |
| A shared file is refused | Only `content:` URIs are read, up to 8 GiB for media and 16 MiB for queues and presets |

## Related

[[Getting-Started]] · [[Agents-and-MCP]] · [[Desktop]] · [[Android]]
