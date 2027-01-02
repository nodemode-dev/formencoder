# Changelog

## v0.20.0 · 2027-01-02

MP3 works on Android, and MP3 can be the sound of a video. Android was checked on an imitation of it on a computer, not on a device.

### New

- Android: MP3 encoding, for MP3 files and for both MP3 presets. LAME, the program that writes MP3 on the desktop, now comes with the Android app too.
- An H.264 video can have MP3 sound, in MP4, MOV, Matroska and MPEG-TS, on every system. Before, choosing it ended in an error.

### Improved

- MP3 files keep every tag of the source or of your metadata settings, such as composer, track and copyright. Before, only six were written.

### Fixed

- A surround source can become an MP3: it is mixed down to stereo. Before, LAME refused it.
- Titles and other tags with accents or in other scripts stay as they are in MP3 files. Before, they could be lost when the app was started from the desktop, and comments could not be read back by every player.
- Android: Preferences, Delivery Tools says which tools are not on Android. Before, it named a command for a computer.

## v0.19.3 · 2026-12-29

FormEncoder's Android app comes with this version. The build of 0.19.2 stopped before it made the app's file, so everything 0.19.2 changed reaches Android here.

### Fixed

- The Android build no longer stops when Maven Central, where it gets its parts, is too busy to answer.
- LAME, which writes MP3 files, was missing from the Windows app. Its build asked for a library that today's Windows tools no longer have. No release has confirmed this fix yet.

### Changed

- On Android the live channel answers only FormEncoder's own window, as the rest of the engine did already.

## v0.19.2 · 2026-12-25

A reliability release: outputs keep off your source files, Stop works at every step, and an output tells you when a setting could not be applied.

### Fixed

- An image sequence exported to its own file type beside itself no longer writes over its source frames. The new frames get their own name, such as `shot_1_000000.png`.
- With "Add a number" turned off, an output no longer replaces a file that is a source in the queue. It takes a numbered name and a message says so.
- "Add a number" also works for image sequences. Before, existing frames of the same name were replaced without a word.
- Caption sidecars, XMP files and loudness reports take a numbered name when theirs is taken, and never replace the caption file they were made from. The sound file beside a raw video stream does the same.
- Captions written as a separate file for AS-10, AS-11, P2 and DCP outputs arrive beside the package. Before, they were lost.
- A stopped image sequence export leaves no half set of frames and keeps an earlier sequence whole, and the next run counts only its own frames. Frames appear in the folder when the export is done.
- The out point of a range ends an image sequence. Before, the whole sequence was encoded while the progress stood at 100 percent.
- When each source track stays its own track, loudness, Fit Tuning and the sample rate reach every track. Before, they were skipped without a word and the sound could run longer than the picture. A silent track no longer makes a loudness encode fail.
- Stop, Pause and quitting act at once while an output is measured, packaged, analysed or transcribed. Before, Stop waited until that step was over.
- An output ended by "Stop on decode errors" is reported as failed, with the decoder's own message, and the setting also works with OpenH264 and Kvazaar.
- A watch folder refuses an output folder, chain or publish step that would bring its own outputs back into it.
- Max File Size says which bitrate it used or why it could not be applied, and the estimated size counts with it.
- An output says when its colour space label does not match the picture, for example HDR exported as Rec. 709 without SDR Conform.
- The time left and the elapsed time no longer count a pause.
- Files and folders with `%0` in their name can be added and encoded.
- Agents and extensions: when a batch fails, the message names the steps that could not be undone.
- The documents name the right number of commands, 94.

## v0.19.1 · 2026-12-26

FormEncoder's Android app can be downloaded. The build of 0.19.0 stopped before it made the app's file. Everything 0.19.0 changed on Android comes with this version. Android was checked on an imitation of it on a computer, not on a device.

### Fixed

- Android: the release has its APK. The build made the encoding engine for Android 14 and then looked for it under older Android versions only.

## v0.19.0 · 2026-12-25

FormEncoder on Android starts, keeps your settings and saves files where you choose. Nobody had reported the fault at the start; it was found while the same one was fixed in another Form app. Android was checked on an imitation of it on a computer, not on a device.

### Fixed

- Android: FormEncoder starts. It stopped with "No module named 'opentelemetry'", because a library it uses had begun to need a package that was not in the app.
- Android: closing the window with Back and opening the app again works. Before, the window came up and nothing in it answered.
- Android: a start that fails says why and has a Try again button. Before, it said only "3", or failed the same way until Android ended the app.
- Android: the theme, panel sizes and workspace stay after a restart.
- Android: an output with several files, such as an image sequence or a film with its captions, can be saved. Save Queue, Export Preset, Convert Captions and an extension's save open Android's save sheet too; they opened the app's private folder.
- Android: a message about a saved file comes after it was saved, with the name you gave it. Cancelling says nothing.
- Changes made while the window had lost its engine without noticing, for example after a tablet slept, are not lost: the window notices, connects again and catches up.
- Android: typing no longer closes the menu or hides the field you type in when the keyboard opens. A finger takes hold of crop handles and panel edges, and scrolling a menu no longer runs a command.
- Android: on phones and upright tablets no control lies outside the screen or over another, and the menus stay in reach while encoding.

### Added

- Android: a Save button on each finished output and one in the queue's bar for several at once, and Save a Copy in the Media Browser for files from earlier sessions.

### Changed

- No telemetry: the package that stopped the Android app was the interface of a telemetry library. FormEncoder never used it, and it is gone from every system. A check now refuses any telemetry package, and on Android the app also opts out of the usage statistics Google's WebView can send.
- Android: the file browser shows the Output, Imports, Inbox and Renders folders only, and settings for folders of a computer are left out.

## v0.18.1 · 2026-12-23

A small fix release.

### Fixed

- Right-clicking the window, or an extension's panel in the desktop app, no longer opens the browser's menu (Back, Refresh, Save as, Print). Text fields and the terminal keep Cut, Copy and Paste, and FormEncoder's own right-click menus work as before.

## v0.18.0 · 2026-12-21

### Fixed

- Windows: FormEncoder starts without unpacking its engine first. Two ways a start could hang are closed: the engine no longer asks a Windows service (WMI) that may never answer, and nothing it loads or starts can wait on the pipe to its window, which stopped FormWav on one PC. Neither was reported for FormEncoder.
- Agents: Claude Code, Codex and the others get an answer from FormEncoder's MCP server at once, also when FormEncoder is not open. The engine starts when a tool is first used.
- The agent dock's tour shows once, the first time you open the Terminal panel. Skip or finish it and it stays away, after a restart and after an update. Preferences, Agents, Show agent dock tour again brings it back.
- The desktop app keeps the window's sizes and choices when it closes, so they are there at the next start and after an update.
- Opening Preferences, Providers no longer asks the system keychain for every key.

### Changed

