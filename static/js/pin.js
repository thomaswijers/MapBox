import { $, post, withLoading } from './util.js';

const dialog = $('pin-dialog');
const form = $('pin-form');
const input = $('pin-input');
const reasonText = $('pin-reason');
const error = $('pin-error');
const submit = $('pin-submit');
let finish = null; // resolves the promise from askForPin

function askForPin(reason) {
  reasonText.textContent = reason;
  input.value = '';
  error.hidden = true;
  dialog.showModal();
  return new Promise(resolve => { finish = resolve; });
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const body = new FormData();
  body.append('pin', input.value);
  const res = await withLoading(submit, 'Checking...', () => post('/unlock', body));
  if (res?.ok) {
    finish?.(true);
    finish = null;
    dialog.close();
    return;
  }
  error.textContent = res ? 'Wrong PIN, try again.' : 'Could not reach the box.';
  error.hidden = false;
  input.value = '';
  input.focus();
});

$('pin-cancel').addEventListener('click', () => dialog.close());
dialog.addEventListener('close', () => {
  finish?.(false);
  finish = null;
});

/**
 * Runs `request` (a function that returns a fetch promise). If the box wants the
 * PIN first, asks for it and runs the request again. Once the PIN is entered it
 * counts until the browser is closed.
 * Resolves with the response, null if the box couldn't be reached, or
 * undefined if the user cancelled the PIN question.
 */
export async function withPin(reason, request) {
  let res = await request().catch(() => null);
  while (res?.status === 403 && (await res.clone().json().catch(() => ({}))).pin_required) {
    if (!await askForPin(reason)) return undefined;
    res = await request().catch(() => null);
  }
  return res;
}
