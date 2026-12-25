# Manual: Preferences and Shortcuts

Edit > Preferences... (Cmd+,), or the gear in the title bar. Part of the [[User-Manual]]. Drag the window by its title to move it; the arrow keys move through the pages, and Cmd+, closes it again.

## Preferences pages

| Page | What it sets |
| --- | --- |
| General | Encode outputs in parallel and how many at once (1 to 16), start the queue after an idle time (minutes), the default preset for new sources, how long a still lasts, skip missing sources, stop on decode errors, remove completed items on exit; on Linux, **Use the desktop's titlebar** (the menus move to a row of their own under it) |
| Output | An output folder, or write outputs beside their source; number names that are already taken, image sequences included (with this off a file of that name is replaced, but never a source in the queue) |
| Watch Folders | Auto-encode, how often to look, how long a file must settle, image sequences and how long to wait for them |
| Notifications | A chime; notify after each item, when the queue finishes, or never; preview while encoding |
| Media and Hardware | The FFmpeg folder; Hardware encoding when available, Hardware encoding, or Software encoding; threads |
| Memory and Cache | Memory to keep free, decoding on the CPU or the GPU, the cache folder and its size limit |
| Delivery Tools | bmx, asdcplib, OpenJPEG, Kvazaar, LAME, whisper.cpp, c2patool and camera raw decoders; download Cisco's OpenH264 |
| Providers | Language model providers and the Assistant ([[Manual-Agents-and-Assistant]]) |
| Agents | **Show agent dock tour again**: the short tour shows once, the first time the Terminal panel opens |
| Logs | The log folder |
| Appearance | **Theme** (26 themes, FORM-DARK first, with the light Paper, Mist, Sage and Blossom, and AMOLED Black), **Accent colour**, **Accent strength**, and the **Interface size** (75, 90, 100, 110, 125 or 150%, or 50 to 200%) |

Edit > Reset Preferences returns them to how FormEncoder comes. The interface is in English.

## Interface size

Window > Zoom In, Zoom Out and Actual Size, and Cmd with = and 0, change the interface size. Cmd with - stays Stop Current Item, so Zoom Out has no key. In the desktop app the size is the window's own zoom, saved and applied before the window paints.

## Keyboard shortcuts

**Edit > Keyboard Shortcuts...** changes the shortcut of any menu command, and resets them. The defaults:

| Keys | Command |
| --- | --- |
| Cmd+I | Add Source... |
| Cmd+Alt+I | Add Watch Folder... |
| Cmd+S | Save Queue |
| Cmd+L | Show Log |
| Cmd+Z, Cmd+Shift+Z | Undo, Redo |
| Cmd+D | Duplicate |
| Delete | Clear |
| Cmd+. | Reset Status |
| Cmd+E | Export Settings... |
| Cmd+U | Apply Preset |
| Cmd+N | Create Encoding Preset... |
| Cmd+G | Create Group |
| Enter | Start Queue |
| Escape | Stop Queue |
| Cmd+- | Stop Current Item |
| Cmd+1 to Cmd+5 | Queue, Encoding, Preset Browser, Watch Folders, Media Browser |
| Cmd+K | Command Palette |
| Cmd+, | Preferences |
| ` (backtick) | Maximize Panel |
| Cmd+=, Cmd+0 | Zoom In, Actual Size |

## Related

[[Manual-Queue-and-Presets]] · [[User-Manual]]
