import type { Ctx } from '../app/ctx';
import { toast } from './toast';

export interface AndroidBridge {
  save(token: string, path: string, name: string, mime: string): void;
  share(token: string, path: string, name: string, mime: string): void;
  home(token: string): void;
  termuxProbe(token: string): void;
  termuxAllow(token: string): void;
  termuxStart(token: string, id: string): void;
}

interface Shared { path: string; name: string }
type Holder = { FormencoderAndroid?: AndroidBridge; __formencoderAndroidDone?: (token: string, said: string) => void; __FORM_PLATFORM__?: { os?: string; form?: string }; formencoderOpenFiles?: (items: Shared[]) => void };

const holder = window as unknown as Holder;
const waiting = new Map<string, (said: string) => void>();
let serial = 0;

const MIME: Record<string, string> = {
  mp4: 'video/mp4', m4v: 'video/x-m4v', mov: 'video/quicktime', mkv: 'video/x-matroska', webm: 'video/webm', mxf: 'application/mxf', ts: 'video/mp2t',
  mp3: 'audio/mpeg', m4a: 'audio/mp4', aac: 'audio/aac', wav: 'audio/wav', flac: 'audio/flac', ogg: 'audio/ogg', opus: 'audio/opus',
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', tif: 'image/tiff', tiff: 'image/tiff', webp: 'image/webp', gif: 'image/gif',
  srt: 'application/x-subrip', vtt: 'text/vtt', fequeue: 'application/x-formencoder-queue', fepreset: 'application/x-formencoder-preset',
};

export const onAndroid = (): boolean => document.documentElement.dataset.platform === 'android';

export function bridge(): AndroidBridge | null {
  return onAndroid() ? holder.FormencoderAndroid ?? null : null;
}

holder.__formencoderAndroidDone = (token: string, said: string): void => {
  const fn = waiting.get(token);
  waiting.delete(token);
  fn?.(said);
};

export function ask(start: (token: string) => void): Promise<string> {
  serial += 1;
  const token = `fe-${serial}-${Date.now()}`;
  return new Promise((done) => {
    waiting.set(token, done);
    start(token);
  });
}

const mimeOf = (path: string): string => MIME[path.toLowerCase().replace(/^.*\./, '')] ?? 'application/octet-stream';
const nameOf = (path: string): string => path.replace(/^.*[\\/]/, '');

export async function saveToDevice(path: string): Promise<void> {
  const b = bridge();
  if (!b) return;
  const said = await ask((t) => b.save(t, path, nameOf(path), mimeOf(path)));
  if (said) toast(`Saved ${said} to this device.`, 'ok');
}

export async function shareFromDevice(path: string): Promise<void> {
  const b = bridge();
  if (b) await ask((t) => b.share(t, path, nameOf(path), mimeOf(path)));
}

async function openShared(ctx: Ctx, items: Shared[]): Promise<void> {
  const queues = items.filter((i) => /\.fequeue$/i.test(i.name));
  const presets = items.filter((i) => /\.fepreset$/i.test(i.name));
  const media = items.filter((i) => !queues.includes(i) && !presets.includes(i)).map((i) => i.path);
  for (const q of queues) await ctx.run('queue.open', { path: q.path, append: true });
  for (const p of presets) await ctx.run('preset.import', { path: p.path });
  if (media.length) {
    await ctx.run('queue.addSource', { paths: media });
    ctx.ui.emit('showPanel', 'queue');
  }
}

function paintForm(): void {
  const form = holder.__FORM_PLATFORM__?.form;
  const next = form === 'desktop' || form === 'tablet' ? form : 'phone';
  if (document.documentElement.dataset.form !== next) document.documentElement.dataset.form = next;
}

export function startAndroid(ctx: Ctx): void {
  if (!onAndroid()) return;
  window.addEventListener('form-platform', paintForm);
  const pending: Shared[][] = [];
  let open = false;
  const drain = (): void => {
    while (open && pending.length) void openShared(ctx, pending.shift() ?? []).catch((e: Error) => toast(e.message, 'error'));
  };
  holder.formencoderOpenFiles = (items: Shared[]): void => {
    pending.push(Array.isArray(items) ? items : []);
    drain();
  };
  ctx.client.events.on('open', () => { open = true; drain(); });
  ctx.client.events.on('close', () => { open = false; });
}
