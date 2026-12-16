import type { Ctx } from '../app/ctx';
import { activeProvider, failure, heldProviders, listModels, loadProviders, saveKey, saveProviders, watchProviders, type Provider, type ProvidersView } from '../engine/providers';
import { el, escapeHtml, q, setChecked, setClass, setHidden, setText, setValue } from './dom';
import { toast } from './toast';

const BODY = `<div class="fe-pv">
<div class="fx-prefs-section">Assistant</div>
<label class="fe-field fe-prefs-row"><span class="fe-field-label">Turn the Assistant on</span><span class="fe-field-ctl"><input type="checkbox" class="fx-check" data-pv="assistant" data-automation-id="preferences.assistant"></span></label>
<p class="fx-prefs-note">The Assistant is a panel (Window, Assistant). You ask it in words, and it runs formencoder's own commands, where you see each change in the queue and can undo it. Deleting, clearing, publishing to an outside service and changing preferences stay yours, from the menus. It is off until you turn it on here, and it uses the provider below.</p>
<div class="fx-prefs-section">Language Model Provider</div>
<label class="fe-field fe-prefs-row"><span class="fe-field-label">Provider</span><span class="fe-field-ctl"><select class="fx-select" data-pv="active" aria-label="Provider" data-automation-id="preferences.provider"></select></span></label>
<label class="fe-field fe-prefs-row" data-row="name"><span class="fe-field-label">Name</span><span class="fe-field-ctl"><input class="cv-input" type="text" spellcheck="false" autocomplete="off" data-pv="name" aria-label="Provider name"></span></label>
<label class="fe-field fe-prefs-row"><span class="fe-field-label">Address</span><span class="fe-field-ctl"><input class="cv-input" type="text" spellcheck="false" autocomplete="off" data-pv="base" aria-label="Provider address"></span></label>
<label class="fe-field fe-prefs-row"><span class="fe-field-label">Model</span><span class="fe-field-ctl"><input class="cv-input" type="text" spellcheck="false" autocomplete="off" list="fe-pv-models" data-pv="model" aria-label="Model"></span></label>
<datalist id="fe-pv-models"></datalist>
<div class="fe-pv-run"><span class="fx-note" data-note="models">&nbsp;</span><button class="cv-btn" type="button" data-act="models">List Models</button></div>
<label class="fe-field fe-prefs-row"><span class="fe-field-label">Key</span><span class="fe-field-ctl"><input class="cv-input" type="password" spellcheck="false" autocomplete="off" placeholder="Paste a key" data-pv="key" aria-label="Key"></span></label>
<div class="fe-pv-run"><span class="fx-note" data-note="key">&nbsp;</span><span class="fe-pv-acts"><button class="cv-btn" type="button" data-act="key">Save Key</button><button class="cv-btn" type="button" data-act="clear">Clear</button></span></div>
<div class="fe-pv-run"><button class="cv-btn" type="button" data-act="add">Add Your Own Provider</button><button class="cv-btn" type="button" data-act="remove">Remove This Provider</button></div>
<p class="fx-prefs-note" data-note="kept">&nbsp;</p>
<p class="fx-prefs-note">OpenCode, OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama and LM Studio are ready to use; your own is any OpenAI-compatible address, with a key and a model typed or picked from its list. Ollama and LM Studio run on this computer or your network and usually need no key.</p>
</div>`;

