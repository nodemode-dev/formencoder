import type { Ctx } from '../app/ctx';
import type { CommandSpec } from '../engine/types';
import { cliLine, copyText, mcpCall } from './command-line';
import { el, patchList, q, setClass, setDisabled, setText, setTitle } from './dom';
import { keyLabel } from './popup';

interface Entry {
  id: string;
  label: string;
  path: string;
  keys: string;
  kind: 'command' | 'preset' | 'panel';
  run: () => void;
  spec?: CommandSpec;
  ask?: () => void;
}

export class Palette {
  private readonly root: HTMLElement;
  private readonly input: HTMLInputElement;
  private readonly list: HTMLElement;
  private readonly cli: HTMLElement;
  private readonly copyButtons: HTMLButtonElement[];
  private entries: Entry[] = [];
  private picked = 0;
  private shown: Entry[] = [];
  extraEntries: () => Entry[] = () => [];

  constructor(private readonly ctx: Ctx, private readonly shortcut: (id: string) => string) {
    this.root = el(`<div class="fx-palette-scrim" hidden><div class="cv-search-pop fx-palette" role="dialog" aria-label="Command palette">
      <input class="cv-search-input" placeholder="Search every command, preset and panel" spellcheck="false" data-automation-id="palette.input">
      <div class="cv-search-results fx-palette-list" role="listbox"></div>
      <div class="fx-palette-cmd" data-automation-id="palette.cli"><code class="fx-pal-cli"></code><button class="cv-btn cv-btn-ghost fx-pal-copy" type="button" data-copy="cli">Copy CLI</button><button class="cv-btn cv-btn-ghost fx-pal-copy" type="button" data-copy="mcp">Copy MCP</button></div>
      <div class="fx-palette-foot"><span>Enter runs</span><span>Shift+Enter opens its options</span><span>Esc closes</span><span class="fx-palette-count"></span></div>
    </div></div>`);
    this.input = q<HTMLInputElement>(this.root, 'input');
    this.list = q(this.root, '.fx-palette-list');
    this.cli = q(this.root, '.fx-pal-cli');
    this.copyButtons = Array.from(this.root.querySelectorAll<HTMLButtonElement>('.fx-pal-copy'));
    for (const b of this.copyButtons) {
      b.addEventListener('pointerdown', (e) => e.preventDefault());
      b.addEventListener('click', () => {
        const spec = this.shown[this.picked]?.spec;
        if (!spec) return;
        if (b.dataset.copy === 'cli') void copyText(cliLine(spec, {}), 'command line');
        else void copyText(mcpCall(spec, {}), 'MCP call');
      });
    }
    document.getElementById('overlay-root')?.appendChild(this.root);
    this.root.addEventListener('pointerdown', (e) => {
      if (e.target === this.root && e.pointerType !== 'touch') this.close();
    });
    this.root.addEventListener('click', (e) => {
      if (e.target === this.root && (e as PointerEvent).pointerType === 'touch') this.close();
    });
    this.input.addEventListener('input', () => {
      this.picked = 0;
      this.render();
    });
    this.input.addEventListener('keydown', (e) => {
      e.stopPropagation();
      if (e.key === 'Escape') this.close();
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        this.picked = Math.max(0, Math.min(this.shown.length - 1, this.picked + (e.key === 'ArrowDown' ? 1 : -1)));
        this.highlight();
      }
      if (e.key === 'Enter') {
        e.preventDefault();
        const it = this.shown[this.picked];
        if (it) {
          this.close();
          if (e.shiftKey && it.ask) it.ask();
          else it.run();
        }
      }
    });
  }

  get isOpen(): boolean {
    return !this.root.hidden;
  }

  async open(query = ''): Promise<void> {
    const presets = await this.ctx.presets().catch(() => []);
    this.entries = [
      ...[...this.ctx.specs.values()].filter((s) => s.menu).map<Entry>((s) => ({
        id: s.id,
        label: s.label.replace(/\.\.\.$/, ''),
        path: s.menu,
        keys: keyLabel(this.shortcut(s.id) || s.shortcut),
        kind: 'command',
        run: () => void this.ctx.invoke(s.id),
        spec: s,
        ask: this.ctx.hasParams(s.id) ? () => void this.ctx.invoke(s.id, null, true) : undefined,
      })),
      ...presets.map<Entry>((p) => ({
        id: p.id,
        label: p.name,
        path: `Apply Preset / ${p.category}`,
        keys: '',
        kind: 'preset',
        run: () => void this.ctx.invoke('queue.setPreset', { preset: p.id }),
      })),
      ...this.extraEntries(),
    ];
    this.root.hidden = false;
    this.input.value = query;
    this.picked = 0;
    this.render();
    this.input.focus();
    this.input.select();
  }

  close(): void {
    this.root.hidden = true;
  }

  private score(e: Entry, q: string): number {
    if (!q) return e.kind === 'panel' ? 1 : 0.5;
    const l = e.label.toLowerCase();
    if (l === q) return 100;
    if (l.startsWith(q)) return 80;
    if (l.includes(q)) return 60;
    if (e.id.toLowerCase().includes(q)) return 40;
    if (e.path.toLowerCase().includes(q)) return 20;
    const words = q.split(/\s+/).filter(Boolean);
    if (words.length > 1 && words.every((w) => l.includes(w) || e.path.toLowerCase().includes(w))) return 30;
    return 0;
  }

  private render(): void {
    const qy = this.input.value.trim().toLowerCase();
    this.shown = this.entries
      .map((e) => [e, this.score(e, qy)] as const)
      .filter(([, s]) => s > 0)
      .sort((a, b) => b[1] - a[1] || a[0].label.localeCompare(b[0].label))
      .slice(0, 60)
      .map(([e]) => e);
    setText(q(this.root, '.fx-palette-count'), `${this.shown.length} of ${this.entries.length}`);
    patchList(this.list, this.shown, {
      key: (e) => `${e.kind}:${e.id}`,
      create: (e) => {
        const n = el('<div class="cv-search-item fx-palette-item" role="option"><span class="fx-pal-label"></span><span class="fx-pal-path"></span><span class="cv-search-keys"></span></div>');
        const choose = (ev: MouseEvent): void => {
          ev.preventDefault();
          this.close();
          const cur = this.shown.find((x) => `${x.kind}:${x.id}` === n.dataset.key) ?? e;
          if (ev.altKey && cur.ask) cur.ask();
          else cur.run();
        };
        n.addEventListener('pointerdown', (ev) => { if (ev.pointerType !== 'touch') choose(ev); });
        n.addEventListener('click', (ev) => { if ((ev as PointerEvent).pointerType === 'touch') choose(ev); });
        return n;
      },
      update: (n, e) => {
        setText(n.children[0], e.label);
        setText(n.children[1], e.path || e.id);
        setText(n.children[2], e.keys);
      },
    });
    this.highlight();
  }

  private highlight(): void {
    Array.from(this.list.children).forEach((n, i) => setClass(n, 'is-picked', i === this.picked));
    (this.list.children[this.picked] as HTMLElement | undefined)?.scrollIntoView({ block: 'nearest' });
    const spec = this.shown[this.picked]?.spec;
    const line = spec ? `${cliLine(spec, {})}  ·  MCP ${spec.mcpName || spec.id}${this.shown[this.picked]?.ask ? '  ·  Shift+Enter for its options' : ''}` : '';
    setText(this.cli, line);
    setTitle(this.cli, line);
    for (const b of this.copyButtons) setDisabled(b, !spec);
  }
}
