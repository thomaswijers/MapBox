import { $, withLoading } from './util.js';
import { post } from './api.js';

const screenButtons = () => document.querySelectorAll('.show-form button, #blank-form button, #welcome-form button');

/**
 * Marks the map that's now showing (null: none) as live in the list and tells
 * the rest of the page with a 'screenchange' event.
 */
export function markOnScreen(mapId) {
  for (const card of document.querySelectorAll('.map-card')) {
    card.classList.toggle('live', card.dataset.id === mapId);
  }
  document.dispatchEvent(new CustomEvent('screenchange', { detail: mapId }));
}

/** Sends a Show or Blank request in the background, with a spinner on its button. */
async function sendToScreen(form, busyText, mapId) {
  const button = form.querySelector('button');
  const others = [...screenButtons()].filter(b => b !== button);
  others.forEach(b => { b.disabled = true; });
  const res = await withLoading(button, busyText, () => post(form.action));
  others.forEach(b => { b.disabled = false; });
  if (res?.ok) {
    markOnScreen(mapId);
  } else {
    const text = button.textContent;
    button.textContent = 'Failed, try again';
    setTimeout(() => { button.textContent = text; }, 2500);
  }
}

// Show forms on the cards and in the preview dialog carry data-map-id.
document.querySelectorAll('.show-form').forEach(form => {
  form.addEventListener('submit', e => {
    e.preventDefault();
    sendToScreen(form, 'Showing...', form.dataset.mapId);
  });
});

$('blank-form').addEventListener('submit', e => {
  e.preventDefault();
  sendToScreen(e.currentTarget, 'Blanking...', null);
});

// The sun or moon on the Blank screen button: picks the day or night picture.
$('night-btn').addEventListener('click', async e => {
  const button = e.currentTarget;
  const night = button.getAttribute('aria-pressed') !== 'true';
  button.setAttribute('aria-pressed', night);
  button.disabled = true;
  const res = await post(`/night/${night ? 1 : 0}`);
  button.disabled = false;
  if (!res?.ok) button.setAttribute('aria-pressed', !night); // not saved: back to how it was
});

$('welcome-form').addEventListener('submit', e => {
  e.preventDefault();
  sendToScreen(e.currentTarget, 'Showing...', null);
});
