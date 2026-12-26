import { onAndroid } from './android';
import type { Dialog } from './dialogs';
import { el, q, setClass, setText } from './dom';
import { icon } from './icons';
import { typingIn } from './typing';

const FOLD_KEY = 'formencoder.prefsRailCollapsed';
const SPOT_KEY = 'formencoder.dialogSpots';
const FOLD_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M11 6l-6 6 6 6M19 6l-6 6 6 6"/></svg>';
const FOCUSABLE = 'button, input, select, textarea, a[href], [tabindex="0"]';

interface Section { tab: HTMLButtonElement; sec: HTMLElement; body: HTMLElement }

export class PrefsShell {
  private readonly frame: HTMLElement;
  private readonly head: HTMLElement;
  private readonly rail = el('<div class="fx-prefs-rail"></div>');
  private readonly nav = el('<nav class="fx-prefs-nav" role="tablist" aria-orientation="vertical" aria-label="Preference sections"></nav>');
  private readonly pages = el('<div class="fx-prefs-pages"></div>');
  private readonly port = el('<span class="fx-prefs-port" aria-hidden="true"></span>');
  private readonly shade: SVGPathElement;
  private readonly line: SVGPathElement;
  private readonly sections = new Map<string, Section>();
  private current = '';
  private wireD = '';
  private portY = -1;
  private wireRaf = 0;
  private spyRaf = 0;
  private spyMuted = 0;
  private offset = { x: 0, y: 0 };

  constructor(private readonly dialog: Dialog) {
    this.frame = q(dialog.scrim, '.cv-dialog');
    this.head = q(dialog.scrim, '.cv-dialog-head');
    this.frame.classList.add('fx-prefs-dlg');
    this.head.prepend(el(`<span class="fx-prefs-headicon">${icon('settings', 16)}</span>`));
    dialog.body.appendChild(this.pages);
    const wire = el<HTMLElement>('<svg class="fx-prefs-wire" aria-hidden="true"><path class="fx-prefs-wire-shade"></path><path class="fx-prefs-wire-line"></path></svg>');
    this.shade = q<SVGPathElement>(wire, '.fx-prefs-wire-shade');
    this.line = q<SVGPathElement>(wire, '.fx-prefs-wire-line');
    this.rail.append(this.nav, this.foldButton());
    this.frame.append(this.rail, wire, this.port);
    this.nav.addEventListener('keydown', (e) => this.railKey(e));
    dialog.scrim.addEventListener('keydown', (e) => this.key(e));
    dialog.onClose = () => this.expanded(false);
    this.pages.addEventListener('scroll', () => this.queueSpy(), { passive: true });
    new ResizeObserver(() => this.queueWire()).observe(this.frame);
    window.addEventListener('resize', () => {
      if (onAndroid()) this.frame.style.translate = typingIn(this.frame) || !(this.offset.x || this.offset.y) ? '' : `${this.offset.x}px ${this.offset.y}px`;
      this.queueWire();
    });
    this.bindMove();
  }

  add(id: string, label: string, glyph: string, body: HTMLElement): void {
    const tab = el<HTMLButtonElement>(`<button class="fx-prefs-railtab" type="button" role="tab" aria-selected="false" tabindex="-1"><span class="fx-prefs-tabicon">${icon(glyph, 18)}</span><span class="fx-prefs-tablabel"></span></button>`);
    const sec = el(`<section class="fx-prefs-sec" role="tabpanel"><button class="fx-prefs-sechead" type="button" aria-expanded="true"><span class="fx-prefs-secicon">${icon(glyph, 16)}</span><span class="fx-prefs-seclabel"></span><span class="fx-prefs-chev">${icon('chevronDown', 16)}</span></button></section>`);
    setText(q(tab, '.fx-prefs-tablabel'), label);
    setText(q(sec, '.fx-prefs-seclabel'), label);
    tab.title = label;
    tab.dataset.section = id;
    tab.dataset.automationId = `preferences.${id}`;
    sec.dataset.section = id;
    body.classList.add('fx-prefs-secbody');
    sec.appendChild(body);
    tab.addEventListener('click', () => this.show(id));
    q(sec, '.fx-prefs-sechead').addEventListener('click', () => this.fold(id));
    this.nav.appendChild(tab);
    this.pages.appendChild(sec);
    this.sections.set(id, { tab, sec, body });
  }

