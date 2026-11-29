"""How an agent program is started on Windows, tested through the argv builder with a made-up folder and environment, so it
runs on any system."""

import os

import pytest

from app.services import agent_lookup

WIN = "win32"
MODERN_SHIM = (
    '@ECHO off\r\nGOTO start\r\n:find_dp0\r\nSET dp0=%~dp0\r\nEXIT /b\r\n:start\r\nSETLOCAL\r\nCALL :find_dp0\r\n\r\n'
    'IF EXIST "%dp0%\\node.exe" (\r\n  SET "_prog=%dp0%\\node.exe"\r\n) ELSE (\r\n  SET "_prog=node"\r\n  SET PATHEXT=%PATHEXT:;.JS;=;%\r\n)\r\n\r\n'
    'endLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "%_prog%"  "%dp0%\\node_modules\\@scope\\tool\\cli.js" %*\r\n'
)
OLD_SHIM = '@IF EXIST "%~dp0\\node.exe" (\r\n  "%~dp0\\node.exe"  "%~dp0\\node_modules\\tool\\bin\\tool.js" %*\r\n) ELSE (\r\n  node  "%~dp0\\node_modules\\tool\\bin\\tool.js" %*\r\n)\r\n'
EXE_SHIM = '@ECHO off\r\n"%~dp0\\node_modules\\tool\\bin\\tool.exe"   %*\r\n'
REFUSED = list('&|<>^()!%"') + ["\n", "\r", "\t", "\x00", "\x1b", "\x7f"]


def _file(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _env(tmp_path, **more):
    return {"COMSPEC": r"C:\Windows\System32\cmd.exe", "PATH": str(tmp_path / "empty"), **more}


def test_a_modern_npm_shim_runs_its_script_with_the_node_beside_it(tmp_path):
    shim = _file(tmp_path / "npm" / "tool.cmd", MODERN_SHIM)
    node = _file(tmp_path / "npm" / "node.exe")
    script = _file(tmp_path / "npm" / "node_modules" / "@scope" / "tool" / "cli.js")
    argv = agent_lookup.start_argv([str(shim), "--print", "a & b | c"], _env(tmp_path), WIN)
    assert argv == [str(node), str(script), "--print", "a & b | c"]


def test_an_older_npm_shim_runs_its_script_with_node_from_path(tmp_path):
    shim = _file(tmp_path / "npm" / "tool.CMD", OLD_SHIM)
    script = _file(tmp_path / "npm" / "node_modules" / "tool" / "bin" / "tool.js")
    node = _file(tmp_path / "nodejs" / "node.exe")
    env = _env(tmp_path, PATH=os.pathsep.join([str(tmp_path / "empty"), str(tmp_path / "nodejs")]))
    assert agent_lookup.start_argv([str(shim), "100%"], env, WIN) == [str(node), str(script), "100%"]


def test_a_shim_that_names_an_exe_runs_the_exe(tmp_path):
    shim = _file(tmp_path / "npm" / "tool.cmd", EXE_SHIM)
    exe = _file(tmp_path / "npm" / "node_modules" / "tool" / "bin" / "tool.exe")
    assert agent_lookup.start_argv([str(shim), "(x)"], _env(tmp_path), WIN) == [str(exe), "(x)"]


def test_a_shim_whose_script_is_missing_falls_back_to_the_interpreter(tmp_path):
    shim = _file(tmp_path / "npm" / "tool.cmd", MODERN_SHIM)
    _file(tmp_path / "npm" / "node.exe")
    env = _env(tmp_path)
    assert agent_lookup.start_argv([str(shim), "--version"], env, WIN) == [env["COMSPEC"], "/d", "/c", str(shim), "--version"]


def test_a_shim_with_no_node_falls_back_to_the_interpreter(tmp_path):
    shim = _file(tmp_path / "npm" / "tool.cmd", MODERN_SHIM)
    _file(tmp_path / "npm" / "node_modules" / "@scope" / "tool" / "cli.js")
    assert agent_lookup.start_argv([str(shim), "x"], _env(tmp_path), WIN)[:3] == [r"C:\Windows\System32\cmd.exe", "/d", "/c"]


def test_plain_words_and_spaces_pass_the_interpreter(tmp_path):
    bat = _file(tmp_path / "my tools" / "agent.bat", "@echo off\r\nrem not a shim\r\n")
    env = _env(tmp_path)
    words = [str(bat), "--resume", "fix the build please", r"C:\work\clip one.mov"]
    assert agent_lookup.start_argv(words, env, WIN) == [env["COMSPEC"], "/d", "/c", *words]


@pytest.mark.parametrize("char", REFUSED)
@pytest.mark.parametrize("spaced", [False, True])
def test_an_interpreter_argument_with_a_special_character_is_refused(tmp_path, char, spaced):
    bat = _file(tmp_path / "bin" / "agent.cmd", "@echo off\r\n")
    word = f"say {char} this" if spaced else f"say{char}this"
    with pytest.raises(agent_lookup.Refused, match="standard input or a file"):
        agent_lookup.start_argv([str(bat), word], _env(tmp_path), WIN)


@pytest.mark.parametrize("char", list("&()!%"))
def test_an_interpreter_program_path_with_a_special_character_is_refused(tmp_path, char):
    bat = _file(tmp_path / f"odd{char}dir" / "agent.bat", "@echo off\r\n")
    with pytest.raises(agent_lookup.Refused):
        agent_lookup.start_argv([str(bat), "--version"], _env(tmp_path), WIN)


def test_a_trailing_dot_still_counts_as_a_batch_file(tmp_path):
    bat = _file(tmp_path / "bin" / "agent.cmd", "@echo off\r\n")
    with pytest.raises(agent_lookup.Refused):
        agent_lookup.start_argv([str(bat) + ".", "a&b"], _env(tmp_path), WIN)


def test_an_exe_takes_any_argument_directly(tmp_path):
    exe = _file(tmp_path / "bin" / "agent.exe")
    words = [str(exe), 'a & b | "c" %PATH% ^ (d) !e!\nf']
    assert agent_lookup.start_argv(words, _env(tmp_path), WIN) == words


def test_a_refused_start_is_reported_as_not_starting(tmp_path):
    bat = _file(tmp_path / "odd&dir" / "agent.cmd", "@echo off\r\n")
    agent_lookup.forget()
    found = agent_lookup.Found("claude", "Claude Code", path=str(bat), how="path", state="found")
    checked = agent_lookup.check(found, _env(tmp_path), fresh=True, platform=WIN)
    assert checked.state == "broken"
    assert "command interpreter" in checked.error
    agent_lookup.forget()