- Agents: `./formencoder run mcp` starts the MCP server, the same words as in every Form app. `mcp` still works, and `./formencoder run mcp --check` prints the version and how many tools it has.
- Preferences: two panels joined by a wire, as in the other Form apps, with every page in one list you can scroll. Drag the window by its title; it stays where you put it. The settings are the same.
- Menus: on Windows and Linux the menus work from the keyboard. Alt or F10 goes to the menu bar, Alt with a letter opens a menu, the arrows move and open submenus, and a letter jumps to an item. Value lists look like the rest of the window instead of the system's.
- The settings button has the same gear as the other Form apps.

## v0.17.2 · 2026-12-16

A small fix release.

### Fixed

- The Android app builds again: the build fetches Android's Python runtime from a second source when the first is busy, and checks that both serve the same file.

## v0.17.1 · 2026-12-16

A small fix release.

### Fixed

- Android: the app now carries its FFmpeg, so encoding works on the device; before, the build found no Android FFmpeg to put in the app.
- Licences: the FFmpeg notices name the release FormEncoder now uses, 7.1.5-3, and list the libraries it carries on Linux and the hardware headers built into it on Windows and Linux.

## v0.17.0 · 2026-12-15

FormEncoder for Android, language model providers and an Assistant, OpenCode and Ollama beside the other agent programs, and FormEncoder's own titlebar on Linux and Windows.

- New: FormEncoder for Android, for Android 14 and newer on arm64 tablets, phones and desktop-mode devices. It is the same window and engine: the desktop layout on a wide window with a mouse, a touch-sized one on tablets and a single column on phones, with the full menu row at the top on every device. Share or open movies, audio, images, queues and presets from other apps, or pick them in Add Source; a finished output's menu has Save a Copy to This Device and Share.
- New, Android: FFmpeg ships inside the app, and H.264 and HEVC use the device's own hardware encoders where it has them. x264, x265, OpenH264, the delivery tools (AS-10, AS-11, P2 and DCP packages, MP3 through LAME, speech to text, Content Credentials), the terminal tabs and starting another Form app's engine are not available on Android, and FormEncoder says so where you would use them.
- New, Android: the Terminal panel's Termux agents tab starts Claude Code, Codex, OpenCode or Grok Build inside Termux when Termux has them, or shows the two steps that let FormEncoder use Termux. Other Form apps signed with the same key can find FormEncoder's engine.
- New: Preferences, Providers sets a language model provider: OpenCode, OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama, LM Studio, or your own OpenAI-compatible address, with a key and a model typed or picked from its list. Keys stay in your system's keychain; where there is none they go to an encrypted file only you can read, and on Android to one sealed by the Android Keystore. A key is only ever sent to its own provider.
- New: the Assistant panel (Window, Assistant) runs FormEncoder's own commands for you through the chosen model: ask in words and watch each change land in the queue, where you can undo it. Deleting, clearing, publishing and preferences stay with you. It is off until you turn it on in Preferences, Providers.
- New: OpenCode and Ollama join the Terminal panel, the Agent menu and the Install commands. An OpenCode tab finds FormEncoder's tools on its own; an Ollama tab runs the model you chose for Ollama. Grok is now called Grok Build everywhere.
- New, Linux and Windows: FormEncoder draws its own titlebar, with the menus, the title, minimise, maximise or restore and close, and resize edges on every side; double-click it to maximise. On Linux, Preferences, General has "Use the desktop's titlebar", which brings your desktop's titlebar back with the menus in a row under it.
- Changed, macOS: the menus are only in the menu bar at the top of the screen; none is drawn in the window.
- Changed: FormEncoder finds FormCut, FormVFX, FormWAV and FormVis installed by FormPortal in the apps folder you chose in FormPortal, and reads FormPortal's extensions from the same place.

## v0.16.0 · 2026-12-12

- New: formvfx compositions with aspect variants (formvfx 0.69.0 and later) show how many variants they have in the Family panel, and Queue offers one row per variant. Each row pulls that variant's frames over Live Link at its own size, so one composition becomes a 16:9, a 9:16 and a 1:1 file in one step. Agents do the same with family {action: add, app: formvfx, id, variants: "each"} or a list of names.
- With an older formvfx, which sends no variants, nothing changes.

## v0.15.1 · 2026-12-11

0.15.0 was never published: its Windows build did not finish on the build service. 0.15.1 is the same app as 0.15.0, built again, and carries everything below.

## v0.15.0 · 2026-12-11

The FormAI suite release: Grok as the fifth agent program, Install buttons, safer starts on Windows, the AppImage on Wayland and in the applications menu, an interface size, and 26 themes.

- New: Grok (xAI's grok program, Grok Build) is the fifth agent program beside Claude Code, Codex, Cursor and Antigravity. The Terminal panel has a tab for it, the Agent menu has Start Grok, and a Grok tab finds FormEncoder's tools in a .mcp.json of its own folder, with the tab's own access that ends when the tab closes. FORMENCODER_GROK_BIN names the program when it is somewhere unusual.
- New: a program that is not on this computer gets an Install button in the Terminal panel. One click runs its maker's own installer in a new tab, with the command shown first (PowerShell on Windows, your login shell elsewhere); when it ends, FormEncoder finds the program and opens it. The command palette and the Agent menu have Install Claude Code, Codex, Cursor, Antigravity and Grok. Agents cannot start an install.
- New: the Terminal panel opens on Claude Code when it is installed and no tab is open.
- New: Interface size in Preferences, Appearance: 75, 90, 100, 110, 125 or 150%, or any value from 50 to 200%. The Window menu and the command palette have Zoom In, Zoom Out and Actual Size, and Cmd or Ctrl with = and 0 change it. Cmd or Ctrl with - stays Stop Current Item, so Zoom Out has no key. In the desktop app the size is the window's own zoom, saved and applied before the window paints.
- New: 26 themes. FORM-DARK and nine more join the 16 FormEncoder had: Paper, Mist, Sage and Blossom (light), Graphite, Dusk, Fjord, Aurora and Cocoa. New installs start on FORM-DARK with FormEncoder's accent. If you already chose a theme or an accent, you keep it, and you can switch at any time in Preferences, Appearance.
- Changed: AMOLED Black is true black on every background and panel.
- Changed: text on accent-coloured buttons turns black or white by contrast, so it stays readable with any accent.
- New, Linux AppImage: FormEncoder adds itself to your applications menu, with its icon, the first time it starts, and says so once with a Remove button. Preferences, General has "Add to the applications menu (AppImage)" to turn it off or on at any time. The deb and rpm are not affected.
- Fixed, Linux: the AppImage no longer crashes at start on Wayland desktops; it uses the system's Wayland libraries when present; FORMENCODER_BUNDLED_WAYLAND=1 keeps the AppImage's own copies; deb, rpm and Flatpak are not affected.
- Fixed, Windows: the installer ends a running FormEncoder engine, and the encodes it started, before it replaces or removes files, so installing over a running copy no longer stops with a file-in-use error.
- Fixed, Windows: a first message for Claude Code that the command interpreter would refuse is typed into the new tab once Claude Code is ready, instead of being refused. A program installed in a folder whose path has a space starts through its short name.
- Fixed, Windows: the Terminal panel's shell tab starts your shell when COMSPEC is quoted or missing (Windows PowerShell, else the system's cmd.exe), in a folder whose path may have spaces.
- Fixed: the third-party notices check (setup/notices.py --check) runs on its own again.
- The shared agent finder is version 1.2.0 and the shared dock module 2.3.0. FormEncoder's ports are unchanged (interface 5270, engine 8270); FormRig moved off them, so the two can run at the same time.
- The README's status badge reads Live with the version and is one of the release's version sites. The three browser demos are rebuilt from this version and say 0.15.0.

