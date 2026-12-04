import { $ } from './util.js';
import { buildPicker } from './tag-picker.js';
import { MAX_IMAGE_PX, renderImage, toJpeg } from './image.js';
import { openCrop } from './crop.js';
import { renderScreen } from './screen-preview.js';
import { openPreview } from './preview.js';
import { askDuplicate } from './duplicate.js';
import { askForPin } from './pin.js';

const THUMB_PX = 360; // drawn this wide (times the pixel ratio); CSS shrinks it to fit

const list = $('pending');
const template = $('pending-item-template');
const dropZone = $('drop');
const fileInput = $('file-input');
const uploadButton = $('upload-btn');
const statusText = $('upload-status');
const bar = $('bar');
const barFill = $('bar-fill');

let queue = [];
let uploading = false;

// ---------- queue ----------

async function addFiles(files) {
  if (uploading) return;
  for (const file of files) {
    if (!file.type.startsWith('image/')) continue;
    try {
      queue.push(createItem(file, await createImageBitmap(file)));
    } catch {
      // the browser can't read this image; skip it
    }
  }
  updateUploadButton();
}

function createItem(file, bitmap) {
  const li = template.content.firstElementChild.cloneNode(true);
  const item = {
    file, bitmap, li,
    rotation: 0,
    crop: null,
    nameInput: li.querySelector('.p-name'),
    tagsInput: li.querySelector('.p-tags'),
    gridInput: li.querySelector('.p-grid'),
    thumb: li.querySelector('.thumb-in'),
    cropButton: li.querySelector('.crop'),
    stateBox: li.querySelector('.state'),
  };

  item.nameInput.value = baseName(file.name);
  li.querySelector('.rot-l').addEventListener('click', () => rotate(item, 270));
  li.querySelector('.rot-r').addEventListener('click', () => rotate(item, 90));
  li.querySelector('.remove').addEventListener('click', () => removeItem(item));
  item.cropButton.addEventListener('click', async () => {
    const crop = await openCrop(item.bitmap, item.rotation, item.crop);
    if (crop !== undefined) {
      item.crop = crop;
      paintThumb(item);
    }
  });
  item.gridInput.addEventListener('change', () => paintThumb(item));
  li.querySelector('.preview-btn').addEventListener('click', () => previewItem(item));
  item.thumb.addEventListener('click', () => { if (!uploading) previewItem(item); });
  buildPicker(li.querySelector('.picker'), item.tagsInput);

  paintThumb(item);
  list.append(li);
  return item;
}

const baseName = filename => filename.replace(/\.[^.]+$/, '');

function rotate(item, degrees) {
  item.rotation = (item.rotation + degrees) % 360;
  item.crop = null; // the old crop doesn't fit the turned image
  paintThumb(item);
}

// The map as the Sheikah Slate's screen will show it, `width` device pixels wide.
function screenView(item, width) {
  const map = renderImage(item.bitmap, item.rotation, item.crop, width, width);
  return renderScreen(map, width, item.gridInput.value);
}

function paintThumb(item) {
  item.thumb.querySelector('canvas')?.remove();
  item.thumb.prepend(screenView(item, Math.round(THUMB_PX * devicePixelRatio)));
  item.cropButton.textContent = item.crop ? 'Cropped' : 'Crop';
}

function previewItem(item) {
  const width = Math.min(MAX_IMAGE_PX, Math.round(Math.min(window.innerWidth, 1100) * devicePixelRatio));
  openPreview(item.nameInput.value.trim() || baseName(item.file.name), screenView(item, width));
}

function removeItem(item) {
  queue = queue.filter(i => i !== item);
  item.li.remove();
  item.bitmap.close(); // frees the decoded image right away
  updateUploadButton();
}

function updateUploadButton() {
  uploadButton.hidden = queue.length === 0;
  uploadButton.textContent = `Upload ${mapCount(queue.length)}`;
}

// ---------- loading state ----------

// state: 'waiting' | 'busy' (spinner) | 'done' | 'skipped' | 'failed'
function setItemState(item, state, text) {
  item.li.dataset.state = state;
  item.stateBox.hidden = false;
  item.stateBox.querySelector('.state-text').textContent = text;
}

const warnBeforeLeaving = e => e.preventDefault();

function setUploading(on) {
  uploading = on;
  fileInput.disabled = on;
  dropZone.classList.toggle('busy', on);
  for (const item of queue) {
    item.li.querySelectorAll('.fields input, .fields button').forEach(el => { el.disabled = on; });
  }
  uploadButton.disabled = on;
  uploadButton.classList.toggle('loading', on);
  if (on) window.addEventListener('beforeunload', warnBeforeLeaving);
  else window.removeEventListener('beforeunload', warnBeforeLeaving);
}

function showProgress(fraction) {
  const percent = Math.round(fraction * 100);
  barFill.style.width = percent + '%';
  statusText.textContent = percent + '% sent';
}

// ---------- uploading ----------

