import { CONFIG, parseTags } from './util.js';

/**
 * Fills `box` with a button for every tag in use. Clicking one adds it to or
 * removes it from the comma-separated `input`.
 * Returns a function that updates which buttons are on, for when the input is
 * changed from code.
 */
export function buildPicker(box, input) {
  const buttons = CONFIG.tags.map(tag => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = tag;
    button.addEventListener('click', () => toggle(tag));
    return button;
  });

  function toggle(tag) {
    const tags = parseTags(input.value);
    const i = tags.findIndex(t => t.toLowerCase() === tag.toLowerCase());
    if (i >= 0) tags.splice(i, 1);
    else tags.push(tag);
    input.value = tags.join(', ');
    sync();
  }

  function sync() {
    const chosen = parseTags(input.value).map(t => t.toLowerCase());
    buttons.forEach(b => b.classList.toggle('on', chosen.includes(b.textContent.toLowerCase())));
  }

  box.replaceChildren(...buttons);
  input.addEventListener('input', sync);
  sync();
  return sync;
}
