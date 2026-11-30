"""The Rust crates formencoder ships: the desktop shell (src-tauri), the encoding engine compiled into fe_core (native) and
c2patool, which the release builds with cargo install --locked. Each set is read from its Cargo.lock, starting at the
crate that is built, so every platform and the build dependencies are included."""

import glob
import json
import os
import re
import subprocess
import tomllib
from typing import Dict, List, Optional, Tuple

LICENCE_PREFIXES = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "COPYRIGHT", "UNLICENSE", "AUTHORS")
Crate = Tuple[str, str]


EXTRA_DIRS: List[str] = []
TEXTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "third_party", "licence-texts", "crate")
SOURCE_FILE = "SOURCE.txt"
FILE_URL = re.compile(r"^\s+(\S+): (https://\S+)$")


def registry_dirs() -> List[str]:
    home = os.environ.get("CARGO_HOME", os.path.join(os.path.expanduser("~"), ".cargo"))
    return sorted(glob.glob(os.path.join(home, "registry", "src", "*"))) + EXTRA_DIRS


def registry_crate(name: str, version: str) -> Optional[str]:
    for base in registry_dirs():
        folder = os.path.join(base, f"{name}-{version}")
        if os.path.isfile(os.path.join(folder, "Cargo.toml")):
            return folder
    return None


WASM_ONLY = re.compile(r'^cfg\((target_os = "wasi"|target_arch = "wasm32"|target_family = "wasm")\)$')


def _names(table: dict) -> set:
    return {spec.get("package", key) if isinstance(spec, dict) else key for key, spec in (table or {}).items()}


def not_shipped(manifest: str) -> set:
    """Dependencies a manifest names only for its tests (dev-dependencies) or only for WebAssembly targets."""
    with open(manifest, "rb") as handle:
        data = tomllib.load(handle)
    shipped, other = _names(data.get("dependencies")) | _names(data.get("build-dependencies")), _names(data.get("dev-dependencies"))
    for cfg, table in (data.get("target") or {}).items():
        other |= _names(table.get("dev-dependencies"))
        deps = _names(table.get("dependencies")) | _names(table.get("build-dependencies"))
        if WASM_ONLY.match(cfg.strip()):
            other |= deps
        else:
            shipped |= deps
    return other - shipped


def local_manifests(folder: str) -> Dict[str, str]:
    """The manifests of the crates built from this folder (a workspace, or one crate's own source)."""
    found = {}
    for path in [os.path.join(folder, "Cargo.toml"), *glob.glob(os.path.join(folder, "*", "Cargo.toml"))]:
        try:
            with open(path, "rb") as handle:
                name = tomllib.load(handle).get("package", {}).get("name")
        except (OSError, tomllib.TOMLDecodeError):
            continue
        if name:
            found[name] = path
    return found


def locked_crates(lock_path: str, root_crate: str) -> List[Crate]:
    """Every registry crate the lock file reaches from root_crate, without the test-only and WebAssembly-only
    dependencies of the crates built here (path crates of the workspace itself are left out)."""
    with open(lock_path, "rb") as handle:
        packages = tomllib.load(handle)["package"]
    manifests = local_manifests(os.path.dirname(lock_path))
    skip = {name: not_shipped(path) for name, path in manifests.items()}
    versions: Dict[str, List[str]] = {}
    for package in packages:
        versions.setdefault(package["name"], []).append(package["version"])
    by_key = {(p["name"], p["version"]): p for p in packages}
    root = next(p for p in packages if p["name"] == root_crate)
    seen, queue = set(), [(root["name"], root["version"])]
    while queue:
        key = queue.pop()
        for spec in by_key[key].get("dependencies", []):
            dep = _dependency(spec, versions)
            if dep[0] in skip.get(key[0], ()) and key[0] in manifests:
                continue
            if dep not in seen:
                seen.add(dep)
                queue.append(dep)
    return sorted(crate for crate in seen if "source" in by_key[crate])


def _dependency(spec: str, versions: Dict[str, List[str]]) -> Crate:
    parts = spec.split(" ")
    if len(parts) >= 2:
        return parts[0], parts[1]
    return parts[0], versions[parts[0]][0]