// XMLHttpRequest instead of fetch, because fetch can't report upload progress.
// Like api.js, it asks for the PIN again when it has expired and then sends again.
async function sendMap(blob, fields, onProgress) {
  let res = await sendOnce(blob, fields, onProgress);
  while (res.status === 403 && res.body.pin_required && await askForPin()) {
    res = await sendOnce(blob, fields, onProgress);
  }
  return res;
}

function sendOnce(blob, fields, onProgress) {
  return new Promise(resolve => {
    const form = new FormData();
    form.append('file', blob, 'map.jpg');
    for (const [key, value] of Object.entries(fields)) form.append(key, value);

    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/upload');
    xhr.upload.onprogress = e => { if (e.lengthComputable) onProgress(e.loaded / e.total); };
    xhr.onload = () => {
      let body = {};
      try { body = JSON.parse(xhr.responseText); } catch { }
      resolve({ status: xhr.status, body });
    };
    xhr.onerror = () => resolve({ status: 0, body: {} });
    xhr.send(form);
  });
}

// A short pause so the browser draws the spinner before the heavy image work starts.
// Not requestAnimationFrame: that pauses while the tab is in the background,
// which would freeze the upload when the phone screen locks.
const pauseForPaint = () => new Promise(resolve => setTimeout(resolve, 50));

/** Uploads one map. Returns the state and text to show on it. */
async function uploadItem(item, onProgress) {
  setItemState(item, 'busy', 'Preparing');
  await pauseForPaint();
  const blob = await toJpeg(renderImage(item.bitmap, item.rotation, item.crop, MAX_IMAGE_PX, MAX_IMAGE_PX));

  const name = item.nameInput.value.trim() || baseName(item.file.name);
  const fields = { name, tags: item.tagsInput.value, grid: item.gridInput.value };
  const progress = fraction => {
    onProgress(fraction);
    setItemState(item, 'busy', fraction >= 1 ? 'Saving' : Math.round(fraction * 100) + '%');
  };

  let res = await sendMap(blob, fields, progress);
  if (res.status === 409) {
    setItemState(item, 'busy', 'Duplicate?');
    const size = Math.round(320 * devicePixelRatio);
    const preview = renderImage(item.bitmap, item.rotation, item.crop, size, size);
    if (!await askDuplicate(name, res.body.existing, preview)) {
      return { state: 'skipped', text: 'Skipped' };
    }
    res = await sendMap(blob, { ...fields, force: '1' }, progress);
  }

  if (res.status === 200) return { state: 'done', text: 'Uploaded' };
  return { state: 'failed', text: res.status === 0 ? 'No connection' : res.body.message || 'Failed' };
}

const mapCount = n => (n === 1 ? '1 map' : `${n} maps`);

function summary(uploaded, skipped) {
  if (!skipped) return `${mapCount(uploaded)} uploaded.`;
  if (!uploaded) return `${mapCount(skipped)} skipped.`;
  return `${mapCount(uploaded)} uploaded, ${skipped} skipped.`;
}

async function uploadAll() {
  const items = [...queue];
  setUploading(true);
  bar.hidden = false;
  showProgress(0);
  items.forEach(item => setItemState(item, 'waiting', 'Waiting'));

  const failed = [];
  let skipped = 0;
  for (const [i, item] of items.entries()) {
    uploadButton.textContent = `Uploading ${i + 1} of ${items.length}`;
    const result = await uploadItem(item, fraction => showProgress((i + fraction) / items.length));
    setItemState(item, result.state, result.text);
    if (result.state === 'failed') failed.push(item);
    if (result.state === 'skipped') skipped++;
    showProgress((i + 1) / items.length);
  }

  if (failed.length === 0) {
    window.removeEventListener('beforeunload', warnBeforeLeaving);
    uploadButton.classList.remove('loading');
    uploadButton.textContent = 'Done';
    statusText.textContent = summary(items.length - skipped, skipped);
    setTimeout(() => location.reload(), 700);
    return;
  }

  items.filter(item => !failed.includes(item)).forEach(removeItem);
  setUploading(false);
  updateUploadButton();
  const names = failed.map(item => item.nameInput.value.trim() || baseName(item.file.name));
  statusText.textContent = `Failed: ${names.join(', ')}. They are still in the list, press Upload to try again. ` +
    'Reload the page to see the maps that did upload.';
}

// ---------- events ----------

fileInput.addEventListener('change', () => {
  addFiles([...fileInput.files]);
  fileInput.value = '';
});

// Without this, dropping a file anywhere else on the page opens it in the browser.
['dragover', 'drop'].forEach(type => window.addEventListener(type, e => e.preventDefault()));
dropZone.addEventListener('dragover', () => dropZone.classList.add('over'));
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('over'));
dropZone.addEventListener('drop', e => {
  dropZone.classList.remove('over');
  addFiles([...e.dataTransfer.files]);
});

uploadButton.addEventListener('click', uploadAll);
