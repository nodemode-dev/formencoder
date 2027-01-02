# native · HASHOUT_LOG (the fencoder crates)

Living context for formencoder's encoding engine. The code carries almost no comments; the reasoning lives here.

## What it is

formencoder's engine is written in Rust as the Cargo workspace `native/` and loaded by the engine service as the `fe_core` Python extension (PyO3, abi3 for Python 3.10 and later). It owns the queue, the export settings model, the presets, the FFmpeg graph builder, the parallel runner, watch folders, logs and every command the interface and the agents call. Python around it does only what needs the network or the web stack: HTTP and the live socket, MCP, the family bridge (formcut, formvfx, formwav, formvis) and publish destinations.

## Crate map (since 0.2.1)

Seven crates, each depending only on the ones above it in this list:

| Crate | Modules | Role |
| --- | --- | --- |
| `fencoder-core` | util, paths, prefs, logs, text (and `assets/fonts`), metadata, vr, plugins, colour | foundations every other crate reads |
| `fencoder-io` | ffmpeg, tools, openh264, encoders, formats, captions, credentials, raw, transcribe, wrap | FFmpeg and the separate delivery programs, what this machine can encode, the 40 formats, packaging |
| `fencoder-plan` | settings, pipeline, presets, sidecars | export settings, presets and the FFmpeg graph planner |
| `fencoder-run` | runner | parallel encode jobs |
| `fencoder-engine` | engine | the queue document, undo, autosave, watch folders, events |
| `fencoder-commands` | commands, execute, preview | the registry and its handlers, `Execute` (execute and batch), previews |
| `fencoder-py` | py | the PyO3 module, built by maturin as `fe_core` |

Why it is shaped this way:

