import { $, post } from './util.js';

const screenButtons = () => document.querySelectorAll('.show-form button, #blank-form button, #welcome-form button');

/**
 * Moves the "On screen" badge to the map that's now showing (null: none) and
 * tells the rest of the page with a 'screenchange' event.
 */
export function markOnScreen(mapId) {
  for (const card of document.querySelectorAll('.map-card.current')) {
    card.classList.remove('current');
    card.querySelector('.badge')?.remove();
  }
  const card = mapId && document.querySelector(`.map-card[data-id="${mapId}"]`);
  if (card) {
    const badge = document.createElement('span');
    badge.className = 'badge';
    badge.textContent = 'On screen';
    card.classList.add('current');
    card.querySelector('.map-body').prepend(badge);
  }
  document.dispatchEvent(new CustomEvent('screenchange', { detail: mapId }));
}

/** Sends a Show or Blank request in the background, with a spinner on its button. */
async function sendToScreen(form, busyText, mapId) {
  const button = form.querySelector('button');
  const text = button.textContent;
  screenButtons().forEach(b => { b.disabled = true; });
  button.classList.add('loading');
  button.textContent = busyText;

  const res = await post(form.action);

  button.classList.remove('loading');
  screenButtons().forEach(b => { b.disabled = false; });
  if (res?.ok) {
    button.textContent = text;
    markOnScreen(mapId);
  } else {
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

$('welcome-form').addEventListener('submit', e => {
  e.preventDefault();
  sendToScreen(e.currentTarget, 'Showing...', null);
});
