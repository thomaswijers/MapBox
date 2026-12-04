import { $, withLoading } from './util.js';

// The PIN popup, for when the PIN expires while the page is open (see api.js).
const dialog = $('pin-dialog');
const form = $('pin-form');
const input = $('pin-input');
const error = $('pin-error');
const submit = $('pin-submit');
let finish = null; // resolves the promise from askForPin

/** Asks for the PIN. Resolves true once it's accepted, false if cancelled. */
export function askForPin() {
  input.value = '';
  error.hidden = true;
  dialog.showModal();
  return new Promise(resolve => { finish = resolve; });
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const body = new FormData();
  body.append('pin', input.value);
  // A plain fetch: /unlock itself never asks for the PIN.
  const res = await withLoading(submit, 'Checking...',
    () => fetch('/unlock', { method: 'POST', body }).catch(() => null));
  if (res?.ok) {
    finish?.(true);
    finish = null;
    dialog.close();
    return;
  }
  error.textContent = res ? 'Wrong PIN, try again.' : 'Could not reach the Sheikah Slate.';
  error.hidden = false;
  input.value = '';
  input.focus();
});

dialog.addEventListener('close', () => {
  finish?.(false);
  finish = null;
});
