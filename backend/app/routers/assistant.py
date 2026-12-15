import asyncio
import json
import re
import secrets
import threading

from fastapi import APIRouter, Body, HTTPException, Request

from ..core import window_key
from ..engine import rpc as engine_rpc
from ..engine.host import host
from ..services import providers

router = APIRouter(prefix="/api", tags=["assistant"])
KEPT = 8
STEPS = 16
RESULT_MAX = 20000
SOURCE = "assistant"
WINDOW_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
HELD_BACK = ("prefs", "shortcuts", "settings", "plugin")
LIST, RUN, WINDOW = "list_commands", "run_command", "run_window_command"
SYSTEM = ("You are the Assistant inside formencoder, the Form family's media encoder: a queue of sources with outputs, presets, "
          "watch folders, ingest, proxies, loudness and captions. You act only through your tools. list_commands names formencoder's "
          "engine commands with their parameters and the window's own commands; run_command runs one engine command, and the person "
          "sees every change in the window and can undo it; run_window_command runs one of the window's own commands, the ones its "
          "menus run. Commands that delete, clear or reset, publish to an outside service, or change preferences are not offered: say "
          "the person can run those from the menus. Use a tool only when the person asks for that action. Answer in short, plain "
          "sentences and say which commands you ran.")
TOOLS = [
    {"name": LIST, "description": "List formencoder's engine commands (id, label, parameters) and the window's commands (id, title).",
     "schema": {"type": "object", "properties": {}}},
    {"name": RUN, "description": "Run one formencoder engine command. Returns its result as JSON.",
     "schema": {"type": "object", "properties": {"name": {"type": "string", "description": "The command's id, for example queue.addSource."},
                                                 "params": {"type": "object", "description": "The command's parameters, as list_commands gives them."}},
                "required": ["name"]}},
    {"name": WINDOW, "description": "Run one of the formencoder window's own commands, by id, as its menus do.",
     "schema": {"type": "object", "properties": {"id": {"type": "string", "description": "The window command's id, for example panel.queue."}}, "required": ["id"]}},
]
_talks: dict[str, dict] = {}
_lock = threading.Lock()


def _view(data: dict, assistant: dict) -> dict:
    return {"providers": data, "assistant": assistant, "keys": providers.key_views(data), "kept": providers.where_kept(),
            "presets": [{"id": p.id, "name": p.name, "base_url": p.base_url, "local": p.local} for p in providers.PRESETS]}


@router.get("/providers")
async def read(request: Request) -> dict:
    window_key.require(request)
    return await asyncio.to_thread(lambda: _view(*providers.stored()))


@router.put("/providers")
async def write(request: Request, body: dict = Body(...)) -> dict:
    window_key.require(request)
    data, assistant = providers.stored()
    patch: dict = {}
    if "providers" in body:
        data = providers.normalised(body["providers"])
        try:
            providers.check(data)
        except providers.ProviderError as exc:
            raise HTTPException(400, str(exc)) from None
        patch["providers"] = data
    if isinstance(body.get("assistant"), dict):
        assistant = {"enabled": bool(body["assistant"].get("enabled"))}
        patch["assistant"] = assistant
    if patch:
        providers.set_sections(patch)
    return await asyncio.to_thread(_view, data, assistant)


@router.post("/providers/key")
async def set_key(request: Request, body: dict = Body(...)) -> dict:
    window_key.require(request)
    data, assistant = providers.stored()
    if not providers.find(data, str(body.get("id") or "")):
        raise HTTPException(404, "There is no such provider.")
    try:
        if body.get("key"):
            await asyncio.to_thread(providers.key_set, str(body["id"]), str(body["key"]))
        else:
            await asyncio.to_thread(providers.key_clear, str(body["id"]))
    except providers.ProviderError as exc:
        raise HTTPException(400, str(exc)) from None
    return await asyncio.to_thread(_view, data, assistant)


@router.post("/providers/models")
async def list_models(request: Request, body: dict = Body(...)) -> dict:
    window_key.require(request)
    data, _ = providers.stored()
    p = providers.find(data, str(body.get("id") or ""))
    if p is None:
        raise HTTPException(404, "There is no such provider.")
    try:
        return {"models": await asyncio.to_thread(providers.models, p)}
    except providers.ProviderError as exc:
        raise HTTPException(502, str(exc)) from None


@router.post("/providers/answers")
async def answers(request: Request, body: dict = Body(...)) -> dict:
    window_key.require(request)
    data, _ = providers.stored()
    p = providers.find(data, str(body.get("id") or ""))
    if p is None:
        raise HTTPException(404, "There is no such provider.")
    return {"id": p["id"], "address": p["base_url"], "answers": await asyncio.to_thread(providers.answers, p)}


