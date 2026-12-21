# Agents and MCP

formencoder's engine exposes every command to agents through MCP, the same commands the menus and buttons run. Changes appear in the window live, and the undoable ones are one step in History. The server speaks two transports: stdio through `./formencoder run mcp` (`mcp` and `--mcp` mean the same, and the installed app takes `run mcp` too; it answers `initialize` and the lists at once, starts the engine for the first tool call when it is not running, and with `--check` prints the version and the number of tools) and Streamable HTTP at `http://127.0.0.1:8270/mcp` on the engine.

## Layout

| Path | What lives there |
| --- | --- |
| `backend/app/routers/mcp.py` | The `/mcp` endpoint |
| `backend/app/agent/tools.py` | The 29 curated tools, one tool per engine command, profiles, resources and prompts |
| `backend/app/agent/consent.py`, `approvals.py` | Tab tokens, approvals asked in the window, Allow Always |
| `backend/app/agent/stdio.py`, `setup/mcp_stdio.py` | The stdio transport and its `--profile` option |
| `backend/app/agent/connect.py` | `./formencoder agents install` for Claude Code, Codex, Cursor and Antigravity |
| `backend/app/agent/cli.py`, `setup/fe.py` | The command line |
| `backend/app/services/agent_programs.py`, `agent_lookup.py`, `agent_extra.py` | Finding, installing and starting Claude Code, Codex, Cursor, Antigravity, Grok Build, OpenCode and Ollama in Terminal tabs |
| `backend/app/routers/assistant.py`, `backend/app/services/providers.py`, `frontend/src/panels/assistant.ts` | The Assistant panel and its language model providers |
| `backend/app/functions/`, `form-functions.json` | Form functions for NodeMode graphs |
| `setup/agents.py` | `agents sync` (skill references and `agents/manifest.json`), `install`, `status` |
| `.claude/skills/formencoder-harness/`, `.claude/skills/formencoder-skillset/` | The skills |

## Three ways in

- **In formencoder**: the Terminal panel (or the Agent workspace) opens tabs in formencoder's agent workspace. Its Claude Code, Codex, Cursor, Antigravity, Grok Build and OpenCode buttons each start that agent in a tab of its own, and an Ollama tab runs the model chosen for Ollama; a missing program gets an Install button that runs its maker's installer in a tab. An agent tab already has formencoder's MCP server (named `formencoder_tab` there) and the `formencoder-harness` skill, and works without permission prompts while its tab is open. A plain shell tab carries no agent access: a program typed there asks like any outside agent.
- **From the repository**: `.mcp.json`, `.codex/config.toml` and `.cursor/mcp.json` run `./formencoder mcp`, the same as `run mcp`. The first change asks once in the formencoder window: Allow, Allow Always or Don't Allow.
- **From anywhere**: `./formencoder agents install` (or the Agents panel) adds the MCP server and the skill to your Claude Code, Codex and Cursor setup, and the MCP server to Antigravity's (`~/.gemini/config/mcp_config.json`).

`FORMENCODER_AGENTS=deny` refuses every change from every agent, whatever was allowed before, Terminal agents included; reads still work. Any other value, `allow` included, means the stored choice decides (ask by default). Only the person, in the formencoder window, can allow an outside agent, so an unattended outside agent with no window open is refused its changes; start it from the Terminal panel instead.

## The tools

29 curated tools: `status`, `list_commands`, `describe_command`, `execute`, `batch`, `probe`, `encode`, `queue`, `export_settings`, `preview_frame`, `contact_sheet`, `wait`, `verify`, `presets`, `formats`, `watch_folder`, `family`, `log`, `history`, `ui`, `guide`, `approval_status`, `terminal_list`, `terminal_open`, `terminal_send`, `terminal_read`, `terminal_close`, `extensions_list`, `extension_command`. The core profile (`--profile core`, Cursor and Antigravity) lists these 29; the full profile (`--profile full`, Claude Code and Codex) adds one tool per engine command, such as `queue_add_source`, 123 tools in all as `agents/manifest.json` lists them; `--profile core,queue,preset` adds only those namespaces, and over HTTP `?profile=` does the same. Every tool can be called by name whatever the profile. `.claude/skills/formencoder-harness/references/tools.md` and `commands.md` are generated from the engine and list them. The server also offers resources (`formencoder://status`, `queue`, `presets`, `formats` and more) and prompts (`workflow`, `youtube_version`, `broadcast_master`, `proxies`, `review_copy`). `encode` queues, encodes, waits and verifies in one call; `preview_frame` and `contact_sheet` render frames through an output's exact settings so an agent looks before it encodes; `verify` probes the file against its settings.

