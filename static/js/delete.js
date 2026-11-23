import { $ } from './util.js';
import { errorText, tell, waitForChoice } from './dialogs.js';
import { post } from './api.js';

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
    text.textContent = `"${name}" will be removed from the box and from its sessions. This can't be undone.`;
    if (card.classList.contains('live')) text.textContent += ' It is on the screen now, so the screen will go black.';
    if (await waitForChoice(dialog) !== 'delete') return;

    const res = await post(form.action);
    if (res?.ok) location.reload();
    else await tell('Could not delete the map', await errorText(res));
  });
});
