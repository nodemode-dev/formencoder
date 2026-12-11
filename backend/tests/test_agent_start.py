"""How an agent program is started on Windows (the family finder, agent_lookup 1.2.0), tested through the argv builder with
a made-up folder and environment, so it runs on any system and nothing is started."""

import pytest

from app.services import agent_lookup

WIN = "win32"
MODERN_SHIM = (
    '@ECHO off\r\nGOTO start\r\n:find_dp0\r\nSET dp0=%~dp0\r\nEXIT /b\r\n:start\r\nSETLOCAL\r\nCALL :find_dp0\r\n\r\n'
    'IF EXIST "%dp0%\\node.exe" (\r\n  SET "_prog=%dp0%\\node.exe"\r\n) ELSE (\r\n  SET "_prog=node"\r\n  SET PATHEXT=%PATHEXT:;.JS;=;%\r\n)\r\n\r\n'
    'endLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "%_prog%"  "%dp0%\\node_modules\\@scope\\tool\\cli.js" %*\r\n'
)
OLD_SHIM = '@IF EXIST "%~dp0\\node.exe" (\r\n  "%~dp0\\node.exe"  "%~dp0\\node_modules\\tool\\bin\\tool.js" %*\r\n) ELSE (\r\n  node  "%~dp0\\node_modules\\tool\\bin\\tool.js" %*\r\n)\r\n'
PNPM_SHIM = (
    '@SETLOCAL\r\n@IF NOT DEFINED NODE_PATH (\r\n  @SET "NODE_PATH=C:\\pnpm\\global\\5\\node_modules"\r\n) ELSE (\r\n'
    '  @SET "NODE_PATH=%NODE_PATH%;C:\\pnpm\\global\\5\\node_modules"\r\n)\r\n@IF EXIST "%~dp0\\node.exe" (\r\n'
    '  "%~dp0\\node.exe"  "%~dp0\\global\\5\\node_modules\\tool\\cli.js" %*\r\n) ELSE (\r\n'
    '  @SET PATHEXT=%PATHEXT:;.JS;=;%\r\n  node  "%~dp0\\global\\5\\node_modules\\tool\\cli.js" %*\r\n)\r\n'
)
BUN_SHIM = '@"%~dp0\\bun.exe" "%~dp0\\install\\global\\node_modules\\tool\\cli.js" %*\r\n'
EXE_SHIM = '@ECHO off\r\n"%~dp0\\node_modules\\tool\\bin\\tool.exe"   %*\r\n'
REFUSED = list('&|<>^()!%"') + ["\n", "\r", "\t", "\x00", "\x1b", "\x7f"]
COMSPEC = r"C:\Windows\System32\cmd.exe"


