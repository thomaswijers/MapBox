import { $, CONFIG, parseTags, withLoading } from './util.js';
import { askConfirm } from './dialogs.js';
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
    img.src = '/thumbs/' + mapId;
    img.alt = '';
    imageFrame.replaceChildren(img);
  }
  cropButton.textContent = picture?.crop ? 'Cropped' : 'Crop';
  undoButton.hidden = !pictureChanged();
  $('edit-picture-hint').hidden = !pictureChanged();
}

// The full-size picture is only downloaded when it's actually being changed.
async function loadPicture() {
  if (!picture) {
    const blob = await fetch('/maps/' + mapId).then(res => res.blob());
    picture = { bitmap: await createImageBitmap(blob), rotation: 0, crop: null };
  }
  return picture;
}

async function rotate(degrees) {
  const p = await loadPicture();
  p.rotation = (p.rotation + degrees) % 360;
  p.crop = null; // the old crop doesn't fit the turned picture
  paintPicture();
}

document.querySelectorAll('.map-card .edit').forEach(button => {
  button.addEventListener('click', () => {
    const card = button.closest('.map-card');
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
  });
});

$('edit-rot-l').addEventListener('click', () => rotate(270));
$('edit-rot-r').addEventListener('click', () => rotate(90));
cropButton.addEventListener('click', async () => {
  const p = await loadPicture();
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

$('edit-cancel').addEventListener('click', () => dialog.close());

async function save() {
  if (pictureChanged()) {
    const image = renderImage(picture.bitmap, picture.rotation, picture.crop, MAX_IMAGE_PX, MAX_IMAGE_PX);
    const body = new FormData();
    body.append('file', await toJpeg(image), 'map.jpg');
    const res = await fetch('/replace/' + mapId, { method: 'POST', body }).catch(() => null);
    if (!res?.ok) return res;
  }
  return fetch('/edit/' + mapId, { method: 'POST', body: new FormData(form) }).catch(() => null);
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const hasEffects = CONFIG.maps.find(m => m.id === mapId)?.hasEffects;
  if (pictureChanged() && hasEffects && !await askConfirm({
    title: "Clear this map's effects?",
    text: 'Rotating or cropping moves the squares, so the fog, fire and other effects painted on this map are removed.',
    confirm: 'Save and clear effects',
    danger: true,
  })) return;
  const res = await withLoading(saveButton, 'Saving...', save);
  if (res?.ok) location.reload();
  else $('edit-error').hidden = false;
});
