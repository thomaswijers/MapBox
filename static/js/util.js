export const $ = id => document.getElementById(id);

// Values from the server (CLIENT_CONFIG and index() in app.py).
export const CONFIG = JSON.parse($('config').textContent);
export const SCREEN_ASPECT = CONFIG.screen.width / CONFIG.screen.height;

export const parseTags = text => text.split(',').map(t => t.trim()).filter(Boolean);

const maps = new Map(CONFIG.maps.map(m => [m.id, m]));

export const mapName = id => maps.get(id)?.name ?? '';

// Image links carry ?v=, which changes whenever the map's picture does (see
// library.version), so browsers can keep the images instead of asking again.
const version = id => maps.get(id)?.v ?? '';
export const thumbUrl = id => `/thumbs/${id}?v=${version(id)}`;
export const mapUrl = id => `/maps/${id}?v=${version(id)}`;
/** The map as the Sheikah Slate shows it with the grid `grid` ("none": without). */
export const screenUrl = (id, grid) => `/screen/${id}?grid=${grid}&v=${version(id)}-${CONFIG.renderKey}`;

/** Shows a spinner and `busyText` on `button` while `work` runs. */
export async function withLoading(button, busyText, work) {
  const content = button.innerHTML; // its icon too
  button.disabled = true;
  button.classList.add('loading');
  button.textContent = busyText;
  try {
    return await work();
  } finally {
    button.disabled = false;
    button.classList.remove('loading');
    button.innerHTML = content;
  }
}
