import { $ } from './util.js';
import { post } from './api.js';

/**
 * Opens a <dialog> whose buttons sit in a <form method="dialog"> and resolves
 * with the value of the button that closed it ('' for Escape).
 */
export function waitForChoice(dialog) {
  dialog.returnValue = '';
  dialog.showModal();
  return new Promise(resolve => {
    dialog.addEventListener('close', () => resolve(dialog.returnValue), { once: true });
  });
}

const messageDialog = $('message-dialog');
const cancelButton = $('message-cancel');
const okButton = $('message-ok');

function fill(title, text, okText, danger) {
  $('message-title').textContent = title;
  $('message-text').textContent = text;
  okButton.textContent = okText;
  okButton.className = danger ? 'danger' : 'primary';
}

/** Asks a yes/no question. Resolves true if the user picks `confirm`. */
export async function askConfirm({ title, text, confirm, danger = false }) {
  fill(title, text, confirm, danger);
  cancelButton.hidden = false;
  return await waitForChoice(messageDialog) === 'ok';
}

/** Asks what to do with unsaved changes. Resolves 'save', 'discard' or '' (stay). */
export async function askToSave(title, text) {
  $('save-dialog-title').textContent = title;
  $('save-dialog-text').textContent = text;
  const choice = await waitForChoice($('save-dialog'));
  return choice === 'cancel' ? '' : choice;
}

/** Shows a message with an OK button. Resolves when it's closed. */
export async function tell(title, text) {
  fill(title, text, 'OK', false);
  cancelButton.hidden = true;
  await waitForChoice(messageDialog);
}

/** The message from a failed request, for showing to the user. */
export async function errorText(res) {
  if (!res) return 'Could not reach the Sheikah Slate. Is your phone still on its Wi-Fi?';
  const body = await res.json().catch(() => ({}));
  return body.message || 'Something went wrong. Try again.';
}

// Any button with data-close closes the dialog it's in (Cancel, Close).
document.addEventListener('click', e => {
  e.target.closest('[data-close]')?.closest('dialog')?.close();
});

/**
 * Asks "Delete ...?" and, on yes, POSTs to `url`. Shows a message if that fails.
 * Resolves true when it was deleted.
 */
export async function confirmDelete({ title, text, confirm = 'Delete', url, failed }) {
  if (!await askConfirm({ title, text, confirm, danger: true })) return false;
  const res = await post(url);
  if (res?.ok) return true;
  await tell(failed, await errorText(res));
  return false;
}