def offered(row: dict) -> bool:
    notes = row.get("annotations") or {}
    return not (notes.get("destructiveHint") or notes.get("openWorldHint") or str(row.get("category")) in HELD_BACK)


def _engine_rows() -> list[dict]:
    rows = json.loads(host.call_sync(lambda e: e.command_list(None, False), timeout=30))
    return [r for r in rows if isinstance(r, dict) and offered(r)]


def _catalogue(window: list[dict]) -> str:
    try:
        engine = [{"id": r["id"], "label": r.get("label"), "params": r.get("params")} for r in _engine_rows()]
    except BaseException as exc:
        engine = [{"error": f"the encoding engine did not list its commands: {exc}"}]
    return json.dumps({"engine": engine, "window": window})


def _window(raw: object) -> list[dict]:
    out = []
    for w in raw if isinstance(raw, list) else []:
        if isinstance(w, dict) and WINDOW_ID.match(str(w.get("id") or "")):
            out.append({"id": w["id"], "title": str(w.get("title") or w["id"])[:120]})
    return out[:300]


def _run(call: dict, ran: list[str], loop: asyncio.AbstractEventLoop) -> str:
    name = str(call["args"].get("name") or "")
    try:
        row = next((r for r in _engine_rows() if r["id"] == name), None)
    except BaseException as exc:
        return f"The encoding engine is not answering: {exc}"
    if row is None:
        return f"There is no engine command {name} the Assistant may run; the person can run it from formencoder's menus."
    params = call["args"].get("params")
    try:
        result = asyncio.run_coroutine_threadsafe(engine_rpc.execute(name, params if isinstance(params, dict) else {}, SOURCE), loop).result(600)
    except engine_rpc.RpcError as exc:
        ran.append(f"{row.get('label') or name} did not run: {exc}")
        return f"{name} did not run: {exc}"
    ran.append(f"Ran {row.get('label') or name}.")
    return json.dumps(result, default=str)[:RESULT_MAX]


def _advance(talk: dict, loop: asyncio.AbstractEventLoop) -> dict:
    convo: providers.Conversation = talk["convo"]
    ran: list[str] = []
    for _ in range(STEPS):
        text, calls = convo.step()
        here, there = [], []
        for c in calls:
            if c["name"] == LIST:
                here.append((c, _catalogue(talk["window"])))
            elif c["name"] == RUN:
                here.append((c, _run(c, ran, loop)))
            elif c["name"] == WINDOW and str(c["args"].get("id") or "") in talk["ids"]:
                there.append(c)
            else:
                here.append((c, f"There is no window command {c['args'].get('id') or c['name']}."))
        if there:
            convo.pending = here
            return {"text": text, "calls": [{"id": c["id"], "command": str(c["args"]["id"])} for c in there], "ran": ran}
        if not here:
            return {"text": text, "calls": [], "ran": ran}
        convo.answer(here)
    return {"text": "", "calls": [], "ran": ran, "stopped": True}


def _keep(talk: dict) -> str:
    sid = secrets.token_urlsafe(12)
    with _lock:
        _talks[sid] = talk
        for old in list(_talks)[:-KEPT]:
            del _talks[old]
    return sid


@router.post("/assistant")
async def ask(request: Request, body: dict = Body(...)) -> dict:
    """One turn of a conversation. The window sends a question with its own command list, or the results of the window commands
    the model asked for; the engine runs engine commands itself and answers with the model's text and the window commands to run."""
    window_key.require(request)
    data, assistant = providers.stored()
    if not assistant["enabled"]:
        raise HTTPException(409, "The Assistant is off. Turn it on in Preferences, Providers.")
    p = providers.find(data)
    if p is None:
        raise HTTPException(409, "Choose a provider in Preferences, Providers.")
    sid = str(body.get("session") or "")
    try:
        if sid:
            with _lock:
                talk = _talks.get(sid)
            if talk is None:
                raise HTTPException(410, "That conversation has ended; ask again.")
            convo: providers.Conversation = talk["convo"]
            results = [r for r in body.get("results") or [] if isinstance(r, dict)]
            convo.answer(convo.pending + [({"id": str(r.get("id") or "")}, str(r.get("text") or "")[:RESULT_MAX]) for r in results])
            convo.pending = []
        else:
            question = str(body.get("question") or "").strip()
            if not question:
                raise HTTPException(400, "Ask the Assistant something first.")
            window = _window(body.get("window"))
            talk = {"convo": providers.Conversation(p, SYSTEM, question[:RESULT_MAX], TOOLS), "window": window, "ids": {w["id"] for w in window}}
            sid = _keep(talk)
        step = await asyncio.to_thread(_advance, talk, asyncio.get_running_loop())
    except providers.ProviderError as exc:
        raise HTTPException(502, str(exc)) from None
    return {"session": sid, **step, "provider": p["name"], "model": p["model"]}
