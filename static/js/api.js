import { askForPin } from './pin.js';

// Every request to the Sheikah Slate goes through here. They never throw: they resolve
// with the response, or null when the Sheikah Slate can't be reached. When the PIN has
// expired (10 minutes without using the page), the Sheikah Slate answers 403 with
// pin_required; then the PIN is asked for and the request is sent again.
// If the user cancels that, the 403 response is returned like any other error.

async function request(url, options) {
  const send = () => fetch(url, options).catch(() => null);
  let res = await send();
  while (res?.status === 403 && (await res.clone().json().catch(() => ({}))).pin_required) {
    if (!await askForPin()) break;
    res = await send();
  }
  return res;
}

export const get = url => request(url);

/** POST with an optional FormData body. */
export const post = (url, body) => request(url, { method: 'POST', body });

/** POST with `data` as JSON. */
export const postJson = (url, data) => request(url, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data ?? {}),
});