  open(id: string): void {
    const start = this.sections.has(id) ? id : [...this.sections.keys()][0];
    this.dialog.open(this.sections.get(start)?.tab ?? null);
    this.expanded(true);
    const kept = this.offset;
    this.offset = { x: 0, y: 0 };
    this.frame.style.translate = '';
    this.moveTo(kept.x, kept.y);
    this.mark(start);
    this.scrollTo(start, 'auto');
    this.queueWire();
  }

  private show(id: string): void {
    this.mark(id);
    this.scrollTo(id, 'smooth');
  }

  private expanded(on: boolean): void {
    for (const b of document.querySelectorAll('[data-prefs-open]')) b.setAttribute('aria-expanded', String(on));
  }

  private foldButton(): HTMLButtonElement {
    const b = el<HTMLButtonElement>(`<button class="fx-prefs-fold" type="button"><span class="icon" style="width:18px;height:18px" aria-hidden="true">${FOLD_ICON}</span></button>`);
    let folded = false;
    try { folded = localStorage.getItem(FOLD_KEY) === '1'; } catch { folded = false; }
    const paint = (): void => {
      setClass(this.frame, 'is-rail-collapsed', folded);
      b.title = folded ? 'Expand tabs' : 'Collapse tabs';
      b.setAttribute('aria-label', b.title);
      b.setAttribute('aria-expanded', String(!folded));
      this.queueWire();
    };
    b.addEventListener('click', () => {
      folded = !folded;
      paint();
      try { localStorage.setItem(FOLD_KEY, folded ? '1' : '0'); } catch { return; }
    });
    paint();
    return b;
  }

  private mark(id: string): void {
    if (this.current === id) return;
    this.current = id;
    for (const [sid, s] of this.sections) {
      const on = sid === id;
      setClass(s.sec, 'is-current', on);
      setClass(s.tab, 'is-active', on);
      s.tab.setAttribute('aria-selected', String(on));
      s.tab.setAttribute('tabindex', on ? '0' : '-1');
    }
    this.queueWire();
  }

  private scrollTo(id: string, behavior: ScrollBehavior): void {
    const s = this.sections.get(id);
    if (!s) return;
    if (s.sec.classList.contains('is-folded')) this.fold(id);
    const top = s.sec.getBoundingClientRect().top - this.pages.getBoundingClientRect().top + this.pages.scrollTop - 12;
    this.spyMuted = performance.now() + 700;
    this.pages.scrollTo({ top, behavior });
  }

  private fold(id: string): void {
    const s = this.sections.get(id);
    if (!s) return;
    const folded = !s.sec.classList.contains('is-folded');
    setClass(s.sec, 'is-folded', folded);
    s.body.hidden = folded;
    q(s.sec, '.fx-prefs-sechead').setAttribute('aria-expanded', String(!folded));
    this.queueWire();
    this.queueSpy();
  }

  private queueSpy(): void {
    if (this.spyRaf) return;
    this.spyRaf = requestAnimationFrame(() => {
      this.spyRaf = 0;
      const pages = this.pages;
      if (!pages.clientHeight || performance.now() < this.spyMuted) return;
      const all = [...this.sections];
      const edge = pages.getBoundingClientRect().top + 24;
      const atEnd = pages.scrollHeight > pages.clientHeight + 4 && pages.scrollTop + pages.clientHeight >= pages.scrollHeight - 2;
      const passed = all.filter(([, s]) => s.sec.getBoundingClientRect().top <= edge);
      const now = atEnd ? all[all.length - 1] : passed[passed.length - 1] ?? all[0];
      if (now) this.mark(now[0]);
    });
  }

  private queueWire(): void {
    if (this.wireRaf) return;
    this.wireRaf = requestAnimationFrame(() => {
      this.wireRaf = 0;
      this.drawWire();
    });
  }