- Each crate's `lib.rs` re-exports the modules of the crates below it, so `crate::paths` resolves the same in every crate. Files moved between crates with `git mv` and kept their imports; a new module uses the same `crate::` paths.
- `settings` and `pipeline` call each other (settings asks the planner for geometry and fixed rasters, the planner reads settings helpers), so they share `fencoder-plan` rather than being split by a trait nobody else needs.
- `engine` and `commands` called each other through `Engine::execute`. `execute`, `batch` and `resolve_refs` now live in `fencoder-commands/src/execute.rs` as the `Execute` trait implemented for `Engine`; the engine crate no longer knows the registry exists. Anything calling `e.execute(...)` imports `crate::execute::Execute`.
- Since 0.2.2 the handlers sit in `fencoder-commands/src/commands/[namespace]_cmds.rs`, child modules of `commands`, as formvfx keeps `engine/cmd/[namespace].rs`. The `_cmds` suffix (formsculpt's naming) keeps a child from shadowing a crate module with the same name (`prefs_cmds` beside `crate::prefs`). Each file opens with `use super::*;`, which brings the parent's imports, helpers (`s`, `bv`, `path_list`) and the other children's handlers; handlers are `pub(super)` so the table in `commands.rs` and the sibling files can reach them. `source_of`, `RESERVED_KEYS` and `normalize_combo` stay public through `pub use` in `commands.rs`.
- The registry rows carry `mcpName` (dotted id to snake case), `category` (the namespace) and MCP `annotations` (`readOnlyHint` from `query`, `destructiveHint` from `DESTRUCTIVE`, `idempotentHint` for queries and set commands, `openWorldHint` for family, publish and `plugin.run`). Add a command that deletes, overwrites or resets something to `DESTRUCTIVE` in the same change, since approvals will be driven from it.
- The Python distribution is still named `fe-core` in `pyproject.toml`: renaming it would leave an old `fe-core` install beside a new one in an existing venv, both providing `fe_core`.
- The workspace builds into `native/target`; profiles live only in `native/Cargo.toml`.
- Since 0.2.5 release builds are unstripped (`strip = false`, and `strip = false` under `[profile.release.build-override]`). On macOS 27 with rustc 1.97.1 dyld refused the stripped `fe_core.abi3.so` ("mis-aligned LINKEDIT string pool") and `install-native` failed its import check; formcut found the same for its native library and for stripped procedural macros. Do not turn stripping back on without loading the result on a Mac.

FFmpeg is a separate program, never linked. The engine builds argument lists and runs `ffmpeg` and `ffprobe` as child processes, so FFmpeg's licence does not reach formencoder's binaries.

## Shape

- **One `Engine`, one thread.** `py.rs` exposes it as an unsendable pyclass; the service calls it from a single host thread. Encodes run on worker threads that own their FFmpeg child and talk back through `runner::Shared` (updates, result, pid, stop and pause flags). `Engine::tick` drains those, emits events, finishes jobs, scans watch folders, autostarts and dispatches.
- **The document is JSON.** `doc = {items, watch}` is a `serde_json::Value`, saved to `queue.json` beside the runtime of finished outputs. JSON keeps the command layer, the interface and the agents on one shape with no translation, and an undo step is the previous `doc` (100 kept).
- **Commands are a table.** `commands.rs` lists every id with its label, menu, parameter schema, required keys, undoable or query flag, shortcut and doc line. `check` rejects unknown keys and bad enums before a command runs, so an agent gets a sentence instead of a silent no-op. Ids and parameter names stay stable between releases.
- **`batch`.** Steps run in order inside one undo step; `"$N.key"` (counted from 1) is replaced by a value from step N's result. Atomic by default: a failing step restores the document.
- **Family and publish cross the boundary as events.** A family source (formcut sequence, formvfx comp, formwav mix, formvis image) is materialised by Python: the runner emits `familyRequest`, waits, and Python answers with `family.resolved {output, media | error}`. Publish works the same way with `publishRequest` and `publish.result`. The engine never opens a socket.

## Settings

- One settings object per output, normalised by `settings::normalize` against `settings::default(format)`. `apply_patch` takes nested objects or dotted keys (`video.width`), switches format while keeping range, crop, scaling, effects, captions, metadata and publish, and renames the preset to `Name (modified)` the way Media Encoder does.
- Output names come from tokens: `{source} {preset} {format} {date} {time} {width} {height} {fps} {index}`; image sequences add `_%06d`. `incrementNames` adds `_1`, `_2` instead of overwriting.
- `formats.rs` holds the 40 formats, their codecs, containers and the field specs (`fields`) the Export Settings dialog and the agents both read, with `showIf` conditions, so neither side hard-codes which control belongs to which format.

## FFmpeg

- **Locator order:** Preferences `ffmpegDir`, `FORMENCODER_FFMPEG_DIR`, the frozen app's own folders, the per-person data folder, formcut's folder, the clone's `src-tauri/ffmpeg` and `src-tauri/binaries`, then `PATH`. The release ships the LGPL 7.1 builds pinned in `src-tauri/binaries/ffmpeg-licence.json`.
- **The LGPL build has no drawtext, zscale, libx264 or libx265.** Text overlays (name, text, timecode, burnt-in captions) are rendered here with ab_glyph from the bundled Inter Medium and DejaVu Sans Mono, written as PNG or streamed as raw RGBA, and composited with `overlay`. The timecode overlay is a rawvideo pipe on stdin, one frame per output frame, written by a thread in `run_pass`. HDR to SDR is a generated 33-point `.cube` (`colour::sdr_conform_lut`, PQ or HLG to BT.709 with a knee) applied by `lut3d`. H.264 and HEVC use the hardware encoders the build has (VideoToolbox, NVENC, QSV, AMF, VA-API, Media Foundation) and fall back to libx264 or libx265 only when the FFmpeg on the machine has them.
- **Encoder choice** is probed, not assumed: `encoders::works` runs a 64x64 two-frame encode per candidate and caches the result in `encoders.json`. `choose` honours the output's `hardware` (auto, on, off). VBR 2-pass needs a software encoder and falls back with a note when only hardware is available.
- **Two-pass with `filter_complex`.** Pass 1 maps the audio to PCM into the null muxer so no labelled output is left unconnected.
- **Stitch** concatenates sources through one graph scaled into the first source's frame; a missing stream is filled with `color` or `anullsrc`.
- **Timecode.** The source timecode is parsed at the source rate, offset by the in point, and written at the output rate. Drop-frame is only written at 29.97 and 59.94, which is what FFmpeg accepts.

## Effects (Media Encoder's Effects tab)

- **Time Tuner** measures frame change with a perceptual difference hash (each frame scaled to 9x8 greyscale by ffmpeg, 64 bits from comparing each pixel with its right neighbour, the score of an adjacent pair is the Hamming distance, ties to the earlier frame; never a luminance difference statistic, see CLAUDE.md), drops or duplicates the frames that change least, within plus or minus 10 percent, optionally skipping the first two seconds of slate.
- **Video Limiter** is `lutyuv` clipping luma and chroma to the legal range with a soft knee.
- **Loudness normalisation** is two-pass `loudnorm` with the measured values, then `alimiter` for the true peak; ATSC A/85, EBU R128, ITU BS.1770 and custom targets. The XML report and the after-measurement are written by `sidecars.rs`.
- **Lumetri LUT** goes through `lut3d` with an intensity blend.

## Runner

- `runner::start` spawns a worker per output. Stop kills the child; pause suspends it (SIGSTOP and SIGCONT on unix, thread suspension through the toolhelp snapshot on Windows).
- Progress is read from `-progress pipe:1`; speed, fps, ETA and out time go into the runtime. The stderr tail is kept for the log.
- Before the encode `cap_bitrate` lowers the target bitrate to fit Max File Size; the size of the finished file is not checked.
- After the encode: sidecars and XMP written, the loudness report measured, then `publishRequest` if the output publishes.
- Copy outputs (Ingest) verify by size, MD5 or a full byte compare.

## Packaged deliverables (`wrap.rs`, `tools.rs`)

- **Formats with a `package` key** (`as10`, `as11op1a`, `as11d10`, `p2`, `dcp`) encode their essence with FFmpeg into the job folder, then a separate BSD tool packages it at the output path. `tools.rs` finds the programs (`FORMENCODER_TOOLS_DIR`, the per-person `tools/bin`, the app's `tools` resource, the clone's `src-tauri/tools`, `PATH`); `setup/install_tools.py` builds them from pinned tags and refuses a tag whose commit moved.
- **AS-10, AS-11**: FFmpeg writes MXF OP1a (XDCAM HD422 or, for D10, `mxf_d10` IMX with the 32 VBI lines padded on top); `bmxtranswrap -t as10|as11op1a|as11d10` rewraps it with the framework text files written beside the essence. AS-10 needs exactly eight mono PCM tracks and AS-11 four, so those formats force `audio.channels = custom` with that many mono tracks (silence when the source has none). D10 wants one AES3 stream, so the mono tracks are `join`ed (`amerge` cannot negotiate pan outputs from one `asplit`). The AS-11 segment starts at the essence's own timecode, read back with ffprobe, and runs the frame count ffprobe reports, so it never exceeds the file.
- **P2**: DVCPRO HD (`dvvideo`) in MXF, rewrapped by `bmxtranswrap -t avid` to OP-Atom and moved into `CONTENTS/VIDEO`, `CONTENTS/AUDIO` with the clip XML in `CONTENTS/CLIP`. The OP-Atom files are bmx's Avid flavour; the XML carries the fields formencoder knows (no byte index).
- **Fixed rasters** (`pipeline::fixed_raster`): IMX, DVCPRO HD, DCP and the AS-10/AS-11 XDCAM shims pin size, rate, field order and pixel aspect. Anamorphic rasters are fitted at their display width, then squeezed, then `setsar`. `settings::normalize` writes the raster back so the interface shows it.
- **DCP**: the graph ends `lut3d` with `colour::dcp_xyz_lut` (Rec. 709 at gamma 2.4 to X'Y'Z' at gamma 2.6, 48/52.37 scale, 65 points), `gbrp12be` and `shuffleplanes=2:0:1` so each raw frame is R, G, B planes; FFmpeg writes them as files in the job folder plus a 24-bit 5.1 WAV. A `J2k` worker thread turns finished frames into cinema-profile codestreams with `opj_compress` in parallel and deletes the raw frame; past about 1 GB of waiting frames it suspends FFmpeg (`Shared.throttled`, which Stop and Resume respect) until the backlog halves. Then `asdcp-wrap` (SMPTE labels and 5.1 MCA with `-L -m -w`, or Interop) makes the picture and sound MXFs and `wrap::dcp` writes the CPL, PKL (SHA-1, base64), ASSETMAP and VOLINDEX in the chosen standard's namespaces and element order. ClairMeta passes both standards with no errors or warnings.
- **Verify** reads packages back: mxf2raw for the operational pattern, AS-10 shim, AS-11 frameworks, track counts and D10 essence; the P2 tree; for DCP the PKL hashes, Rsize 3 or 4 from `asdcp-info -d` and the 250 Mb/s ceiling from `asdcp-info -r`.

## Software encoders outside FFmpeg (`openh264.rs`, `runner::run_pass_external`)

- **Why:** the shipped LGPL FFmpeg has no software H.264, HEVC or MP3. `encoders::detect` appends `openh264` (Cisco's library, found by `openh264::library`), `kvazaar` and `lame` to the h264, hevc and mp3 lists after FFmpeg's own, so hardware and libx264 or libx265 still win when present and `hardware: off` lands on them.
- **Video:** pass 1 is the usual graph ending `-f rawvideo -pix_fmt yuv420p -` (no `-progress`, stdout carries frames) with the audio written beside it to `audio.mka` (or the elementary audio file). `run_pass_external` reads whole frames from FFmpeg's stdout and hands them to OpenH264 through its C vtable (offsets of `SEncParamExt`, `SSourcePicture` and `SFrameBSInfo` measured from the 2.6.0 headers, the same on every 64-bit target; the library's own version is checked first) or to Kvazaar's stdin. Progress is frames done over planned frames. Pass 2 muxes with `-c copy` and `setts=ts=N/(rate*TB):duration=1/(rate*TB)`, because FFmpeg's raw H.264 and HEVC demuxers leave packets without timestamps and the MP4 muxer then drops frames (60 of 75) or ends on a one-tick frame. That rewrite assumes decode order is display order, so Kvazaar runs with the low-delay `lp-g4d3t1` GOP and OpenH264 has no B-frames. Kvazaar needs its intra period in multiples of 16.
- **OpenH264 settings:** real-time camera usage (non-real-time is refused by 2.6.0), frame skipping off so no frame is dropped, CABAC for Main and High, fixed slices for threads, BT.709 VUI. 8-bit 4:2:0 only, one pass; the plan notes say so when the settings asked for more.
- **MP3 (since 0.20.0):** `pipeline::lame_steps` plans it. FFmpeg writes `lame_in0.wav`, then `plan.post` runs `lame -q 2 -b N --cbr`. Inside a video the last pass writes the picture (and embedded captions) to `picture.<container>` and the sound beside it, and after LAME an FFmpeg `-c copy` step joins them; the container's own `common` and `mux` arguments are given again there, so timecode, tags and `+faststart` are in the final file. With OpenH264 the usual mux pass moves to `plan.post`, behind LAME. Several tracks go through one `lame_in.mka`, split into a WAV per track, because WAV holds one stream; an MP3 file or a raw stream's sound file refuses more than one track.
- **Channels:** LAME refuses more than two, so the chain ends `aformat=...channel_layouts=stereo|mono`, which mixes surround down and leaves mono alone. The routing filter drops only the chain's own `aformat=channel_layouts=` entry, so this one stays.
- **ID3 (`id3.rs`):** LAME gets no tag options. It reads them in the program's locale, so an app started without `LANG` (from the macOS Finder, say) lost every title with an accent and wrote the genre Blues, and its Unicode comment frame has no byte order mark, which FFmpeg skips as broken. `id3::write` puts an ID3v2.3 UTF-16 tag in front of the finished file instead: the known keys as their own frames, `comment` as COMM, a year as TYER, everything else as TXXX. LAME's own Info frame stays behind it, so gapless playback keeps its numbers; an FFmpeg remux would have replaced it.
- **OpenH264 is never bundled.** `backend/app/openh264_fetch.py` downloads Cisco's 2.6.0 binary for the platform, checks the archive's pinned SHA-256 and writes the attribution and licence pointer into `tools/licences`.
- **The Use OpenH264 switch (0.2.9).** Cisco's binary licence holds only while the user can turn the binary's use off and on again where the attribution is shown. The `openh264` preference (default true) is that switch: `openh264::library()` returns None while it is off, so `encoders::external`, the planner and `runner` all stop seeing the library at once and H.264 falls back as if it were not downloaded. `openh264::installed()` is the same search without the switch; `tools::listing` uses it for `installed` and adds `enabled`, so Preferences can say Installed while the switch is off. Never load the library through `installed()`.

## Speech to text (`transcribe.rs`)

- An output of kind `transcribe` (from `captions.transcribe`) runs on a runner thread like analysis: FFmpeg extracts 16 kHz mono PCM into the job folder, then `whisper-cli` (whisper.cpp, built by install-tools with `GGML_NATIVE=OFF` so a bundled build runs on other CPUs) writes `.srt`, `.vtt`, `.txt` or `.json` with `-of` beside the source. Progress is parsed from `-pp` (`progress = N%`), the detected language from `auto-detected language:`.
- The transcript is named `<stem>.srt` so `captions::sidecar_for` finds it for burn-in, embedding and sidecars with no further setting; when that name is taken it becomes `<stem>_transcript.srt` unless `overwrite`.
- Models (`ggml-*.bin`) live in the per-person `models` folder (`FORMENCODER_MODELS` overrides), downloaded by `backend/app/model_fetch.py` against the SHA-256 and size Hugging Face publishes for each file.

## Content Credentials (`credentials.rs`)

- `contentCredentials` settings: after the encode, `c2patool` signs a manifest into the first file (actions `c2pa.created` or `c2pa.transcoded` with formencoder as software agent, an optional CreativeWork author, the source as parent ingredient when c2pa can read it) into a hidden file that is renamed over the output. With no certificate and key c2patool's built-in test certificate signs and the output notes say viewers will call it untrusted.
- Verify reads the store back and passes when the active manifest's generator is formencoder and the only validation code, if any, is `signingCredential.untrusted`.
- MXF, MKV, WebM, image sequences and packages are not signable by c2pa; those outputs say so in their notes.

## Camera raw (`raw.rs`)

- Bayer sources (FFmpeg's tiff decoder reads CinemaDNG and DNG as `bayer_*` with black and white levels applied, linear light) get `format=rgb48le` (the debayer) and a `lutrgb` exposure and BT.709 OETF from the item's `rawExposure` and `rawTransfer` interpretation; `dng` joined the image extensions so numbered DNG frames import as a sequence.
- Other camera raw (R3D, ARRIRAW, X-OCN, Canon RAW, BRAW) is decoded by the maker's own program through the `rawDecoders` preference: `runner::source_for` runs the command with `{input}`, `{folder}` and `{name}` filled in, into the job's raw folder, and encodes the image sequence or movie it names. `queue.addSource` accepts a file FFmpeg cannot read when a decoder covers its extension. formencoder ships no vendor SDK or tool.

## Plug-ins (`plugins.rs`)

- A plug-in is a folder with `plugin.json`; the program runs as a child process in that folder, gets one JSON request line on stdin and answers with JSON lines on stdout (`progress`, `result`, `error`), as written in `docs/PLUGINS.md`. Manifests are checked when listed and an unusable one says why.
- `afterEncode` plug-ins named in an output's `plugins` run after Content Credentials, on the runner thread, and may add files and notes. `plugin.run` starts a `command` event on its own thread and keeps the run in a process-wide table that `plugin.result` reads, so the engine thread never waits on a plug-in. `publish` plug-ins run from the service's publish step.

## Keyboard shortcuts

`Cmd::shortcut_now` reads the `shortcuts` preference (command id to combination, `""` for none) over the table's default, and both `command.list` and the menu bar use it. `normalize_combo` writes combinations as Ctrl, Cmd, Alt, Shift then the key, the order the interface's `comboOf` produces. Cmd+K, Cmd+Shift+P, the backquote and Cmd+, stay with the app.

## Preview

`preview::PreviewJob` takes an Engine snapshot (the source and normalised settings) and runs off the engine thread with the GIL released: one PNG through the same graph as the encode with `preview_at`, or a contact sheet of several. `view: source` is the Compare tab's left side.

## Logs

`formencoder_encoding_log.txt` and `formencoder_error_log.txt` in `~/Formencoder/logs` (or the Preferences log folder), in the same plain shape Media Encoder's AMEEncodingLog uses so people who read those can read these.

## Ingest never copies a file onto itself (0.8.2)

Refers to `fencoder-run/src/runner.rs` `copy` · kind: fix · logged: v0.8.2 · 2026-11-10

- When the destination resolved onto the source (a folder ingested into its own parent, or a drive root such as `E:\` whose `parent()` is `None`, which made the relative path absolute so `dest.join` returned the source), `File::create` truncated the camera original to 0 bytes and the size and MD5 checks of two empty files passed. The root of a parentless source is now the source itself, a folder source is refused when the destination is inside it, and each file is refused before `File::create` when its target and the source canonicalise to the same path. Checked with `cargo check -p fencoder-run`; not run against real media.

## Parallel outputs of one source get their own file names (0.8.2)

Refers to `fencoder-engine/src/engine.rs` `dispatch`, `fencoder-run/src/runner.rs` `encode` · kind: fix · logged: v0.8.2 · 2026-11-10

- Two outputs of one source that resolve to the same name (two H.264 presets without `outputName`) started together under parallel encoding; each job ran `unique_path` before either file existed (both write to the part file until the end), so both chose the same output and part path and two FFmpeg processes wrote one file. `dispatch` now picks the final name itself: when the planned path is held by a running job (its runtime `path`), or exists with `incrementNames` on, it takes the first `_N` name that is neither held nor on disk, so the runner's own `unique_path` keeps it. The part file name also carries the output id (`.clip.mp4.<oid>.fe-part.mp4`). Checked with `cargo check`; not run with FFmpeg.

## Image sequences start at their real first frame (0.8.2)

Refers to `fencoder-io/src/ffmpeg.rs` `probe` · kind: fix · logged: v0.8.2 · 2026-11-10

- `probe` gave every `%0` pattern `first: 0`, so ffprobe ran with `-start_number 0`, image2 searched only indices 0 to 4, and a sequence numbered from 1001 (or 86400) had no video at add time and failed again at encode, where the runner re-probes and `input_args` reads `sequence.first`. `pattern_first` now lists the pattern's folder for names with the same head, digit count and extension and returns the lowest frame, used for `-start_number` and in the returned `sequence`. Checked with a scratch binary outside the repo: three PNGs numbered 1001 to 1003 probe as a 0.12 s sequence with `first: 1001`.

## LUT paths with an apostrophe (0.8.2)

Refers to `fencoder-core/src/colour.rs` `esc` · kind: fix · logged: v0.8.2 · 2026-11-10

- `esc` wrote `\'` inside the single-quoted `lut3d=file='...'`, but FFmpeg's graph parser has no escapes inside quotes, so the quote closed early and the whole graph failed ("Filter not found") for a LUT such as `Director's Cut.cube` or a cache under `C:\Users\o'brien`. An apostrophe is now written as `'\\\''`: close the quote, an escaped backslash and an escaped quote for the two parsing levels, reopen. `:` keeps its `\:`, which the graph level passes through inside quotes for the option level. Checked with FFmpeg 6.1 in a scratch folder: the path `o'brien/Director's Cut, v2.cube` through `esc` loads in both a `-filter_complex` graph and a `-vf` chain, and the old escaping fails with "Filter not found".

## libx265 two pass keeps its pass options (0.8.2)

Refers to `fencoder-plan/src/pipeline.rs` `video_codec_args`, `build` · kind: fix · logged: v0.8.2 · 2026-11-10

- The pass options went into `-x265-params` with the raw stats path, which libx265 splits on `:` and unescapes on `\`, so on Windows (`stats=C:\Users\...`) the list broke; and HDR10 pushed a second `-x265-params` into `common`, and FFmpeg keeps only the last, so pass 2 ran without `pass=2:stats=...`. Both delivered a one-pass file under a VBR 2 pass label. The stats path is now written with `/` and `\:`, and the HDR10 options are held in `x265_hdr` and appended to the final pass's own `-x265-params` (or added when there is none), so there is one option string per pass. Checked with FFmpeg 6.1 and libx265 in a scratch folder whose name holds a colon: pass 1 writes `pass.log` there, and pass 2 with the merged string reads it and writes the mastering display and content light side data.

## Dither and pixel aspect are checked before they reach the graph (0.8.2)

Refers to `fencoder-plan/src/settings.rs` `normalize` · kind: fix · logged: v0.8.2 · 2026-11-10

- `video.dither` (pasted into `paletteuse=dither=...`) and `video.pixelAspect` (pasted into `setsar=...`) were free strings, so a `.fepreset` or an agent's `export_settings` could add filters to the graph, for example one that writes a file. `normalize` now resets `video.dither` to `sierra2_4a` unless it is one of the four options `formats.rs` lists, and `video.pixelAspect` to `1:1` unless it is `source` or digits:digits; values that are not strings are left alone. Checked with a scratch binary outside the repo: `none[vout];movie=/etc/hosts` becomes `sierra2_4a`, `1:1,foo` and `4:3;x` become `1:1`, and `bayer`, `40:33` and `source` are kept.

## Generated LUTs appear in the cache whole (0.8.2)

Refers to `fencoder-core/src/colour.rs` `sdr_conform_lut`, `dcp_xyz_lut`, `write_whole` · kind: fix · logged: v0.8.2 · 2026-11-10

- Both wrote the cube straight to its final cache name and later callers trusted `is_file()`, so a second job starting while the first was writing (the DCP cube is about 7 MB) handed FFmpeg a truncated table, and a write cut short by quitting stayed in the cache and broke every later use. `write_whole` writes to `<name>.cube.<pid>.<n>.part` and renames it onto the final name; when the rename fails but another writer already put the file there, that file is used. Checked with a scratch binary outside the repo: four threads calling `dcp_xyz_lut` on an empty cache all return a 7,414,967 byte file and no `.part` file remains.

## Stop just before FFmpeg starts (0.8.2)

Refers to `fencoder-run/src/runner.rs` `run_pass`, `run_pass_external` · kind: fix · logged: v0.8.2 · 2026-11-10

- `Job::stop` sets `stop` and kills the pid it finds. A Stop that landed after `encode`'s last `stopped()` check and before `run_pass` stored the child's pid killed nothing, so the whole encode ran before it was discarded as stopped. Both passes now look at `stop` under the same lock that stores the pid and kill the child at once. Not changed: the two-pass loudness and Fit Tuning measurements still run FFmpeg with `.output()` and no recorded pid, so Stop waits for them; registering those children needs a pid hook through `pipeline::measure_loudness` and `tuner_frames`. Checked with `cargo check`; not run with FFmpeg.

## Batches keep the undo cap (0.8.2)

Refers to `fencoder-commands/src/execute.rs` `batch` · kind: fix · logged: v0.8.2 · 2026-11-10

- `execute` keeps at most 100 undo steps, but `batch` pushed a full copy of the document for every batch with no cap, so an agent driving the queue through the MCP `batch` tool grew the engine's memory for the whole session. `batch` now drops the oldest step past 100, as `execute` does. Checked with `cargo check`; not run.

## Ingest never writes through a link to the source (0.8.3)

Refers to `fencoder-run/src/runner.rs` `copy`, `write_part`, `same_file`, `resolved` · kind: fix · logged: v0.8.3 · 2026-11-11

- The 0.8.2 self-copy check compared canonical paths only, and a hard link has its own path, so with `dst/bars.mp4` linked to `src/bars.mp4` the target passed the check, `File::create` truncated the shared inode and the size and MD5 checks compared two empty files (QA repro on 0.8.2: the source became 0 bytes and the job reported done). `same_file` now compares the device and inode (`MetadataExt` `dev`/`ino`) on Unix and the volume serial number and file index (`GetFileInformationByHandle`, the `Win32_Storage_FileSystem` feature of `windows-sys`) on Windows, and the copy is refused with the existing "would be copied onto itself" message.
- The destination is never opened with truncation any more: `write_part` writes `.<name>.<oid>.fe-part` beside the target, syncs it, and `copy` renames it onto the target; on a stop or an error the part file is removed. A link the check missed (another file system, a file that cannot be opened for its id on Windows) is then replaced by the rename and its inode is left alone. Verification reads the part file (see the next point).
- Follow-up in 0.8.3 after review: `write_part` opened the predictable `.<name>.<oid>.fe-part` with `File::create`, which follows an existing link, and the size, MD5 and bit checks ran on the target after the rename, so a copy that failed verification had already replaced the old destination. `copy` now removes any stale part file first, `write_part` opens it with `OpenOptions::new().write(true).create_new(true)`, and `check_part` verifies the part file before the rename; on a failed check, a stop or any error the part file is removed and the destination is left as it was. `test_md5_check_catches_a_copy_that_changes_after_it_was_written` now tampers with the part file instead of the target (the target is only written by the rename now) and also asserts that an older destination is kept and no part file is left; on the previous order it fails on the kept destination. `test_a_stale_part_file_link_is_replaced_not_written_through` places a symlink at the part name before the job starts; before the change the copy was written into the link's target. `test_a_stopped_copy_leaves_no_part_file_and_keeps_the_old_destination` guards the stop path.
- A folder ingested into a folder inside itself that does not exist yet (`CARD` into `CARD/backup`) was not refused, because `fs::canonicalize` of a missing folder is an error and the check was skipped, so the copy walked into `CARD/backup/CARD/...`. `resolved` canonicalises the nearest existing ancestor and appends the rest lexically (`..` pops, `.` is dropped).
- Checked with `backend/tests/test_ingest.py`: the hard link tests (size and MD5) and the nested folder test fail on 0.8.2 (source 0 bytes; status done) and pass now; `cargo check --workspace --locked` with `-D warnings` passes on macOS and for `x86_64-pc-windows-msvc`.

## Outputs are local files, inputs are local files (unreleased, after 0.8.4)

Refers to `fencoder-core/src/paths.rs` `has_scheme`, `local_input`, `local_output`, `absolute_or_same`; `fencoder-run/src/runner.rs` `encode`, `run`; `fencoder-plan/src/pipeline.rs` `build`; `fencoder-engine/src/engine.rs` `make_output`, `output_path`; `fencoder-commands/src/commands.rs` `path_list`; `fencoder-io/src/ffmpeg.rs` `probe` · kind: fix · logged: unreleased · 2026-11-19

- FFmpeg treats an argument that starts with `name:` (`tcp:`, `udp:`, `http:`, `rtmp:`, `ftp:`, `pipe:`, `file:` and others) as a protocol, not a file. An output path or folder was passed on as given, so such a value sent the encode to that address, and the folder for it was made under the engine's working directory. A leading `-` and a relative path were passed as given too.
- Every output now passes `paths::local_output`: `~` expanded, a value that starts with two or more scheme characters and a colon refused with a message that says to start with `./` if the colon is really in the name (a Windows drive letter is one character and stays a path), then made absolute with `std::path::absolute`, which does not touch the disk. The one place all outputs go through is `runner::encode` (first line, so a family source is not waited for first); `pipeline::build` checks again for the command-line preview and `encode.command`, and the secondary files (elementary audio, sidecars, `.fe-part`) are derived from the checked path. The pass log and the x265 stats file live in the job folder, which `build` makes absolute. `make_output` and `queue.setOutput` refuse a path or folder at once, so an agent or the window gets the message when the output is set, not when the encode starts. `Engine::output_path` now returns the absolute path, so the busy and incremented names compare like with like.
- Inputs: the app has no feature that reads from the network, and the engine's own `-f concat` list names only PNG files it wrote. `path_list` skipped its exists check for a `%0` pattern, so `http://host/f_%06d.png` went to ffprobe; it now refuses an address. `ffmpeg::probe` returns an error for one (so a loaded queue or a watch result cannot reach the network through it), `pipeline::build` refuses one for the source, a stitched part or the audio source, and `runner::run` refuses one for an analysis or a transcribe job. A playlist or concat file on disk that names an address is not followed by this FFmpeg (6.1): it fetched nothing in the run below, so no protocol whitelist was added.
- Not changed: the ingest copy destination and the transcribe sidecars are written with `std::fs`, not FFmpeg, so a `name:` value there makes a folder, not a connection. Output folders are not limited to a list: the person chooses where files go, and the operating system decides what the engine may write.
- Checked with a 1 second test clip and the real engine (`fe_core`, rebuilt with `maturin develop --release`) and local listeners on loopback: before, `tcp://`, `http://`, `rtmp://` and `ftp://` outputs made 5 connections and sent 1.9 kB, and `file:`, `pipe:`, `tcp:` folders appeared in the working directory; after, all of `tcp`, `http`, `udp`, `rtmp`, `ftp`, `pipe:1`, `file:` and an `http://` folder are refused when the output is set, a stored output made into `tcp://` through the output folder preference fails with the same message when the encode starts, listeners saw 0 connections and no folder was made. `-an.mp4`, a relative path, `~/x.mp4` and a plain absolute path encode and are written at the absolute path. Inputs: `probe` and `queue.addSource` on `http://` and `tcp://` (also with `%06d`) made 39 connections to the listener; now 0.

## Android: FFmpeg's names, MediaCodec, and what the app does not carry (0.17.0)

- `fencoder-io/src/ffmpeg.rs`: `host_triple()` is `aarch64-linux-android` on Android, and the folder search also accepts `libffmpeg.so` and `libffprobe.so` there, the names Android installs programs under in the app's native library folder (which the Android engine passes as `FORMENCODER_FFMPEG_DIR`). Desktop names are unchanged.
- `fencoder-io/src/encoders.rs`: `h264_mediacodec` and `hevc_mediacodec` join the H.264 and HEVC lists after the desktop hardware encoders and before the software ones, and `_mediacodec` is a hardware suffix. The existing test encode (two frames of `testsrc2`, `yuv420p`) decides whether a device has them, so a device without them never offers them. formai-binaries' Android FFmpeg is built with `--enable-jni --enable-mediacodec`; run as a plain program with no Java VM, FFmpeg uses the NDK MediaCodec API.
- `fencoder-plan/src/pipeline.rs`: MediaCodec takes `-bitrate_mode cbr` with the target bitrate, or `vbr` with target and peak. Constant quality is not offered by most devices, so a quality setting encodes at the target bitrate and the plan says so in its notes; VBR 2 pass gets the existing one-pass note; no `-level:v` is passed to MediaCodec.
- `fencoder-io/src/tools.rs`: on Android a missing delivery tool says the Android app does not carry it, instead of pointing at `install-tools`.
- `fencoder-core/src/util.rs`: `available_memory` reads `/proc/meminfo` on Android as on Linux, so the memory reserve works there.
- Checked: `cargo check --locked --target aarch64-linux-android -p fencoder-commands` and `cargo check --locked` for the host, both clean; `maturin develop` and the backend suite (553 tests) pass on the host.

## An output never lands on a source, and only a frame number makes a sequence (0.19.2)

Refers to `fencoder-core/src/paths.rs` `frames`, `Frames`; `fencoder-run/src/runner.rs` `inputs`, `lands_on`, `free_path`, `file_id`; `fencoder-engine/src/engine.rs` `dispatch`, `planned_output`; `fencoder-plan/src/settings.rs` `writes_sequence` · kind: fix · logged: v0.19.2 · 2026-12-25

- A PNG sequence exported to PNG beside itself resolves to its own pattern (`source_stem` cuts `_%06d` off and `output_name` puts it back), and every guard skipped a path holding `%0`, so FFmpeg wrote over the frames it was reading. `free_path` now picks the name for `dispatch` (with the names running jobs hold) and again in `runner::encode`. A name is taken when a running job holds it or something is on disk there; for a sequence that means any frame of its pattern. The number goes before the frame number (`shot_1_%06d.png`), so `_1` can never join the digits.
- With `incrementNames` off an existing file is still replaced, except when it is a source: the job's own inputs (`inputs`: path, stitched parts, overlay image, caption file) or the path of any item in the queue. Then the output takes the next free name and a toast says so. `dispatch` hands that list to the job (`Ctx::sources`), so sidecars and the sound beside a raw stream keep off the queue's sources too. A source at the very same path counts even when its id cannot be read (on Windows, while another program holds it open). Otherwise sources are compared by file id, so another spelling, a symbolic link or a hard link of a source counts as that source. Ids are read only when something is already at the planned name.
- Whether an output is a sequence comes from its settings (`writes_sequence`), and whether an input is one from a real `%0Nd` in the file name (`paths::frames`), not from the characters `%0` anywhere in the path. A file named `promo %02 final.mov`, or any file in a folder with `%0` in its name, was read as a frame pattern and could not be added, and an output there had no part file and replaced what it found.
- A finished sequence lists only the frames it wrote (see "finished before they appear" below); the old prefix match counted `clip_1_000000.png` as a frame of `clip_%06d.png`.
- Known limit: FFmpeg reads the whole path of an image sequence as a pattern, so a sequence read from or written to a folder with `%` in its name still fails with FFmpeg's own message.

## The out point of a range ends an image sequence (0.19.2)

Refers to `fencoder-plan/src/pipeline.rs` `input_args`; `fencoder-io/src/ffmpeg.rs` `probe` · kind: fix · logged: v0.19.2 · 2026-12-25

- The sequence branch of `input_args` wrote `-ss` and returned before `-t`, so a trimmed sequence, a decoded camera raw source and a family's frames all ran to their last frame while the progress counted the trimmed length. It now has the same input `-t` as the video branch, left out only when the length is unknown. The two-pass loudness measurement takes its inputs from the same function.
- `probe` divided a sequence's frame count by at least 1 fps, so a sequence slower than one frame a second was listed too short; with the out point honoured that would have cut it.
- Checked with FFmpeg 6.1 at 0.5, 10, 23.976, 25, 29.97 and 120 fps: the full length keeps every frame, and frames 3 to 5 of ten come out as three.

## Sidecars take a free name (0.19.2)

Refers to `fencoder-run/src/runner.rs` `claim`, `encode`; `fencoder-plan/src/sidecars.rs` `write_xmp`, `write_loudness_report` · kind: fix · logged: v0.19.2 · 2026-12-25

- A caption sidecar is the output path with another extension, so `clip.mp4` beside `clip.mov` wrote its captions onto `clip.srt`, the file they were read from; the XMP file and the loudness report replaced files the same way. All three now go through `claim`, which asks `free_path` for the name and creates the file at once (`create_new`), so two outputs that finish together cannot take one name. With `incrementNames` off an existing sidecar is still replaced, but not a file the job reads.
- The output's notes name the caption file when it was numbered, and `sidecars` and `loudnessReport` hold the names really written.
- The captions of an AS-10, AS-11, P2 or DCP output were planned beside the essence in the job folder and deleted with it; the runner now puts them beside the package.

## Stop reaches every program a job runs (0.19.2)

Refers to `fencoder-core/src/util.rs` `watch_children`, `child`, `child_output`; `fencoder-run/src/runner.rs` `track`, `run`; `fencoder-io/src/wrap.rs` `dcp`, `sha1_b64`; `fencoder-engine/src/engine.rs` `shutdown` · kind: fix · logged: v0.19.2 · 2026-12-25

- Only the encoding passes stored their pid, so Stop did nothing during the loudness and Fit Tuning measurements, bmx, asdcp-wrap, LAME, c2patool, speech to text, camera raw decoding, analysis and plug-ins until that program ended by itself, and quitting on macOS or Linux left it running. This closes the point left open under "Stop just before FFmpeg starts (0.8.2)".
- A job owns one thread, so the hook is a thread local instead of a parameter through four crates: `run` calls `util::watch_children` once, and whatever starts a program on that thread uses `util::child_output`, or `util::child(Some(pid))` and `child(None)` around its own wait. On any other thread (Verify, previews, the media report) there is no hook and nothing changes. A new helper that waits for a program should do the same.
- `track` stores the pid under the lock that holds `stop` and `paused`, so a program that starts after Stop is ended at once and one that starts while the queue is paused is held.
- A stopped DCP removes the track files it had written and its folder when that is empty; hashing checks for Stop between blocks. A job stopped during the last loudness measurement ends as stopped before any publish step, with its file in place.
- `shutdown` waits up to 3 seconds for the stopped jobs to end, so their programs are gone and their part files removed before the process exits (`host.stop` gives the engine thread 8 seconds).

## A stop at a decode error is a failure with its reason (0.19.2)

Refers to `fencoder-run/src/runner.rs` `stop_at_fault`, `run`, `run_pass`, `run_pass_external` · kind: fix · logged: v0.19.2 · 2026-12-25

- With `stopOnDecodeErrors` on, the watcher set the same `stop` flag as the Stop button, so a damaged source ended as "stopped by the user" with FFmpeg's lines dropped. It now leaves its line in `Shared::fault`, and `run` reports the output as failed with that line and the tail. A Stop pressed first keeps its own words.
- `run_pass_external` (OpenH264, Kvazaar) never looked at the preference; it uses the same check now.

## The command count in the documents (0.19.2)

Refers to `fencoder-commands/src/commands.rs` `all` · kind: docs · logged: v0.19.2 · 2026-12-25

- The registry has 94 commands, and `app.capabilities` and the self check print 94. README, the Architecture wiki page, the verification sub-skill and the harness skill still said 96, so a correct build looked broken against the verification table. The number is written by hand in those five files (`./formencoder agents sync` writes it only in `references/commands.md`): change them with the registry.

## A pause stops the clock (0.19.2)

Refers to `fencoder-run/src/runner.rs` `Shared::held`, `Ctx::worked`, `Job::pause` · kind: fix · logged: v0.19.2 · 2026-12-25

- `Ctx.paused_for` was subtracted from the elapsed time but never written, so a pause counted as encoding: the time left jumped after a resume and the Encoding log held the pause. The pause now lives in `Shared` (`paused_at`, `paused_for`), which `Job::pause` writes, and `worked` is the one clock for the progress, the final elapsed time and the frame rate of the OpenH264 and Kvazaar path. FFmpeg's own `fps` and `speed` still come from its own clock, which runs on through a pause.
- Checked with the built engine: a ProRes encode paused for 8 s ends with an elapsed time 8.7 s under the wall clock, and the time left goes on from 196 s to 192 s. Before it was 0.4 s under, and the time left went from 399 s to 482 s.

## Max File Size says what it did (0.19.2)

Refers to `fencoder-plan/src/pipeline.rs` `cap_bitrate`; `fencoder-run/src/runner.rs` `encode`; `fencoder-commands/src/commands/encode_cmds.rs` `estimate`, `command_line`; `commands/queue_cmds.rs` `apply_settings` · kind: fix · logged: v0.19.2 · 2026-12-25

- The field is offered for every format but only lowers a VBR or CBR target. Constant quality, codecs with a fixed or no bitrate (XDCAM's only rate control is `cbr` at a fixed 35 or 50 Mb/s, hence the test for a `vbr` mode in the codec's list), an audio-only output, an unknown length and a limit below the audio alone were passed over without a word. `cap_bitrate` now reads the field itself and returns a note for each of these, and one that names the old and new target when it acts.
- The estimate, `settings.apply` and Show FFmpeg Command cap a copy of the settings first, so they show what the encode will use; the settings handed back keep the person's own bitrate.
- Not changed: the arithmetic, and the peak at up to 1.2 times the target, so a VBR file can still end a little over the limit.
- Checked with the built engine: 2 MB on a 30 s WebM at 10 Mb/s gives a 1.8 MB file, an estimate of 1.98 MB (38.7 MB before) and the note; constant quality, ProRes and WAV each give their own note; no note without a limit or when the output already fits.

## Colour tags that do not match the picture are said (0.19.2)

Refers to `fencoder-plan/src/pipeline.rs` `build` · kind: fix · logged: v0.19.2 · 2026-12-25

- The `colorspace` filter converts between Rec. 709, Rec. 601 and Rec. 2020 only (`colour::colorspace_name`), while `tag_args` always writes the tags of the chosen space. An SDR source set to PQ, HLG or P3, an HDR source left at Rec. 709 without SDR Conform, and SDR Conform with Colour Space at Same as source or Rec. 2020 were therefore marked as something they are not, without a word. `build` now follows the space the picture is really in and adds a note when the mark differs; for HDR to Rec. 709 the note names SDR Conform, and with a LUT on it leaves room for a LUT that converts.
- The picture and the tags are unchanged: a real conversion to PQ, HLG or P3 would be a feature (the bundled FFmpeg has no `zscale`).
- Checked with the built engine on PQ, Rec. 709 and untagged clips to ProRes: a note in each of the four mismatched cases, none in the five that match or are converted.

## Every source track gets the audio filters (0.19.2)

Refers to `fencoder-plan/src/pipeline.rs` `build`, `loudness_measure_inputs`, `measure_loudness`, `loudnorm` · kind: fix · logged: v0.19.2 · 2026-12-25

- With `audio.channels` at `tracks` the source tracks were mapped straight through and the filter chain built above was dropped: no Fit Tuning (sound longer than picture), no loudness, no limiter, no sample rate, while the loudness report was written as if it had run. Each track now has its own `-filter:a:N`. A simple filter and not a branch of the graph, because a stream mapped from the input keeps its language, title and disposition. With an empty chain the plain `-map 0:a:N` stays.
- Loudness is measured for every track, in one FFmpeg run (`loudnorm@tN` names the instance, since the results are printed in no fixed order), and `Measured.loudness` is a list. The values of the first track cannot serve the others: `loudnorm` applies them as one linear gain with no limiter, and a quiet first track (-40 LUFS) drove a loud second one to -1.2 LUFS and into clipping in a trial. The tracks are thus normalised apart from each other, so the balance between stems is not kept; the notes say so. The report and Verify still look at the first track.
- A track that measures outside `loudnorm`'s range (a silent one prints `-inf`) counts as not measured and goes through the one-pass filter. Before, any silent first track with two-pass loudness made the encode fail with "Numerical result out of range".
- Checked with the built engine: three tracks (quiet, loud, silent) with Fit Tuning -5 percent, 44.1 kHz and EBU R128 give -23.2 LUFS on both sounding tracks, picture and sound of 28.5 s, the languages kept, and Verify passes; before, -39.7 and -10.2 LUFS and 30 s of sound. Stereo loudness and a two-pass video encode with tracks still work.

## Image sequences and separate sound files are finished before they appear (0.19.2)

Refers to `fencoder-run/src/runner.rs` `encode`, `part_name`, `place_frames`, `run` · kind: fix · logged: v0.19.2 · 2026-12-25

- A sequence was written frame by frame under its final name, and the result listed every file in the folder with the same start of the name. A stopped export left its frames, and the next, shorter run counted and published them as its own. FFmpeg now writes the frames into `.<oid>.fe-part`, a folder beside them, and `place_frames` renames them into place after a successful encode; the list is what that folder held. A stop or a failure removes the folder, so an earlier sequence under the same names stays whole, as single files already did. While it encodes, a sequence that replaces an older one needs the room for both. Frames of an earlier, longer run stay in the folder: they are the person's.
- Moving thousands of new files can meet one that a virus scanner or an indexer holds open for a moment (Windows), so each frame is tried again for up to two seconds. A frame that still cannot be moved ends the output as failed; the rest stay in the part folder, and the error names it.
- `plan.extra_outputs` (the sound beside a raw H.264, HEVC or MPEG-2 stream) had no part file and was written straight over a file of that name: `clip.wav` recorded beside `clip.mov` was lost to a raw export with PCM sound. It now has a part file and takes its name from `free_path`: the next free number when Add a number is on, and never a source's name.
- A failed or stopped job clears its folder in the cache (`jobs/<oid>`), which held the unfinished essence and sound of a DCP until the same output ran again.
- Checked with the built engine: 25 frames, then a stopped 1000 frame run into the same names leaves the 25 untouched and no part folder; a third run of 10 frames reports 10 files and their bytes. A stopped raw H.264 export leaves nothing. The four formats with separate streams encode and verify, and a `clip.wav` that was there is unchanged.

## A watch folder never takes in its own outputs (0.19.2)

Refers to `fencoder-commands/src/commands/watch_cmds.rs` `feeds`, `refuse_loop` · kind: fix · logged: v0.19.2 · 2026-12-25

- `watch.chain` refused a loop of chains, but an output folder set to the watched folder was accepted, and each encode then became the next source until the disk was full. The same loop could be built from an output folder and a chain, or from a folder publish step. `refuse_loop` follows where each output of a watch folder really goes (path, folder, chain or `Output`, and enabled folder publish steps; canonical paths, so links count) and refuses what comes back to its start. `watch.add`, `watch.addOutput`, `watch.setOutput` and `watch.chain` ask it before they change anything.
- An output folder that another watch folder watches stays allowed when it leads nowhere back: it is a chain for one output only.
- The check sits on the commands. A saved queue with such a loop loads as before, and the next change to that output is refused until its folder is changed.
- Checked with the built engine: own folder, own folder through a symbolic link, A to B to A by folder and by chain, a publish step back, and a new watch folder that points at itself are refused and leave the list unchanged; `Output`, another folder and a plain chain are accepted.

## A failed batch names what undo does not cover (0.19.2)

Refers to `fencoder-commands/src/execute.rs` `batch` · kind: fix · logged: v0.19.2 · 2026-12-25

- A failed atomic batch restores the document only, but said "the batch was undone" after steps that live elsewhere: a changed preference, a written preset, a started queue (which then encodes what else is ready). The sentence now lists the steps before the failure that are not undoable and not queries, and `queue.start` when a `start: true` parameter set the queue going. Nothing more is rolled back: a stopped job or an overwritten preset cannot be.
- Checked with the built engine (`queue.addSource` with `start`, `prefs.set`, then a failing step) and the crate's six unit tests.

