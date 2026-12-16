import type { Ctx } from '../app/ctx';
import { activeProvider, askAssistant, failure, loadProviders, watchProviders, type ProvidersView } from '../engine/providers';
import type { Panel } from '../ui/dock';
import { el, escapeHtml, q, setHidden, setText } from '../ui/dom';

export interface WindowCommand { id: string; title: string; run: () => void }

const KEEP = 80;
const T = {
  off: "The Assistant is off. Turn it on in Preferences, Providers, then ask it here in words: it runs formencoder's own commands, and you see each change in the queue.",
  open: 'Open Preferences, Providers',
  noModel: (name: string) => `${name} has no model chosen yet. Choose one in Preferences, Providers.`,
  ask: 'Ask the Assistant to do something in formencoder',
  send: 'Send',
  working: 'Working...',
  ran: (label: string) => `Ran ${label}.`,
  unknown: (id: string) => `There is no window command ${id}.`,
  done: 'Done.',
  tooLong: 'Stopped after the most steps one question may take; ask again to go on.',
};

export class AssistantPanel implements Panel {
  readonly id = 'assistant';
  readonly title = 'Assistant';
  readonly el: HTMLElement;
  private ready = false;
  private busy = false;
  private readonly using: HTMLElement;
  private readonly off: HTMLElement;
  private readonly log: HTMLElement;
  private readonly form: HTMLFormElement;
  private readonly input: HTMLTextAreaElement;
  private readonly send: HTMLButtonElement;

  constructor(ctx: Ctx, private readonly commands: () => WindowCommand[], openSettings: () => void) {
    this.el = el(`<div class="fe-assist" data-automation-id="assistant">
      <p class="fe-assist-using fx-note" aria-live="polite">&nbsp;</p>
      <div class="fe-assist-off" hidden><p class="fx-note">${escapeHtml(T.off)}</p><button class="cv-btn" type="button" data-act="prefs">${escapeHtml(T.open)}</button></div>
      <ol class="fe-assist-log" aria-live="polite"></ol>
      <form class="fe-assist-ask"><textarea class="cv-input" rows="2" spellcheck="true" aria-label="${escapeHtml(T.ask)}" placeholder="${escapeHtml(T.ask)}" data-automation-id="assistant.input"></textarea><button class="cv-btn cv-btn-primary" type="submit">${escapeHtml(T.send)}</button></form>
    </div>`);
    this.using = q(this.el, '.fe-assist-using');
    this.off = q(this.el, '.fe-assist-off');
    this.log = q(this.el, '.fe-assist-log');
    this.form = q<HTMLFormElement>(this.el, '.fe-assist-ask');
    this.input = q<HTMLTextAreaElement>(this.form, 'textarea');
    this.send = q<HTMLButtonElement>(this.form, 'button');
    q(this.off, '[data-act="prefs"]').addEventListener('click', openSettings);
    this.form.addEventListener('submit', (e) => {
      e.preventDefault();
      const question = this.input.value.trim();
      if (!question || this.busy || !this.ready) return;
      this.input.value = '';
      void this.ask(question);
    });
    this.input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        this.form.requestSubmit();
      }
    });
    this.paintReady();
    watchProviders(ctx.client, (v) => this.paint(v));
    void loadProviders().catch(() => undefined);
  }

  shown(): void {
    if (this.ready) this.input.focus();
  }

  private line(who: 'you' | 'it' | 'step' | 'error', text: string): HTMLElement {
    const li = document.createElement('li');
    li.className = `fe-assist-line is-${who}`;
    li.textContent = text;
    this.log.append(li);
    while (this.log.children.length > KEEP) this.log.firstElementChild?.remove();
    this.log.scrollTop = this.log.scrollHeight;
    return li;
  }

  private paintReady(): void {
    if (this.input.disabled === this.ready) this.input.disabled = !this.ready;
    const off = !this.ready || this.busy;
    if (this.send.disabled !== off) this.send.disabled = off;
    this.form.setAttribute('aria-busy', String(this.busy));
  }

  private paint(v: ProvidersView): void {
    const p = activeProvider(v);
    setHidden(this.off, v.assistant.enabled);
    setText(this.using, !p ? ' ' : p.model ? `${p.name} · ${p.model}` : T.noModel(p.name));
    this.ready = v.assistant.enabled && !!p?.model;
    this.paintReady();
  }

  private async ask(question: string): Promise<void> {
    this.busy = true;
    this.paintReady();
    this.line('you', question);
    const wait = this.line('it', T.working);
    try {
      const listed = this.commands();
      let step = await askAssistant({ question, window: listed.map(({ id, title }) => ({ id, title })) });
      for (;;) {
        for (const r of step.ran) this.line('step', r);
        if (!step.calls.length) break;
        if (step.text) this.line('it', step.text);
        const results = step.calls.map((c) => {
          const cmd = listed.find((x) => x.id === c.command);
          const text = cmd ? (cmd.run(), T.ran(cmd.title)) : T.unknown(c.command);
          this.line('step', text);
          return { id: c.id, text };
        });
        await new Promise((done) => requestAnimationFrame(done));
        step = await askAssistant({ session: step.session, results });
      }
      setText(wait, step.text || (step.stopped ? T.tooLong : T.done));
      wait.title = `${step.provider} · ${step.model}`;
      this.log.append(wait);
    } catch (err) {
      setText(wait, failure(err));
      wait.className = 'fe-assist-line is-error';
    } finally {
      this.busy = false;
      this.paintReady();
    }
  }
}