  private drawWire(): void {
    const tab = this.sections.get(this.current)?.tab;
    const F = this.frame.getBoundingClientRect();
    if (!this.dialog.isOpen || !F.width || !tab) return;
    const N = this.nav.getBoundingClientRect();
    let T = tab.getBoundingClientRect();
    if (T.top < N.top || T.bottom > N.bottom) {
      this.nav.scrollTop += T.top < N.top ? T.top - N.top - 6 : T.bottom - N.bottom + 6;
      T = tab.getBoundingClientRect();
    }
    if (T.left < N.left || T.right > N.right) {
      this.nav.scrollLeft += T.left < N.left ? T.left - N.left - 6 : T.right - N.right + 6;
      T = tab.getBoundingClientRect();
    }
    const portY = Math.round(this.head.getBoundingClientRect().bottom - F.top);
    const sx = Math.round(T.right - F.left);
    const ty = Math.round(T.top - F.top + T.height / 2);
    const rr = this.rail.getBoundingClientRect().right - F.left;
    const trunk = Math.round(rr - rr * 0.45);
    const dy = portY - ty;
    const r = 10;
    const dir = dy > 0 ? 1 : -1;
    const d = Math.abs(dy) < 2 * r
      ? `M ${sx} ${ty} H ${trunk} V ${portY} H -7`
      : `M ${sx} ${ty} H ${trunk - r} a ${r} ${r} 0 0 ${dir > 0 ? 1 : 0} ${r} ${dir * r} V ${portY - dir * r} a ${r} ${r} 0 0 ${dir > 0 ? 0 : 1} ${r} ${dir * r} H -7`;
    if (d !== this.wireD) {
      this.wireD = d;
      this.shade.setAttribute('d', d);
      this.line.setAttribute('d', d);
    }
    if (portY !== this.portY) {
      this.portY = portY;
      this.port.style.transform = `translateY(${portY}px)`;
    }
  }

  private railKey(e: KeyboardEvent): void {
    if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) return;
    e.preventDefault();
    const ids = [...this.sections.keys()];
    const at = ids.indexOf(this.current);
    const next = e.key === 'Home' ? 0 : e.key === 'End' ? ids.length - 1 : (at + (e.key === 'ArrowDown' ? 1 : ids.length - 1)) % ids.length;
    this.show(ids[next]);
    this.sections.get(ids[next])?.tab.focus();
  }

  private key(e: KeyboardEvent): void {
    if ((e.metaKey || e.ctrlKey) && e.key === ',') {
      e.preventDefault();
      this.dialog.close();
      return;
    }
    if (e.key !== 'Tab') return;
    const items = Array.from(this.dialog.scrim.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((n) => n.offsetParent !== null && n.tabIndex >= 0);
    if (document.activeElement !== (e.shiftKey ? items[0] : items[items.length - 1])) return;
    e.preventDefault();
    (e.shiftKey ? items[items.length - 1] : items[0])?.focus();
  }

  private bindMove(): void {
    try {
      const kept = JSON.parse(localStorage.getItem(SPOT_KEY) ?? '{}') as { x?: unknown; y?: unknown };
      if (typeof kept.x === 'number' && typeof kept.y === 'number') this.offset = { x: kept.x, y: kept.y };
    } catch { this.offset = { x: 0, y: 0 }; }
    const head = this.head;
    head.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || (e.target as Element).closest('button, input, label')) return;
      const at = { ...this.offset };
      const sx = e.clientX;
      const sy = e.clientY;
      head.setPointerCapture(e.pointerId);
      const move = (ev: PointerEvent): void => this.moveTo(at.x + ev.clientX - sx, at.y + ev.clientY - sy);
      const up = (): void => {
        head.removeEventListener('pointermove', move);
        head.removeEventListener('pointerup', up);
        head.removeEventListener('pointercancel', up);
        try { localStorage.setItem(SPOT_KEY, JSON.stringify(this.offset)); } catch { return; }
      };
      head.addEventListener('pointermove', move);
      head.addEventListener('pointerup', up);
      head.addEventListener('pointercancel', up);
    });
  }

  private moveTo(x: number, y: number): void {
    const was = this.offset;
    const r = this.frame.getBoundingClientRect();
    if (!r.width) return;
    const left = r.left - was.x;
    const top = r.top - was.y;
    const nx = Math.min(Math.max(x, 48 - r.width - left), window.innerWidth - 48 - left);
    const ny = Math.min(Math.max(y, -top), window.innerHeight - 44 - top);
    this.offset = { x: nx, y: ny };
    this.frame.style.translate = nx || ny ? `${nx}px ${ny}px` : '';
  }
}
