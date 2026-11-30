"""THIRD-PARTY-NOTICES.txt: the engine serves it, and setup/notices.py --check finds a gap in it."""

import importlib
import sys

import pytest

from tests.conftest import REPO

NOTICES = REPO / "THIRD-PARTY-NOTICES.txt"


@pytest.fixture(scope="module")
def notices():
    sys.path.insert(0, str(REPO / "setup"))
    try:
        yield importlib.import_module("notices")
    finally:
        sys.path.remove(str(REPO / "setup"))


def test_the_engine_serves_the_third_party_notices(client):
    res = client.get("/api/notices")
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/plain")
    for line in ("python: fastapi 0.142.3", "npm: @xterm/xterm 6.0.0", "crate: tauri ", "crate: pyo3 ", "binary: ffmpeg ",
                 "binary: openh264 ", "tool: c2patool ", "font: inter-medium "):
        assert line in res.text
    assert "libopus" in res.text and "GNU LESSER GENERAL PUBLIC LICENSE" in res.text


def test_missing_notices_are_reported_not_invented(client, tmp_path, monkeypatch):
    from app.core import config

    monkeypatch.setattr(config, "notices_path", lambda: tmp_path / "none.txt")
    assert client.get("/api/notices").status_code == 404


def test_the_notices_cover_everything_that_ships(notices):
    assert notices.check() == []


def test_a_dropped_section_or_a_stale_version_fails_the_check(notices, tmp_path):
    text = NOTICES.read_text(encoding="utf-8")
    sections = [s for s in notices.parse(text) if not (s.kind == "npm" and s.name == "@xterm/xterm")]
    for s in sections:
        if s.kind == "binary" and s.name == "ffmpeg":
            s.version = "0.0.0"
    copy = tmp_path / "THIRD-PARTY-NOTICES.txt"
    copy.write_text(notices.render(sections), encoding="utf-8")
    problems = notices.check(str(copy))
    assert "npm @xterm/xterm 6.0.0 ships but has no notice" in problems
    assert any(p.startswith("binary ffmpeg ") and p.endswith("ships but has no notice") for p in problems)
    assert "binary ffmpeg 0.0.0 has a notice but no longer ships" in problems


def test_the_file_reads_back_as_it_was_written(notices):
    text = NOTICES.read_text(encoding="utf-8")
    assert notices.render(notices.parse(text)) == text


def test_crates_without_a_licence_file_carry_the_vendored_text_and_its_source(notices):
    import notices_crates

    upstream = notices_crates.vendored_texts(("alloc-stdlib", "0.2.4"))
    assert upstream and [name for name, _body in upstream[0]] == ["LICENSE"]
    assert "from upstream: https://github.com/dropbox/rust-alloc-no-stdlib/blob/" in upstream[1]
    rebuilt = notices_crates.vendored_texts(("range-traits", "0.3.2"))
    assert rebuilt and "reconstructed from the SPDX standard text" in rebuilt[1]
    assert notices_crates.vendored_texts(("no-such-crate", "0.0.0")) is None
    sections = notices.parse(NOTICES.read_text(encoding="utf-8"))
    assert not [s.name for s in sections if s.note == notices.NOTES["crate-no-files"]]
