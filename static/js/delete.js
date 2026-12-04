import { $, thumbUrl } from './util.js';
import { errorText, tell, waitForChoice } from './dialogs.js';
import { post } from './api.js';

const dialog = $('delete-dialog');
const text = $('delete-text');
const image = $('delete-image');

/** Asks before deleting the map of `card` (a .map-card), then deletes it. */
export async function deleteMap(card) {
  const name = card.dataset.name;
  image.src = thumbUrl(card.dataset.id);
  image.alt = name;
  text.textContent = `"${name}" will be removed from the Sheikah Slate and from its sessions. This can't be undone.`;
  if (card.classList.contains('live')) text.textContent += ' It is on the screen now, so the screen will go black.';
  if (await waitForChoice(dialog) !== 'delete') return;

  const res = await post('/delete/' + card.dataset.id);
  if (res?.ok) location.reload();
  else await tell('Could not delete the map', await errorText(res));
}
