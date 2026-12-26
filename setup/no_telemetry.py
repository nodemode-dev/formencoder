#!/usr/bin/env python3
"""Fails when a package that reports about people or their use would ship with FormEncoder or build it.

  python3 setup/no_telemetry.py              every requirements file with all it pulls in (asks pip, needs the network),
                                             the window's lock file and both Cargo.lock files
"""

import json
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMED = re.compile(r"telemetry|(^|[-/@])(sentry|posthog|amplitude|mixpanel|datadog|ddtrace|newrelic|new-relic|bugsnag|rollbar|honeybadger|raygun4py|raygun|"
                   r"matomo|piwik|plausible|logrocket|fullstory|hotjar|scarf|applicationinsights|google-analytics|react-ga|statsig|"
                   r"launchdarkly|crashlytics|firebase-analytics|segment-analytics|analytics-python)([-/]|$)|^@segment/|azure-monitor")
LISTED = re.compile(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
UNRESOLVED = ("requirements_android.txt",)


def plain(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def reporting(names) -> list[str]:
    return sorted({name for name in names if NAMED.search(plain(name))})


def listed(path: Path) -> list[str]:
    lines = (line.split("#", 1)[0] for line in path.read_text(encoding="utf-8").splitlines())
    return [found.group(1) for line in lines if (found := LISTED.match(line))]


def resolved(path: Path) -> list[str]:
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "report.json"
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--dry-run", "--ignore-installed",
                        "--report", str(report), "-r", str(path)], check=True)
        return [item["metadata"]["name"] for item in json.loads(report.read_text(encoding="utf-8"))["install"]]


def main() -> int:
    sources = {}
    for path in sorted((ROOT / "backend").glob("requirements*.txt")):
        sources[f"backend/{path.name}"] = listed(path) + ([] if path.name in UNRESOLVED else resolved(path))
    packages = json.loads((ROOT / "frontend" / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    sources["frontend/package-lock.json"] = [name.rsplit("node_modules/", 1)[-1] for name in packages if name]
    for folder in ("native", "src-tauri"):
        crates = tomllib.loads((ROOT / folder / "Cargo.lock").read_text(encoding="utf-8"))["package"]
        sources[f"{folder}/Cargo.lock"] = [crate["name"] for crate in crates]
    bad = [f"{where} brings {name}" for where, names in sources.items() for name in reporting(names)]
    if bad:
        print("A Form app carries no package that reports about people or their use.", *bad, sep="\n", file=sys.stderr)
        return 1
    print(f"no telemetry package among {sum(len(set(names)) for names in sources.values())} packages in {', '.join(sources)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
