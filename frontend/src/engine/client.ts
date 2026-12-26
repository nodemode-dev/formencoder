import { Emitter } from './events';
import { loadWindowKey, WINDOW_KEY_HEADER } from './window-key';

export const LOCAL_HEADERS: Record<string, string> = { 'x-formencoder-local': '1', 'x-formencoder-source': 'ui' };

const keyReady: Promise<void> = loadWindowKey().then((key) => {
  if (key) LOCAL_HEADERS[WINDOW_KEY_HEADER] = key;
});

export interface ServerEvent {
  type: string;
  source?: string;
  [key: string]: unknown;
}

export interface ClientEvents {
  open: { revision: number; version: string; core: boolean; error: string | null; asking?: string[]; again: boolean };
  close: void;
  event: ServerEvent;
  changed: ServerEvent;
  toast: ServerEvent;
  activity: ServerEvent;
  consent: ServerEvent;
  uiAction: ServerEvent;
  progress: ServerEvent;
  finished: ServerEvent;
  queue: ServerEvent;
  notify: ServerEvent;
  ffmpegFetch: ServerEvent;
  toolFetch: ServerEvent;
  approvals: ServerEvent;
  agentActivity: ServerEvent;
  terminals: ServerEvent;
}

interface Pending {
  resolve: (v: unknown) => void;
  reject: (e: Error) => void;
  text: string;
  sent: boolean;
}

interface Reply {
  id: number;
  text: string;
  after: number;
}

const BEAT_MS = 20000;
const PONG_MS = 3000;
const LATE_MS = 1000;
const OPEN_MS = 6000;
const CLOSED = 'the engine connection closed';

export class RpcFailure extends Error {
  constructor(message: string, readonly code: number) {
    super(message);
  }
}

