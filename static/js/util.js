export const $ = id => document.getElementById(id);

// Values from the server (CLIENT_CONFIG and index() in app.py).
export const CONFIG = JSON.parse($('config').textContent);
export const SCREEN_ASPECT = CONFIG.screen.width / CONFIG.screen.height;

export const parseTags = text => text.split(',').map(t => t.trim()).filter(Boolean);

/** Shows a spinner and `busyText` on `button` while `work` runs. */
export async function withLoading(button, busyText, work) {
  const text = button.textContent;
  button.disabled = true;
  button.classList.add('loading');
  button.textContent = busyText;
  try {
    return await work();
  } finally {
    button.disabled = false;
    button.classList.remove('loading');
    button.textContent = text;
  }
}
