# Manual: Android and Touch

FormEncoder on Android tablets, phones and desktop-mode devices. Part of the [[User-Manual]]; the technical side is on [[Android]].

## Installing

Download `formencoder-<version>-android-arm64.apk` from the release and open it. It needs Android 14 or newer on a 64-bit Arm device. Use v0.19.0 or later: earlier versions could stop at their start with an error about `opentelemetry`.

## What you get

The same window and the same engine as on a computer, with the engine running inside the app. A wide window with a mouse gets the desktop layout, tablets get touch-sized controls, and phones get a single column, with the full menu row at the top on every device.

H.264 and HEVC use the device's own hardware encoders where it has them. VP9, Opus, AAC, FLAC, PCM, ProRes, DNxHD and the image formats are encoded in software.

## Opening files

Share or open movies, audio, images, `.fequeue` queues and `.fepreset` presets from other apps (Files, a chat, a camera app), or pick them in **Add Source**. Media is queued, a queue opens and a preset is imported.

## Saving and sharing outputs

Finished files stay inside the app until you save them:

- **Save** on a finished row opens Android's save sheet (`ACTION_CREATE_DOCUMENT`), and you pick the folder and the name. An output with several files, such as an image sequence or a film with its captions, asks for a folder instead.
- The save button in the queue's bar saves the finished outputs you selected, or all of them, into one folder.
- Hold a finished row for its menu: **Save a Copy to This Device**, and **Share**, which hands the file to another app.
- **Save a Copy** in the Media Browser saves files from earlier sessions.

Save Queue, Export Preset and Convert Captions open the same sheet.

An encode stops when you leave the app with Back, and Android may stop a long one while another app is in front. Keep FormEncoder open while it encodes.

## Your settings

The theme, the panel sizes and the workspace stay as you left them after you close the app.

## Agents

The Terminal panel's **Termux agents** tab starts Claude Code, Codex, OpenCode or Grok Build in Termux when Termux has them, or shows the two steps that let FormEncoder use Termux. The Assistant works with any provider from Preferences, Providers, an Ollama server on another computer included.

## What stays on the desktop

- x264, x265 and OpenH264.
- The delivery tools: AS-10, AS-11, P2 and DCP packages, MP3 through LAME, speech to text and Content Credentials.
- Terminal tabs and desktop agent programs.
- Starting another Form app's engine: open that app on the device and FormEncoder finds it.

FormEncoder says so where you would use each of these.

## Related

[[Android]] · [[Manual-Agents-and-Assistant]] · [[Manual-Queue-and-Presets]]
