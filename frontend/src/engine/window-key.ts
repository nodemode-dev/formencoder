export const WINDOW_KEY_HEADER = 'x-formencoder-window-key';
const STORE = 'formencoder-window-key';
const CLAIM_STORE = 'formencoder-window-claim';

function remembered(): string {
  try { return sessionStorage.getItem(STORE) ?? ''; } catch { return ''; }
}

function remember(value: string): void {
  try { sessionStorage.setItem(STORE, value); } catch { return; }
}

function claimCode(): string {
  const found = /(?:^#|&)claim=([0-9a-f]{16,128})(?:&|$)/.exec(location.hash);
  if (found) {
    history.replaceState(history.state, '', location.pathname + location.search);
    try { sessionStorage.setItem(CLAIM_STORE, found[1]); } catch { return found[1]; }
    return found[1];
  }
  try { return sessionStorage.getItem(CLAIM_STORE) ?? ''; } catch { return ''; }
}

async function keyWorks(value: string): Promise<boolean> {
  try {
    const res = await fetch('/api/window/ticket', { method: 'POST', headers: { 'x-formencoder-local': '1', [WINDOW_KEY_HEADER]: value } });
    return res.ok;
  } catch {
    return false;
  }
}

let signing: Uint8Array | null = null;

async function loadSigningKey(value: string): Promise<void> {
  try {
    const res = await fetch('/api/window/signing-key', { method: 'POST', headers: { 'x-formencoder-local': '1', [WINDOW_KEY_HEADER]: value } });
    const body = res.ok ? await res.json() as { key?: unknown } : {};
    if (typeof body.key !== 'string' || !body.key) return;
    const raw = atob(body.key.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - (body.key.length % 4)) % 4));
    signing = Uint8Array.from(raw, (c) => c.charCodeAt(0));
  } catch { signing = null; }
}

export const signingKey = (): Uint8Array | null => signing;

function forgetClaim(): void {
  try { sessionStorage.removeItem(CLAIM_STORE); } catch { return; }
}

async function claimKey(code: string): Promise<string> {
  if (!code) return '';
  try {
    const res = await fetch('/api/window/key', { method: 'POST', headers: { 'x-formencoder-local': '1', 'content-type': 'application/json' }, body: JSON.stringify({ code }) });
    forgetClaim();
    const body = res.ok ? await res.json() as { key?: unknown } : {};
    if (typeof body.key === 'string' && body.key) {
      remember(body.key);
      return body.key;
    }
  } catch {
    return '';
  }
  return '';
}

async function findKey(): Promise<string> {
  const holder = window as unknown as { __FORMENCODER_WINDOW_KEY?: unknown };
  const given = holder.__FORMENCODER_WINDOW_KEY;
  delete holder.__FORMENCODER_WINDOW_KEY;
  const code = claimCode();
  if (typeof given === 'string' && given) return given;
  const kept = remembered();
  if (kept && await keyWorks(kept)) return kept;
  return claimKey(code);
}

export async function loadWindowKey(): Promise<string> {
  const key = await findKey();
  if (key) await loadSigningKey(key);
  return key;
}
