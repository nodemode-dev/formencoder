# Manual: Queue and Presets

The Queue holds what you encode; presets say how. Part of the [[User-Manual]].

## Adding sources

- Drag files into the Queue, or **File > Add Source...** (Cmd+I) or **Add Folder...**.
- **File > Stitch Clips Together** makes one source from several clips.
- **File > Queue Family Source** queues a sequence, composition, session or image from another Form app ([[Manual-Form-Family]]).
- **File > Interpret Footage...** overrides frame rate, pixel aspect, field order, alpha and rotation, and develops camera raw.
- A new source gets one output from the default preset (Preferences, General).

## Outputs

Each source has one or more outputs. Drag a preset from the Preset Browser onto a source to add another, or use **Queue > Add Output**.

| Command | Where | What it does |
| --- | --- | --- |
| Export Settings... | Edit (Cmd+E) | Opens the output's settings window ([[Manual-Encoding]]) |
| Apply Preset | Preset (Cmd+U) | Applies the selected preset to the selected outputs |
| Set Format | Queue | Changes the format, keeping what still applies |
| Set Output File... | Queue | Where and under which name the file is written |
| Set Source Range | Queue | Entire, in to out, work area or custom |
| Duplicate | Edit (Cmd+D) | Copies the selected items |
| Clear | Edit (Delete) | Removes the selected items |
| Skip Selection | Edit | Leaves items out of this run |
| Reset Status | Edit (Cmd+.) | Makes a Done or Failed output Ready again |
| Move In Queue | Queue | Reorders items |

## Running the queue

| Command | Keys | What it does |
| --- | --- | --- |
| Start Queue | Enter | Encodes every Ready output |
| Pause Queue | | Pauses all running outputs |
| Stop Queue | Escape | Stops the run |
| Stop Current Item | Cmd+- | Stops only the item encoding now |
| Clear Completed | | Removes Done items |
| Auto-Encode Watch Folders | | Encodes what lands in watch folders by itself |

Each output shows **Ready**, **Preparing**, **Encoding**, **Paused**, **Done**, **Failed**, **Stopped** or **Skipped**. The Encoding panel (Cmd+2) shows frame, speed and time left. Preferences, General can start the queue after an idle time.

After an encode, Queue has **Verify Output** (reads the file back against its settings), **Output Report**, **Estimated File Size** and **Show FFmpeg Command**. A finished output's menu has **Send to formcut** and **Send to formvfx**.

## Saving the queue

**File > Save Queue** (Cmd+S) writes a `.fequeue` file; **Open Queue...** opens one. Missing sources, LUTs and overlay files are caught before an output starts.

## Presets

The **Preset Browser** (Window, Cmd+3) lists 93 system encoding presets in Web Video, Social Media, Devices, Mezzanine, Broadcast, Cinema, DVD, Image Sequence, Image, Animated GIF, Audio Only, Archive, Proxy and Form Family, and 5 Ingest presets. System presets are read-only.

| Command (Preset menu) | What it does |
| --- | --- |
| Create Encoding Preset... (Cmd+N) | A new preset from settings you choose |
| Edit Preset... | Changes a user preset |
| Save A Copy | Copies any preset, system ones included, as a user preset |
| Create Group (Cmd+G) | A folder for presets |
| Create Alias | A second name for a preset |
| Import Preset..., Export Preset... | `.fepreset` files; Media Encoder `.epr` presets import too |
| Delete Preset | Removes a user preset |
| Reveal Preset Folder | Opens the folder user presets live in |

## The other menus

- **File**: Ingest..., Create Proxies, Analyze Media, Speech to Text..., Read Captions, Convert Captions, Speech Models, Show Log (Cmd+L), Clear Log, Add Watch Folder... (Cmd+Alt+I).
- **Edit**: Undo, Redo, History, Keyboard Shortcuts..., Preferences... (Cmd+,), Media Cache, Clean Media Cache, Reset Preferences, Delivery Tools.
- **Watch**: Add or remove watch folders and their outputs, Chain Watch Folder, Watch Folder Active, Scan Watch Folders Now.
- **Effects**: Install LUT..., LUTs. Metadata Templates, Save Metadata Template and Delete Metadata Template are in the command palette (Cmd+K).
- **Window**: every panel (Queue Cmd+1, Encoding Cmd+2, Preset Browser Cmd+3, Watch Folders Cmd+4, Media Browser Cmd+5), Formats, Format Settings, Hardware And Encoders, Workspaces, Command Palette... (Cmd+K), Maximize Panel, Zoom In, Zoom Out, Actual Size.
- **Help**: demos, FormEncoder on GitHub, Report an Issue, Download formencoder's FFmpeg (LGPL) (not on Android), About formencoder.

## Related

[[Manual-Encoding]] · [[Manual-Preferences-and-Shortcuts]]
