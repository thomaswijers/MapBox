import { $ } from './util.js';
import { errorText, tell, waitForChoice } from './dialogs.js';
import { withPin } from './pin.js';

const dialog = $('delete-dialog');
const text = $('delete-text');
const image = $('delete-image');

document.querySelectorAll('.delete-form').forEach(form => {
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const card = form.closest('.map-card');
    const name = card.dataset.name;

    image.src = card.querySelector('.preview img').src;
    image.alt = name;
    text.textContent = `"${name}" will be removed from the box and from its groups. This can't be undone.`;
    if (card.classList.contains('current')) text.textContent += ' It is on the screen now, so the screen will go black.';
    if (await waitForChoice(dialog) !== 'delete') return;

    const res = await withPin('Enter the PIN to delete maps.', () => fetch(form.action, { method: 'POST' }));
    if (res === undefined) return;
    if (res?.ok) location.reload();
    else await tell('Could not delete the map', await errorText(res));
  });
});