Menus that stay under the menu bar, and a sign that a long menu has more below.

- Fixed: a menu from the menu bar that was taller than the room under the bar opened upwards and covered the bar. It now always opens under its button and is at most three quarters of the window tall; its submenus keep under the bar too.
- Fixed: a long right-click menu, such as those of the Queue, the Media Browser and the Preset Browser, could cover the menu bar and the title. It still opens at the pointer, but never above the bar's bottom edge, and takes the same height limit.
- New: when a menu is cut off, its bottom rows fade and a small arrow shows that more rows are below. Both go away at the last row and come back when you scroll up. End and Home in an open menu go to its last and first row.
- Open menus close when the window is resized.
- The three browser demos are rebuilt from this version and say 0.14.0.

## v0.13.2 · 2026-11-29

Safer agent changes, folder destinations that keep every file, and a cache folder of its own.

- Changed: an outside agent is now asked before anything it adds would publish. Adding or linking family items, linking a FormCut project, and creating, updating, duplicating or importing a preset all count the publish destinations they would bring, including those of a preset named by the command or inside an imported preset file. A preset or preset file that cannot be read now asks instead of being let through.
- Changed: saving the queue counts as a change, so an outside agent is asked once like any other change. Saving over an existing `.fequeue` file needs the overwrite to be confirmed; the save dialog in the window does this for you.
- Changed: a chosen cache folder now keeps the cache in a `Formencoder Cache` folder inside it, so trimming and cleaning the cache only ever remove cache files.
- Fixed: a folder publish destination numbers a copy whose name is already taken, as outputs do while numbered names are on, instead of replacing the file there. It also refuses an empty path, and an agent is asked before it adds one.
- Fixed: names shown in an approval are kept to one line.
- Fixed: preferences that only the window may change stay with the window, whatever name a caller gives itself.
- Fixed: FormWAV and FormVis started headless by the family bridge are found at a port of their own, an engine that never answers is stopped, and the address of one that has exited is forgotten.
- Fixed, on Windows: agent programs installed by npm start directly. Other `.cmd` and `.bat` programs are started only with plain words; a start that would need special characters is refused with a message that points to standard input or a file.
- A few commands the engine uses only for itself are no longer listed, described, shown in a menu or offered to agents, and are refused from any other caller. The agent manifest and the harness command reference are regenerated to match.
- The three browser demos are rebuilt from this version and say 0.13.2.

## v0.13.1 · 2026-11-20

The Windows release builds again.

- Fixed: the Windows build of 0.13.0 stopped while packaging the engine, because one space was missing from the packaging command. The command is whole again, and every check now reads that command the way the packager does, so a slip of this kind fails the checks before a release.
- Fixed, on 64-bit Windows: the LAME MP3 encoder and the C2PA tool were left out of the Windows app because they did not build there. Both are now built for the right processor, and the C2PA tool uses a full Perl when the computer has one.
- The engine's 105 tests that need its native core were run again with it built: the whole engine suite passes, 282 tests.
- Not run for this release: Windows itself (the first proof is the windows_x64 release build), macOS and the desktop app.

## v0.13.0 · 2026-11-20

The family's design names, and a released status.

- Every colour, size and layer name of the Form family's design now exists in FormEncoder, so the family's shared panels and stylesheets find each one here. The look does not change: the accent stays FormEncoder's coral, and the window looks as before in Studio Dark and Light.
- In AMOLED Black the panels sit on pure black, as in the other Form apps, where they were a shade lighter.
- The README now says FormEncoder is released, built and bundled for macOS, Windows and Linux and tested on all three.
- The three browser demos are rebuilt from this version and say 0.13.0.

## v0.12.0 · 2026-11-20

The app's side of starting and stopping cleanly, and two fixes to agent tabs and to start-up on macOS.

- On Windows the engine is tied to the app through the system: an app ended in Task Manager, or any other way, takes its engine with it at once.
- When the app cannot start its engine, the message now says what went wrong, shows the engine's last lines and its exit code, and gives the full path of the engine's log. A copy that is already open is still named as the likely cause when that is the reason.
- The app waits at most 90 seconds for its engine to be ready, then says so instead of waiting without end.
- On Windows the engine is built with no console window beside the app. `FORMENCODER_ENGINE_WINDOWED=0` at build time keeps the console.
- Fixed: two Antigravity tabs open at once each keep their own connection to the app, and closing one no longer cuts off the other. Each tab works in a folder of its own.
- Fixed, on macOS: an engine left over from an earlier start that had ended but was not yet cleaned up by the system kept the next start waiting and then refused it. It now counts as gone.
- The Agents panel's guide now says that Codex, Cursor and Antigravity each get a button of their own when they are on this computer.
- Not run for this release: Windows, macOS, the desktop app (its Windows code was type-checked here, not built or run) and a packaged engine. The checks ran on Linux from source, with stand-ins for the agent programs.
- The version string inside the three browser demo bundles was not changed in this release; they still say 0.11.0.

## v0.11.0 · 2026-11-20

Starting and stopping cleanly, on Windows too: the engine's side. One engine of the app per data folder, an engine that leaves when its app is gone, a log file, and a start failure that is said before the app closes. The app's side of the same work (below, under "Not in this release") is still to come.

