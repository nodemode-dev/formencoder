"""The parts of formencoder that are not Python packages or crates: the npm packages built into the window, the fonts
compiled into fe_core, the FFmpeg build in the desktop bundle, OpenH264 (downloaded from Cisco on request) and the
delivery tools the release builds from pinned sources."""

import json
import os
import re
import sys
from typing import List, Tuple

LICENCE_NAME = re.compile(r"^(licen[cs]e|copying|notice|authors|copyright)", re.IGNORECASE)
FONTS = (
    ("inter-medium", "Inter", "OFL-1.1", "https://github.com/rsms/inter", "native/fencoder-core/assets/fonts/Inter-LICENSE.txt"),
    ("dejavu-sans-mono", "DejaVu", "Bitstream-Vera AND LicenseRef-DejaVu", "https://dejavu-fonts.github.io/",
     "native/fencoder-core/assets/fonts/DejaVu-LICENSE.txt"),
)
FFMPEG_DOCS = ("src-tauri/binaries/THIRD-PARTY-NOTICES.txt", "src-tauri/binaries/LGPL-2.1.txt")
CISCO_BLOCK = re.compile(r"## OpenH264\n.*?```text\n(.*?)\n```", re.S)


def _read(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def npm_production(repo: str) -> List[Tuple[str, dict]]:
    with open(os.path.join(repo, "frontend", "package-lock.json"), encoding="utf-8") as handle:
        packages = json.load(handle)["packages"]
    return sorted((path.split("node_modules/")[-1], meta) for path, meta in packages.items()
                  if path.startswith("node_modules/") and not meta.get("dev") and not meta.get("devOptional"))


def npm_files(repo: str, name: str) -> List[Tuple[str, str]]:
    folder = os.path.join(repo, "frontend", "node_modules", name)
    if not os.path.isdir(folder):
        return []
    return [(base, _read(os.path.join(folder, base))) for base in sorted(os.listdir(folder))
            if LICENCE_NAME.match(base) and os.path.isfile(os.path.join(folder, base))]


def font_files(repo: str, rel: str) -> List[Tuple[str, str]]:
    return [(os.path.basename(rel), _read(os.path.join(repo, rel)))]


def ffmpeg_release(repo: str) -> str:
    sys.path.insert(0, os.path.join(repo, "backend"))
    from app import ffmpeg_fetch

    return ffmpeg_fetch.release(ffmpeg_fetch.record() or {})


def ffmpeg_files(repo: str) -> List[Tuple[str, str]]:
    return [(os.path.basename(rel), _read(os.path.join(repo, rel))) for rel in FFMPEG_DOCS]


def cisco_files(repo: str) -> List[Tuple[str, str]]:
    found = CISCO_BLOCK.search(_read(os.path.join(repo, "NOTICE.md")))
    return [("NOTICE.md, OpenH264", found.group(1) + "\n")] if found else []


def tools(repo: str) -> dict:
    sys.path.insert(0, os.path.join(repo, "setup"))
    import install_tools

    return install_tools.TOOLS


def tool_source(spec: dict) -> str:
    if "crate" in spec:
        return f"https://crates.io/crates/{spec['crate']}/{spec['tag']}"
    return spec.get("repo") or spec.get("tarball") or ""
