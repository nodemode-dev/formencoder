---
name: android-providers-menus
description: What formencoder can and cannot do on Android, its Assistant and language model providers, the agent programs in its Terminal panel (Claude Code, Codex, OpenCode, Grok Build, Cursor, Antigravity, Ollama) and Termux on Android, and where its menus are on each system. Use when the person runs formencoder on an Android tablet or phone, asks about the Assistant, a provider or a key, or asks where a menu or the titlebar went.
---

# Android, providers and menus

## On Android

- formencoder for Android is the same window and engine. Sources come in from other apps (Share or Open with) or from the device's picker in Add Source; finished outputs stay in the app's storage until the person taps Save on the row (Android's sheet asks for the place and name; several files ask for a folder) or uses Share in the output's menu. An agent cannot save outside the app for them.
- FFmpeg ships inside the app. H.264 and HEVC use the device's own encoders when MediaCodec offers them; `status` and `format.encoders` list the hardware encoders this device has. They have no constant quality mode: set a target bitrate. VP9, Opus, AAC, FLAC, PCM, ProRes (prores_ks), DNxHD and the image formats are software encoders and work everywhere. MP3 works too, for MP3 files and as the sound of an H.264 video, through the LAME the app carries (from 0.20.0).
- Not on Android, and the engine says so when asked: x264 and x265, OpenH264, the other delivery tools (AS-10, AS-11, P2 and DCP packages, speech to text, Content Credentials), the terminal tabs, and starting another Form app's engine (the person opens that app; its engine is then found).
- Agents on Android run in Termux: the Termux agents tab of the Terminal panel starts Claude Code, Codex, OpenCode or Grok Build there when Termux has them and allows it, or lists the two setup steps. Other Form apps signed with the same key find formencoder's engine and MCP path through its engine provider.

## Providers and the Assistant

- Preferences, Providers holds the language model provider: OpenCode, OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama, LM Studio, or the person's own OpenAI-compatible address. Keys stay in the system keychain, or in the family's encrypted key file where there is none. Never ask the person to paste a key into a chat or a tool call.
- The Assistant panel (Window, Assistant) runs formencoder's own commands through the chosen model. It is off until the person turns it on. It does not delete, clear, publish or change preferences; those stay with the person.

## The dock's programs

Claude Code, Codex, OpenCode, Grok Build, Cursor and Antigravity open in the Terminal panel with formencoder's MCP server connected; Ollama opens `ollama run` with the model chosen for the Ollama provider. Programs that are not installed show their install line in More agents.

## Menus

On Linux and Windows the menus are in formencoder's own titlebar (on Linux, Preferences, General can switch to the desktop's titlebar, with the menus in a row under it). On macOS they are only in the menu bar at the top of the screen. On Android the full menu row is at the top of the window and scrolls sideways when narrow. Every menu item is also a command, so `execute` reaches it from an agent.