- One engine of the app serves a data folder. A second copy of FormEncoder on the same folder is told "formencoder is already running on [folder]" and does not start a second engine on the same queue and settings.
- An engine that was left running after its app had gone is ended and replaced by the next start of the app. An engine whose app is still there is never ended.
- The engine leaves within about two seconds when the app that started it is gone, however the app ended, and takes its lock and its address record with it.
- The engine keeps a log: `logs/formencoder-engine.log` in the data folder (`~/Formencoder`, or the folder `FORMENCODER_DATA_DIR` names). A refused start and an error that stops the engine are written there. An engine with no error stream, such as a build without a console, keeps its errors in `logs/formencoder-engine-errors.log`.
- A double click on the engine's own program opens FormEncoder instead of serving on its own; where no app is found beside it, it says so and stops. `formencoder-engine --headless`, the engine a command line or an agent's bridge starts with no app, serves as before, beside the app's engine if there is one.
- When the app cannot start its engine, the sentence is shown before the loading window closes; the window used to close first. The sentence says that a copy of FormEncoder may already be open and where the engine's log is.
- Changed: an engine that is asked to stop with a terminate signal gives up its lock and its address record and leaves with exit code 0.
- A terminal's reader no longer writes an error line when the engine is already on its way out.
- Not in this release: on Windows, tying the engine to the app through the system so that an app ended in Task Manager takes its engine with it at once; the engine's last lines and exit code in the failure message; a limit on the wait for the engine's address. Until then the engine's own watch is what ends it.
- Not run for this release: Windows, macOS, the desktop app (the change to it was not compiled) and a packaged engine. The checks ran on Linux from source, with stand-ins for the app.
- The version string inside the three browser demo bundles (`demo/assets/demo.js`, `demos/broadcast/assets/broadcast.js`, `demos/inspect/assets/inspect.js`) is bumped to 0.11.0 by hand, without a rebuild.

## v0.10.0 · 2026-11-19

The family's terminal panel, and four agent programs. The Terminal panel is now the one the other Form apps have, Google's Antigravity (`agy`) is offered beside Claude Code, Codex and Cursor, and FormEncoder finds these programs however it was started.

- The Terminal panel is the family's shared panel. It keeps its place in FormEncoder (any group, floating, per workspace, opened from the Window menu). Inside it are tabs: plain shells, Claude Code, Codex, Cursor and Antigravity each in a tab of its own, and read-only tabs for terminals an outside agent opened. A line at the bottom opens Claude Code with what you type.
- Changed on purpose: a plain shell tab carries no agent access. A program you type into a shell asks like any outside agent; the agent tabs you start from the panel's buttons do not ask.
- The permission question is the panel's dialog in the middle of the window: Deny, Allow once, or Always allow that agent. Escape refuses. A question that is still waiting is shown again after a reload, and it closes by itself within about a second when the agent that asked goes away.
- Antigravity is the fourth agent program. It has its own button and tab in the Terminal panel, a Start Antigravity entry in the Agent button's menu and a Set up Antigravity button in the Agents panel. `./formencoder agents install antigravity` adds FormEncoder to `~/.gemini/config/mcp_config.json`, keeps everything else in that file, and leaves alone an entry of the same name that FormEncoder did not write. Antigravity gets the MCP server only; no skill is copied for it.
- FormEncoder finds the agent programs however it was started. An app opened from the Dock, the Start menu or a desktop launcher used to see only a short list of folders and could report a program as not installed. It now also looks in the usual install folders and reads your shell's own list once. The status says where each program was found, and tells apart a program that is missing from one that was found but does not start, with the program's own error line. `FORMENCODER_CLAUDE_BIN`, `FORMENCODER_CODEX_BIN`, `FORMENCODER_CURSOR_BIN` and `FORMENCODER_ANTIGRAVITY_BIN` name a program's file directly.
- An agent tab is started through your login shell, with the program's own folder first on its PATH, so a program that needs the `node` installed beside it starts.
- The reported version of an agent program is now the version itself (for example `2.1.0`), not the whole line the program prints.
- The engine starts when it has no output streams. An engine built without a console no longer stops at its first line of output. This was seen in a Windows build of another Form app; the fix here was run on Linux only.
- The MCP entry the agent tabs use inside FormEncoder's agent workspace is named `formencoder_tab`, apart from the `formencoder` entry that `agents install` writes for use outside the app.
- `agents/manifest.json` lists the Terminal panel's tabs, and `./formencoder agents sync --check` fails when the shared panel's files or the shared program finder were changed in place.
- FormEncoder's own tests can no longer start a real agent program: the whole run sees stand-ins only.
- The README, the wiki, the command help and the agent skills name four agent programs.
- Not run for this release: Windows, macOS, the desktop app, and the real Claude Code, Codex, Cursor and Antigravity (stand-ins were used). The Antigravity button and tab were not looked at in a browser.
- The version string inside the three browser demo bundles (`demo/assets/demo.js`, `demos/broadcast/assets/broadcast.js`, `demos/inspect/assets/inspect.js`) is bumped to 0.10.0 by hand, without a rebuild.

## v0.9.0 · 2026-11-19

The family update. Only the FormEncoder window can change things or answer for the person, an agent's permission is asked for in clearer words, encodes write to local files only, and there is a true-black theme. FormEncoder keeps its own Terminal panel in this release.

- Only the FormEncoder window can change things through the engine, answer a permission or approval question, or drive its terminal. Changes from outside the app's window are refused. Outside agents still come in through MCP or the command line and are asked about in the window, as before.
- The permission question names the agent and says what it asked to do, lists the answers on offer and says when it expires. It can be answered "once", for that call only. Every open window is told when a question has ended, whether it was answered, ran out of time or was withdrawn.
- Allow Always and Full faith are protected. A change made to the saved agent permission outside the app is ignored, the permission goes back to Ask, and the Agents panel says so. After updating, an agent that was allowed before is asked once more. The protection keeps its secret in the system keychain (new dependency: keyring, MIT); on a computer without a keychain the saved choices stand as before.
- `FORMENCODER_AGENTS` can no longer switch the agent question off. `deny` still refuses every change from every agent, now including agents started in the Terminal panel, and reading still works. Any other value, `allow` included, leaves the person's own choice in charge, so an outside agent is asked about in the window. If a script of yours sets `FORMENCODER_AGENTS=allow`, remove it: it no longer does anything. An unattended run can still call the read-only tools.
- Agents can no longer change the FFmpeg folder, the camera raw decoders or the media cache folder, or turn off the numbering of output names. Those stay in Preferences in the window.
- The agent token a Terminal panel shell carries is now its own: it is replaced when the shell restarts and dropped when it closes. Terminals that agents open do not get one.
- The engine can start Claude Code, Codex and Cursor as tabs of their own, each with its own access that ends with the tab, and one call reports which of the three are installed, their versions and how to install a missing one. The Terminal panel itself looks and works as it did.
- Encode outputs are local files only. An output path or folder that is a network address or a stream (`tcp:`, `udp:`, `http:`, `rtmp:`, `ftp:`, `pipe:`, `file:` and the like) is refused when it is set and again when the job starts. Every other output path is made absolute before FFmpeg is called, so the queue shows the full path of an output that was given as a relative one. Inputs that are addresses are refused as well: FormEncoder reads local files.
- FFmpeg is downloaded from the formai-binaries release, with the earlier formcut-binaries address as the fallback, and every file is still checked against the record. When both fail, the error names both addresses. `FORMENCODER_FFMPEG_RELEASE` (a release folder URL) is documented and, when set, is the only address asked.
- New theme, AMOLED Black: a true-black window for OLED screens, with panes told apart by thin outlines. That makes sixteen themes.
- At start the desktop app waits at most 10 seconds, once the engine has given its address, for the engine to recognise the window as the app's own. If that does not happen, the app shows "The formencoder engine failed to start" and opens no window. How long the engine may take to start is unchanged.
- Running from source, reloading the page no longer makes the engine report a second window that never opened.
- `agents/manifest.json` lists what FormEncoder offers agents: 125 MCP tools (54 of them read-only, 71 that ask the person first) and 2 skills with 18 sub-skills. `./formencoder agents sync` writes it and `--check` fails when it is out of date.
- Encode as a Form function, merged after 0.8.4: `form-functions.json` lets a graph in NodeMode's hub run a FormEncoder preset on one file with no window open, and fail when the result does not verify. Its settings accept only listed values and bounded numbers, and name no file. `form-functions.json` is written again for this release and states 0.9.0.
- Documents brought in line with the app: AGENTS.md, the Agents wiki page and the skillset state the real tool counts (29 curated tools, 125 in the full profile), the demo pages say sixteen themes, formcompiler is named under nodemode-dev, and the wiki's Parity links open `docs/PARITY.md`.
- The version string inside the three browser demo bundles (`demo/assets/demo.js`, `demos/broadcast/assets/broadcast.js`, `demos/inspect/assets/inspect.js`) is bumped to 0.9.0 by hand, without a rebuild.

