import { CONFIG } from './util.js';
import { post, postJson } from './api.js';

// Overlays drawn on top of the map on the Sheikah Slate's screen (see overlays.py).
// Each has a name, so new kinds can be added next to the note later.

/** The overlays on screen when the page loaded, as {name: overlay}. */
export const current = { ...CONFIG.overlays };

/** Puts `overlay` ({type, ...}) on the screen under `name`. Resolves with the response, or null. */
export async function setOverlay(name, overlay) {
  const res = await postJson('/overlays/' + name, overlay);
  if (res?.ok) current[name] = overlay;
  return res;
}

export async function removeOverlay(name) {
  const res = await post(`/overlays/${name}/remove`);
  if (res?.ok) delete current[name];
  return res;
}
