import os
import re
import secrets
import shutil
from collections.abc import AsyncIterator
from pathlib import Path

from ..core import config

MAX_BYTES = 1 << 30
SPARE_BYTES = 64 << 20
NAME_BYTES = 200
SOUND = (".aac", ".ac3", ".eac3", ".mp3", ".wav")
_UNSAFE = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]')
_FRAMES = re.compile(r"%0\d*d")
_PART = re.compile(r"\.fe-part(\.[^.]+)?$")


class TooBig(Exception):
    pass


def folder() -> Path:
    return config.data_dir() / "Outbox"


def clear() -> None:
    shutil.rmtree(folder(), ignore_errors=True)


def safe_name(name: str, fallback: str = "file") -> str:
    clean = _UNSAFE.sub("_", name).strip(" .") or fallback
    stem, ext = os.path.splitext(clean)
    if len(ext.encode()) > 20:
        stem, ext = clean, ""
    return stem.encode()[:NAME_BYTES - len(ext.encode())].decode("utf-8", "ignore").rstrip(" .") + ext


def _batch() -> Path:
    place = folder() / secrets.token_hex(8)
    place.mkdir(parents=True)
    return place


def drop(path: str) -> None:
    root = folder().resolve()
    target = Path(path).resolve()
    if root in target.parents:
        shutil.rmtree(root / target.relative_to(root).parts[0], ignore_errors=True)


async def put(name: str, chunks: AsyncIterator[bytes]) -> Path:
    place = _batch()
    target = place / safe_name(name)
    total = 0
    try:
        with target.open("wb") as out:
            async for chunk in chunks:
                total += len(chunk)
                if total > MAX_BYTES:
                    raise TooBig
                out.write(chunk)
    except BaseException:
        shutil.rmtree(place, ignore_errors=True)
        raise
    return target


def _ours(raw: str) -> Path:
    path = Path(raw)
    home = config.data_dir().resolve()
    real = path.resolve()
    if home not in real.parents:
        raise ValueError(f"{path.name} is not one of the files FormEncoder made or brought in")
    if real.parent == home and not real.is_dir():
        raise ValueError(f"{path.name} belongs to FormEncoder itself")
    return path


def _frames(pattern: Path) -> list[Path]:
    head, _, tail = _FRAMES.sub("\0", pattern.name, count=1).partition("\0")
    want = re.compile(re.escape(head) + r"\d+" + re.escape(tail))
    return sorted(p for p in pattern.parent.iterdir() if want.fullmatch(p.name)) if pattern.parent.is_dir() else []


def output_files(row: dict) -> tuple[str, list[Path]]:
    raw = str(row.get("path") or "")
    if row.get("status") != "done" or not raw:
        raise ValueError(f"{row.get('name') or 'That output'} has not been encoded yet")
    path = _ours(raw)
    if _FRAMES.search(path.name):
        stem = _FRAMES.split(path.name)[0].rstrip("_.- ") or "Frames"
        found = _frames(path)
    else:
        stem = path.stem if path.is_file() else path.name
        found = [path] if path.exists() else []
        if path.is_file() and int(row.get("count") or 1) > 1:
            found += [p for p in (path.with_suffix(ext) for ext in SOUND) if p != path and p.is_file()]
    if not found:
        raise ValueError(f"{path.name} is no longer in FormEncoder. Encode it again.")
    beside = [*(row.get("sidecars") or []), *([row["loudnessReport"]] if row.get("loudnessReport") else [])]
    found += [p for p in (_ours(str(b)) for b in beside) if p.is_file() and p not in found]
    return stem, found


def _size(path: Path) -> int:
    if path.is_dir():
        return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
    return path.stat().st_size


def _free(place: Path, name: str, taken: set[str]) -> Path:
    stem, ext = os.path.splitext(name)
    tried, n = name, 2
    while tried.lower() in taken:
        tried = f"{stem} ({n}){ext}"
        n += 1
    taken.add(tried.lower())
    return place / tried


def gather(groups: list[tuple[str, list[Path]]]) -> dict:
    """One file is saved from where it lies. Several are copied into one outbox folder, because the shell copies out whole folders."""
    every = [p for _, files in groups for p in files]
    if len(every) == 1:
        return {"path": str(every[0]), "name": every[0].name, "folder": every[0].is_dir()}
    need = sum(_size(p) for p in every)
    if need + SPARE_BYTES > shutil.disk_usage(config.data_dir()).free:
        raise ValueError(f"Saving {len(every)} files together needs {need / (1 << 30):.1f} GB of free space on this device. Save them one at a time.")
    batch = _batch()
    try:
        top = batch / safe_name(groups[0][0] if len(groups) == 1 else "FormEncoder")
        top.mkdir()
        taken: set[str] = set()
        for stem, files in groups:
            apart = len(groups) > 1 and len(files) > 1
            place = _free(top, safe_name(stem), taken) if apart else top
            place.mkdir(exist_ok=True)
            names = set() if apart else taken
            for p in files:
                target = _free(place, p.name, names)
                if p.is_dir():
                    shutil.copytree(p, target, ignore=lambda _, names: [n for n in names if _PART.search(n)])
                else:
                    shutil.copyfile(p, target)
    except BaseException:
        shutil.rmtree(batch, ignore_errors=True)
        raise
    return {"path": str(top), "name": top.name, "folder": True}


def pick(paths: list[str]) -> list[tuple[str, list[Path]]]:
    groups = []
    for raw in paths:
        path = _ours(raw)
        found = _frames(path) if _FRAMES.search(path.name) else [path] if path.exists() else []
        if not found:
            raise ValueError(f"{path.name} is no longer in FormEncoder")
        groups.append((_FRAMES.split(path.name)[0].rstrip("_.- ") or "Frames" if len(found) > 1 else path.stem, found))
    return groups
