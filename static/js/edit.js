import { $, CONFIG, mapUrl, parseTags, thumbUrl, withLoading } from './util.js';
import { askConfirm, errorText, tell } from './dialogs.js';
import { get, post } from './api.js';
import { buildPicker } from './tag-picker.js';
import { MAX_IMAGE_PX, renderImage, toJpeg } from './image.js';
import { openCrop } from './crop.js';

const dialog = $('edit-dialog');
const form = $('edit-form');
const nameInput = $('edit-name');
const tagsInput = $('edit-tags');
const gridInput = $('edit-grid');
const imageFrame = $('edit-image');
const cropButton = $('edit-crop');
const undoButton = $('edit-undo');
const saveButton = form.querySelector('button[type="submit"]');
const syncPicker = buildPicker($('edit-picker'), tagsInput);

let mapId = null;
let picture = null; // {bitmap, rotation, crop}, loaded once the picture is rotated or cropped

const pictureChanged = () => Boolean(picture && (picture.rotation || picture.crop));

function paintPicture() {
  if (pictureChanged()) {
    imageFrame.replaceChildren(renderImage(picture.bitmap, picture.rotation, picture.crop, 640, 640));
  } else {
    const img = new Image();
    img.src = thumbUrl(mapId);
    img.alt = '';
    imageFrame.replaceChildren(img);
  }
  cropButton.textContent = picture?.crop ? 'Cropped' : 'Crop';
  undoButton.hidden = !pictureChanged();
  $('edit-picture-hint').hidden = !pictureChanged();
}

// The full-size picture is only downloaded when it's actually being changed.
// Resolves null if it can't be.
async function loadPicture() {
  if (!picture) {
    const res = await get(mapUrl(mapId));
    if (!res?.ok) {
      await tell('Could not load the picture', await errorText(res));
      return null;
    }
    const blob = await res.blob();
    picture = { bitmap: await createImageBitmap(blob), rotation: 0, crop: null };
  }
  return picture;
}

async function rotate(degrees) {
  const p = await loadPicture();
  if (!p) return;
  p.rotation = (p.rotation + degrees) % 360;
  p.crop = null; // the old crop doesn't fit the turned picture
  paintPicture();
}

/** Opens the Edit popup for the map of `card` (a .map-card). */
export function editMap(card) {
  mapId = card.dataset.id;
  nameInput.value = card.dataset.name;
  tagsInput.value = parseTags(card.dataset.tags).join(', ');
  gridInput.value = card.dataset.grid;
  syncPicker();
  picture?.bitmap.close();
  picture = null;
  paintPicture();
  $('edit-error').hidden = true;
  dialog.showModal();
}

$('edit-rot-l').addEventListener('click', () => rotate(270));
$('edit-rot-r').addEventListener('click', () => rotate(90));
cropButton.addEventListener('click', async () => {
  const p = await loadPicture();
  if (!p) return;
  const crop = await openCrop(p.bitmap, p.rotation, p.crop);
  if (crop !== undefined) {
    p.crop = crop;
    paintPicture();
  }
});
undoButton.addEventListener('click', () => {
  picture.rotation = 0;
  picture.crop = null;
  paintPicture();
});


async function save() {
  if (pictureChanged()) {
    const image = renderImage(picture.bitmap, picture.rotation, picture.crop, MAX_IMAGE_PX, MAX_IMAGE_PX);
    const body = new FormData();
    body.append('file', await toJpeg(image), 'map.jpg');
    const res = await post('/replace/' + mapId, body);
    if (!res?.ok) return res;
  }
  return post('/edit/' + mapId, new FormData(form));
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const hasEffects = CONFIG.maps.find(m => m.id === mapId)?.hasEffects;
  if (pictureChanged() && hasEffects && !await askConfirm({
    title: "Clear this map's effects and drawing?",
    text: 'Rotating or cropping moves everything on the map, so its painted effects and drawn lines are removed.',
    confirm: 'Save and clear',
    danger: true,
  })) return;
  const res = await withLoading(saveButton, 'Saving...', save);
  if (res?.ok) {
    location.reload();
    return;
  }
  $('edit-error').textContent = await errorText(res);
  $('edit-error').hidden = false;
});
