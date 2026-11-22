import { CONFIG } from './util.js';

// Overlays drawn on top of the map on the box's screen (see overlays.py).
// Each has a name, so new kinds can be added next to the note later.

/** The overlays on screen when the page loaded, as {name: overlay}. */
export const current = { ...CONFIG.overlays };

const send = (url, body) => fetch(url, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: body && JSON.stringify(body),
}).catch(() => null);

/** Puts `overlay` ({type, ...}) on the screen under `name`. Resolves with the response, or null. */
export async function setOverlay(name, overlay) {
  const res = await send('/overlays/' + name, overlay);
  if (res?.ok) current[name] = overlay;
  return res;
}

export async function removeOverlay(name) {
  const res = await send(`/overlays/${name}/remove`);
  if (res?.ok) delete current[name];
  return res;
}
