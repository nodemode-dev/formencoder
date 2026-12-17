# User Manual

This is the FormEncoder user manual for v0.17.2: how to queue media, choose presets, set every export setting, run watch folders and ingest, publish, work with the other Form apps, and let agents help, with the labels exactly as the app shows them. In this manual **Cmd** is Cmd on macOS and Ctrl on Windows and Linux. Every menu item is a command: Cmd+K (the command palette) searches all of them.

## The window at a glance

| Part | What it does |
| --- | --- |
| Title bar | The menus (File, Edit, Queue, Preset, Watch, Effects, Extensions, Window, Help), the title, the workspace menu, undo and redo, the command palette, the **Agent** button and Preferences. On Linux and Windows FormEncoder draws it, with minimise, maximise or restore and close; on macOS the menus are in the system menu bar |
| Queue | Sources, each with one or more outputs, and their status |
| Encoding | Each running output's frame, speed and time left |
| Watch Folders | Folders that queue whatever lands in them |
| Media Browser, Media Info | Browse your drives and read a file's details |
| Preset Browser | System and user presets, groups and aliases |
| Form Family | What FormCut, FormVFX, FormWAV and FormVis offer as sources |
| Log | What happened, with errors |
| Terminal, Agents, Assistant | Agent tabs, agent activity and setup, and the Assistant |
| Extensions | Form extensions and process plug-ins |
| Export Settings | Its own window for one output's every setting |

**Workspaces** (Window > Workspaces, or the title bar): Default, Encoding, Ingest, Agent and Minimal; Save Workspace As... keeps yours and Reset Workspace restores one. Window > Maximize Panel (the backtick key) maximises the focused panel.

## The manual pages

| Page | What it covers |
| --- | --- |
| [[Manual-Queue-and-Presets]] | Adding sources, outputs, status, starting and stopping, saving the queue, the Preset Browser and every menu command |
| [[Manual-Encoding]] | Export Settings, packaged deliverables, effects, captions and metadata, watch folders, ingest, proxies, publish, presets |
| [[Manual-Form-Family]] | FormCut, FormVFX, FormWAV and FormVis as sources and destinations |
| [[Manual-Extensions-and-Plug-ins]] | Form extensions and process plug-ins |
| [[Manual-Agents-and-Assistant]] | The Terminal panel, agents and approvals, the Assistant and providers, the command line |
| [[Manual-Preferences-and-Shortcuts]] | Every Preferences page, themes, interface size, keyboard shortcuts |
| [[Manual-Android-and-Touch]] | FormEncoder for Android: what works, saving and sharing, Termux |

## Common tasks

**Make a YouTube version.** Drag the clip into the Queue (or File > Add Source..., Cmd+I), drag Social Media > YouTube 1080p from the Preset Browser onto it, press Start Queue (Enter).

**Several deliveries at once.** Drop more presets on the same source; each becomes an output, and outputs of one source encode in parallel when Preferences, General allows.

**Look before you encode.** Click an output's format or preset to open Export Settings, and use the Output and Compare views with the scrubber; the estimated file size is at the bottom.

**Encode everything a camera drops in a folder.** File > Add Watch Folder... (Cmd+Alt+I), give it outputs, turn on Queue > Auto-Encode Watch Folders.

**Check a file.** Queue > Verify Output reads it back against its settings; Queue > Output Report shows what was done.

**Undo.** Edit > Undo (Cmd+Z) and Redo (Cmd+Shift+Z); Edit > History lists the steps.

## When something goes wrong

See [[Troubleshooting]]. File > Show Log (Cmd+L) shows what happened, and Help > Report an Issue opens the issue tracker.