def _file(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _env(tmp_path, **more):
    return {"COMSPEC": COMSPEC, "PATH": str(tmp_path / "empty"), **more}


def _which(monkeypatch, found):
    """shutil.which on this system would look for node, not node.exe, so the test says what PATH holds."""
    monkeypatch.setattr(agent_lookup.shutil, "which", lambda name, path=None: found.get(name))


def test_a_modern_npm_shim_runs_its_script_with_the_node_beside_it(tmp_path):
    shim = _file(tmp_path / "npm" / "tool.cmd", MODERN_SHIM)
    node = _file(tmp_path / "npm" / "node.exe")
    script = _file(tmp_path / "npm" / "node_modules" / "@scope" / "tool" / "cli.js")
    argv = agent_lookup.start_argv([str(shim), "--print", "a & b | c"], _env(tmp_path), WIN)
    assert argv == [str(node), str(script), "--print", "a & b | c"]


@pytest.mark.parametrize("name", ["tool.CMD", "tool.Cmd", "tool.cmd.", "tool.cmd ", "tool.bat"])
def test_an_older_npm_shim_in_any_letter_case_runs_its_script_with_node_from_path(tmp_path, monkeypatch, name):
    shim = _file(tmp_path / "npm" / name, OLD_SHIM)
    script = _file(tmp_path / "npm" / "node_modules" / "tool" / "bin" / "tool.js")
    node = str(tmp_path / "nodejs" / "node.exe")
    _which(monkeypatch, {"node": node})
    assert agent_lookup.start_argv([str(shim), "100%"], _env(tmp_path), WIN) == [node, str(script), "100%"]


def test_a_pnpm_shim_that_sets_node_path_runs_its_script(tmp_path, monkeypatch):
    shim = _file(tmp_path / "pnpm" / "claude.CMD", PNPM_SHIM)
    script = _file(tmp_path / "pnpm" / "global" / "5" / "node_modules" / "tool" / "cli.js")
    _which(monkeypatch, {})
    node = _file(tmp_path / "pnpm" / "node.exe")
    assert agent_lookup.start_argv([str(shim), 'a "quoted" & piped'], _env(tmp_path), WIN) == [str(node), str(script), 'a "quoted" & piped']


def test_a_bun_shim_runs_its_script_with_the_bun_beside_it(tmp_path, monkeypatch):
    _which(monkeypatch, {})
    shim = _file(tmp_path / "bun" / "tool.cmd", BUN_SHIM)
    script = _file(tmp_path / "bun" / "install" / "global" / "node_modules" / "tool" / "cli.js")
    bun = _file(tmp_path / "bun" / "bun.exe")
    assert agent_lookup.start_argv([str(shim), "(x)"], _env(tmp_path), WIN) == [str(bun), str(script), "(x)"]


def test_a_shim_whose_lines_name_different_runners_is_not_followed(tmp_path, monkeypatch):
    _which(monkeypatch, {})
    shim = _file(tmp_path / "tool.cmd", '"%~dp0\\node.exe" "%~dp0\\cli.js" %*\r\nbun "%~dp0\\cli.js" %*\r\n')
    _file(tmp_path / "cli.js")
    _file(tmp_path / "node.exe")
    assert agent_lookup.shim_target(str(shim), {}) is None


def test_a_launcher_that_sets_its_own_variables_is_not_read_as_a_shim(tmp_path):
    shim = _file(tmp_path / "bin" / "agy.cmd", '@echo off\r\nset ELECTRON_RUN_AS_NODE=1\r\n"%~dp0..\\App.exe" %*\r\n')
    _file(tmp_path / "App.exe")
    assert agent_lookup.shim_target(str(shim), {}) is None


def test_a_shim_that_names_an_exe_runs_the_exe(tmp_path):
    shim = _file(tmp_path / "npm" / "tool.cmd", EXE_SHIM)
    exe = _file(tmp_path / "npm" / "node_modules" / "tool" / "bin" / "tool.exe")
    assert agent_lookup.start_argv([str(shim), "(x)"], _env(tmp_path), WIN) == [str(exe), "(x)"]


def test_a_shim_whose_script_is_missing_falls_back_to_the_interpreter(tmp_path):
    shim = _file(tmp_path / "npm" / "tool.cmd", MODERN_SHIM)
    _file(tmp_path / "npm" / "node.exe")
    assert agent_lookup.start_argv([str(shim), "--version"], _env(tmp_path), WIN) == [COMSPEC, "/c", str(shim), "--version"]


def test_a_shim_with_no_node_falls_back_to_the_interpreter(tmp_path, monkeypatch):
    _which(monkeypatch, {})
    shim = _file(tmp_path / "npm" / "tool.cmd", MODERN_SHIM)
    _file(tmp_path / "npm" / "node_modules" / "@scope" / "tool" / "cli.js")
    assert agent_lookup.start_argv([str(shim), "x"], _env(tmp_path), WIN) == [COMSPEC, "/c", str(shim), "x"]


def test_plain_words_pass_the_interpreter_after_a_program_path_without_spaces(tmp_path):
    bat = _file(tmp_path / "tools" / "agent.bat", "@echo off\r\nrem not a shim\r\n")
    words = [str(bat), "--resume", "fix the build please", r"C:\work\clip one.mov", "user@host"]
    assert agent_lookup.start_argv(words, _env(tmp_path), WIN) == [COMSPEC, "/c", *words]


def test_a_program_path_with_a_space_may_not_be_followed_by_a_spaced_or_empty_word_or_hold_an_at_sign():
    spaced = "C:\\Users\\A B\\npm\\tool.cmd"
    env = {"COMSPEC": COMSPEC}
    assert agent_lookup.start_argv([spaced, "--version"], env, WIN) == [COMSPEC, "/c", spaced, "--version"]
    for words in ([spaced, "two words"], [spaced, ""], [spaced, "tab\there"], ["C:\\Users\\a@b c\\tool.cmd"]):
        with pytest.raises(agent_lookup.CommandLineRefused, match="standard input or a file"):
            agent_lookup.start_argv(words, env, WIN)


@pytest.mark.parametrize("char", REFUSED)
@pytest.mark.parametrize("spaced", [False, True])
def test_an_interpreter_argument_with_a_special_character_is_refused(tmp_path, char, spaced):
    bat = _file(tmp_path / "bin" / "agent.cmd", "@echo off\r\n")
    word = f"say {char} this" if spaced else f"say{char}this"
    with pytest.raises(agent_lookup.CommandLineRefused, match="standard input or a file"):
        agent_lookup.start_argv([str(bat), word], _env(tmp_path), WIN)


@pytest.mark.parametrize("char", list("&()!%"))
def test_an_interpreter_program_path_with_a_special_character_is_refused(tmp_path, char):
    bat = _file(tmp_path / f"odd{char}dir" / "agent.bat", "@echo off\r\n")
    with pytest.raises(agent_lookup.CommandLineRefused, match="path of this program"):
        agent_lookup.start_argv([str(bat), "--version"], _env(tmp_path), WIN)


@pytest.mark.parametrize("suffix", [".", " ", "::$DATA"])
def test_a_trailing_dot_space_or_stream_name_still_counts_as_a_batch_file(tmp_path, suffix):
    bat = _file(tmp_path / "bin" / "agent.cmd", "@echo off\r\n")
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([str(bat) + suffix, "a&b"], _env(tmp_path), WIN)


def test_an_exe_takes_any_argument_directly(tmp_path):
    exe = _file(tmp_path / "bin" / "agent.exe")
    words = [str(exe), 'a & b | "c" %PATH% ^ (d) !e!\nf']
    assert agent_lookup.start_argv(words, _env(tmp_path), WIN) == words


def test_the_refusal_is_an_os_error_and_a_check_reports_it_as_not_starting(tmp_path):
    assert issubclass(agent_lookup.CommandLineRefused, OSError)
    bat = _file(tmp_path / "odd&dir" / "agent.cmd", "@echo off\r\n")
    agent_lookup.forget()
    found = agent_lookup.Found("claude", "Claude Code", path=str(bat), how="path", state="found")
    checked = agent_lookup.check(found, _env(tmp_path), fresh=True, platform=WIN)
    assert checked.state == "broken"
    assert "command interpreter" in checked.error
    agent_lookup.forget()
