import { $ } from './util.js';

const dialog = $('preview-dialog');
const title = $('preview-title');
const frame = $('preview-frame');
const showForm = $('preview-show-form');

/**
 * Opens the preview with `content`: an <img> (loading is shown until it loads)
 * or a canvas. For a saved map, pass its id to offer "Show on box"; leave it
 * out for maps that aren't uploaded yet.
 */
export function openPreview(name, content, mapId = null) {
  title.textContent = name;
  frame.replaceChildren(content);
  if (content instanceof HTMLImageElement && !content.complete) {
    frame.classList.add('loading');
    content.addEventListener('load', () => frame.classList.remove('loading'), { once: true });
    content.addEventListener('error', () => frame.classList.remove('loading'), { once: true });
  }
  showForm.hidden = !mapId;
  if (mapId) {
    showForm.action = '/show/' + mapId;
    showForm.dataset.mapId = mapId;
  }
  dialog.showModal();
}

$('preview-close').addEventListener('click', () => dialog.close());

document.querySelectorAll('.map-card .preview').forEach(button => {
  button.addEventListener('click', () => {
    const card = button.closest('.map-card');
    const img = new Image();
    img.alt = card.dataset.name;
    img.src = '/screen/' + card.dataset.id;
    openPreview(card.dataset.name, img, card.dataset.id);
  });
});
