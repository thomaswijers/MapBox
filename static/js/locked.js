// The lock screen (templates/locked.html). It has no maps on it, so it doesn't
// use the main page's modules.
const $ = id => document.getElementById(id);
const post = (url, body) => fetch(url, { method: 'POST', body }).catch(() => null);

const form = $('lock-form');
const input = $('lock-pin');
const error = $('lock-error');
const submit = $('lock-submit');

form.addEventListener('submit', async e => {
  e.preventDefault();
  const body = new FormData();
  body.append('pin', input.value);
  submit.disabled = true;
  submit.textContent = 'Checking...';
  const res = await post('/unlock', body);
  if (res?.ok) {
    location.reload();
    return;
  }
  submit.disabled = false;
  submit.textContent = 'Unlock';
  const message = res && (await res.json().catch(() => ({}))).message;
  error.textContent = res ? message || 'Wrong PIN, try again.' : 'Could not reach the Sheikah Slate.';
  error.hidden = false;
  input.value = '';
  input.focus();
});

