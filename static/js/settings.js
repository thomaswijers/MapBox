import { $, withLoading } from './util.js';
import { askConfirm, errorText, tell } from './dialogs.js';
import { withPin } from './pin.js';

const dialog = $('settings-dialog');

$('settings-btn').addEventListener('click', () => dialog.showModal());
$('settings-close').addEventListener('click', () => dialog.close());

$('help-btn').addEventListener('click', () => $('help-dialog').showModal());
$('help-close').addEventListener('click', () => $('help-dialog').close());

// ---------- backup ----------

const restoreInput = $('restore-file');
restoreInput.addEventListener('change', async () => {
  const file = restoreInput.files[0];
  restoreInput.value = '';
  if (!file) return;
  const body = new FormData();
  body.append('file', file);
  restoreInput.disabled = true;
  const res = await withLoading($('restore-btn'), 'Restoring...',
    () => withPin('Enter the PIN to restore a backup.', () => fetch('/restore', { method: 'POST', body })));
  restoreInput.disabled = false;
  if (res === undefined) return;
  if (!res?.ok) {
    await tell('Could not restore the backup', await errorText(res));
    return;
  }
  const { maps, groups } = await res.json();
  const count = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  await tell('Backup restored', maps || groups
    ? `Added ${count(maps, 'map')} and ${count(groups, 'session')}. Maps you already had were left alone.`
    : 'Everything in this backup is already on the box.');
  location.reload();
});

// ---------- PIN ----------

$('pin-change-form').addEventListener('submit', async e => {
  e.preventDefault();
  const pin = $('new-pin').value;
  const status = $('pin-status');
  status.classList.remove('error');
  if (!/^\d{4,8}$/.test(pin)) {
    status.textContent = 'Use 4 to 8 digits.';
    status.classList.add('error');
    return;
  }
  if (pin !== $('new-pin-again').value) {
    status.textContent = "The two PINs don't match.";
    status.classList.add('error');
    return;
  }
  const body = new FormData();
  body.append('pin', pin);
  const res = await withLoading($('pin-change-btn'), 'Saving...',
    () => withPin('Enter the current PIN to change it.', () => fetch('/pin', { method: 'POST', body })));
  if (res === undefined) return;
  if (res?.ok) {
    e.target.reset();
    status.textContent = 'PIN changed.';
  } else {
    status.textContent = await errorText(res);
    status.classList.add('error');
  }
});

// ---------- shut down ----------

$('shutdown-btn').addEventListener('click', async () => {
  const sure = await askConfirm({
    title: 'Shut down the box?',
    text: 'To turn it on again later, unplug it and plug it back in.',
    confirm: 'Shut down',
    danger: true,
  });
  if (!sure) return;
  const res = await withPin('Enter the PIN to shut down the box.', () => fetch('/shutdown', { method: 'POST' }));
  if (res === undefined) return;
  if (res?.ok) {
    dialog.close();
    await tell('Shutting down', 'Unplug the box when the green light on the Pi stops blinking, in about 20 seconds.');
  } else {
    await tell('Could not shut down', await errorText(res));
  }
});
