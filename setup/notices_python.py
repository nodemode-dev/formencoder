"""The Python packages frozen into the engine: the names in backend/requirements.txt and requirements_macos.txt (build-only
tools left out) and everything they require on macOS, Linux or Windows, extras included where a requirement asks for
them. A package is read from the interpreter running this script, or from a wheel in the folder given with --wheels, so a
package needed only on another platform can still be described."""

import email.message
import glob
import hashlib
import importlib.metadata as md
import os
import re
import zipfile
from typing import Dict, List, Optional, Set, Tuple

REQUIREMENTS = ("backend/requirements.txt", "backend/requirements_macos.txt")
BUILD_ONLY = {"maturin", "pyinstaller"}
TARGETS = (
    {"sys_platform": "darwin", "platform_system": "Darwin", "os_name": "posix", "python_version": "3.12",
     "python_full_version": "3.12.0", "platform_python_implementation": "CPython", "implementation_name": "cpython",
     "platform_machine": "arm64"},
    {"sys_platform": "linux", "platform_system": "Linux", "os_name": "posix", "python_version": "3.12",
     "python_full_version": "3.12.0", "platform_python_implementation": "CPython", "implementation_name": "cpython",
     "platform_machine": "x86_64"},
    {"sys_platform": "win32", "platform_system": "Windows", "os_name": "nt", "python_version": "3.12",
     "python_full_version": "3.12.0", "platform_python_implementation": "CPython", "implementation_name": "cpython",
     "platform_machine": "AMD64"},
)
LICENCE_NAME = re.compile(r"^(licen[cs]e|copying|notice|authors|copyright)", re.IGNORECASE)
LICENCE_DIR = re.compile(r"(^|/)licen[cs]es?/", re.IGNORECASE)
CODE_SUFFIXES = (".py", ".pyc", ".pyi", ".so", ".dylib", ".pyd", ".dll")
ROOT_LINE = re.compile(r"\s*([A-Za-z0-9._-]+)\s*(\[([A-Za-z0-9_,\s-]+)\])?\s*(==\s*([^\s;#]+))?")


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


class Dist:
    """One distribution's name, version, metadata and licence files, read from an install or from a wheel."""

    def __init__(self, metadata: email.message.Message, files: List[Tuple[str, str]]) -> None:
        self.metadata, self.files = metadata, files
        self.name, self.version = norm(metadata["Name"]), metadata["Version"]
        self.requires = metadata.get_all("Requires-Dist") or []


def _keep(text: str) -> bool:
    base = text.rsplit("/", 1)[-1]
    return not text.endswith(CODE_SUFFIXES) and bool(LICENCE_NAME.match(base) or LICENCE_DIR.search(text))


def _unique(files: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
    seen, picked = set(), []
    for name, body in files:
        digest = hashlib.sha256(body.encode()).hexdigest()
        if digest not in seen:
            seen.add(digest)
            picked.append((name, body))
    return picked


def installed(name: str) -> Optional[Dist]:
    try:
        dist = md.distribution(name)
    except md.PackageNotFoundError:
        return None
    files = []
    for path in sorted(dist.files or [], key=str):
        text = str(path).replace("\\", "/")
        if _keep(text):
            try:
                files.append((text, dist.locate_file(path).read_text(encoding="utf-8", errors="replace")))
            except OSError:
                continue
    return Dist(dist.metadata, _unique(files))


def from_wheels(folder: Optional[str]) -> Dict[str, Dist]:
    found: Dict[str, Dist] = {}
    for wheel in sorted(glob.glob(os.path.join(folder, "*.whl"))) if folder else []:
        with zipfile.ZipFile(wheel) as archive:
            names = archive.namelist()
            meta_name = next(n for n in names if re.match(r"^[^/]+\.dist-info/METADATA$", n))
            metadata = email.message_from_bytes(archive.read(meta_name))
            files = [(n, archive.read(n).decode("utf-8", "replace")) for n in sorted(names) if _keep(n) and not n.endswith("/")]
        dist = Dist(metadata, _unique(files))
        found[dist.name] = dist
    return found


def requirement_roots(repo: str) -> Dict[str, Tuple[Optional[str], Set[str]]]:
    roots: Dict[str, Tuple[Optional[str], Set[str]]] = {}
    for rel in REQUIREMENTS:
        with open(os.path.join(repo, rel), encoding="utf-8") as handle:
            for line in handle:
                match = ROOT_LINE.match(line.split("#", 1)[0])
                if match and norm(match.group(1)) not in BUILD_ONLY:
                    extras = {e.strip() for e in (match.group(3) or "").split(",") if e.strip()}
                    roots[norm(match.group(1))] = (match.group(5), extras)
    return roots


def _wanted(requirement: str, extras: Set[str]) -> Optional[Tuple[str, Set[str]]]:
    from packaging.requirements import Requirement

    parsed = Requirement(requirement)
    if parsed.marker is not None:
        options = [""] + sorted(extras)
        if not any(parsed.marker.evaluate({**target, "extra": extra}) for target in TARGETS for extra in options):
            return None
    return norm(parsed.name), set(parsed.extras)


def closure(roots: Dict[str, Tuple[Optional[str], Set[str]]], wheels: Dict[str, Dist], missing: Set[str]) -> Dict[str, Dist]:
    """Every distribution the roots need on some platform; names that cannot be read here are added to missing."""
    found: Dict[str, Dist] = {}
    asked: Dict[str, Set[str]] = {}
    queue = [(name, extras) for name, (_pin, extras) in roots.items()]
    while queue:
        name, extras = queue.pop()
        if name in found and extras <= asked.get(name, set()):
            continue
        asked[name] = asked.get(name, set()) | extras
        dist = found.get(name) or installed(name) or wheels.get(name)
        if dist is None:
            missing.add(name)
            continue
        found[name] = dist
        for requirement in dist.requires:
            wanted = _wanted(requirement, asked[name])
            if wanted:
                queue.append(wanted)
    return found


def licence_of(dist: Dist) -> str:
    meta = dist.metadata
    for value in (meta.get("License-Expression"), meta.get("License")):
        if value and len(value) < 120 and "\n" not in value.strip():
            return value.strip()
    classifiers = [c.rsplit("::", 1)[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    return ", ".join(classifiers) or "see the licence text"


def source_of(dist: Dist) -> str:
    meta = dist.metadata
    urls = [u.split(",", 1)[-1].strip() for u in meta.get_all("Project-URL") or []]
    return meta.get("Home-page") or (urls[0] if urls else f"https://pypi.org/project/{meta['Name']}/")