export function wsUrl(path: string): string {
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${location.host}${path}`;
}

export async function windowTicket(signal?: AbortSignal): Promise<string> {
  try {
    const body = await api<{ ticket?: unknown }>('/api/window/ticket', { method: 'POST', body: '{}', signal });
    return typeof body.ticket === 'string' ? body.ticket : '';
  } catch (e) {
    if (signal && !(e instanceof RpcFailure)) throw e;
    return '';
  }
}

export function onReturn(fn: () => void): void {
  const seen = (): void => {
    if (document.visibilityState === 'visible') fn();
  };
  for (const n of ['visibilitychange', 'resume']) document.addEventListener(n, seen);
  for (const n of ['pageshow', 'focus', 'online', 'form-resume']) window.addEventListener(n, seen);
}

export async function api<T = unknown>(path: string, init: RequestInit = {}): Promise<T> {
  await keyReady;
  const headers = new Headers(init.headers);
  for (const [k, v] of Object.entries(LOCAL_HEADERS)) headers.set(k, v);
  if (init.body && typeof init.body === 'string' && !headers.has('content-type')) headers.set('content-type', 'application/json');
  const res = await fetch(path, { ...init, headers });
  if (!res.ok) throw new RpcFailure(await res.text(), res.status);
  const type = res.headers.get('content-type') || '';
  return (type.includes('json') ? await res.json() : await res.text()) as T;
}

export class Client {
  readonly events = new Emitter<ClientEvents>();
  private ws: WebSocket | null = null;
  private seq = 0;
  private readonly pending = new Map<number, Pending>();
  private replies: Reply[] = [];
  private readonly session = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
  private engine = '';
  private retry = 250;
  private again: number | undefined;
  private opening: number | undefined;
  private probe: number | undefined;
  private beat: number | undefined;
  private asking: AbortController | null = null;
  private asked = 0;
  private heard = 0;
  private up = false;
  connected = false;

  async connect(): Promise<void> {
    if (this.beat === undefined) {
      onReturn(() => this.back());
      this.beat = window.setInterval(() => {
        if (document.visibilityState === 'visible') this.check();
      }, BEAT_MS);
    }
    this.forget();
    const turn = new AbortController();
    this.asking = turn;
    this.limit(turn);
    const ticket = await windowTicket(turn.signal).catch(() => null);
    if (this.asking !== turn) return;
    if (ticket === null) {
      this.lost();
      return;
    }
    const ws = new WebSocket(wsUrl(`/api/live?kind=ui&session=${this.session}&ticket=${encodeURIComponent(ticket)}`));
    this.ws = ws;
    ws.onmessage = (ev) => {
      if (this.ws === ws) this.receive(String(ev.data));
    };
    ws.onclose = () => {
      if (this.ws === ws) this.lost();
    };
  }

  private limit(turn: AbortController): void {
    const began = performance.now();
    this.opening = window.setTimeout(() => {
      if (this.asking !== turn) return;
      if (performance.now() - began > OPEN_MS + LATE_MS) this.limit(turn);
      else this.lost();
    }, OPEN_MS);
  }

  private forget(): void {
    window.clearTimeout(this.again);
    window.clearTimeout(this.opening);
    window.clearTimeout(this.probe);
    this.again = undefined;
    this.probe = undefined;
    this.connected = false;
    this.asking?.abort();
    this.asking = null;
    const ws = this.ws;
    this.ws = null;
    ws?.close();
  }

  private lost(): void {
    this.forget();
    const failed = [...this.pending.values()];
    this.pending.clear();
    for (const p of failed) p.reject(new RpcFailure(CLOSED, -1));
    if (this.up) {
      this.up = false;
      this.events.emit('close', undefined);
    }
    this.again = window.setTimeout(() => void this.connect(), this.retry);
    this.retry = Math.min(4000, this.retry * 2);
  }

  private back(): void {
    if (this.again !== undefined) void this.connect();
    else this.check();
  }

  private check(): void {
    const ws = this.ws;
    if (!ws || !this.connected || this.probe !== undefined) return;
    if (ws.readyState === WebSocket.OPEN) this.ping(ws);
    else void this.connect();
  }

  private ping(ws: WebSocket): void {
    this.asked += 1;
    const sent = performance.now();
    this.probe = window.setTimeout(() => {
      this.probe = undefined;
      if (this.ws !== ws) return;
      if (this.heard > sent || performance.now() - sent > PONG_MS + LATE_MS) this.ping(ws);
      else void this.connect();
    }, PONG_MS);
    ws.send(JSON.stringify({ type: 'ping', n: this.asked, open: [...this.pending.keys()] }));
  }

  private greet(ws: WebSocket, engine: string): void {
    const same = !this.engine || this.engine === engine;
    this.engine = engine;
    window.clearTimeout(this.opening);
    this.retry = 250;
    this.connected = true;
    this.up = true;
    for (const [id, p] of [...this.pending]) {
      if (p.sent && !same) {
        this.pending.delete(id);
        p.reject(new RpcFailure(CLOSED, -1));
        continue;
      }
      p.sent = true;
      ws.send(p.text);
    }
    this.replies = same ? this.replies.map((r) => ({ ...r, after: this.asked })) : [];
    for (const r of this.replies) ws.send(r.text);
  }

  private receive(text: string): void {
    let msg: Record<string, unknown>;
    this.heard = performance.now();
    try {
      msg = JSON.parse(text);
    } catch {
      return;
    }
    if (typeof msg.id === 'number' && ('result' in msg || 'error' in msg)) {
      const p = this.pending.get(msg.id);
      if (!p) return;
      this.pending.delete(msg.id);
      if ('error' in msg) {
        const err = msg.error as { message?: string; code?: number };
        p.reject(new RpcFailure(err.message || 'error', err.code ?? -32000));
      } else p.resolve(msg.result);
      return;
    }
    const type = String(msg.type || '');
    if (type === 'hello') {
      const again = this.engine !== '';
      if (this.ws) this.greet(this.ws, String(msg.engine ?? ''));
      this.events.emit('open', { ...msg, again } as unknown as ClientEvents['open']);
      return;
    }
    if (type === 'pong') {
      if (msg.n !== this.asked) return;
      window.clearTimeout(this.probe);
      this.probe = undefined;
      this.replies = this.replies.filter((r) => r.after >= this.asked);
      return;
    }
    if (type === 'consent' && this.replies.some((r) => r.id === Number(msg.requestId))) return;
    const ev = msg as ServerEvent;
    this.events.emit('event', ev);
    if (type in KNOWN) this.events.emit(type as keyof ClientEvents, ev as never);
  }

  private send(text: string): boolean {
    if (!this.connected || this.ws?.readyState !== WebSocket.OPEN) return false;
    this.ws.send(text);
    this.check();
    return true;
  }

  call<T = unknown>(method: string, params: unknown = {}): Promise<T> {
    const id = ++this.seq;
    return new Promise<T>((resolve, reject) => {
      const p: Pending = { resolve: resolve as (v: unknown) => void, reject, text: JSON.stringify({ jsonrpc: '2.0', id, method, params }), sent: false };
      this.pending.set(id, p);
      p.sent = this.send(p.text);
    });
  }

  exec<T = unknown>(command: string, params: Record<string, unknown> = {}): Promise<T> {
    return this.call<T>('command.execute', { command, params });
  }

  reply(requestId: unknown, value: unknown): void {
    const text = JSON.stringify({ method: 'reply', params: { requestId, value } });
    this.replies.push({ id: Number(requestId), text, after: this.asked });
    this.send(text);
  }
}

const KNOWN: Record<string, true> = {
  changed: true, toast: true, activity: true, consent: true, uiAction: true, progress: true, finished: true, queue: true, notify: true, ffmpegFetch: true, toolFetch: true, approvals: true, agentActivity: true, terminals: true,
};