## v0.8.4 · 2026-11-13

A start-up fix found by running the Linux AppImage.

- The window no longer opens on "Could not connect to 127.0.0.1: Connection refused". The engine printed its address before it was listening, and the window navigated the moment it read the line; the engine now listens as soon as it has its port, so an early connection waits and is answered instead of being refused.
- The version string inside the three browser demo bundles (`demo/assets/demo.js`, `demos/broadcast/assets/broadcast.js`, `demos/inspect/assets/inspect.js`) is bumped to 0.8.4 by hand, without a rebuild.

## v0.8.3 · 2026-11-11

Fixes from the QA pass after 0.8.2.

- Ingest no longer destroys the source when the destination already holds a hard link to it: the copy used to open that link for writing, which emptied the original clip, and the size and MD5 checks then compared two empty files. A destination that is the same file as the source (same device and file number) is now refused, and every file is written to a hidden part file beside its destination and renamed into place, so an existing file is never truncated in place and a stopped or failed copy leaves no half-written file.
- Ingesting a folder into a folder inside itself that does not exist yet (`CARD` into `CARD/backup`) is refused, as it already was when that folder existed.
- `net.fetch` for extensions resolves the host once, refuses the request when any address is not public (now also the 100.64.0.0/10 shared range and IPv4 addresses inside IPv6 forms), and connects to the address it checked while TLS still verifies the certificate for the host name, so a second DNS answer can no longer point the request at this computer or the local network. Proxy settings in the environment are ignored.
- Ingest checks the size, MD5 or bytes of each copied file before it replaces anything, so a copy that fails verification is deleted and the file already at the destination is kept. A part file left at the same hidden name (including a link placed there) is removed first and the new part file is created fresh, so the copy never writes through it.
- `net.fetch` tries each checked address in turn, as an ordinary connection does, so a host with both IPv6 and IPv4 addresses still answers on a network where IPv6 does not work. Every address still has to be public before any is tried.
- The version string inside the three browser demo bundles (`demo/assets/demo.js`, `demos/broadcast/assets/broadcast.js`, `demos/inspect/assets/inspect.js`) is bumped to 0.8.3 by hand, without a rebuild.

## v0.8.2 · 2026-11-10

Fixes from a review of the engine, the interface and the launchers.

- Ingest never copies a file onto itself: ingesting a folder into its own parent, or a card mounted as a drive root, used to truncate the original clip to nothing and still report a verified copy. Such a copy now fails with a message and the source is untouched.
- Two outputs of one source with the same name no longer encode into the same file at the same time; the second gets its own `_1` name.
- Image sequences numbered from 1001 (or any frame above 4) can be added and encoded.
- An extension needs the matching permission for engine commands that run programs, change preferences, plug-ins or tools, download models, reach other apps, write watch folders or output paths, or publish; "document" alone no longer covers them.
- A LUT whose path contains an apostrophe no longer breaks the encode.
- HEVC VBR 2 pass with libx265 keeps its second pass on Windows and with HDR10 metadata.
- Dither and pixel aspect settings from a preset or an agent only accept the listed values.
- Generated SDR conform and DCP colour tables are written whole, so two jobs starting together, or a quit during the write, no longer leave a broken table in the cache.
- Stop pressed just as FFmpeg starts stops the encode instead of letting it run to the end.
- Closed or restarted terminals no longer leave zombie shells behind.
- Batches sent by agents keep to the 100-step undo history.
- Speech model downloads go to `FORMENCODER_MODELS` when it is set, where transcription looks for them.
- A command the window reported as failed while the engine was reconnecting is no longer sent once the engine is back.
- Effects > Installed LUTs in Export Settings opens its menu again.
- A submenu that loads late (Apply Preset, Format) can no longer stay on screen on its own and disable keyboard shortcuts.
- Switching workspace or closing a maximized panel no longer leaves the dock blank.
- Extension panels docked in the layout stay there across a reload.
- The development interface follows `FORMENCODER_PORT` to the engine.
- The Media Browser's Up goes from `C:\Users` to `C:\` on Windows.
- Reset Workspace on a saved workspace brings back the saved arrangement, not Default.
- Approving an agent's request in one window no longer shows an error in another open window.
- `formencoder.bat` passes every argument on to `install`, `install-native`, `install-tools`, `mcp`, `agents` and `counts`.
- Keyboard shortcuts work after a slow first connection to the engine.
- Cancel in Export Settings drops the edits even after FFmpeg Command was used.
- Opening a demo again replaces mismatched demo media instead of adding numbered copies.
- The built-in save dialog keeps network share (`\\server\share`) paths.
- The version string inside the three browser demo bundles (`demo/assets/demo.js`, `demos/broadcast/assets/broadcast.js`, `demos/inspect/assets/inspect.js`) is bumped to 0.8.2 by hand, without a rebuild.

## v0.8.1 · 2026-11-10

A small fix to the Terminal panel.

- Terminal output no longer shows replacement characters when a multi-byte character (an accent, a symbol) is split across two reads from the shell; the session decodes the stream incrementally and delivers a trailing partial character once when the shell exits. The piped fallback used when no pseudo-terminal library is available decodes the same way.
- The version string inside the three browser demo bundles (`demo/assets/demo.js`, `demos/broadcast/assets/broadcast.js`, `demos/inspect/assets/inspect.js`) is bumped to 0.8.1 by hand, without a rebuild.