def cargo_metadata(workspace: str, offline: bool) -> Dict[Crate, dict]:
    cargo = os.environ.get("CARGO", "cargo")
    command = [cargo, "metadata", "--format-version", "1", "--locked"] + (["--offline"] if offline else [])
    try:
        done = subprocess.run(command, cwd=workspace, capture_output=True, text=True, check=True, timeout=900)
    except (OSError, subprocess.SubprocessError):
        return {}
    return {(p["name"], p["version"]): p for p in json.loads(done.stdout)["packages"]}


def _from_manifest(folder: str) -> dict:
    with open(os.path.join(folder, "Cargo.toml"), "rb") as handle:
        package = tomllib.load(handle).get("package", {})
    return {"license": package.get("license"), "license_file": package.get("license-file"),
            "repository": package.get("repository"), "manifest_path": os.path.join(folder, "Cargo.toml")}


def describe(crate: Crate, metadata: Dict[Crate, dict]) -> dict:
    """Licence, source and licence files of one crate: from cargo metadata, else from its folder in the registry cache."""
    meta = metadata.get(crate)
    if meta is None:
        folder = registry_crate(*crate)
        meta = _from_manifest(folder) if folder else {}
    folder = os.path.dirname(meta["manifest_path"]) if meta.get("manifest_path") else None
    present = bool(folder and os.path.isdir(folder))
    files = _licence_files(folder, meta.get("license_file")) if present else []
    vendored = vendored_texts(crate) if present and not files else None
    state = "files" if files else ("vendored" if vendored else ("no-files" if present else "missing"))
    return {
        "licence": meta.get("license") or ("see licence file" if meta.get("license_file") else "unknown here"),
        "source": meta.get("repository") or f"https://crates.io/crates/{crate[0]}/{crate[1]}",
        "files": vendored[0] if vendored else files,
        "state": state,
        "note": vendored[1] if vendored else "",
    }


def vendored_texts(crate: Crate) -> Optional[Tuple[List[Tuple[str, str]], str]]:
    """The licence texts kept in third_party/licence-texts for a crate whose published package carries none, with a
    note naming where they come from (read from the folder's SOURCE.txt)."""
    folder = os.path.join(TEXTS_DIR, f"{crate[0]}-{crate[1]}")
    source = os.path.join(folder, SOURCE_FILE)
    if not os.path.isfile(source):
        return None
    with open(source, encoding="utf-8") as handle:
        text = handle.read()
    files = []
    for name in sorted(os.listdir(folder)):
        if name != SOURCE_FILE and os.path.isfile(os.path.join(folder, name)):
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as handle:
                files.append((name, handle.read()))
    return (files, _source_note(text)) if files else None


def _source_note(text: str) -> str:
    urls = [match.group(2) for match in map(FILE_URL.match, text.splitlines()) if match]
    lines = text.splitlines()
    if lines and lines[0].startswith("reconstructed"):
        declared = next((line.split(": ", 1)[1] for line in lines if line.startswith("Declared licence: ")), "")
        return ("The published crate carries no licence file and none exists upstream; the text below is reconstructed "
                f"from the SPDX standard text for {declared} ({', '.join(urls)}) with the copyright holders its "
                "Cargo.toml names.")
    later = (" The project added some of these files after the commit this version was published from, so their "
             "commit is a later one.") if "later" in text else ""
    return f"The published crate carries no licence file; the text below is from upstream: {', '.join(urls)}.{later}"


def _licence_files(folder: str, named: Optional[str]) -> List[Tuple[str, str]]:
    names = sorted(name for name in os.listdir(folder) if name.upper().startswith(LICENCE_PREFIXES)
                   and os.path.isfile(os.path.join(folder, name)))
    if named and named not in names and os.path.isfile(os.path.join(folder, named)):
        names.append(named)
    files = []
    for name in names:
        with open(os.path.join(folder, name), "r", encoding="utf-8", errors="replace") as handle:
            files.append((name, handle.read()))
    return files
