# Manual: Agents and Assistant

AI help in FormEncoder: agent programs in the Terminal panel, outside agents and approvals, the Assistant panel, and the command line. Every change an agent makes shows in the queue live, and the undoable ones are one step in History. Part of the [[User-Manual]]; the technical side is on [[Agents-and-MCP]].

## The Agent button and the Terminal panel

The title bar's **Agent** button has **Open Terminal**, **Start** Claude Code, Codex, Cursor, Antigravity, Grok Build, OpenCode or Ollama, **Install** (one entry per program), **Assistant**, **Agent Workspace Layout** and **Agent Activity and Setup**.

- The Terminal panel opens tabs in FormEncoder's agent workspace. A program started from its buttons already has FormEncoder's tools and skill, and works without approval prompts while its tab is open.
- A program that is missing gets an **Install** button: one click runs its maker's own installer in a new tab, with the command shown first. Agents cannot start an install.
- A plain shell tab has no agent access; a program you type there asks like any outside agent.
- The Terminal panel opens on Claude Code when it is installed and no tab is open.

## Outside agents and approvals

`./formencoder agents install` (or the Agents panel) connects Claude Code, Codex, Cursor and Antigravity for your account. In the repository, `.mcp.json`, `.codex/config.toml` and `.cursor/mcp.json` are already set.

- The first change from an outside agent asks in the window: **Deny**, **Allow once** or **Always allow** that agent. Escape refuses.
- Consequential actions (deleting, clearing or resetting, publishing to an outside service, overwriting a file, changing where a watch folder writes, typing into a terminal) wait for your approval, unless you turn on **Full faith** in the Agents panel.
- The Agents panel's **Agent activity** lists every agent tool call with its approval outcome.
- With no window open, an outside agent's changes are refused. Starting FormEncoder with `FORMENCODER_AGENTS=deny` refuses every agent's changes.

## The Assistant and providers

**Preferences, Providers** sets a language model provider: OpenCode, OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama, LM Studio, or your own OpenAI-compatible address, with a key and a model typed or picked from its list. Keys stay in your system's keychain; where there is none, in an encrypted file only you can read (on Android, sealed by the Android Keystore). A key is only ever sent to its own provider.

Turn the Assistant on there, then open **Window > Assistant** (or Agent > Assistant). Ask in words; each change lands in the queue as an undo step. Deleting, clearing, publishing and preferences stay with you.

## The command line

With FormEncoder running, from a source checkout:

```bash
./formencoder encode clip.mov --preset system/youtube-1080p
./formencoder queue
./formencoder presets youtube
./formencoder probe clip.mov
./formencoder frame out.png --output '#1' --time 2
./formencoder exec queue.start
./formencoder wait
```

Changes from the command line ask once in the window, like any outside agent.

## On Android

The Terminal panel's **Termux agents** tab starts Claude Code, Codex, OpenCode or Grok Build inside Termux, or shows the two steps that let FormEncoder use Termux. The Assistant works with any provider. See [[Manual-Android-and-Touch]].

## Related

[[Agents-and-MCP]] · [[Manual-Queue-and-Presets]]