## v0.8.0 · 2026-11-09

The three demos open inside FormEncoder, not only in a browser.

- An empty Queue shows a Demos section under the drop card, one card a demo: Queue and presets, Delivery specs, and Inspect and convert. Help > Demos lists the same three.
- Opening a demo copies its credited sources into FormEncoder's imports folder (once; a second open reuses them) and queues them with the demo's outputs on the engine's own presets: ten outputs of three sea clips and a reading for the Queue demo; a review copy with timecode, name, FOR REVIEW ONLY and captions burned in, EBU R128 with TTML, ATSC A/85 with SCC, broadcast WAV and an XDCAM MXF master for Delivery specs; high and low bit rate encodes, proxies and GIFs of a hike shoot and its JPEG sequence for Inspect and convert, with Media Info on the stream clip. Start encodes them for real.
- The demo replaces what is queued as one History step, so one Undo brings the queue back; when the queue has sources, FormEncoder asks first.
- Agents: `ui {action: demo, id: queue|broadcast|inspect}` opens one in the window.
- The media ships in the interface build under `frontend/public/demos/`, decoded from the browser demos' packs by `scripts/demo-media.py`, with its credits there and a row in `NOTICE.md`. The browser demos import their curated sources and delivery profiles from `frontend/src/demos/`.

## v0.7.0 · 2026-11-07

FormEncoder loads extensions made to the Form Extension Contract, API 1, installed by FormPortal or run from a form.ext folder. The extensions are not part of FormEncoder; its own process plug-ins keep working as before.

- An Extensions menu between Effects and Window, an Extensions panel with one row per extension (version, source, permissions, state and why one is refused), contributed panels docked in the right-hand group or opened as dialogs, and contributed commands in the command palette.
- Each extension runs in a sandboxed frame and reaches FormEncoder only through the contract's messages: the queue as its document, changes as one undoable History step, FormEncoder's own commands, files through FormEncoder's file dialog, and https requests made by the engine. The first open or run of a version asks the person, in plain words, before anything of the extension loads.
- The engine reads FormPortal's `enabled.json` and form.ext's `dev.json`, picks up changes while the window is open, and serves each extension's files under `/api/extensions/files/` with the contract's headers and nothing outside the package.
- Agents: the MCP tools `extensions_list` and `extension_command`, and `./formencoder extensions` and `./formencoder extension` on the command line. The API page is `docs/EXTENSIONS.md`.

## v0.6.3 · 2026-11-07

Two more browser demos, each on real, credited media. The engine does not change.

- `demos/broadcast/` shows delivery specs: loudness measured against EBU R128, ATSC A/85, OP-59, ARIB TR-B32, streaming and podcast targets, Normalise with an optional look-ahead limiter, captions burned in or written as SRT, WebVTT, TTML or SCC, timecode, name and text overlays, a profile per destination, and a verify report measured on the rendered WebM. It opens on a public-domain reading over aerial waves with six caption cues.
- `demos/inspect/` shows inspect and convert: a hike shoot of clips at 29.97, 23.976 and 60 fps and a numbered JPEG sequence, frame-exact stepping with drop-frame timecode, A, B and Compare views of two encodes, Media Info columns that mark the rows that differ, contact sheets, numbered PNG or JPEG frames in a ZIP, GIF, proxies, and ingest with size, MD5 or bit-for-bit verification.
- The three demos link to each other from a quiet row in the status bar. Credits are in each demo's `CREDITS.md`, with rows in `NOTICE.md`.

## v0.6.2 · 2026-11-07

The desktop app opens with the same splash as formvis.

- The splash is a rounded dark card with the icon, "Starting formencoder" and a family-gradient bar that completes as the window appears. On macOS the window's corners are masked so nothing square shows behind the card.
- The main window is built with the dark background and stays unseen until the interface has painted its first content and the splash has been up for 2.6 s, so no white frame shows between the two. The shell shows the window anyway after 20 s if the interface never reports.

## v0.6.1 · 2026-11-07

The browser demo opens on real media instead of a generated sample. The engine does not change.

- The queue starts with three Pexels sea clips (1280x720 at 29.97 fps, 1280x720 at 25 fps, a vertical 404x720 at 59.94 fps) and a 21 s public-domain LibriVox reading, with ten outputs ready to run: WebM, a GIF of each clip, a still, and the reading normalised to -16 LUFS as Ogg Opus beside a broadcast WAV. Authors, source pages and licences are in `demo/CREDITS.md`.
- The files ship as data packs in `demo/media/` and load into rows that are already in the Queue, so nothing moves when they arrive. The generated sample remains as a fallback and from the film button.
- A clip with no audio track reads "No audio track" in Media Info.

## v0.6.0 · 2026-11-07

An offline browser demo in `demo/`. The engine does not change.

- `demo/index.html` opens from `file://` or any static server, with no engine, backend or network. It runs the real interface (the dock, tokens, themes, icons, Queue, Preset Browser, Media Info, Encoding and Log panels) on a client-side engine that probes a dropped video or audio file (MP4, MOV, WebM, Matroska, WAV, Ogg, FLAC, MP3), measures its loudness (BS.1770-4, EBU R128 range, true peak) and encodes it to WebM (VP9 or VP8 with Opus through WebCodecs), animated GIF, WAV, AIFF, Ogg Opus, PNG or JPEG, with loudness normalisation, in and out points and per-output Export Settings.
- It starts with a sample generated in the page. The Preset Browser lists all 93 system presets; the 42 the browser can write run, and the rest (ProRes, DNxHR, MXF, DCP and others) are marked and skipped.
- The build is committed under `demo/assets` (about 460 KB); rebuild with `npx vite build --config ../demo/vite.config.mjs` from `frontend/`. See `demo/README.md` and `demo/HASHOUT_LOG.md`.

## v0.5.5 · 2026-11-04

The queue tests in `backend/tests/test_queue.py` (pause and resume, stop, an encode interrupted by a restart) pass on every run, and the delivery tools build with CMake 4. The engine does not change.

- The tests' long clip lasts 10 minutes instead of 20 seconds. On Apple silicon the ProRes encode (`prores_videotoolbox`) finished the 20 second clip in about 0.6 s, before the tests could pause, stop or restart it, so those tests failed whenever the encode won the race. The 20 second clip is made once and looped into the longer file by stream copy, so the fixture costs no more time to make.
- `./formencoder install-tools` passes `-DCMAKE_POLICY_VERSION_MINIMUM=3.5` to every CMake configure. With CMake 4.x, bmx (libMXF), asdcplib and OpenJPEG failed to configure ("Compatibility with CMake < 3.5 has been removed"), and under `--keep-going` they were left out of the release, so AS-10, AS-11, P2 and DCP packaging went missing without a hard failure.

