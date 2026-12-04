import { $, thumbUrl } from './util.js';
import { waitForChoice } from './dialogs.js';

const dialog = $('duplicate-dialog');
const text = $('duplicate-text');
const newView = $('duplicate-new');
const existingImage = $('duplicate-existing');

/**
 * Asks whether to upload a map that looks like one already saved, showing the
 * two side by side. `existing` is {id, name} from the server; `preview` is a
 * canvas of the new map. Resolves true for "Upload anyway", false for skip.
 */
export async function askDuplicate(name, existing, preview) {
  text.textContent = `"${name}" looks the same as "${existing.name}", which is already saved.`;
  newView.replaceChildren(preview);
  existingImage.src = thumbUrl(existing.id);
  existingImage.alt = existing.name;
  return await waitForChoice(dialog) === 'upload';
}
