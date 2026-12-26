import json
import os
import re
import secrets
import threading
from pathlib import Path

from ..agent import consent
from ..core import security, window_key

FILE_NAME = "window-store.json"
ROUTE = "/api/window/store"
MAX_BYTES = 8 * 1024 * 1024
MAX_NAME = 200
_SECRET = re.compile(r"token|secret|password|passphrase|credential|api[-_. ]?key|window[-_. ]?key", re.IGNORECASE)
_lock = threading.Lock()
_last = {"page": "", "n": 0}


class TooLarge(ValueError):
    pass


def _kept(data: Path, entries: dict) -> dict:
    held = [key for key in (window_key.KEY, window_key.AGENT_KEY, window_key.signing_key(), window_key.read_agent_key(data), *list(consent.TOKENS)) if key]
    return {
        name: value
        for name, value in entries.items()
        if isinstance(name, str) and isinstance(value, str) and 0 < len(name) <= MAX_NAME
        and not _SECRET.search(name) and not any(key in value for key in held)
    }


def read(data: Path) -> dict:
    try:
        raw = json.loads((data / FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return _kept(data, raw) if isinstance(raw, dict) else {}


def write(data: Path, entries: dict, page: str, n: int) -> bool:
    body = json.dumps(_kept(data, entries), ensure_ascii=False).encode("utf-8", "replace")
    if len(body) > MAX_BYTES:
        raise TooLarge("The window's settings are larger than 8 MB and were not kept.")
    with _lock:
        if page == _last["page"] and n <= _last["n"]:
            return False
        part = data / f"{FILE_NAME}.part"
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(part, data / FILE_NAME)
        _last.update(page=page, n=n)
    return True


SCRIPT = """(function () {
  var F = __FACTS__;
  if (window.location.origin !== F.origin || window.top !== window) return;
  var s, m;
  try { s = window.localStorage; m = window.sessionStorage; } catch (e) { return; }
  if (!s) return;
  try {
    if (!m || m.getItem('formencoder-store-run') !== F.run) {
      var names = Object.keys(F.saved), own = new RegExp(F.never, 'i');
      if (names.length) {
        Object.keys(s).forEach(function (k) { if (!own.test(k)) s.removeItem(k); });
        names.forEach(function (k) { s.setItem(k, F.saved[k]); });
      }
      if (m) m.setItem('formencoder-store-run', F.run);
    }
  } catch (e) {}
  var P = Storage.prototype, set = P.setItem, del = P.removeItem, clr = P.clear;
  var send = window.fetch.bind(window), page = Math.random().toString(36).slice(2) + Date.now().toString(36);
  var n = 0, timer = 0, dirty = false, tries = 0;
  var headers = { 'Content-Type': 'application/json' };
  headers[F.local] = '1';
  headers[F.header] = F.key;
  function save(last) {
    clearTimeout(timer);
    timer = 0;
    if (!dirty) return;
    var all = {}, i, k;
    for (i = 0; i < s.length; i++) { k = s.key(i); if (k !== null) all[k] = s.getItem(k); }
    var mine = ++n, body = JSON.stringify({ entries: all, page: page, n: mine });
    var small = new Blob([body]).size < 60000;
    send(F.route, { method: 'PUT', headers: headers, body: body, keepalive: last === true && small })
      .then(function (r) { if (!r.ok) throw r.status; tries = 0; if (mine === n && !timer) dirty = false; })
      .catch(function () { if (++tries < 6 && !timer) timer = setTimeout(save, 1000 * tries); });
  }
  function later(o) { if (o !== s) return; dirty = true; tries = 0; clearTimeout(timer); timer = setTimeout(save, 250); }
  P.setItem = function (k, v) { set.call(this, k, v); later(this); };
  P.removeItem = function (k) { del.call(this, k); later(this); };
  P.clear = function () { clr.call(this); later(this); };
  window.addEventListener('pagehide', function () { save(true); });
  document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden') save(true); });
})();"""


def script(data: Path, origin: str) -> str:
    facts = {"origin": origin, "saved": read(data), "run": secrets.token_hex(8), "route": ROUTE, "key": window_key.KEY,
             "local": security.LOCAL_HEADER, "header": window_key.HEADER, "never": _SECRET.pattern}
    return SCRIPT.replace("__FACTS__", json.dumps(facts, ensure_ascii=True))
