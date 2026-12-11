import { el } from './dom';

const timers = new WeakMap<Element, number>();

export function toast(text: string, kind: 'info' | 'error' | 'ok' = 'info', action?: { label: string; run: () => void }): void {
  const root = document.getElementById('toast-root');
  if (!root) return;
  const ms = action ? 12000 : kind === 'error' ? 6000 : 3600, cls = `cv-toast${kind === 'error' ? ' is-error' : kind === 'ok' ? ' is-ok' : ''}${action ? ' has-action' : ''}`;
  const same = Array.from(root.children).find((n) => (action ? n.firstElementChild?.textContent : n.textContent) === text && n.className === cls);
  if (same) {
    window.clearTimeout(timers.get(same));
    timers.set(same, window.setTimeout(() => same.remove(), ms));
    return;
  }
  const node = el(`<div class="${cls}" role="status"></div>`);
  if (action) {
    const words = el('<span class="cv-toast-text"></span>');
    words.textContent = text;
    const go = el<HTMLButtonElement>('<button class="cv-btn cv-toast-act" type="button"></button>');
    go.textContent = action.label;
    go.addEventListener('click', () => {
      window.clearTimeout(timers.get(node));
      node.remove();
      action.run();
    });
    node.append(words, go);
  } else node.textContent = text;
  root.appendChild(node);
  while (root.children.length > 4) root.firstElementChild?.remove();
  timers.set(node, window.setTimeout(() => node.remove(), ms));
}
