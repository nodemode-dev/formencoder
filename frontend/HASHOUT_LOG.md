# frontend · HASHOUT_LOG

Living context for formencoder's interface. The code carries almost no comments; the reasoning lives here.

## What it is

Vanilla TypeScript and Vite (port 5270, `server.host: false`, proxying `/api` and `/mcp` to the engine on 8270). No framework: panels mount their markup once and patch it in place with the primitives in `ui/dom.ts`.

## Family chrome

- The look is the form family's: the Studio Dark tokens and the fifteen theme profiles (`ui/themes.ts`), the glass menus, the dock (`ui/dock.ts`), menus and popups (`ui/popup.ts`), dialogs, the palette, the file dialog, the terminal and agents panels. These came over from formvfx and keep their `cv-` and `fx-` class prefixes, the way formvfx kept formvis's `cv-`: a shared component keeps the prefix of the app it came from, so the family's stylesheets read the same everywhere. Everything formencoder adds is `fe-`.
- `styles/tokens.css` is the token layer (accent `#f2545b`, formencoder's hue), `styles/base.css` the shared chrome, `styles/fe.css` formencoder's panels and the Export Settings window. Every `z-index` is a `--z-*` token.
- `index.html` applies the saved theme and accent inline before the first paint (`formencoder_ui_settings` in local storage), and `#app` stays hidden until the first state arrives (`revealApp`), so there is no theme flash and no half-drawn first frame.
- `revealApp` also waits for the bundled faces (Inter 400, 500, 600 and JetBrains Mono 400) and `document.fonts.ready`, at most 4 s. On macOS the system font comes first in `--font-ui`, but on Windows and Linux Inter is the face drawn, and a machine without Inter installed first draws a fallback and swaps when the woff2 arrives (`font-display: swap` in @fontsource). Revealed before the swap, the narrower Inter text moved the Form Family bar's pending label, and the window check (CLS 0) failed on the GitHub runner while passing on a machine with Inter installed (0.5.0).

## State

- `engine/client.ts` is one websocket (`/api/live`) carrying JSON-RPC both ways plus the engine's events.
- `engine/store.ts` pulls `ui.state` on `open`, `changed` and `finished`, and merges `progress` events into the output they name without a pull, then emits `progress` with that output so a panel patches one row. Panels subscribe to the slice that matters (`items`, `run`, `watch`, `history`, `selection`); each slice fires only when its JSON signature changed.
- Selection is local (`store.select`) and mirrored to the engine with `queue.select` so agents see it.
- `app/ctx.ts` `invoke(command)` fills what a menu command needs: the selected outputs or source as `refs`, `output` or `item`; file pickers for paths; a form generated from the command's JSON Schema (`ui/forms.ts`) for any required parameter still missing. Query commands raise `result`, which the app shows (Preferences, Log, Media Info, About, or a report).

## Panels

- Queue: items with their outputs; Format, Preset and Output File are links (format menu, Export Settings, a save dialog). Presets drag from the Preset Browser onto a source (adds an output) or an output (applies it); media drags from the Media Browser; files dropped from the system are copied into the data folder's `imports` (browser) or added by path (desktop app, through Tauri's drag and drop).
- Encoding: one row per running output with a preview of the frame being encoded (through `/api/preview.png` at the output's `outTime`, at most every 2.5 s, only while the panel is visible and Preferences allow it).
- Export Settings is a window, not a panel: the settings are a local copy; every change goes through `settings.apply` (the engine normalises and applies the patch, so format switches behave exactly as they do for agents) and the preview renders the copy through `frame.png` with `patch`. OK writes it with `queue.setSettings` and `replace`; Cancel drops it.
- Field controls for Video, Audio and Multiplexer come from `format.describe` (keys, types, options, units, `showIf`); Effects, Captions, Publish and Metadata have their own field lists in `panels/export-settings.ts` that use the same control factory (`ui/fields.ts`).
- Preferences > Delivery Tools builds one row per tool from `tools.list` while the dialog is built (before it shows), so later refreshes only repaint text; the path line keeps its height with a no-break space and the OpenH264 button has a minimum width so Download from Cisco and Download Again take the same box. The button calls the service's `openh264.fetch`.
- Delivery Tools also lists the speech models (download buttons call `model.fetch`; `toolFetch` events write the percentage into that row's state text) and a JSON editor for the `rawDecoders` preference with the vendor raw tools formencoder found.
- The Form Family panel's formcut row has a link line (always present for formcut, hidden for the others, so linking only changes its text): Receive Exports picks a preset and calls `family.linkFormcut`; Stop Receiving calls `family.unlinkFormcut`. Sources stays enabled for an app that is not running when the service can start its engine (`canStart`).
- Edit > Keyboard Shortcuts (`ui/shortcuts.ts`) builds one row per menu command, grouped by menu in first-seen order, inside a list of fixed height so filtering never resizes the dialog. A key button captures the next combination (`comboOf`), Delete or Backspace clears, Escape cancels; `shortcuts.set` refuses a taken combination and the dialog offers to move it (`force`). After any change it reloads the command specs and emits `specs`, which `Keys` turns into a fresh table.
- Content Credentials fields sit at the end of the Metadata pane and show only when the switch is on (`data-showIf` on rows built outside `format.describe`).
- Packaged formats (AS-10, AS-11, P2, DCP) add their `package` fields to the Multiplexer pane, ending with a read-only `note` field that says which tool packages the output and whether it is installed; the note's text is part of its `patchList` key so installing the tool replaces just that row.

## DOM stability

- Lists use `patchList` keyed by ids; progress updates set text and a CSS custom property (`--p`, a `scaleX` on the bar) on the row's existing nodes.
- Pending indicators carry `.ns-pending` and keep their box; they show after 300 ms and stay at least 250 ms (`pendingClass`). Shown is `visibility: inherit`, not `visible`: a visible child inside the hidden `#app` is drawn anyway, so a pending label started before the reveal showed alone and its moves counted as layout shifts (0.5.0).
- Images change with `swapMedia` (decode off-screen, swap once).
- The Export Settings preview images fill their figure (`position: absolute; inset: 0; object-fit: contain`), so a preview with another aspect ratio letterboxes inside the same box instead of resizing the figure; `imageRect` works out the contained picture from the natural size for the crop box. Opening the window applies the current view's hidden figures before the first render, and opening it for a different output clears the last output's pictures (a 1998x1080 DCP frame once resized the figure 16 px when the next output's 16:9 frame arrived).
- Labels that change length on the same control reserve their width (`.fe-run-label`).
- Single-line text that arrives after mount keeps a fixed height while empty: the Media Browser path line (`.fe-m-path`, 23 px) once shifted the list 14 px when the first folder loaded.
- Double-click on the Queue list's own background (or the empty card) runs Add Source; Send to formcut and Send to formvfx in a finished output's menu call `family.send` through the client, not a command, because sending is an outside effect with nothing to undo.
- Verified under 4x CPU and network throttling: one reveal on a constant background, no node added or removed in the Queue list while outputs reset and encode, no layout shift.

## Command dialogs and command lines (0.2.3)

- The family standard (formdes) is that every command with parameters has a dialog built from its signature. `schemaForm` already built one but opened only when a required parameter was missing, so all-optional commands ran with defaults and could not be set from the window. `ctx.invoke(id, params, ask)` now opens it whenever `ask` is true; the palette passes it on Shift+Enter and Alt+click. With `ask`, a missing selection is left for the dialog to ask instead of a refusing toast, and file pickers are skipped because the dialog has browse buttons.
- The dialog ends with the command line and MCP call for the values as typed, the palette with the highlighted command's line and tool name. Both teach the person the agent and shell forms of what they are doing; the copy buttons hand them to a terminal or an agent.
- A long `white-space: nowrap` text in a grid with an automatic column widens the column to the text's min-content: the dialog body is such a grid, and the filled command line pushed its column to 672 px, reflowing the doc note above it. Single-line readouts inside a grid or flex track get `flex: 1 1 0; width: 0; min-width: 0` so they contribute nothing to min-content.
- The palette list has a fixed height, not a max-height, so the strip and the foot under it never move as the result count changes.

## Approval dialog and full faith (0.2.4)

- `app.approvals(pending)` shows one approval request at a time as its own dialog and closes it if the request was decided in another window; closing it declines, so a request never stays open behind a dismissed dialog. Pending requests are read on connect, so an agent that asked while no window was open is answered the moment formencoder opens.
- The Full faith switch lives in the Agents panel, deliberately not in the approval dialog: turning it on should be a decision taken calmly, not a shortcut out of a prompt. It writes over the live socket because that is the only route the engine accepts it from.
- Inherited: the activity feed inserts newest-first, so a new row pushes older rows down (a 0.00002 layout shift measured in 0.2.4). The Agent Connect panel in 0.2.5 replaces this feed.

## About credit (0.4.2)

- formencoder's Home has no credit line, so by the owner's choice the credit sits in About: the head's note reads "Version x · Apache-2.0 · by nodemode.ai" (was "· nodemode-ai"). Same element, text only, so the dialog's head keeps its size.

## Use OpenH264 switch and effect names (0.2.9)

- Preferences > Delivery Tools builds the Use OpenH264 checkbox once with its row, with Cisco's attribution directly under it (Cisco's terms put the text where the use is controlled). It writes the `openh264` preference and `paintTools` sets it from `tools.list`'s `enabled` with `setChecked`, so a repaint never rebuilds it. Not verified in the window under throttling.
- Effect labels are formencoder's own: Look / LUT, Fit Tuning, Live Link. The keys under them (`effects.lut`, `effects.timeTuner`, `family.addLink`) are unchanged, so saved presets and agent calls still work.

## App icon in the family construction (0.2.7)

- The ||> mark keeps its silhouette (two bars, then a hollow play triangle) but moves from flat red on a flat tile into the redrawn family: the dark gradient squircle with bloom, rim and drop shadow, the play triangle as a glossy slab in the blue, violet, pink, amber paint with a darker extruded edge (a copy of the shape in the side gradient, 13 units down), and the two bars as gradient pills at 55 and 85 percent so they read as a motion trail into it.
- The macOS .icns uses the 824 px tile inside a 1024 canvas with a 100 px margin; .ico, the PNGs and the Square*Logo set stay full bleed. Sizes 64 px and below (50 px for the Windows set) use the simple detail: the mark drawn larger with a wider hole.
- favicon.svg and the splash use one filter-free build of the mark with a rounded-rect tile (`compact.py`; the splash's ids carry a `splash-` prefix). `brandMark()` in ui/icons.ts stays the currentColor glyph, since UI icons are currentColor.
- `compact.py` strips only the root `<svg>` size. The design drop stripped every `width="1024" height="1024"`, which also zeroed the bloom rect, so the favicon and splash had no glow.
- The tile shadow is its own layer under an unfiltered tile, because a filter on the tile made Chromium band the gradient.
- `gen.py` draws on the 64-unit grid of the old mark, scaled to the 1024 canvas by `f` (10.6, or 11.4 for the simple detail); `rtri` is a triangle with each corner rounded by a quadratic curve.
- Regenerating, from `assets/icon_src/` with Pillow and Playwright 1.56.0 (whose Chromium renders the four masters): `python3 gen.py mac full R_mac_full.svg`, the same for `mac simple`, `full full` and `full simple`; `node render.mjs R_[mode]_[detail].svg R_[mode]_[detail].png 1024` for each; `python3 build.py` writes every size into `out/`, mirroring the repo paths. `python3 compact.py` prints the favicon, `python3 compact.py splash-` the splash's mark. In 0.2.7 this reproduced every committed icon byte for byte.

## Vite pin and npm audit (0.4.3)

- Family rule from `FAMILY_DEV_PLAN.md` v0.4.x Phase 2b (formai_dev sidecar): every frontend installs with zero `npm audit` findings. Vite 8.3.0 carries a `launch-editor` with two command-injection advisories in the dev server (ledger FB-004); 8.3.5 clears them. Dev dependency only, nothing in the shipped bundle changed.
- Verified: `npm install` then `npm audit` reports 0 vulnerabilities, `npm run typecheck` passes, `vite build` succeeds, and `vite` serves 200 on localhost with no Network address printed.

## Vite 8.3.8, so npm audit passes again (after 0.17.2, no version change)

- GHSA-p4f5-76q4-ffq7 (critical): Vite 8.3.0 to 8.3.6 lets a dev server exposed to the network run code sent to it, so CI's `npm audit --audit-level=low` failed on 8.3.5. Vite moves to 8.3.8, still an exact pin; 8.3.7 has the fix and 8.3.8 is the newest 8.3 release. Not 8.4.x, so the window stays on the minor it was built and checked with.
- The dev server was never exposed (`server.host` is false) and Vite does not ship in the app, so no user was at risk; the move keeps the family rule above.
- The lockfile is npm's output (`npm install --save-exact vite@8.3.8`); it also moves Vite's own dependencies (rolldown 1.2.15 to 1.2.19, postcss 8.5.31 to 8.5.35, @oxc-project/types, @rolldown/pluginutils, source-map-js) and adds rolldown's optional wasm32-wasi binding with its helpers.
- Verified: `npm ci`, `npm audit --audit-level=low` (0 vulnerabilities), `npm run typecheck` and `npm run build` pass.

## Splash does not shift (0.4.9, FB-137)

- `public/splash.html` centred the logo and the line under it together, so a paint that landed after the logo but before the line centred the logo alone and moved it when the line arrived (layout shift about 2.6e-4, in roughly 1 load in 6 to 10). The body now starts at a fixed top padding (`calc(50vh - 53px)`, the old centred position of the 72 px logo, 18 px gap and 16 px line) and the line has a fixed 16 px height, so the logo's position no longer depends on later siblings.
- Verified: a server that sends the page up to `</svg>`, waits 1 s and sends the rest gave a shift of 2.6e-4 before and 0 after.

## Window smoke (0.4.9, F7)

- `tests/window/test_window.py` serves the built `dist` from a real engine (empty data folder and home, FFmpeg fetch, autostart and the family bridge's headless peers off) and opens `/` and `/splash.html` in Chromium at 4x CPU slowdown and a slow network: a title, no 4xx or 5xx (so nothing refused by the guard), no console or page error, layout shift 0. It needs `npm run build` first and runs in the `window` CI job. Nothing is ignored. The window holds a websocket, which the idle wait tolerates, and the 3 s settle follows.

## The About box names NodeAgentc, Inc. and links the licence (0.5.2)

- The launch punch list (2026-11-03): the About of a downloaded app says NodeAgentc, Inc., not nodemode-ai, and lists the licence. The head line in `app.ts` `about()` reads "Version x · Apache-2.0 · NodeAgentc, Inc." and a note under the FFmpeg line carries the copyright and links the LICENSE file on GitHub (`nodemode-dev/formencoder/blob/main/LICENSE`) with `target="_blank"`.
- The bundle (`src-tauri/tauri.conf.json`) names the publisher, carries the SPDX id in its copyright line, and sets `license` and `licenseFile`; `src-tauri/Cargo.toml` `authors` is the company (the .deb's Maintainer; tauri-build writes `CompanyName` from `bundle.publisher`).
- Verified: the JSON parses; `python3 setup/lint_text.py .` passes. No desktop build was run.
- The launch sweep (2026-11-04): `plugins.updater.endpoints` in `src-tauri/tauri.conf.json` named the old `formencoder-updates` release on the private formcompiler repository, which no installed copy can read; it now names the download store's feed, `https://dl.formai.studio/formencoder/updates/latest.json`, the address formcompiler's tauri_config.py writes at build time and the one a local build must carry too. The Help menu's GitHub and Report an Issue links name `nodemode-dev/formencoder`, where the repository lives now.

## Splash and reveal match formvis (0.6.2)

- The splash is formvis's card: transparent html, a rounded 16 px body with a 1 px border, the 72 px icon, "Starting formencoder", and a 180 px bar filled with the family gradient on the same 2.6 s curve. `formencoderSplashDone` finishes the bar. The old page's grey sliding bar and its "engine" wording are gone.
- `tauri.conf.json` builds the splash hidden; `src-tauri/src/reveal.rs` (a copy of formvis's, minus its traffic lights) shows it through `round_splash` in setup (macOS: non-opaque window, clear background, content layer radius 16 with masksToBounds, then show). The main window is built with the page's dark background, hidden (macOS: on screen at alpha 0, clicks passing through), and `show_main` waits for SPLASH_MIN 2600 ms from launch, finishes the bar for 220 ms, shows the window whole and closes the splash. After 20 s it shows anyway if the page never reports.
- The page side is `announceReady` in `app/app.ts`: when `revealApp` has put `app-ready` on the body, two frames later it invokes `app_ready` once. It lives in app.ts, not `revealApp`, so the demo bundle (which shares dom.ts) is untouched. The page is a remote 127.0.0.1 origin, so `build.rs` generates `allow-app-ready` and the capability lists it.
- `objc2` and `objc2-app-kit` are macOS-only dependencies, already in the tree through Tauri.
- Not compiled: `cargo check` was not run for lack of machine capacity; the Rust was read against formvis's reveal.rs and main.rs. The splash page was screenshotted at 360x200 on a transparent background.

## The extension host, window side (0.7.0)

- `ext/host-bridge.ts` is the Form Extension Contract kit's host bridge, vendored unchanged: it makes the `sandbox="allow-scripts"` frames, routes JSON-RPC over `postMessage` only from the frame's own window, checks permissions, keeps grants (`formext.grants`) and per-extension storage in local storage, and runs headless commands in a hidden frame with the 120 s idle limit (paused while `files.*`, `app.run`, `document.apply` or `net.fetch` is pending). Panels and dialogs open with the kit's `open()`, after `allow()` (one consent dialog per id and version even when a panel and a command ask together), so no frame exists while the consent dialog is up and the first `host.hello` carries the grant; Not Now opens nothing, and Forget Permission closes the extension's panels and dialogs instead of remounting them without powers. `ExtPanel.mount` counts turns so a remount that lands while an older one waits for consent keeps only the newest frame. `ext/extensions.ts` wraps it and is the only file that knows formencoder: the handlers, the consent dialog (a `Dialog` titled Allow Name?, the permission words from the kit, Not Now and Allow), the theme, events, the menu and palette entries, dock panels and dialogs, and the agent requests.
- Document: `document.read` maps `what` onto `ui.state` (queue, watch), `queue.getSettings` per selected output (selection, at most 50), `preset.list`, `format.list` and `history.list`; anything else is -32602. `document.apply` is one `command.batch` with the extension's label and `atomic: true`, so a failing op undoes the whole step and the engine's sentence comes back as -32004. `app.commands` is the command specs the window already holds, `app.run` one `command.execute`. All go over the live socket, so they act as the window (source `ui`), the same as the person: an extension can never do what the window cannot.
- Files: `files.open` uses `pickFiles` (Tauri dialog or the built-in browser) and reads through `/api/fs/file`; `files.save` picks a place the same way and posts to `/api/extensions/save`. The desktop dialog asks before replacing a file itself, so the window sends `overwrite: true` there; in a browser the engine answers 409 and the window asks with `confirmAction`.
- Theme: tokens are read from the computed root style (`--bg-primary` as `--bg`, `--bg-secondary` as `--panel`, `--bg-tertiary` as `--surface`, `--text-primary`, `--text-secondary`, `--text-muted`, `--accent-color`, `--border-color`, `--radius`, the status colours and the two fonts) and the mode from `theme-light` on body. A MutationObserver on the root's style and class and body's class sends `ext.theme` once per animation frame and only when the tokens changed, so Preferences and the boot script need no hook.
- Events: `document.changed` on the store's `items` and `watch` slices, `selection.changed` on `selection`, `encode.finished` on the socket's `finished`.
- Menu: `Extensions` sits in `MenuBar`'s `ORDER` between Effects and Window, so the bar has its final width before the first paint; its items come from `menuEntries()` when the menu opens. Palette: `extraEntries` returns the panels and the extension commands.
- Panel (`panels/extensions.ts`): mounted once; rows are `patchList` keyed by extension id and patched with `setText`, `setClass` and `setHidden`, chips are a keyed list inside the row. The window's reveal waits for the first extension list as well as the first state (at most 1.2 s), so a saved layout that shows the panel paints it filled. Polling compares the engine's stamp and refetches only when it moved; `refresh` keeps every row, panel and frame whose record did not change and remounts only changed ones (Reload also remounts open panels of development extensions, whose files may have changed without the manifest). The name line uses `flex: 1 1 0; width: 0` with ellipsis and the version and source sit on their own line, because in the 300 px right column the name collapsed to one letter beside the state pill.
- Dock panels register as `ext:{id}:{panel}` when the list arrives. A saved workspace that names one loaded before the list is skipped by `applyLayout` (the factory did not exist yet), so extension panels open from the menu, the panel or a command, never on their own at start. The frame mounts on first `shown` and stays while the tab exists; `ui.setTitle` rewrites the tab text in place.
- Agent requests arrive as `{type: extensions, action: list|run}` socket events (seen on the client's catch-all `event`, so `client.ts` is unchanged) and are answered with `client.reply`.

## The three demos open in the app (0.8.0) {#in-app-demos}

Asked for: the owner's rule is that every Form app opens all of its demos from inside the app. The Queue demo (`demo/`), Delivery specs (`demos/broadcast`) and Inspect and convert (`demos/inspect`) were browser pages only. Now:

- formencoder has no Start page; the window opens on the Queue, and an empty Queue is its home. The empty card gained a Demos section under the drop card (`ui/demos.ts` `demosHtml`): one card a demo with an inline SVG schematic in the tokens (`--surface-*`, `--line-*`, `--accent-color`), the title and one line. The blurb clamps to two lines with the height reserved and the thumbnail is a fixed 16:9 box, so cards never resize. The empty view is a scrolling column (`justify-content: safe center`), so on a short window the cards scroll instead of being cut. Clicks are caught on `.fe-q-empty` by `data-demo-open` (never by words) and stopped, so the card's double-click Add Source never fires on a demo.
- Help > Demos holds one item a demo (`menu.demo.{id}`); the menu bar is built from the in-window menus, and the desktop shell has no native menu of its own, so nothing else needed the items.
- What opening does: the demo is a queue, the formencoder document. `demos/catalog.ts` lists each demo's sources and outputs as the engine's own presets and settings patches; the Queue demo's sources and outputs are the browser demo's `CURATED` list itself, moved to `demos/queue-sources.ts` and imported back by `demo/src/engine/media.ts`, and the Delivery specs outputs are made from the browser demo's `PROFILES` (moved to `demos/broadcast-profiles.ts`, re-exported by `demos/broadcast/src/engine/standards.ts`): review copy with the timecode, name and FOR REVIEW ONLY burned in and the captions burned in, EBU R128 with TTML beside the file, ATSC A/85 with SCC and the limiter, BWF, and the XDCAM MXF master. Inspect and convert queues the stream clip's high (3.5 Mb/s) and low (0.45 Mb/s) encodes of frames 60 to 149, its proxy and GIF, a proxy each for the other two clips and a GIF of the cloud sequence at 24 fps, and brings Media Info forward. Every demo points Media Info at its first source, so a panel left open never shows the previous demo's file. The browser demos' own panels (Compare, Checksums, the Loudness matrix) stay in the browser; the app shows the same material through its own panels.
- Media: the engine reads files by path, so the window fetches the demo's files from `/demos/{id}/` (Vite copies `public/` into `dist`, which the engine serves in the desktop app) and posts them to `/api/fs/upload` as `demo-{id}-{file}`. A file already in `imports` under that name and size is reused, so opening a demo twice copies nothing; the prefix keeps the cloud frames numbered (an upload that met a taken name would get " 1" and break the sequence) and the cues beside the programme under its stem.
- New, never over the person's work: the whole open is one `command.batch` (removing what is queued, then one `queue.addSource` a source with its `outputs`), labelled "Open the ... demo", so one Undo brings the person's queue back. When the queue has sources, a dialog says so before anything changes (Cancel or Open Demo); formencoder has no unsaved-changes prompt of its own, the queue is kept by the engine. Outputs land beside the copies in `imports`, never beside the demo sources in the repository.
- Agents: `ui {action: demo, id}` publishes `{type: uiAction, action: demo}` to the windows and the window runs the same `openDemo`, with the same dialog; `window.formencoder.ui.demo(id)` for automation.
- `scripts/demo-media.py` decodes the packs into `public/demos/{id}/` with a `files.json` each; only sources, not the inspect demo's ready-made outputs (the engine encodes those). About 34 MB in all.

## Extension engine calls follow the extension's permissions (0.8.2)

Refers to `ext/extensions.ts` `gate`, `runApp`, `applyDocument` · kind: fix · logged: v0.8.2 · 2026-11-10

- `app.run` and `document.apply` needed only `document`, and passed any engine command over the window's own socket, where the engine sees the person (source `ui`) and no approval applies. An extension granted "Read and change the open document" could `prefs.set` a raw decoder (a native program the engine runs), or set a publish destination that uploads encodes. `gate` now refuses with `ERR.PERMISSION` (-32001), before anything is sent: `prefs.`, `plugin.`, `tools.`, `lut.install`, `openh264.` and `shortcuts.` without `native-code`, `model.` without `models`, `family.` without `network`, `watch.` and `queue.setOutput` without `files-write`, and any call whose arguments carry a non-empty `publish` without `network`. `document.apply` checks every step. Checked with `tsc --noEmit`; not run against a loaded extension.

## A call reported as failed is not sent later (0.8.2)

Refers to `engine/client.ts` `Client.receive` (hello) · kind: fix · logged: v0.8.2 · 2026-11-10

- A call made while the socket was connecting or reconnecting waited in `outbox`; when that socket closed, `onclose` rejected it (the window toasted "the engine connection closed") but left it in `outbox`, and the next `hello` sent it anyway, so Start Queue or Remove ran after the person was told it failed. On `hello` the outbox now sends a message only when it has no id (a consent `reply`) or its id is still in `pending`. Checked with `tsc --noEmit`; not run against a restarting engine.

## Installed LUTs opens its menu (0.8.2)

Refers to `panels/export-settings.ts` `buildEffects` (the Installed LUTs button) · kind: fix · logged: v0.8.2 · 2026-11-10

- The click handler read `e.currentTarget` after `await ctx.run('lut.list')`; by then dispatch had ended and `currentTarget` was null, so `getBoundingClientRect` threw and no menu appeared. The handler now measures the button itself (`pick`) after the await. Checked with `tsc --noEmit`; not run in the window.

## A late submenu never opens orphaned (0.8.2)

Refers to `ui/popup.ts` `PopupMenu.showSub`, `closeSub` · kind: fix · logged: v0.8.2 · 2026-11-10

- `showSub` awaited the row's asynchronous children (Apply Preset, Format) and then opened its menu whatever had happened meanwhile. Moving to another submenu row, or pressing Escape, before the first list arrived left a submenu that no parent would close and that `openRoots` did not hold, and `Keys.down` ignores keys while any `.cv-menu` is shown, so every shortcut stopped until reload. `closeSub` now bumps `subSeq`; `showSub` takes the value after its own `closeSub` and, after the await, drops its menu when the value moved on or its own panel is hidden. Checked with `tsc --noEmit`; not run in the window.

## Maximize ends with its group (0.8.2)

Refers to `ui/dock.ts` `applyLayout`, `close`, `move` · kind: fix · logged: v0.8.2 · 2026-11-10

- `.fx-dock.is-maximized .fx-group:not(.is-max)` hides every other group. Switching workspace, or closing or moving the last panel out of the maximized group, removed that group but kept `this.maximized` and the dock's `is-maximized` class, so every group on screen was hidden. `applyLayout` now clears both first, and `close` and `move` clear them when the group they remove is the maximized one. Checked with `tsc --noEmit`; not run in the window.

## Docked extension panels survive a reload (0.8.2)

Refers to `app/app.ts` `App.start`, `ui/dock.ts` `applyLayout` · kind: fix · logged: v0.8.2 · 2026-11-10

- `dock.load()` ran right after `new Extensions(...)`, whose `refresh` registers the `ext:*` panel factories only once `/api/extensions` answers, so `applyLayout` skipped every extension panel; a group that held only one stayed as an empty box, and the next `save()` wrote the layout without it. The layout is now restored when `extensions.ready` settles (the extension list arrived, or its 1.2 s limit passed; the window is revealed after the same promise, so nothing is seen before), and `applyLayout` drops any group left with no panels, not only floating ones. Checked with `tsc --noEmit`; not run in the window.

## The dev proxy follows FORMENCODER_PORT (0.8.2)

Refers to `vite.config.ts` `BACKEND_PORT` · kind: fix · logged: v0.8.2 · 2026-11-10

- The README documents `FORMENCODER_PORT` and `boot_backend` and `boot_all` honour it, but the Vite proxy for `/api` and `/mcp` was fixed at 8270, so with another port the window never connected (or reached another engine on 8270). `BACKEND_PORT` now reads `FORMENCODER_PORT`, defaulting to 8270; `server.host` stays `false` and the interface port stays 5270. Checked by loading the config through Vite's `loadConfigFromFile`: the proxy target is `127.0.0.1:9270` with the variable set to 9270 and `127.0.0.1:8270` without it.

## Media Browser Up uses the engine's parent (0.8.2)

Refers to `panels/media.ts` the Up button and `go` · kind: fix · logged: v0.8.2 · 2026-11-10

- Up worked out the parent with a regex, which turns `C:\Users` into `C:`, a drive-relative path that lists the engine's working directory on C:, after which Up did nothing. `go` now keeps the `parent` that `media.browse` returns (Rust `Path::parent`, `C:\` for `C:\Users`, none at a root) and Up goes there when there is one. Checked with `tsc --noEmit`; not run on Windows.

## Reset Workspace returns a saved workspace to how it was saved (0.8.2)

Refers to `ui/dock.ts` `resetWorkspace` · kind: fix · logged: v0.8.2 · 2026-11-10

- A workspace saved with Save Workspace As has no entry in `WORKSPACES`, so Reset applied Default and saved it under `layouts[name]`; `switchTo` prefers `layouts` over `custom`, so the saved arrangement never came back. `resetWorkspace` now reads `custom[name]` from local storage first, then the built-in layout, then Default. Checked with `tsc --noEmit`; not run in the window.

## An approval decided in another window closes quietly (0.8.2)

Refers to `app/app.ts` `App.approvals` · kind: fix · logged: v0.8.2 · 2026-11-10

- When the request shown in this window left the pending list (the person answered in another window), `approvals` closed the dialog while `this.approval` still named it, so the dialog's `onClose` ran `answer(false)`, sent `agents.decide` for a request already decided and showed the engine's "no pending approval N" error. `this.approval` is now cleared before the dialog closes, so `answer` returns at once. Checked with `tsc --noEmit`; not run with two windows.

## Shortcuts load when the command list arrives (0.8.2)

Refers to `app/ctx.ts` `Ctx.start`, `ui/keys.ts` `Keys` · kind: fix · logged: v0.8.2 · 2026-11-10

- `Keys` rebuilt its table on a 400 ms timer after `open`, not after `command.list` answered, so on a slow first connect the table held only Backspace and Cmd+I, Cmd+E, Enter and the rest did nothing for the session. `Ctx.start` now emits `specs` once `loadSpecs` has finished after each `open`, the same event a shortcut edit already raises, and `Keys` no longer keeps its timer. Checked with `tsc --noEmit`; not run against a slow engine.

## Cancel undoes what FFmpeg Command wrote (0.8.2)

Refers to `panels/export-settings.ts` `open`, `close`, actions `command` and `ok` · kind: fix · logged: v0.8.2 · 2026-11-10

- FFmpeg Command needs the edited settings on the output to plan the command (`encode.command` reads the queue), so it writes them with `queue.setSettings`; Cancel then only hid the window, against "OK writes it; Cancel drops it". The dialog now marks `written` when the button writes, and closing by Cancel, the close button or Escape puts back the settings it opened with (`info.settings`); OK clears the mark before closing. Checked with `tsc --noEmit`; not run in the window. The restore is one more undo step in History.

## Demo media is staged once, not copied again (0.8.2)

Refers to `ui/demos.ts` `stage`, `backend/app/routers/files.py` `upload` · kind: fix · logged: v0.8.2 · 2026-11-10

- A staged demo file whose size no longer matched (an interrupted upload, older demo media) was sent again on every open, and the upload route renamed it on collision (`demo-inspect-clouds_0001 1.jpg`, then ` 2`), so `imports` grew with each open and the renamed cloud frames stopped being a numbered sequence. `/api/fs/upload` takes `overwrite=true`, which writes over a file of the same name, and `stage` passes it, so the demo's own `demo-<id>-` names are replaced in place. Other uploads keep the rename. Checked with FastAPI's TestClient in a venv outside the repo: two plain uploads of one name give `name` and `name 1`, and two with `overwrite=true` both return `name`.

## The built-in save dialog keeps UNC paths (0.8.2)

Refers to `ui/file-dialog.ts` the Save button · kind: fix · logged: v0.8.2 · 2026-11-10

- Save joined the folder and name and then collapsed every run of slashes to one separator, which turned `\\server\share\out` into `\server\share\out`, a folder on the current drive. The name is now joined to the folder with one separator, added only when the folder does not already end with it, and nothing else is rewritten. Checked with `tsc --noEmit`; not run on Windows.

## The page holds the window key (unreleased, after 0.8.4)

Refers to `engine/window-key.ts`, `engine/client.ts` `LOCAL_HEADERS`, `api`, `windowTicket`, `Client.connect`, `panels/terminal.ts` `connect` · kind: fix · logged: unreleased · 2026-11-19

- The engine now refuses changes that do not carry `x-formencoder-window-key` (see `backend/HASHOUT_LOG.md`, "The window key"). `loadWindowKey` takes the key once when `engine/client.ts` loads: the global `__FORMENCODER_WINDOW_KEY` that the desktop shell sets (read, then deleted), else `POST /api/window/key` (development; kept in `sessionStorage` so a reload of the same tab keeps working when the engine answers 409 the second time). The key is written into `LOCAL_HEADERS`, so `api()` and the three raw `fetch` calls in `ext/extensions.ts` that spread `LOCAL_HEADERS` all send it; `api()` waits for it first.
- Sockets take a one-time ticket: `windowTicket()` asks `POST /api/window/ticket` before each live socket (re)connect and each terminal socket. `Client.connect` and the terminal panel's `connect` became async for that one await; nothing in the DOM changes.
- Other network calls in `src`: the demo file reads in `ui/demos.ts` are GETs of static files and need nothing.
- Checked against the Vite dev server (on a spare port, with the engine's CORS origins set to it) in headless Chrome: the page booted to "Engine ready", took the key (in `sessionStorage`, no global left), the engine counted 1 window, the live and terminal sockets opened with tickets (the terminal showed a prompt), `POST /api/fs/mkdir` from the page and `api('/api/agents/workspace')` answered 200, a command and `agents.approvals` over the live socket answered, and every non-GET request but the bootstrap carried the key. After a reload the bootstrap answered 409, the page reused the stored key and the engine again counted 1 window. Not run: the desktop shell (it cannot be built here).

## A reload tries the kept key before it asks again (unreleased, after 0.8.4)

Refers to `engine/window-key.ts` `loadWindowKey`, `keyWorks` · kind: fix · logged: unreleased · 2026-11-19

- In development `loadWindowKey` asked `POST /api/window/key` first and used `sessionStorage` only when that failed. The bootstrap answers once, so every reload after the first got 409 and the engine logged a second claim (`secondWindowClaim`) that no second window had made. It now tries the kept key first, checking it with `POST /api/window/ticket` (the cheapest route that needs the key), and asks the bootstrap only when the kept key is missing or no longer works, as after the engine restarted. The packaged global still comes first.
- Checked in headless Chrome against the engine from source and the Vite dev server on spare ports: a load and two reloads, each followed by a write from the page (`api('/api/fs/mkdir')`). Before: 3 bootstrap requests (200, 409, 409), `secondWindowClaim` true. After: 1 request (200), `secondWindowClaim` false, all three writes 200.

## A broken seal is told in the Agents panel (unreleased, after 0.8.4)

Refers to `panels/agents.ts` `AgentsPanel` `load`, `styles/base.css` `.fx-agents-seal` · kind: feat · logged: unreleased · 2026-11-19

- When the stored agent choice (the Allow Always list or full faith) was changed outside the app, the engine ignores the edit and reports `consent.sealBroken` in `/api/agents/status`; until now the page showed nothing. The Permissions section of the Agents panel, where the person sees and changes that choice, now has one sentence under the allowed line: "The saved agent permission was changed outside FormEncoder, so it is back to Ask."
- The sentence is always in the markup with `visibility: hidden`, so its space is reserved from the first paint and showing it moves nothing; `load` toggles only the class `is-shown` on that one node (`setClass`, which writes only on a change). It is read each time the panel is shown, and stays while the engine reports a broken seal: it goes when the person presses Forget all or makes a choice that is sealed again. The cost is one blank line in the section when nothing is wrong.
- The panel has no i18n table: every string in `src` is English literal, so there is nothing to add per language.
- Checked in headless Chrome against the engine from source with a stand-in keyring (a file-backed backend in a launcher script outside the repo) and the Vite dev server on spare ports: with the choice intact the node was hidden; after a hand edit of `agents.json` (an entry added, seal left as it was) the status reported `sealBroken` true, and with the Agents tab shown again the node was visible, in the warning colour, with the same box as when hidden and the three section boxes unchanged between shown and hidden. Between the intact and broken states the allowed line itself changes (the list is empty, so its default sentence shows), which moved the sections below it by 16 px; that is the existing behaviour of that line, not of the new node. Forget all hid the node again and the status went back to `sealBroken` false.

## AMOLED Black: the theme profile (unreleased, after 0.8.4)

Refers to `ui/themes.ts` `ThemeProfile`, `THEMES`, `applyTheme` · kind: feat · logged: unreleased · 2026-11-19

- A true-black theme for OLED screens, id `amoled`, label "AMOLED Black", ported from the family reference (FormTxt): `--bg-primary`, `--bg-secondary`, `--bg-node` and `--canvas-bg` are `#000000`, `--bg-tertiary` is `#141414` (inputs, menus and selected rows use it as their only fill), `--border-color` `#262626`, `--border-light` `#3a3a3a`, text `#ededed`, `#a6a6a6`, `#858585` (17.9, 8.6 and 5.7 to 1 on black), `--grid-color` `#262626`. The accent is formencoder's own. This app's token names match the formvis system, so no mapping was needed. That makes sixteen profiles; the older "fifteen" in this log and in the demo READMEs counted before it.
- `ThemeProfile` gains `oled?: boolean`; `applyTheme` sets `data-oled` on `html` for an oled profile and removes it for every other, touching the attribute only when it changes. CSS hangs its exceptions on `data-oled`, not on the id. The theme picker (`ui/prefs.ts`) builds its chips from `THEMES`, so it lists the profile with no new control.
- Not changed: `applyTheme` has never updated the inline `html` background the pre-paint script sets, so after a live switch `html` keeps the first theme's colour behind `body`; `body` covers the whole window, so nothing shows, and it is the same for every theme.

## AMOLED Black: the pre-paint script (unreleased, after 0.8.4)

Refers to `index.html` inline script `OLED`, `PROFILES` · kind: feat · logged: unreleased · 2026-11-19

- The inline script is a second copy of the profile table, so the `amoled` row is there too, with an `OLED = { 'amoled': 1 }` table that sets `data-oled` beside the variables before the first paint. A theme in one table and not the other would paint Studio Dark first and then switch. The script already sets the `html` background to the profile's `--bg-primary`, so no extra critical style was needed: the first frame of a cold load with `amoled` saved is black.

## AMOLED Black: the tokens and the surfaces that were not black (unreleased, after 0.8.4)

Refers to `styles/tokens.css` `:root[data-oled]`, `styles/base.css` `.cv-titlebar`, `.cv-scrim`, `styles/fe.css` `.fe-w-item`, `.fe-enc-row`, `.fe-f-app`, `.fe-fx`, `.fe-pub`, `.fe-demo-card`, `.fe-es-summary` · kind: feat · logged: unreleased · 2026-11-19

- `:root[data-oled]` sets `--bg-hover` to 10% white and `--border-soft` to 12% white (the usual 6% and 8% are too close to black to read) and `--line-0` to `--border-color`: `--line-0` is the colour of every pane outline and divider and is a mix of the background with black, which is black on a black theme, so the panes lost their edges. `--line-0` is used only for borders. `--surface-1` is not remapped globally: it is also the hover fill of rows and tabs, which would vanish.
- Found by measuring, in headless Chrome on the Default workspace with a source in the queue (every element over 12,000 px2 with a non-black fill or a background image) and with Export Settings open: the title bar (a gradient from `--surface-2` to `--surface-1`, `#090909` at the bottom), the Form Family app cards, the cards that the Queue (Watch rows), Encoding rows, Effects and Publish use (`--surface-1`), the Export Settings summary box (`#090909`, no border, so it keeps a 1px inset line in `--border-color`), and the modal scrim (a purple-black at 45%, which made the dimmed frame `#040306`). Each now has a `data-oled` rule using `--bg-primary` or black. The queue list, the Preset Browser, the Log, Media Info, the Export Settings preview and its dialog were already `#000000`.
- Left as they are by design: the `#141414` fields and menus, tab pills (`--surface-raised`), the selected row tint (accent at 10%), small thumbnails (`.fe-m-thumb`, `#090909`, 34 by 24 px) and the accent.
- Checked: headless Chrome 1440 by 900, 4x CPU throttle (`Emulation.setCPUThrottlingRate`), 150 ms and 1.6 Mbit/s network, cache off, engine from source and Vite dev server on spare ports. Cold load and hard reload with `amoled` saved, about 150 screenshots each, 5 sample points (inset 14 px from the corners, and the centre) on each of the window, title bar, status bar, the four dock areas, queue, preset browser and log or encoding pane: every sample is `#000000` until the app is revealed at about 9.5 s (8.5 s for one sample); after that the only non-black samples are content (logo, tab pill, text, an icon, one error toast that appeared at 8.5 s in the bottom right corner; its cause was not looked into). Live switch Studio Dark to AMOLED Black and back: 717 elements before and after, none added or removed (MutationObserver), none moved (bounding boxes), `data-oled` set and removed.
- Not checked: hover and press contrast in a screenshot, the Settings picker in a screenshot, a running encode's live preview, the desktop app, a real OLED screen.

## The Terminal panel is the family's shared dock, module 2.1.0 (unreleased, after 0.9.0)

- `src/dock/` is the family's module, 15 files copied byte for byte from FormVis at 8bbdf61b. Nothing in it is edited here, ever; `./formencoder agents sync` fails, naming the file, when a file differs from `MANIFEST.json`, is missing, is extra, or imports from outside the folder. This app never writes that manifest.
- `src/dock-adapter.ts` is the one place that knows both sides. It exports `TerminalPanel`, still the framework panel with id `terminal`, so the Window menu, the palette, the Agent button's menu, the `ui` tool's `panel: terminal` and saved workspaces keep working. The panel's element is a plain host (`.fe-dock-host`) with the module's root mounted in it once.
- Placement is the module's `hosted` mode: where the panel is, how big it is and whether it is shown stay the framework's (`ui/dock.ts`), per workspace, as before. The module keeps no layout of its own, writes nothing to `localStorage` and puts no `data-ft-dock*` attribute on `<html>`; its grip, side button and hide button are not shown. So there is no storage key to pick and none to move, and the pre-paint script reserves nothing for it: the whole app stays hidden until the layout is applied, which is the reservation here. The panel's `shown()` and `hidden()` call `dock.shown()` and `dock.hidden()`.
- No chord. The app had none for the terminal, and closing a panel makes the framework forget its group, so a chord that hides and shows would move the panel on every second press. `isDockChord` returns false; Ctrl+J in a shell is a line feed as before and Cmd+J does nothing. `passKey` is absent: the app received no key while the person typed in the old terminal, and receives none now.
- Tabs: shells (plain, no agent access), Claude Code, Codex and Cursor each as a tab of its own started by the engine (`POST /api/terminal/tabs`), and read-only tabs for terminals an outside agent opened (kind `agent` from `/api/terminal/sessions`; the live `terminals` event calls `dock.sync()`). No Chat: the engine has none, so `chat` is left out and the module shows no Chat button. The ask line stays and opens Claude Code with what was typed.
- The channel buys a ticket, then opens `WS /api/terminal/ws?session=..&typed=1`: text frames are output, binary frames are control. `hello` is passed on as an empty write so the module knows the engine answered; `restart` clears the screen; `exit` strikes the tab through.
- The permission question is the module's dialog (`<dialog>`, top layer, so it is above the app's own dialogs without a z-index). It is created with the panel at start, so it works in workspaces that never show the terminal; the terminal emulator is still loaded only when the panel is first shown. Offers are what the engine lists, cut to the module's three: Deny, Allow once, Always allow that agent. The engine's fourth answer, "until the engine stops", has no button now. Escape refuses, as closing the old dialog did. `storedChoice` reports `blocked` when the engine was started with `FORMENCODER_AGENTS=deny`, else `ask`, and the broken-seal flag; it cannot be set from the window. "Outside agents" in the dock's menu opens the Agents panel.
- `--z-overlay` did not exist in this app; `styles/dock-tokens.css` sets it to `--z-modal` for the guide, beside the `--dock-*` map (head 34px, terminal 12.5px at line height 1.15, as the old panel).
- `ui/keys.ts` names the module's three roots where it named `.fx-term-host, .xterm`. `ui/dock.ts` `applyLayout` hid every panel of an old group even after the panel had been moved into a new group of an earlier area, so going from Default to Agent left the Terminal tab selected over an empty panel; it now hides only panels still inside the group being removed.
- Removed, `panels/terminal.ts` (163 lines), the one private shell with three buttons that typed a program's name into it: `const ws = new WebSocket(wsUrl(\`/api/terminal/ws?cols=${t.cols}&rows=${t.rows}&ticket=${encodeURIComponent(ticket)}${launch ? \`&launch=${launch}\` : ''}\`));`, `if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(\`\u0000${JSON.stringify({ launch: agent })}\`);`, and its hint "Agents started here are trusted and already know formencoder: CLAUDE.md, AGENTS.md, the formencoder MCP server and the formencoder-harness skill are in this folder."
- Removed from `app/app.ts`, `askConsent`: `const d = new Dialog('Allow an agent to change the queue?', 460);` with `d.button('Don’t Allow', 'ghost', () => answer(false, 'none')); d.button('Allow Always', '', () => answer(true, 'always')); d.button('Allow', 'primary', () => answer(true, 'session'));`, and `this.consent?.close()`, which answered a waiting question Don't Allow whenever a second one arrived.
- Removed from `styles/base.css`: the ten rules `.fx-term`, `.fx-term-bar`, `.fx-term-title`, `.fx-agent-btn` (three), `.fx-term-cwd`, `.fx-term-host` (two), `.fx-term-hint`.
- Lost with the old panel, for want of a place in the module: the working folder shown in the bar (it is the tab's tooltip now), the hint line under the terminal, and the automation ids `terminal.launch.claude|codex|cursor` and `consent`. `terminal.screen` is kept, on the module's stage.
- Checked in headless Chrome at 1440 by 900 against the Vite dev server and the engine from source with stand-in `claude`, `codex` and `cursor-agent`: captures before and after (panel closed: 0 differing pixels; Default workspace: 25,336, all inside the panel's own box), a shell command and its output, a second shell, Claude Code from the button and from the ask line with the text as its argument, Codex from its button, restart of an ended tab, tabs and their output back after a reload, the same terminal element and output after a move to the Agent workspace and back, theme colours changed in place, no key from the terminal, the ask line or a tab reaching the app, and the question's answers through `/mcp`. Cold loads under 4x CPU and a slow network with the panel at the bottom and at the right: one box in every frame after the reveal. Not checked: the real programs, the desktop app, macOS.

## The shared dock is module 2.2.0, and Antigravity is the fourth agent tab (unreleased, after 0.9.0)

Refers to `src/dock/` (16 entries, copied from FormVis ddc893ae, never edited here), `src/dock-adapter.ts` `Agy`, `Kind`, `Program`, `KINDS`, `PROGRAMS`, `NOTES`, `record`, `program`, `adapterFor`, `TerminalPanel.dock`, `TerminalPanel.launch`; `src/app/app.ts` (the Agent button's menu); `src/panels/agents.ts` (the set-up row) · kind: feat · logged: unreleased · 2026-11-19

- Why: the family offers Google's Antigravity (`agy`) beside Claude Code, Codex and Cursor. Module 2.2.0 takes its agent kinds from the adapter, so the fourth tab is a matter of listing it.
- The adapter is `DockAdapter<'antigravity'>`: `tabs().builtin` lists `antigravity`, `agentStatus()` returns the engine's `antigravity` answer, and when the program is missing or does not start the engine's own sentence is given as the row's `note`. `terminal.open('antigravity', ...)` goes to the same tab route as the other kinds.
- The Agent button's menu gained Start Antigravity; the Agents panel's set-up row gained Set up Antigravity, which posts `client: antigravity` to the same install route. The row wraps as before; nothing else in the panel moved.
- Kept as it was: `keyHeaders`, the automation id on the stage, the hosted placement. The steps the 2.2.0 notes call optional (part names, a status line) were not taken.
- Known differences in the DOM that come with the module, not seen in a window here: every control carries `data-dock-part`, agent tabs carry `is-program`.
- Checked: `tsc --noEmit` with the app's flags clean; `vite build` into a scratch folder completed. Not looked at in a browser in this change: the fourth button, its menu row and the tab were not seen in a window. The engine side was run with a stand-in `agy` (see `backend/HASHOUT_LOG.md`).
- Words, with the texts that name the supported programs: the Agents panel's policy line in `src/panels/agents.ts` says Claude Code, Codex, Cursor and Antigravity tabs are trusted. The README's picture of the Agents panel still shows three set-up buttons, so its description was left as it is.

## The shell's Windows side: the engine in a job, a start failure that says why, a limit on the wait (unreleased, after 0.11.0)

Refers to `src-tauri/src/main.rs` (`EngineStep`, `start_limit`, `kill_backend`, `engine_failed`, the setup closure), `src-tauri/src/engine_start.rs`, `src-tauri/src/win_job.rs`, `src-tauri/Cargo.toml`, `src-tauri/Cargo.lock` · kind: feature · logged: unreleased · 2026-11-20

- Why: 0.11.0 shipped the engine side of the Windows work only. A Windows engine outlived an app that was ended from the Task Manager, a failed start said one fixed sentence, and the wait for the engine's address had no limit.
- The way taken is FormVis's: the engine is still started through tauri-plugin-shell's sidecar, so the job takes the process by its id. `win_job.rs` (Windows only) makes one job object with kill-on-close, `hold_pid` opens the engine's process with `PROCESS_SET_QUOTA | PROCESS_TERMINATE` and assigns it, and `end` ends the job before the child is killed. When the app ends any way at all the job's last handle closes and Windows ends the engine. If the job cannot be made or the assign fails, the start goes on as before.
- The shell gives the engine its own process id in `FORMENCODER_PARENT_PID`, the name `app/core/startup.py` already watches (`engine_start::SHELL_ENV`).
- The engine's events go through one channel with the timers: 90 seconds for the address (`ADDRESS_WAIT`, the owner's D1), then 10 seconds for the window key (the grace the old loop had), and one second after the engine ends for its last lines to arrive. `Tail` keeps the last 12 lines, at most 300 characters each, drops control characters and every line that carries the window key.
- A failed start shows one error dialog titled FormEncoder: the sentence for what went wrong (program missing, could not be started, stopped with its code, the busy code 2 with the old advice to use the open window, a wait that ran out with its length, the window that could not be built), the engine's last lines or "The engine wrote nothing before that.", and the log's full path. The path is worked out the way `app/core/config.py` and `app/core/runtime.py` do it: `FORMENCODER_DATA_DIR` (a leading `~` is the home folder), else `Formencoder` in the home folder (`USERPROFILE` on Windows, as Python's `Path.home()` reads it), then `logs/formencoder-engine.log`. The splash closes after the dialog, so a window is open until then.
- `windows-sys` 0.61.2, the version 28 packages in the lock already use, is the only new crate; the one line in the shell's own entry of `Cargo.lock` was put in by hand and matched byte for byte by `cargo update --workspace --offline` on the old lock in a scratch copy.
- Checked: the two new files in the scratch crate, `cargo check --target x86_64-pc-windows-msvc` clean, `cargo test` 5 passed (the sentences, the tail, the log path, the home folder). Not run: the shell itself was not compiled (no webview packages here), nothing on Windows or macOS.

## The shared dock is module 2.2.1 (unreleased, after 0.11.0)

Refers to `frontend/src/dock/` (every file, from FormVis commit 23b018892caa30eae5654a2f98611bd81f0f77ad) · kind: change · logged: unreleased · 2026-11-20

- Why: the panel's guide spoke of Claude Code only. In 2.2.1 the two guide sentences (`tourInstalledBody`, `tourReadyBody` in `strings.ts`) add that Codex, Cursor and Antigravity each get a button of their own when they are on this computer. `CONTRACT.md` and `MANIFEST.json` change with them; the other files are byte for byte as in 2.2.0.
- Copied unchanged with `git show [commit]:frontend/src/dock/[file]`, each of the 16 files. FormEncoder carries no translations of the panel's sentences and pins no module version of its own, so nothing else changed.
- Checked: `dock_problems()` of `setup/agents.py` finds nothing, `./formencoder agents sync --check` in step, `test_dock_module.py` 10 passed. The guide was not looked at in a window.

## Every FormVis token name resolves in FormEncoder (unreleased, after 0.12.0)

Refers to `frontend/src/styles/tokens.css` · kind: change · logged: unreleased · 2026-11-20

- Why: the family's design alignment. FormVis's token names are the family's names; a stylesheet or a shared module written against them now finds every one here.
- Added with FormVis Studio Dark's values (FormVis `origin/main`, `frontend/src/styles/tokens.css`): the node and canvas names (`--node-shadow`, `--grid-size`, `--node-opacity`, `--connection-width`, `--canvas-bg-image`), the 13 `--handle-*` colours, `--ease-glass`, `--text-on-cta`, `--success-fill` and its hover, `--brand-orange`, 14 z names (`--z-under`, `--z-local-2/4/5`, `--z-rail`, `--z-taskbar`, `--z-settings`, `--z-portal`, `--z-home`, `--z-home-modal`, `--z-home-preview`, `--z-account-panel`, `--z-overlay-modal`, `--z-debug`) and 15 `--cv-*` layout and canvas names. 52 names in all.
- Not added: `--z-overlay`, which `dock-tokens.css` already defines as `var(--z-modal)`; the z values stay FormEncoder's.
- One value takes FormVis's: in `:root[data-oled]` (AMOLED Black), `--surface-1` is `var(--bg-primary)`, as in FormVis, where it was a mix of the background and the third background. Surfaces follow FormVis; this is the only shared name whose value differed apart from the accent.
- Kept: the accent `#f2545b` and its dim form, the base font size, every z value. `--info` has no FormVis counterpart and stays; the `--fx-*` names in `base.css` are layout variables of the dock grid, not tokens. No rule, literal or layout changed.
- Checked on the three demos built from this file, 1440x900, Studio Dark, Light and AMOLED Black: the token dump on `:root` goes from 105 set names to 157 with no value changed except `--surface-1` in AMOLED; Studio Dark and Light identical pixel for pixel on the Queue and Broadcast demos (the Inspect demo differs between two runs of the same build, so its pairs are not a measure); AMOLED shows the darker panels in Broadcast and Inspect.

## About formencoder shows the third-party notices (unreleased)

Refers to `ui/notices.ts` (new) `thirdPartyNotices`, `app/app.ts` `about`, `styles/base.css` `.fx-notices`, `.fx-notices-text` · kind: feat · logged: unreleased · 2026-11-29

- Help > About formencoder gains a closed Third-party notices section under the licence lines. Opened, it fetches `/api/notices` once (the text is about 1.4 MB, so not with the dialog) into a fixed 280 px box that scrolls inside itself, so the dialog does not move when the text arrives. A failed fetch says where the same text is and tries again on the next opening.
- The FFmpeg line now says NOTICE.md lists the components and the full licence texts follow.
- Checked: `npm run build` (tsc and Vite). Not opened in a desktop window.

## Bar menus open under the bar (0.14.0)

Refers to `ui/popup.ts` `menuCap`, `PopupMenu.floor`, `PopupMenu.openUnder` (new), `PopupMenu.openBeside`; `ui/menubar.ts` `MenuBar.show` · kind: fix · logged: v0.14.0 · 2026-11-30

- Why: FORM-MENU-OVERLAP-FIX 1.2.0, rules 1 to 3. `MenuBar.show` opened its menus with `openAt`, the right-click routine. A menu taller than the room under the bar was flipped above its point and clamped to 4 px from the window top, over the bar; the stylesheet's `calc(100vh - 8px)` cap was taller than that room. `openBeside` clamped submenus the same way.
- `openUnder(x, y)` keeps the top at `y` (the button's bottom plus 4) and sets an inline `max-height` of `menuCap(y)` (75% of the window, and never past its bottom less 4 px) while the card is still `visibility: hidden`, so it never paints at another size or place. It remembers `y` as the menu's `floor`. `openBeside` reads the root menu's floor, takes the same cap before measuring and never goes above the floor; with no floor it keeps the 4 px clamp.
- Removed, `MenuBar.show` and `openBeside`:

```ts
m.menu.openAt(r.left, r.bottom + 4);
```

```ts
const y = Math.max(4, Math.min(row.top - 4, window.innerHeight - h - 4));
```

## The more-below hint (0.14.0)

Refers to `ui/popup.ts` `PopupMenu` constructor, `setItems`, `openAt`, `openUnder`, `openBeside`, `showMore` (new), `key`; `styles/base.css` `.cv-menu`, `.cv-menu-list`, `.cv-menu-more` · kind: feat · logged: v0.14.0 · 2026-11-30

- Why: FORM-MENU-OVERLAP-FIX 1.2.0, rule 8. This app hides every scrollbar (`styles/scrollbars.css`), so a capped menu gave no sign that rows remained below.
- The card no longer scrolls: it holds `.cv-menu-list`, which does, and the pill `.cv-menu-more`. The mask goes on the list so the rows fade into the card's own glass; a mask on the card would fade its glass, border and shadow too, and a gradient over the rows would show as a band. `max-height` stays on the card. Nothing outside `popup.ts` reads the card's children or `scrollTop` (`ui/keys.ts` only asks whether a `.cv-menu` is shown).
- `showMore(true)` runs while the card is still hidden, with `no-fade` set for one style read, so the hint is in place on the first painted frame and never fades in on opening. The list's `scroll` calls `showMore()`, so the transition that runs is the one of the state being entered: 160 ms out at the last row, 490 ms back in. `--menu-more` is a registered `@property` so the mask can animate; reduced motion drops both transitions.
- `scroll-padding-block-end` on the list while the hint shows keeps a row focused with the arrow keys out of the fade. End and Home now focus the last and first row: the card used to be the scroller, so End scrolled it while it had focus, and the list is not an ancestor of the card's focus.
- Removed from `styles/base.css` `.cv-menu` (the cap is inline now, with `max-height: 75vh` left as the fallback; scrolling moved to the list):

```css
max-height: calc(100vh - 8px); overflow-y: auto; overscroll-behavior: contain;
```

## Right-click and other point menus keep under the bar (0.14.0)

Refers to `ui/popup.ts` `barFloor` (new), `PopupMenu.openAt`, the window `resize` listener · kind: fix · logged: v0.14.0 · 2026-11-30

- Why: FORM-MENU-OVERLAP-FIX 1.2.0, rule 5 and section 3b. `openAt` clamped to 4 px from the window top with only the stylesheet's cap, so a long right-click menu could cover the menu bar and the title.
- Every menu opened at a point goes through `openAt`, through `contextMenu()`: the Queue's item and output menus, the Media Browser and Preset Browser menus, the panel menus of the dock, the Agent button, the Export Settings, Watch, Family and Extensions pickers, and the three demos' bar and right-click menus. None has code of its own to change.
- `openAt` now takes `barFloor()` (the bottom of `.cv-menubar` plus 4, or 4 when the bar is hidden for the macOS system menus) as the menu's floor, sets the inline `menuCap(floor)` while the card is hidden, keeps the pointer-corner placement and its flips, never goes above the floor, and runs `showMore(true)`. Submenus take the same floor and cap through `openBeside`.
- Open menus close when the window is resized, so a cap is never left at an old window height; no rows are rebuilt.
- Removed, `openAt`:

```ts
const top = Math.max(4, Math.min(fitsBelow ? y : y - h, window.innerHeight - h - 4));
```

## The window claims its key with the launcher's code and gets the read cookie (unreleased)

Refers to `src/engine/window-key.ts` `claimCode`, `claimKey`, `windowCookie`, `loadWindowKey`; `src/dock-adapter.ts` `consentAlwaysAll`

- `loadWindowKey`: the key the desktop shell gave, else the kept key if it still works, else a claim with `#claim=<code>` from the address (kept in sessionStorage, removed from the address bar with `history.replaceState`). It no longer falls back to a remembered key that failed. Then `POST /api/window/cookie`, so `<img>` thumbnails and previews load once GETs are guarded.
- The consent dialog's Always button reads "Always allow this tool, for any outside agent, until formencoder restarts" through the adapter's string override; the shared dock module is not edited.

## Signed URLs replace the read cookie (unreleased)

Refers to `src/engine/signed-url.ts` (new: `sha256`, `hmacSha256`, `signedUrl`); `src/engine/window-key.ts` `loadSigningKey`, `signingKey`, `forgetClaim`, `claimKey`, `loadWindowKey`; `src/ui/dom.ts` `swapMedia`; `src/panels/media.ts` thumbnail probe

- Why: a cookie on localhost goes to every port whatever its name, and a local process can replay it with forged headers. Page elements now load URLs the window signs.
- After it has its key, the window fetches the engine's per-boot signing key (`POST /api/window/signing-key`, window key required) and keeps it in memory. `signedUrl` appends `fex=<expiry>&fes=<signature>`: base64url HMAC-SHA-256 over the expiry, the decoded path and the sorted query, with expiries on 15 minute steps so a URL stays the same within a step. SHA-256 and HMAC are written out because WebCrypto is async; a backend test runs this file under node and checks the engine accepts its signature.
- `swapMedia` signs every URL it loads (file thumbnails in Info, encode previews), and the media thumbnail probe signs its URL. formencoder has no EventSource or download link to sign.
- The claim code is removed from sessionStorage once the engine answers the claim, whatever the answer; a network error keeps it for a retry.

## The shared dock is module 2.3.0 (0.15.0)

Refers to `frontend/src/dock/` (every file, from the family's 2.3.0 folder), `setup/agents.py` `DOCK`, `agents/manifest.json`, `backend/tests/test_dock_module.py` · kind: feat · logged: 0.15.0 · 2026-12-11

- Why: the FormAI suite release. 2.3.0 lists Grok after Antigravity (`agents.ts`, its picture in `icons.ts`), gives an adapter that has `install(kind, {cols, rows})` an Install button in each missing program's More agents row and in Claude Code's not-installed note, opens the newly installed program when its install tab ends, and opens Claude Code first when the dock opens with no tab. New sentences: `grok`, `install`, `installing`, `installed`; changed: `programMissing`, `notInstalled`, `tourInstalledBody`, `tourReadyBody`.
- Copied unchanged, `CONTRACT.md` and `MANIFEST.json` included. FormEncoder carries no translations of the panel's sentences and pins no module version of its own; `DOCK` in `setup/agents.py` (and so the agent manifest) lists `grok` as a tab.
- The adapter is unchanged in this step, so the dock behaves as 2.2.1 apart from the first tab; Grok and Install come with the adapter in the next entries.

## Grok in the dock adapter (0.15.0)

Refers to `src/dock-adapter.ts` `Agy`, `KINDS`, `PROGRAMS`, `NOTES`, `tabs`; `src/app/app.ts` agent menu; `src/panels/agents.ts` · kind: feat · logged: 0.15.0 · 2026-12-11

- The adapter's further kinds are `antigravity | grok`: `grok` is in `tabs().builtin`, in the kinds a tab record may carry and in `agentStatus()`. The title bar's agent menu gets Start Grok; the Agents panel and the consent notes name five programs. The Agents panel's Set up buttons stay four, as `./formencoder agents install` does.

## Install buttons and Install commands (0.15.0)

Refers to `src/dock-adapter.ts` `install`, `TerminalPanel.install`; `src/app/app.ts` `INSTALLS`, palette entries, the agent menu's Install submenu · kind: feat · logged: 0.15.0 · 2026-12-11

- The adapter's `install(kind, {cols, rows})` posts to `/api/terminal/install` and returns the tab record, so the dock shows Install buttons in the More agents rows and in Claude Code's not-installed note, and opens the program when its install tab ends.
- The command palette has Install Claude Code, Codex, Cursor, Antigravity and Grok (path Agents), and the title bar's Agent menu an Install submenu with the same five; each shows the Terminal panel and calls the dock's `install`, which runs one install at a time.

## The applications menu notice and switch (0.15.0)

Refers to `src/ui/desktop-entry.ts` (new: `announceEntry`, `entryKnown`, `setEntry`), `src/ui/toast.ts` `toast` (an optional action), `src/styles/base.css` `.cv-toast.has-action`, `.cv-toast-act`; `src/ui/prefs.ts` `menuEntry`, `open`; `src/app/app.ts` `reveal` · kind: feat · logged: 0.15.0 · 2026-12-11

- When the window is revealed in the desktop app it asks `desktop_entry_status`; only when the shell just added the entry it shows one toast, "FormEncoder was added to your applications menu. You can remove it now or turn this off at any time in Preferences.", with a Remove button (`desktop_entry_set(false)`). A toast with an action stays 12 s; its text and button sit in one flex row, nothing else moves.
- Preferences, General, ends with "Add to the applications menu (AppImage)". The row is built hidden and shown only when the shell says it runs from an AppImage, so no other row moves when it appears.

## 26 themes, FORM-DARK for new people, readable text on the accent (0.15.0)

Refers to `src/ui/themes.ts` `THEMES`, `DEFAULT_THEME`, `accentInk`, `applyTheme`; `index.html` (the pre-paint profiles); `src/styles/tokens.css` `--text-on-accent` · kind: feat · logged: 0.15.0 · 2026-12-11

- Why: the family's theme set. FormEncoder had the 16 themes of FormDeck's set and none of its own, so it takes FORM-DARK (first) and the nine new family themes: Paper, Mist, Sage and Blossom (light), Graphite, Dusk, Fjord, Aurora and Cocoa. 26 in all, six of them light.
- AMOLED Black takes the family's values: every background and panel `#000000`, the raised surface `#0d0d0d`, darker borders.
- New people start on FORM-DARK with FormEncoder's accent `#f2545b` (already the default accent, the app's hue in the family list). A saved theme and accent stay exactly as saved; the storage key and `APPEARANCE` are unchanged, so nobody's choice is reset. The pre-paint script in `index.html` holds the same 26 profiles and default, so the first paint matches.
- Text drawn on the accent: `applyTheme` sets `--accent-contrast` to black or white by contrast (`accentInk`, the family's function), and `--text-on-accent`, which the primary buttons and the Encode button use, now reads it. `--accent-ink` keeps its existing meaning here (accent-tinted text), so the family's readable-text variable is named `--accent-contrast`, as the family notes say.

## The interface size engine (0.15.0)

Refers to `src/ui/ui-scale.ts` (new, the family's file), `src/main.ts` · kind: feat · logged: 0.15.0 · 2026-12-11

- `main.ts` calls `bootScale()` before the app starts: in a browser tab it applies the saved size (`formai.uiScale` in localStorage) as CSS zoom on the root before the first paint; in the desktop app the shell has already zoomed the page and `syncScale()` copies the shell's value into localStorage. FormEncoder had no zoom or interface-size setting of its own, so nothing is carried over.

## Interface size in Preferences, the Window menu, the palette and the keys (0.15.0)

Refers to `src/ui/prefs.ts` `interfaceSize`; `src/styles/fe.css` `.fe-scale`; `src/ui/keys.ts` `taken`, `down`; `src/app/app.ts` Window menu, palette entries · kind: feat · logged: 0.15.0 · 2026-12-11

- Preferences, Appearance has "Interface size": a menu of 75, 90, 100, 110, 125 and 150% and Custom, and beside it a percent field (50 to 200, steps of 5) that is always there, so choosing Custom moves nothing. Both follow every change made elsewhere.
- The Window menu ends with Zoom In, Zoom Out and Actual Size, and the command palette has the same three.
- Keys: Cmd or Ctrl with `=` (or `+`) and `0` change the size through `scaleChord`, only when no command holds that chord. Cmd or Ctrl with `-` is already Stop Current Item (`queue.stopCurrent`), so it keeps that and Zoom Out is a menu and palette item without a key; a person who rebinds a command onto `=` or `0` gets the command, and the menu then shows no key for the zoom.

## Providers and the Assistant (0.17.0)

- `engine/providers.ts` holds the one provider view; Preferences, Providers (`ui/providers-prefs.ts`) and the Assistant panel (`panels/assistant.ts`) both paint from it and reload it on the engine's `providers` and `assistant` events, so a change in one shows in the other without a rebuild.
- The Assistant panel is a dock panel like the others (Window, Assistant; the Agent button's menu). It sends the engine the window's own commands (show a panel, switch workspace, zoom) and runs the ones the model asks for itself. formencoder has no translation layer; every new string is English, the only language it ships.

## The titlebar and the macOS menu bar (0.17.0)

- `index.html`'s second boot script reads `window.__FORMENCODER_TITLEBAR` (set by the shell before any page script) and puts `tb-own`, `tb-desktop` or `tb-mac` on the root, plus `has-native-menus` on macOS, before the first paint. The window buttons are in the header's markup from the start and shown only under `tb-own`, so nothing moves when the window reveals. The drag region is the header's own surface (`data-tauri-drag-region` on the header, the brand and the title), double-click maximises through Tauri's own handler, and eight edge strips call `startResizeDragging`.
- `ui/native-menu.ts` builds the macOS menu bar from `MenuBar.itemsFor`, the same rows and extras the in-window bar shows, plus the standard app and Edit items; it rebuilds only when the shape of the menus changed. If it fails, no menu bar is drawn in the window anyway; the palette (Cmd+K) reaches every command.
- The Linux setting lives in the shell (`titlebar.json`), read before the window is built; flipping it in Preferences, General calls `titlebar_set`, which redecorates the open window and switches the root class.

## Android (0.17.0)

- The boot script also reads `window.__FORM_PLATFORM__` and sets `data-platform="android"` and `data-form` (`desktop`, `tablet`, `phone`) before the first paint; `ui/android.ts` follows later changes through the shell's `form-platform` event. `styles/android.css` holds every Android rule: the menu row scrolls sideways and never collapses, tablets and phones get 40px targets, phones get a two-row header and one column of panels with the queue first.
- On Android the Terminal panel shows one own tab, Termux agents (`ui/termux.ts`), instead of shells and programs; Add Source uses the device's picker and uploads into the engine's imports folder; an output's menu gains Save a Copy to This Device and Share through the `FormencoderAndroid` bridge.

## Menus, Preferences, the dock tour and the gear as the family has them (0.18.0)

- `ui/popup.ts` has one key handler for every menu: arrows, Home, End, letters, Enter, Tab, Esc, and Right and Left for a submenu. The tick column is always kept, so labels line up. Focus goes back to where it was. `ui/menubar-keys.ts` takes a lone Alt or F10 to the menu bar and Alt with a letter to a menu, except where one of formencoder's own shortcuts has the key or a terminal has focus.
- `ui/select-list.ts` draws the list of a native select, because the web view on Linux and Windows draws it in the system's colours. It reads the select's own options and answers through `input` and `change`, so no panel changed. Android keeps its own picker.
- `ui/prefs-shell.ts` and `styles/settings.css`: Preferences is the family's two cards with the wire between them. The pages scroll as one, the rail follows, the window moves by its title and keeps its place (`formencoder.dialogSpots`). The fields and what they write are the same.
- `dock-tour.ts`: the shared dock is hash-locked and only remembers its tour in its own layout, so the adapter asks this file first and it watches the tour's element. Seen is saved the moment the tour is finished, skipped, or the panel closes while it runs. Preferences, Agents shows it again.
- `ui/icons.ts` has the family's gear. Not changed: the 26 themes and the splash were already right, and formencoder has no Home in this pass.
- New interface strings are English.

## Right-click never opens the browser's menu (0.18.1)

Refers to `src/ui/browser-menu.ts` (new, the family's file), `src/main.ts`, `public/splash.html`, `src-tauri/src/browser_menu.rs` (new, the family's file), `src-tauri/src/main.rs` · kind: fix · logged: 0.18.1 · 2026-12-23

- Why: the window is a web page, so a right-click where formencoder has no menu of its own opened the browser's (Back, Refresh, Save as, Print). `hideBrowserMenu()` is one listener on `document` in the bubble phase, so the Queue, Media Browser and Preset Browser menus run first and are unchanged. The splash has no module script, so it carries one line of its own.
- The browser's menu stays only where text is typed. `closest("input")` alone would also keep it on sliders, checkboxes and colour swatches, so the module names the input types that are not typed in.
- The terminal keeps it: xterm moves its text box under the pointer on a right-click, so the menu there is Cut, Copy, Paste.
- Android is skipped: a long press there selects text, and no browser menu exists.
- An extension's panel is a sandboxed frame with an opaque origin (`ext/host-bridge.ts`), which the page cannot reach. The desktop shell adds the same rule to every frame of the main window through `initialization_script_for_all_frames`. It writes nothing into the extension's files, the sandbox stays as it is, and a right-click menu of the extension's own still opens. In a browser from source there is no shell, so an extension's panel keeps the browser's menu there.

## Every export leaves through Android's sheets (0.19.0)

Refers to `src/ui/android.ts`, `src/panels/queue.ts`, `src/panels/media.ts`, `src/app/ctx.ts`, `src/ui/forms.ts`, `src/ui/fields.ts`, `src/ui/file-dialog.ts`, `src/ui/prefs.ts`, `src/ext/extensions.ts`, `src/styles/android.css` · kind: fix · logged: 0.19.0 · 2026-12-25

- An output with several files (an image sequence, a sidecar, a sound file) could not be saved, and Save Queue, Export Preset and an extension's save opened a file browser on the app's private storage. `saveOutputs`, `saveFiles`, `stage` and `saveStaged` are the only ways out now, all through `deliver`: one file by `save`, several by `saveFolder`.
- No notice before the shell answered. It uses the name the shell gives, because the person can change it in the sheet, and a cancel says nothing.
- Save stands on each finished row, in the queue's bar and in the Media Browser. The Media Browser matters after a restart, when the queue no longer knows which outputs were done.
- Private paths are neither shown nor asked for (`shownPath`). Settings that name a folder of a computer are left out on Android.
- `.ts` is given as octet-stream, so Android should not add an ending; not seen on a device.

## The live link is checked, not trusted (0.19.0)

Refers to `src/engine/client.ts`, `src/panels/presets.ts`, `src/panels/log.ts`, `src/panels/agents.ts`, `src/dock-adapter.ts`, `src/app/ctx.ts` · kind: fix · logged: 0.19.0 · 2026-12-25

- After a pause, or on a network that drops quietly, the socket stayed open and dead: changes did not show and the person's own commands were lost. The window asks every 20 s while visible, on return (`form-resume`, focus, online, page show) and with each command; no message of any kind for 3 s replaces the link.
- Commands without an answer are kept and sent again. They are not sent to an engine that was started anew, because its queue is another one. "Reconnecting" does not flash for a replaced silent link.
- It runs on every system, not only on Android.
- A person's own change on a dead link needs about 3 s, because the command itself travels over that link.

## The keyboard, fingers and small screens on Android (0.19.0)

Refers to `src/ui/typing.ts` (new), `src/ui/popup.ts`, `src/ui/menubar.ts`, `src/ui/palette.ts`, `src/ui/dock.ts`, `src/ui/prefs-shell.ts`, `src/panels/export-settings.ts`, `src/styles/android.css` · kind: fix · logged: 0.19.0 · 2026-12-25

- The keyboard only changes the page's height, and every resize closed the menus. `onWindowResize` tells the two apart by the width. The dock group being typed in takes the low window (`is-typing`) and the field is scrolled into view after two frames.
- A finger takes the nearest crop handle within 22 px; a mouse keeps its reach. Menus answer a finger on the tap, not on the press, so scrolling them runs nothing.
- Containers of 560 px or less show fewer columns, so the row's Save stays on a phone's screen. An upright tablet puts the queue on top and the side panels under it.
- The title bar on a tablet up to 1400 px wide has no progress bar: at 1280 it pushed Window and Help out of the menu row while encoding. The percentage stands in the text beside it.
