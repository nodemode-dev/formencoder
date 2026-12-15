import type { MenuBar } from './menubar';
import type { PopupEntry, PopupItem } from './popup';

type Api = typeof import('@tauri-apps/api/menu');

const RESERVED = new Set(['Cmd+C', 'Cmd+V', 'Cmd+X', 'Cmd+A', 'Cmd+Z', 'Cmd+Shift+Z', 'Cmd+H', 'Cmd+Alt+H', 'Cmd+Q', 'Cmd+M', 'Cmd+W']);
const HELD: Record<string, string> = { Cmd: 'CmdOrCtrl', Ctrl: 'Ctrl', Alt: 'Alt', Opt: 'Alt', Shift: 'Shift' };

export function accelerator(keys: string | null | undefined): string | null {
  if (!keys || RESERVED.has(keys)) return null;
  const parts = keys.split('+');
  const held = parts.slice(0, -1);
  if (!held.includes('Cmd') && !held.includes('Ctrl')) return null;
  const out: string[] = [];
  for (const h of held) {
    if (!HELD[h]) return null;
    out.push(HELD[h]);
  }
  const key = parts[parts.length - 1];
  if (!key || !/^([A-Za-z0-9]|F([1-9]|1[0-2])|[=,.\/;'`\[\]\\-])$/.test(key)) return null;
  out.push(key.length === 1 ? key.toUpperCase() : key);
  return out.join('+');
}

export const wantsNativeMenus = (): boolean => document.documentElement.classList.contains('tb-mac');

export class NativeMenus {
  private building = false;
  private again = false;
  private off = false;
  private timer = 0;
  private built = '';

  constructor(private readonly bar: MenuBar) {}

  start(): void {
    this.bar.onLoad = () => this.schedule(0);
    window.addEventListener('focus', () => this.schedule());
    for (const type of ['pointerup', 'keyup'] as const) document.addEventListener(type, () => this.schedule(), { capture: true, passive: true });
    this.schedule(0);
  }

  schedule(delay = 400): void {
    if (this.off) return;
    window.clearTimeout(this.timer);
    this.timer = window.setTimeout(() => void this.sync(), delay);
  }

  private async sync(): Promise<void> {
    if (this.building) {
      this.again = true;
      return;
    }
    this.building = true;
    try {
      const shape = JSON.stringify(this.bar.titles().map((t) => this.bar.itemsFor(t).map((e) => (e === '-' ? e : [e.label, e.checked ?? null, e.enabled ?? true, e.shortcut ?? '']))));
      if (shape !== this.built) {
        await this.build();
        this.built = shape;
      }
    } catch (err) {
      this.off = true;
      console.warn('[formencoder] the macOS menu bar could not be built; no menu bar is drawn in the window on macOS, so the command palette (Cmd+K) reaches every command', err);
    } finally {
      this.building = false;
      if (this.again) {
        this.again = false;
        this.schedule(0);
      }
    }
  }

  private async build(): Promise<void> {
    const api: Api = await import('@tauri-apps/api/menu');
    const from = async (entries: PopupEntry[]): Promise<unknown[]> => {
      const out: unknown[] = [];
      for (const e of entries) {
        if (e === '-') {
          if (out.length) out.push(await api.PredefinedMenuItem.new({ item: 'Separator' }));
          continue;
        }
        out.push(await this.item(api, e, from));
      }
      return out;
    };
    const app = await api.Submenu.new({
      text: 'FormEncoder',
      items: [
        await api.PredefinedMenuItem.new({ item: { About: null } }),
        await api.PredefinedMenuItem.new({ item: 'Separator' }),
        await api.PredefinedMenuItem.new({ item: 'Services' }),
        await api.PredefinedMenuItem.new({ item: 'Separator' }),
        await api.PredefinedMenuItem.new({ item: 'Hide' }),
        await api.PredefinedMenuItem.new({ item: 'HideOthers' }),
        await api.PredefinedMenuItem.new({ item: 'ShowAll' }),
        await api.PredefinedMenuItem.new({ item: 'Separator' }),
        await api.PredefinedMenuItem.new({ item: 'Quit' }),
      ],
    });
    const edit = await api.Submenu.new({
      text: 'Edit',
      items: [
        await api.PredefinedMenuItem.new({ item: 'Cut' }),
        await api.PredefinedMenuItem.new({ item: 'Copy' }),
        await api.PredefinedMenuItem.new({ item: 'Paste' }),
        await api.PredefinedMenuItem.new({ item: 'SelectAll' }),
        await api.PredefinedMenuItem.new({ item: 'Separator' }),
        ...(await from(this.bar.itemsFor('Edit'))),
      ] as never[],
    });
    const menus: unknown[] = [app];
    for (const title of this.bar.titles()) {
      if (title === 'Edit') {
        menus.push(edit);
        continue;
      }
      const items = await from(this.bar.itemsFor(title));
      if (items.length) menus.push(await api.Submenu.new({ text: title, items: items as never[] }));
    }
    const menu = await api.Menu.new({ items: menus as never[] });
    await menu.setAsAppMenu();
  }

  private async item(api: Api, e: PopupItem, from: (entries: PopupEntry[]) => Promise<unknown[]>): Promise<unknown> {
    if (e.children) {
      const kids = typeof e.children === 'function' ? await e.children() : e.children;
      return api.Submenu.new({ text: e.label, items: (await from(kids)) as never[] });
    }
    const acc = accelerator(e.shortcut);
    const base = { text: e.label, enabled: e.enabled !== false, action: () => e.run?.() };
    if (e.checked === true || e.checked === false) return api.CheckMenuItem.new({ ...base, checked: e.checked, ...(acc ? { accelerator: acc } : {}) });
    return acc ? api.MenuItem.new({ ...base, accelerator: acc }).catch(() => api.MenuItem.new(base)) : api.MenuItem.new(base);
  }
}