export function providersPane(ctx: Ctx): HTMLElement {
  const host = el(BODY);
  const pick = <T extends HTMLElement>(sel: string): T => q<T>(host, sel);
  const assistant = pick<HTMLInputElement>('[data-pv="assistant"]');
  const active = pick<HTMLSelectElement>('[data-pv="active"]');
  const name = pick<HTMLInputElement>('[data-pv="name"]');
  const nameRow = pick('[data-row="name"]');
  const base = pick<HTMLInputElement>('[data-pv="base"]');
  const model = pick<HTMLInputElement>('[data-pv="model"]');
  const models = pick<HTMLDataListElement>('datalist');
  const key = pick<HTMLInputElement>('[data-pv="key"]');
  const keyNote = pick('[data-note="key"]');
  const modelsNote = pick('[data-note="models"]');
  const kept = pick('[data-note="kept"]');
  const remove = pick<HTMLButtonElement>('[data-act="remove"]');
  let view: ProvidersView | null = null;

  const current = (): Provider | undefined => (view ? activeProvider(view) : undefined);

  const paint = (v: ProvidersView): void => {
    view = v;
    const ids = v.providers.list.map((p) => `${p.id}=${p.name}`).join('|');
    if (active.dataset.ids !== ids) {
      active.dataset.ids = ids;
      active.innerHTML = v.providers.list.map((p) => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)}</option>`).join('');
    }
    setValue(active, v.providers.active);
    setChecked(assistant, v.assistant.enabled);
    setText(kept, v.kept);
    const p = activeProvider(v);
    if (!p) return;
    const local = p.kind === 'custom' || !!v.presets.find((x) => x.id === p.id)?.local;
    setValue(base, p.base_url);
    if (base.readOnly === local) base.readOnly = !local;
    setClass(base, 'is-readonly', !local);
    setValue(model, p.model);
    setValue(name, p.name);
    setHidden(nameRow, p.kind !== 'custom');
    setHidden(remove, p.kind !== 'custom');
    const k = v.keys.find((x) => x.id === p.id);
    setText(keyNote, k?.error ? k.error : k?.present ? `A key is kept${k.last4 ? `, ending ${k.last4}` : ''}. It is sent only to ${p.base_url || 'this provider'}.` : local ? 'No key: a server on your computer or network usually needs none.' : 'No key yet. Paste it here and press Save Key.');
  };

  const run = async (step: () => Promise<ProvidersView>): Promise<void> => {
    try {
      paint(await step());
    } catch (err) {
      toast(failure(err), 'error');
      const was = heldProviders();
      if (was) paint(was);
    }
  };

  const change = (patch: Partial<ProvidersView['providers']>): Promise<void> => {
    const v = view;
    return v ? run(() => saveProviders({ providers: { ...v.providers, ...patch } })) : Promise.resolve();
  };

  const edit = (patch: Partial<Provider>): Promise<void> => {
    const v = view;
    const p = current();
    return v && p ? change({ list: v.providers.list.map((x) => (x.id === p.id ? { ...x, ...patch } : x)) }) : Promise.resolve();
  };

  assistant.addEventListener('change', () => { void run(() => saveProviders({ assistant: { enabled: assistant.checked } })); });
  active.addEventListener('change', () => { setText(modelsNote, ' '); models.replaceChildren(); void change({ active: active.value }); });
  name.addEventListener('change', () => { void edit({ name: name.value.trim() }); });
  base.addEventListener('change', () => { void edit({ base_url: base.value.trim() }); });
  model.addEventListener('change', () => { void edit({ model: model.value.trim() }); });
  host.addEventListener('click', (e) => {
    const b = (e.target as HTMLElement).closest<HTMLButtonElement>('button[data-act]');
    const p = current();
    const v = view;
    if (!b || !p || !v) return;
    const act = b.dataset.act;
    if (act === 'key' || act === 'clear') {
      const given = act === 'key' ? key.value : '';
      if (act === 'key' && !given.trim()) return;
      void run(() => saveKey(p.id, given)).then(() => { key.value = ''; });
    } else if (act === 'add') {
      let n = 1;
      while (v.providers.list.some((x) => x.id === `custom-${n}`)) n += 1;
      const id = `custom-${n}`;
      void change({ active: id, list: [...v.providers.list, { id, kind: 'custom', name: `My provider ${n}`, base_url: '', model: '', key_ref: `provider:${id}` }] });
    } else if (act === 'remove' && p.kind === 'custom') {
      void saveKey(p.id, '').catch(() => undefined).then(() => change({ active: 'opencode-zen', list: v.providers.list.filter((x) => x.id !== p.id) }));
    } else if (act === 'models') {
      b.disabled = true;
      setText(modelsNote, 'Asking...');
      listModels(p.id)
        .then((rows) => {
          models.innerHTML = rows.map((m) => `<option value="${escapeHtml(m.id)}"></option>`).join('');
          setText(modelsNote, rows.length ? `${p.name} offers ${rows.length} models: pick one in Model.` : `${p.name} listed no models; type one in Model.`);
          if (rows.length) model.focus();
        })
        .catch((err: unknown) => { setText(modelsNote, failure(err)); toast(failure(err), 'error'); })
        .finally(() => { b.disabled = false; });
    }
  });
  watchProviders(ctx.client, paint);
  void loadProviders().catch(() => undefined);
  return host;
}
