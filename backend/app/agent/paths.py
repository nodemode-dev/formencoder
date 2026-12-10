from __future__ import annotations

import json
import os
import re
from pathlib import Path

from ..core import config

FILE_NAME = "agent-folders.json"
MAX_FOLDERS = 50
PATH_KEYS = frozenset({"path", "paths", "folder", "file", "files", "dir", "cwd", "dest", "destination", "target", "outputFolder", "outputPath", "transcodeFolder", "logFolder", "reportFolder"})
RELATIVE = "{arg} must be an absolute path ({value!r} is relative); give the full path."
ODD = "{arg} must be a plain absolute path without surrounding spaces, ~user or network share forms ({value!r}); give the full path."
REF_KEYS = frozenset({"output", "outputs", "item", "items", "refs", "preset", "watch", "id", "fromOutput", "to"})
REF_REFUSED = ("{arg} is the result reference {value!r}; outside agents may use $N references only as the value of {keys}. "
               "Read the result first and pass the value itself.")
URL_REFUSED = ("{arg} is {value!r}, an address rather than a file on this computer; give files as plain absolute paths "
               "(web addresses only in url or endpoint arguments).")
PARENT_REFUSED = "{arg} has a .. part ({value!r}); give the full path without .. parts."
FREE_TEXT_KEYS = frozenset({"text", "title", "name", "comment", "description", "label", "message", "note", "notes", "caption", "query",
                            "filter", "command", "tags"})
URL_KEYS = frozenset({"url", "endpoint", "href", "webhook"})
_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")
_SCHEME = re.compile(r"^[A-Za-z0-9+.-]*[A-Za-z][A-Za-z0-9+.-]*[:,]")
_DRIVE_ROOT = re.compile(r"^[A-Za-z]:\\")
_PARENT = re.compile(r"(?:^|[\\/])\.\.(?:[\\/]|$)")
_REF = re.compile(r"^\$\d+")


def agent_dir() -> Path:
    path = config.data_dir() / "agent-workspace"
    path.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            path.chmod(0o700)
        except OSError:
            pass
    return path


def _store() -> Path:
    return config.data_dir() / FILE_NAME


def chosen() -> list[str]:
    try:
        found = json.loads(_store().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    folders = found.get("agentFolders") if isinstance(found, dict) else None
    return [f for f in folders if isinstance(f, str) and os.path.isabs(f)][:MAX_FOLDERS] if isinstance(folders, list) else []


def choose(folders) -> list[str]:
    """Window only: the folders outside agents may use without a question."""
    if not isinstance(folders, list) or len(folders) > MAX_FOLDERS or not all(isinstance(f, str) and f.strip() for f in folders):
        raise ValueError(f"agentFolders is a list of at most {MAX_FOLDERS} absolute folder paths")
    if any(f != f.strip() or _PARENT.search(f) for f in folders):
        raise ValueError("agentFolders holds plain absolute folder paths, without surrounding spaces or .. parts")
    clean = [os.path.expanduser(f) for f in folders]
    if not all(os.path.isabs(f) for f in clean):
        raise ValueError("agentFolders holds absolute folder paths only")
    _store().write_text(json.dumps({"agentFolders": clean}, indent=2), encoding="utf-8")
    return clean


def granted() -> list[str]:
    return [str(agent_dir()), str(config.data_dir() / "imports"), *chosen()]


def _real(path: str) -> str:
    return os.path.realpath(os.path.expanduser(path))


def inside(path: str, folders: list[str] | None = None) -> bool:
    real = _real(path)
    tools_bin = _real(str(agent_dir() / "bin"))
    if real == tools_bin or real.startswith(tools_bin + os.sep):
        return False
    for folder in folders if folders is not None else granted():
        root = _real(folder)
        if real == root or real.startswith(root.rstrip(os.sep) + os.sep):
            return True
    return False


def looks_absolute(value: str) -> bool:
    return value.startswith(("/", "~/", "\\")) or bool(_DRIVE.match(value))


def _leaf(key: str | None) -> str | None:
    return key.rsplit(".", 1)[-1] if isinstance(key, str) else None


def touched(args) -> list[tuple[str, str]]:
    """(argument name, value) for every string under a path-like key (the last part of a dotted key), and every string
    anywhere that looks like an absolute path, at any depth."""
    found: list[tuple[str, str]] = []

    def walk(value, key: str | None) -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, str(k))
        elif isinstance(value, list):
            for v in value:
                walk(v, key)
        elif isinstance(value, str) and value.strip() and (_leaf(key) in PATH_KEYS or looks_absolute(value.strip())):
            found.append((key or "value", value))

    walk(args, None)
    return found


def _strings(args) -> list[tuple[str | None, str]]:
    found: list[tuple[str | None, str]] = []

    def walk(value, key: str | None) -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, str(k))
        elif isinstance(value, list):
            for v in value:
                walk(v, key)
        elif isinstance(value, str):
            found.append((key, value))

    walk(args, None)
    return found


def address_refusal(args) -> str | None:
    """ffmpeg treats a leading name followed by : or , as a protocol (file:, concat:, pipe:, data:, subfile,,...) and the
    engine resolves relative paths, so every string that is not free text is checked as given: no such prefix (except a
    drive root such as C:\\, and web addresses in url arguments), no .. parts. Numbers such as 16:9 or 00:00:05 pass."""
    for key, value in _strings(args):
        leaf = _leaf(key)
        if leaf in FREE_TEXT_KEYS:
            continue
        web = leaf in URL_KEYS and value.lower().startswith(("https://", "http://"))
        if _SCHEME.match(value) and not web and not _DRIVE_ROOT.match(value):
            return URL_REFUSED.format(arg=key or "value", value=value)
        if _PARENT.search(value) and not web:
            return PARENT_REFUSED.format(arg=key or "value", value=value)
    return None


def check(args) -> tuple[str | None, list[str]]:
    """A refusal for an address, a .. part, or a relative or oddly written path, else the paths outside the granted folders
    (compared by real path, so a link inside a granted folder that points outside counts as outside)."""
    refused = address_refusal(args)
    if refused:
        return refused, []
    folders = granted()
    outside: list[str] = []
    for key, value in touched(args):
        if value != value.strip() or (value.startswith("~") and not value.startswith("~/")) or value.startswith("\\\\"):
            return ODD.format(arg=key, value=value), []
        if not os.path.isabs(os.path.expanduser(value)):
            return RELATIVE.format(arg=key, value=value), []
        if not inside(value, folders) and value not in outside:
            outside.append(value)
    return None, outside


def refs_refusal(args) -> str | None:
    """Agents may use a $N.key result reference only as a whole id value; anywhere else it would be resolved after these checks."""
    def walk(value, key: str | None) -> str | None:
        if isinstance(value, dict):
            for k, v in value.items():
                found = walk(v, str(k))
                if found:
                    return found
        elif isinstance(value, list):
            for v in value:
                found = walk(v, key)
                if found:
                    return found
        elif isinstance(value, str) and value.startswith("$") and _REF.match(value) and _leaf(key) not in REF_KEYS:
            return REF_REFUSED.format(arg=key or "value", value=value, keys=", ".join(sorted(REF_KEYS)))
        return None

    return walk(args, None)