## v0.5.4 · 2026-11-04

README in the Form family template (Mackin's #5), merged with main. The engine does not change.

## v0.5.3 · 2026-11-04

The README follows the Form family layout, with screenshots. The engine does not change.

## v0.5.2 · 2026-11-03

The app's name is FormEncoder, and it has one app icon. The engine does not change.

- The compiled app, its window titles and its splash page are named FormEncoder.
- One app icon for the desktop app, the web favicon, the title bar mark and the splash page, in place of the old SVG mark.
- `.github/CODEOWNERS` lists gbarnai beside nodemode-ai.
- The About box and the installers name NodeAgentc, Inc. as the publisher, with the licence (Apache-2.0) and a link to the LICENSE file. The bundle sets `publisher`, `copyright`, `license` and `licenseFile`, so the macOS About panel, the Windows file properties and installer, and the Linux packages say the same.
- The updater reads its feed from the download store, `https://dl.formai.studio/formencoder/updates/latest.json`, and the Help menu's GitHub links name `nodemode-dev/formencoder`.

## v0.5.1 · 2026-10-31

- The Windows desktop app no longer opens to a blank window on PCs where an installer set the `.js` file type to `text/plain` in the registry: the engine now serves scripts and stylesheets with their real types.
- The pinned FFmpeg download names nodemode-dev/formcut-binaries, where the release now lives.

## v0.5.0 · 2026-10-30

Desktop builds for formcompiler's signed releases. The app itself does not change.

- Windows: `formencoder.bat desktop build` passes extra arguments, such as `--config FILE`, on to `tauri build`, so Windows builds can make updater files.
- macOS: with `APPLE_SIGNING_IDENTITY` set, every program and library staged in `src-tauri/tools` and `src-tauri/ffmpeg` is signed with hardened runtime and a timestamp before the bundle is made, so the app can be notarized.
- LAME configures on Apple silicon: its `config.guess` and `config.sub` are refreshed from automake when present, and macOS passes `--build` and `--host`.
- `.gitattributes` checks out `.bat`, `.cmd` and `.ps1` files with CRLF.
- The version goes from 0.4.9 to 0.5.0, not 0.4.10, because the version test keeps the patch to one digit.

## v0.4.9 · 2026-10-26

The window smoke in `frontend/tests/window`, run in a new CI job: the built window loads under CPU and network throttling with layout shift 0, no console error, no failed request and nothing refused by the guard. It found one small shift: the splash page moved its logo when the line under it arrived, and now holds the logo at a fixed position.

## v0.4.8 · 2026-10-26

A test suite in `backend/tests`, run in CI: the family guard, consent, MCP, version and boot checks, and encoding checks (every shipped preset plans the same FFmpeg arguments every time, real H.264, ProRes and AV1 encodes, loudness within 0.5 LU, caption timing, card ingest checksums and the queue through pause, stop and restart). CI also runs `npm audit`. The app itself does not change.

## v0.4.7 · 2026-10-26

The desktop release build keeps its symbols, since macOS builds fail on a stripped binary. Nothing else changes.

## v0.4.6 · 2026-10-26

A web page on another local port can no longer talk to the engine: an Origin must be the engine's own, the window's dev or preview address, or the desktop shell. The window, the command line and the MCP clients are not affected.

## v0.4.5 · 2026-10-25

formvfx moved its engine to port 8250, so formencoder looks for it there when no record or address says otherwise. Nothing else changed.

## v0.4.4 · 2026-10-25

A web page can no longer reach the engine through an image or a link: a request that carries no Origin is refused when the browser labels it Sec-Fetch-Site cross-site. The window, the dev window, the command line and the MCP clients are not affected.

## v0.4.3 · 2026-10-25

The interface's dev server dependency, vite, moves to 8.3.5, which clears two command-injection advisories in its launch-editor. Nothing in the shipped app changed.

## v0.4.2 · 2026-10-24

The copyright holder in LICENSE and the README is NodeAgentc, Inc., and the About box reads "by nodemode.ai".

## v0.4.1 · 2026-10-23

Fit Tuning measures frame change a new way.

- Fit Tuning scores how much the picture changes between adjacent frames with a perceptual difference hash: each frame is shrunk to a 9x8 greyscale copy, 64 bits are set by comparing every pixel with its right neighbour, and a pair of frames scores the Hamming distance between its hashes. Ties go to the earlier frame. The frames that change least are still dropped or repeated, with the same spacing, and the setting, label and agent calls are unchanged.
- Lengthening with Fit Tuning (a positive change) failed in ffmpeg; it encodes again.

## v0.3.0 · 2026-10-23

Licence ledger for the desktop bundle.

- The app carries formencoder's licence and NOTICE.md. NOTICE.md now lists every Python package frozen into the engine, the Python runtime, pydantic-core's Rust crates, the desktop shell's crates under other licences and the Linux AppImage's LGPL libraries.
- Every release attaches the LAME 3.100 source beside the FFmpeg source, and a list of the delivery tools built into each platform's bundle.
- The macOS requirement files are pinned to the same versions as the other platforms.

## v0.2.9 · 2026-10-23

Licensing and trademark fixes.

- Preferences > Delivery Tools has a Use OpenH264 switch, with "OpenH264 Video Codec provided by Cisco Systems, Inc." under it. Turned off, formencoder never loads Cisco's library and H.264 falls back as if it were not downloaded. NOTICE.md reproduces Cisco's licence.
- Effect and link names are formencoder's own: Look / LUT, Fit Tuning and Live Link. Saved presets, command ids and agent calls are unchanged.
- The Family panel no longer names other vendors' apps beside each family app.
- NOTICE.md and the README carry a trademark notice and record the eight bundled looks as formencoder's own.

## v0.2.8 · 2026-10-22

Releases are built by formcompiler.

- Releases are built by formcompiler (`nodemode-ai/formcompiler`) and published on its release page as `formencoder-vX.Y.Z`, with the FFmpeg source attached, as before.
- The repo's own GitHub Actions now only run the checks, on main, on pull requests and on `compile_vX.Y.Z` branches.
- A release starts when a `compile_vX.Y.Z` branch is pushed (the steps are on the wiki's Releasing page).
- The updater looks for new versions in formcompiler's `formencoder-updates` feed.
- No change to the app itself.

## v0.2.7 · 2026-10-20

A new app icon.

- The icon keeps the bars-and-play mark and is redrawn like the rest of the form family: a dark gradient tile with a soft glow, the play triangle as a glossy blue-to-amber slab with a raised edge, and the bars as a fading motion trail. The macOS icon sits inset with a shadow, as macOS icons do; Windows and Linux icons fill their square. Small sizes draw a simpler, larger mark.
- The browser tab icon and the startup splash show the new mark.

## v0.2.6 · 2026-10-20

The one-shot desktop build, in the shape formlit set for the family.

- `./build_app` at the repo root builds the desktop app from a fresh clone on macOS and Linux: it checks Python, Node and Rust (installing Rust with rustup when missing), installs the engine service, the encoding engine and the interface, builds the interface, freezes the engine into the sidecar, stages the pinned FFmpeg and bundles the app. On macOS it packs a DMG and copies the app to Applications (`--no-install` keeps it in place); on Linux it builds the `.deb` (`--install` installs it). `--open` opens the app, `--clean` rebuilds from nothing, and every step is logged to `build_app.log`.
- `build_app.bat` runs the same steps on Windows and leaves the MSI and setup `.exe` in `src-tauri\target\release\bundle` (`--open` opens that folder).

## v0.2.5 · 2026-10-12

A fix release: the encoding engine builds and loads on macOS 27.

- `./formencoder install-native` (and `formencoder_oc_install`) failed on macOS 27 with rustc 1.97.1: dyld refused the stripped engine library ("mis-aligned LINKEDIT string pool"), so doctor reported the encoding engine missing. Release builds of the engine are now unstripped, and build scripts and procedural macros stay unstripped in the engine and the desktop shell, as in formcut.

## v0.2.4 · 2026-10-12

The v0.3.0 sprint's third step, first half: the agent substrate behind Agent Connect.

- Agents' consequential actions (deleting, clearing or resetting, publishing to an outside service, overwriting a file, changing where a watch folder writes, typing into a terminal) wait for the person's approval in the window, unless the person turns on Full faith in the Agents panel. A call that gets no answer in two minutes, or comes with no window open, answers pendingApproval; approval_status gives the decision and the result.
- Every agent tool call is recorded with its approval outcome and shown in the Agents panel's activity.
- Terminals are sessions agents can open, type into and read through the new MCP tools terminal_open, terminal_send, terminal_read, terminal_list and terminal_close, and over REST under /api/terminal/sessions.
- `formencoder` is on the PATH in every formencoder terminal: bash and zsh start with formencoder's rc files after the person's own login files.
- Security: an HTTP caller can no longer present itself as the window to skip agent consent.

## v0.2.3 · 2026-10-12

Closes the v0.3.0 sprint's second step: one command registry reaching every surface.

- Shift+Enter (or Alt+click) on a command in the palette opens its dialog with every parameter, even when none is required; with nothing selected the dialog asks for the refs instead of refusing.
- The command dialog and the palette show the command line and the MCP call for the command, live as values are typed, with copy buttons.
- `./formencoder agents sync --check` (run in CI) proves the registry, the MCP tools and the command line agree: MCP names, schemas, read-only hints, routing and parameter types.
- The command references give every command's MCP tool name and mark destructive commands; `app.capabilities` names the engine as the fencoder crates.

## v0.2.2 · 2026-10-12

The v0.3.0 sprint's second step: one command registry reaching agents and the command line.

- Every engine command is an MCP tool of its own (`queue_add_source`, `preset_create`...), 117 tools in the full profile that Claude Code and Codex load; Cursor loads the 21 curated tools (the core profile) and reaches every command through `execute`. Profiles also take categories (`core,queue,preset`).
- MCP resources (`formencoder://status`, `queue`, `presets`, `formats`, `encoders`, `commands`, the logs and the guides, with templates for one output, preset, format or command) and recipe prompts (YouTube version, broadcast master, proxies, review copy).
- `./formencoder [id] --name value` runs any command, with `--help` generated from its schema; paths resolve from the folder the command was typed in.
- The engine's command handlers live in one file per namespace (`native/fencoder-commands/src/commands/`).

## v0.2.1 · 2026-10-12

The first step of the v0.3.0 sprint: the engine in the form family's shape. No change to what formencoder encodes.

- The encoding engine is a Cargo workspace of seven crates in `native/`: fencoder-core, fencoder-io, fencoder-plan, fencoder-run, fencoder-engine, fencoder-commands and fencoder-py (still the `fe_core` module).
- Every command in the registry carries its MCP name, category and MCP annotations (read-only, destructive, idempotent, open-world); `./formencoder commands` and `describe` show them.
- Install, clean, counts and both workflows build the workspace.

## v0.2.0 · 2026-10-10

Closes 12.5 of the 13.5 parity points 0.1.0 left open.

- Export settings: custom audio channel routing with gain, crop proportions with an anchor and a crop box, VR (spherical) metadata, MPEG2 and H.264 Blu-ray.
- Broadcast and cinema packages: AS-10, AS-11 OP1a, AS-11 D10, P2 and SMPTE or Interop DCP, wrapped by bmx, asdcplib and OpenJPEG, with 10 presets and package checks in verify.
- Software H.264 (Cisco's OpenH264, downloaded, never bundled), HEVC (Kvazaar) and MP3 (LAME) when the LGPL FFmpeg has none.
- Speech to text with whisper.cpp, Content Credentials with c2patool, metadata templates and rules by category, CinemaDNG development and vendor raw decoder hooks.
- Outputs written under a part name and moved into place; chained and network watch folders; media cache limits, a memory reserve and GPU decoding.
- Plug-ins over JSON on standard input and output; YouTube, Vimeo and Facebook Page publishing; editable keyboard shortcuts.
- Family: formcut exports arrive through formcut's signed webhooks, and an app that is not running has its engine started headless. Fixed: formcut renders are read by `job_id`.
- `./formencoder install-tools` builds the delivery tools from pinned sources; the desktop bundles ship them.
- Engine: 96 commands, 40 formats, 98 presets. Parity: 83 of 84 Media Encoder capabilities (`docs/PARITY.md`).

## v0.1.0 · 2026-10-10

First release of formencoder, the media encoder of the form family.

- Encoding engine `native/fe-core` in Rust: queue with undo, 81 commands, 33 formats, 81 system presets and 5 Ingest presets, export settings with effects (LUT, HDR to SDR conform, image, name, text and timecode overlays, Time Tuner, video limiter, loudness normalisation), captions, metadata, parallel encoding, watch folders, ingest with verification, proxies, analysis, previews and logs, driving a pinned LGPL FFmpeg 7.1.5.
- Engine service: JSON-RPC, live socket, MCP with 21 tools, consent, the agent workspace and terminal, the bridge to formcut, formvfx, formwav and formvis, publish to folders, FTP, S3, webhooks and the family apps, first-run FFmpeg download.
- Interface in the family look with dockable panels and five workspaces, the Export Settings window and a command palette.
- Agent harness: the `formencoder-harness` and `formencoder-skillset` skills and the Claude Code, Codex and Cursor configs.
- Desktop app for macOS, Windows and Linux with the FFmpeg bundled; CI and release workflows.
- Parity: 70.5 of 84 Media Encoder capabilities (`docs/PARITY.md`).
