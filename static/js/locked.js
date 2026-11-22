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
  error.textContent = res ? 'Wrong PIN, try again.' : 'Could not reach the box.';
  error.hidden = false;
  input.value = '';
  input.focus();
});

// Android's sign-in window can't pick files: offer Connect, as on the main page
// (see signin.js). "#signin" at the end of the address shows it for testing.
if (navigator.userAgent.includes('; wv)') || location.hash === '#signin') {
  $('signin-banner').hidden = false;
  $('signin-connect').addEventListener('click', async () => {
    const res = await post('/connect');
    if (res?.ok) {
      $('signin-ask').hidden = true;
      $('signin-done').hidden = false;
    }
  });
}
