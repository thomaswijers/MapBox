import { $, SCREEN_ASPECT } from './util.js';
import { renderImage } from './image.js';

const MIN_SIZE = 48; // smallest crop box, in screen pixels

const dialog = $('crop-dialog');
const stage = $('crop-stage');
const canvas = $('crop-canvas');
const box = $('crop-box');
const aspectButtons = $('crop-aspects');

let aspect = null;                     // width / height, or null for free
let image = { w: 0, h: 0 };            // size of the image shown in the dialog
let rect = { x: 0, y: 0, w: 0, h: 0 }; // crop box on that image
let drag = null;
let result;                            // what openCrop resolves with
let resolveOpen = null;

/**
 * Opens the crop dialog for a bitmap at the given rotation.
 * Resolves with the new crop ({x, y, w, h} as fractions, or null for the whole
 * image), or with undefined if the user cancelled.
 */
export function openCrop(bitmap, rotation, crop) {
  const preview = renderImage(bitmap, rotation, null,
    Math.min(620, window.innerWidth * 0.9 - 40), window.innerHeight * 0.55);
  image = { w: preview.width, h: preview.height };
  canvas.width = image.w;
  canvas.height = image.h;
  canvas.getContext('2d').drawImage(preview, 0, 0);
  stage.style.width = image.w + 'px';
  stage.style.height = image.h + 'px';

  if (crop) {
    setAspect('free');
    rect = { x: crop.x * image.w, y: crop.y * image.h, w: crop.w * image.w, h: crop.h * image.h };
  } else {
    setAspect('screen');
    fitRect();
  }
  paint();

  result = undefined;
  dialog.showModal();
  return new Promise(resolve => { resolveOpen = resolve; });
}

// key: 'screen' (the box's screen shape) or 'free'
function setAspect(key) {
  for (const b of aspectButtons.children) b.classList.toggle('on', b.dataset.ar === key);
  aspect = key === 'screen' ? SCREEN_ASPECT : null;
}

function fitRect() {
  if (!aspect) {
    rect = { x: 0, y: 0, w: image.w, h: image.h };
    return;
  }
  let w = image.w;
  let h = w / aspect;
  if (h > image.h) {
    h = image.h;
    w = h * aspect;
  }
  rect = { x: (image.w - w) / 2, y: (image.h - h) / 2, w, h };
}

function paint() {
  Object.assign(box.style, {
    left: rect.x + 'px', top: rect.y + 'px', width: rect.w + 'px', height: rect.h + 'px',
  });
  stage.classList.toggle('locked', aspect !== null);
}

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

function moveRect(start, dx, dy) {
  return {
    ...start,
    x: clamp(start.x + dx, 0, image.w - start.w),
    y: clamp(start.y + dy, 0, image.h - start.h),
  };
}

function resizeFree(start, handle, dx, dy) {
  let left = start.x, top = start.y, right = start.x + start.w, bottom = start.y + start.h;
  if (handle.includes('w')) left = clamp(left + dx, 0, right - MIN_SIZE);
  if (handle.includes('e')) right = clamp(right + dx, left + MIN_SIZE, image.w);
  if (handle.includes('n')) top = clamp(top + dy, 0, bottom - MIN_SIZE);
  if (handle.includes('s')) bottom = clamp(bottom + dy, top + MIN_SIZE, image.h);
  return { x: left, y: top, w: right - left, h: bottom - top };
}

// With a locked aspect only the corners resize; the opposite corner stays put.
function resizeLocked(start, handle, dx, dy) {
  const west = handle.includes('w');
  const north = handle.includes('n');
  const anchorX = west ? start.x + start.w : start.x;
  const anchorY = north ? start.y + start.h : start.y;
  const pointerX = clamp((west ? start.x : start.x + start.w) + dx, 0, image.w);
  const pointerY = clamp((north ? start.y : start.y + start.h) + dy, 0, image.h);

  const maxW = Math.min(west ? anchorX : image.w - anchorX,
    (north ? anchorY : image.h - anchorY) * aspect);
  const w = Math.min(maxW, Math.max(
    Math.abs(pointerX - anchorX), Math.abs(pointerY - anchorY) * aspect, MIN_SIZE));
  const h = w / aspect;
  return { x: west ? anchorX - w : anchorX, y: north ? anchorY - h : anchorY, w, h };
}

box.addEventListener('pointerdown', e => {
  drag = { handle: e.target.dataset.h || 'move', x: e.clientX, y: e.clientY, start: { ...rect } };
  box.setPointerCapture(e.pointerId);
  e.preventDefault();
});

box.addEventListener('pointermove', e => {
  if (!drag) return;
  const dx = e.clientX - drag.x;
  const dy = e.clientY - drag.y;
  if (drag.handle === 'move') rect = moveRect(drag.start, dx, dy);
  else if (aspect) rect = resizeLocked(drag.start, drag.handle, dx, dy);
  else rect = resizeFree(drag.start, drag.handle, dx, dy);
  paint();
});

box.addEventListener('pointerup', () => { drag = null; });
box.addEventListener('pointercancel', () => { drag = null; });

aspectButtons.addEventListener('click', e => {
  const button = e.target.closest('button');
  if (!button) return;
  setAspect(button.dataset.ar);
  fitRect();
  paint();
});

$('crop-reset').addEventListener('click', () => {
  fitRect();
  paint();
});

$('crop-cancel').addEventListener('click', () => dialog.close());

$('crop-apply').addEventListener('click', () => {
  const wholeImage = rect.w >= image.w - 1 && rect.h >= image.h - 1;
  result = wholeImage ? null : {
    x: rect.x / image.w, y: rect.y / image.h, w: rect.w / image.w, h: rect.h / image.h,
  };
  dialog.close();
});

// Fires for Apply, Cancel and the Escape key alike.
dialog.addEventListener('close', () => {
  resolveOpen?.(result);
  resolveOpen = null;
});
