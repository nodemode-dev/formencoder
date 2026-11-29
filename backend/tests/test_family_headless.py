import sys
import textwrap

import pytest


def test_a_headless_app_without_an_engine_record_is_found_where_it_was_started(tmp_path, monkeypatch):
    from app.engine import family

    server = tmp_path / "fake_formwav.py"
    server.write_text(textwrap.dedent("""
        import json, os
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Health(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"status": "ok", "version": "test"}).encode()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        HTTPServer(("127.0.0.1", int(os.environ.get("FORMWAV_PORT") or 0)), Health).serve_forever()
    """), encoding="utf-8")
    monkeypatch.setenv("FORMWAV_ENGINE", f'"{sys.executable}" "{server}"')
    monkeypatch.delenv("FORMWAV_URL", raising=False)
    try:
        where = family.start_headless("formwav", wait=30)
        assert where["running"] and where["started"]
        assert where["url"] != "http://127.0.0.1:8060"
        assert family.locate("formwav")["url"] == where["url"]
    finally:
        family.stop_started()


def test_a_headless_app_that_exits_is_not_looked_for_where_it_was_started(tmp_path, monkeypatch):
    from app.engine import family

    server = tmp_path / "quits.py"
    server.write_text("raise SystemExit(3)\n", encoding="utf-8")
    monkeypatch.setenv("FORMWAV_ENGINE", f'"{sys.executable}" "{server}"')
    monkeypatch.delenv("FORMWAV_URL", raising=False)
    try:
        with pytest.raises(ValueError, match="exited"):
            family.start_headless("formwav", wait=30)
        assert "formwav" not in family._started_urls
        assert "formwav" not in family._started
    finally:
        family.stop_started()
