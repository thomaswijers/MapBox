import { $, CONFIG, withLoading } from './util.js';
import { askConfirm, errorText, tell } from './dialogs.js';
import { get, post } from './api.js';

const dialog = $('settings-dialog');

$('settings-btn').addEventListener('click', () => {
  dialog.showModal();
  showStorage();
});

$('help-btn').addEventListener('click', () => $('help-dialog').showModal());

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
    () => post('/restore', body));
  restoreInput.disabled = false;
  if (!res?.ok) {
    await tell('Could not restore the backup', await errorText(res));
    return;
  }
  const { maps, sessions } = await res.json();
  const count = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  await tell('Backup restored', maps || sessions
    ? `Added ${count(maps, 'map')} and ${count(sessions, 'session')}. Maps you already had were left alone.`
    : 'Everything in this backup is already on the Sheikah Slate.');
  location.reload();
});

// ---------- storage ----------

// Counted when Settings opens: adding up every file takes a moment on the Pi.
async function showStorage() {
  const res = await get('/storage');
  if (!res?.ok) return;
  const s = await res.json();
  const bar = $('usage-bar');
  bar.classList.toggle('low', s.low);
  bar.setAttribute('aria-valuenow', s.used_pct);
  bar.querySelector('.usage-system').style.width = `${s.system_pct.toFixed(2)}%`;
  bar.querySelector('.usage-maps').style.width = `${s.maps_pct.toFixed(2)}%`;
  $('usage-system').textContent = `Operating system: ${s.system_gb.toFixed(1)} GB`;
  $('usage-maps').textContent = `Maps (${CONFIG.maps.length}): ${s.maps_mb.toFixed(0)} MB`;
  $('usage-free').textContent = `Free: ${s.free_gb.toFixed(1)} GB of ${s.total_gb.toFixed(1)} GB`;
  $('usage-low').hidden = !s.low;
}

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
    () => post('/pin', body));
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
    title: 'Shut down the Sheikah Slate?',
    text: 'To turn it on again later, unplug it and plug it back in.',
    confirm: 'Shut down',
    danger: true,
  });
  if (!sure) return;
  const res = await post('/shutdown');
  if (res?.ok) {
    dialog.close();
    await tell('Shutting down', 'Unplug the Sheikah Slate when the green light on the Pi stops blinking, in about 20 seconds.');
  } else {
    await tell('Could not shut down', await errorText(res));
  }
});
