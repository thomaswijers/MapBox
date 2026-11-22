import { $ } from './util.js';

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

/** Shows a message with an OK button. Resolves when it's closed. */
export async function tell(title, text) {
  fill(title, text, 'OK', false);
  cancelButton.hidden = true;
  await waitForChoice(messageDialog);
}

/** The message from a failed request, for showing to the user. */
export async function errorText(res) {
  if (!res) return 'Could not reach the box. Is your phone still on its Wi-Fi?';
  const body = await res.json().catch(() => ({}));
  return body.message || 'Something went wrong. Try again.';
}