## The skill

`.claude/skills/formencoder-harness` (mirrored to `.agents/skills`) teaches the loop: status, probe, choose a preset by destination, queue, look, encode, verify. Its sub-skills cover the queue and presets, export settings, effects and loudness, captions and metadata, watch folders and ingest, the form family bridge, publish, verification, the window and recipes for common deliveries. Its `references/` hold the commands, tools, presets and formats, generated from the engine by `./formencoder agents sync`.

## The command line

`./formencoder encode FILE --preset system/youtube-1080p`, `queue`, `exec ID 'JSON'`, `batch 'JSON'`, `commands FILTER`, `describe ID`, `presets QUERY`, `probe FILE`, `frame OUT.png --output '#1' --time 2`, `wait`, `extensions`, `extension ID COMMAND --args 'JSON'`.

## Form functions

`form-functions.json` at the repository root lists formencoder's Form functions: window-free, server-free callables a graph (NodeMode's hub) runs as nodes. Each is `fn(inputs, params, out_dir) -> dict` in `backend/app/functions`, takes local file paths in, writes only inside `out_dir`, and returns each output's path.

- `encode` (`app.functions:encode`): one video or audio file in (`media`), the same file encoded with a formencoder preset out (`media`). `params.preset` is required and must be one of the presets in the manifest's enum: the encode presets that write one video or audio file with FFmpeg alone (no stills, image sequences, DCP, P2 or AS-10/AS-11). `params.settings` is an optional export settings patch merged over the preset, as `queue.addSource` takes it, limited to an allowlist of fields that name no file: picture size, rate and quality, audio rate, channels and bitrate, fast start, range, crop, rotation, scaling and loudness normalisation. No field takes a free string: each string is one of the engine's own values (the manifest lists them) and each number has bounds. Anything else (a LUT, an overlay image, a caption source, a report folder, publish, plug-ins, the output name, the format or codec) is refused with an error, not dropped. The output's extension follows the preset's container; `outputs[0].by_param.preset` gives each preset's kind and extension.
- It runs the engine's own queue path (`queue.addSource`, `queue.start`, `encode.report`, `encode.verify`) on a headless engine with a private, temporary data folder, so it never touches the person's queue, presets or preferences, and fails when the output does not verify.
- Suggested defaults: `system/webm-vp9-1080p` for web video (VP9 is in the LGPL FFmpeg on every host; the H.264 presets such as `system/match-source-medium` need a hardware encoder or OpenH264) and `system/aac-256` for audio only.

From a shell, in `backend` with the engine venv:

```
python -m app.functions run encode --inputs '{"media": "clip.mp4"}' --params '{"preset": "system/aac-256"}' --out out
python -m app.functions manifest --check
```

`run` prints the result as one JSON line (or `{"error"}` and exit 1). After changing presets or formats, `python -m app.functions manifest --write` rebuilds `form-functions.json` from the engine; `backend/tests/test_functions.py` fails while it drifts.

## Extensions

`extensions_list` and `extension_command` reach the extensions loaded in the window (see [[Manual-Extensions-and-Plug-ins]]). Extension commands run in the open window, so they need one, and the first run of an extension version asks the person there.

## Grok Build, OpenCode and Ollama

A Grok Build tab finds formencoder's tools in a `.mcp.json` of its own folder, and an OpenCode tab in its own `opencode.json`, each with the tab's own access that ends when the tab closes. `FORMENCODER_GROK_BIN` names the Grok Build program when it is somewhere unusual. `./formencoder agents install` sets up Claude Code, Codex, Cursor and Antigravity only; start Grok Build and OpenCode from the Terminal panel. On Android, agents run in Termux instead ([[Android]]).

## The contract

1. Every capability is an engine command in `native/fencoder-commands`, with its MCP name and annotations there; a tool for it appears by itself in the full profile.
2. After changing commands, formats, presets or tools, run `./formencoder agents sync`; CI runs `./formencoder agents sync --check`, and `backend/tests/test_functions.py` fails while `form-functions.json` drifts.
3. Changes an agent makes go through the same dispatcher as the window, so they undo the same way and need the same approval.
4. Agents cannot start an install, and deleting, clearing, publishing and preferences stay with the person in the Assistant.

## Related

[[Architecture]] · [[Engine-Service]] · [[Manual-Agents-and-Assistant]]
