import { api } from '../engine/client';
import { el } from './dom';

export function thirdPartyNotices(): HTMLElement {
  const section = el(`<details class="fx-notices"><summary>Third-party notices</summary><pre class="fx-notices-text" tabindex="0">Loading the notices...</pre></details>`) as HTMLDetailsElement;
  const text = section.querySelector('pre') as HTMLElement;
  let asked = false;
  section.addEventListener('toggle', () => {
    if (!section.open || asked) return;
    asked = true;
    api<string>('/api/notices')
      .then((body) => { text.textContent = body; })
      .catch(() => {
        asked = false;
        text.textContent = 'The notices could not be loaded. THIRD-PARTY-NOTICES.txt beside the app holds the same text.';
      });
  });
  return section;
}
