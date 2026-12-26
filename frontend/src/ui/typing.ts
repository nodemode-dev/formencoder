import { onAndroid } from './android';

const FIELD = 'input:not([type="checkbox"], [type="radio"], [type="range"], [type="button"], [type="color"], [type="file"]), textarea, select, [contenteditable="true"]';

export function typingIn(within: Node): HTMLElement | null {
  const at = document.activeElement;
  return at instanceof HTMLElement && at.matches(FIELD) && within.contains(at) ? at : null;
}

/** The keyboard changes only the height: a menu is placed again then, and closes for any other resize. */
export function onWindowResize(close: () => void, place: () => void): void {
  let wide = window.innerWidth;
  window.addEventListener('resize', () => {
    const same = window.innerWidth === wide;
    wide = window.innerWidth;
    if (same && onAndroid()) place();
    else close();
  });
}

export function startTyping(): void {
  if (!onAndroid()) return;
  let frame = 0;
  window.addEventListener('resize', () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      frame = requestAnimationFrame(() => typingIn(document)?.scrollIntoView({ block: 'nearest', inline: 'nearest' }));
    });
  });
}
