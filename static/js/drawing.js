import { $, CONFIG, withLoading } from './util.js';
import { askConfirm, errorText, tell } from './dialogs.js';
import { postJson } from './api.js';

// Draw mode in the Effects tab: lines drawn with a finger, pencil or mouse on the
// map, saved per map with their own Save button (see drawing.py). A stroke is
// {mode: 'draw' | 'erase', color, size, points: [[x, y], ...]} in screen pixels.
const MAX_STROKES = CONFIG.maxStrokes;

let saved = [];      // strokes as last saved on the Sheikah Slate
let strokes = [];    // strokes being edited
let undoStack = [];  // earlier versions of `strokes`, for Undo
let redoStack = [];
let current = null;  // the stroke being drawn right now
let mode = 'draw';
let color = '#3cd3fc'; // Sheikah blue
let size = 8;
let repaint = () => {};
let mapId = () => null;
let canvas = null;
let active = false;  // Draw mode is on

const sizeInput = $('draw-size');
const saveButton = $('draw-save');

/** Connects Draw mode to the Effects tab's canvas and map. */
export function initDrawing(options) {
  repaint = options.repaint;
  mapId = options.mapId;
  canvas = options.canvas;
  new ResizeObserver(updateCursor).observe(canvas); // the circle follows the map's size on screen
}

/** Turns Draw mode's cursor on or off. */
export function setDrawingActive(on) {
  active = on;
  updateCursor();
}

// The cursor is a circle as big as the brush on screen: the brush colour with a thin
// dark ring (dashed for the eraser), so it shows on light and dark maps alike.
function updateCursor() {
  if (!canvas) return;
  if (!active) {
    canvas.style.cursor = '';
    return;
  }
  const diameter = Math.max(4, Math.min(126, size * canvas.clientWidth / CONFIG.screen.width));
  const box = Math.ceil(diameter) + 2;
  const r = diameter / 2;
  const c = box / 2;
  const ring = mode === 'erase'
    ? `<circle cx="${c}" cy="${c}" r="${r}" fill="none" stroke="white" stroke-width="1.5" stroke-dasharray="3 2"/>`
    : `<circle cx="${c}" cy="${c}" r="${r}" fill="none" stroke="${color}" stroke-width="1.5"/>`;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${box}" height="${box}">`
    + `<circle cx="${c}" cy="${c}" r="${r}" fill="none" stroke="black" stroke-opacity="0.6" stroke-width="3"/>${ring}</svg>`;
  canvas.style.cursor = `url("data:image/svg+xml,${encodeURIComponent(svg)}") ${Math.round(c)} ${Math.round(c)}, crosshair`;
}

/** Starts editing the drawing of a freshly loaded map. */
export function loadDrawing(list) {
  saved = list;
  strokes = list;
  undoStack = [];
  redoStack = [];
  updateButtons();
}

export const hasDrawingChanges = () => JSON.stringify(strokes) !== JSON.stringify(saved);

// ---------- drawing on the canvas (mirrors draw_strokes in images.py) ----------

/** Draws the strokes on `ctx`, which draws in screen pixels. Erasing only rubs out lines. */
export function renderStrokes(ctx) {
  const all = current ? [...strokes, current] : strokes;
  if (!all.length) return;
  const layer = document.createElement('canvas');
  layer.width = ctx.canvas.width;
  layer.height = ctx.canvas.height;
  const g = layer.getContext('2d');
  g.setTransform(ctx.getTransform());
  g.lineCap = 'round';
  g.lineJoin = 'round';
  for (const s of all) {
    g.globalCompositeOperation = s.mode === 'erase' ? 'destination-out' : 'source-over';
    g.strokeStyle = g.fillStyle = s.color;
    g.lineWidth = s.size;
    const [[x, y], ...rest] = s.points;
    g.beginPath();
    if (rest.length) {
      g.moveTo(x, y);
      for (const [px, py] of rest) g.lineTo(px, py);
      g.stroke();
    } else {
      g.arc(x, y, s.size / 2, 0, Math.PI * 2); // a single tap makes a dot
      g.fill();
    }
  }
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(layer, 0, 0);
  ctx.restore();
}

// ---------- strokes from the pointer ----------

export function startStroke({ x, y }) {
  if (strokes.length >= MAX_STROKES) {
    tell('The drawing is full', `A map can hold ${MAX_STROKES} lines. Clear the drawing or undo some lines first.`);
    return false;
  }
  current = { mode, color, size, points: [[Math.round(x), Math.round(y)]] };
  repaint();
  return true;
}

export function extendStroke({ x, y }) {
  if (!current) return;
  const [lx, ly] = current.points.at(-1);
  if (Math.hypot(x - lx, y - ly) < 2) return; // skip tiny moves: smaller to save, same look
  current.points.push([Math.round(x), Math.round(y)]);
  repaint();
}

export function endStroke() {
  if (!current) return;
  change([...strokes, current]);
  current = null;
}

// ---------- history ----------

function change(next) {
  undoStack.push(strokes);
  redoStack = [];
  strokes = next;
  repaint();
}

function updateButtons() {
  const changed = hasDrawingChanges();
  $('draw-unsaved').hidden = !changed;
  saveButton.disabled = !changed;
  $('draw-undo').disabled = !undoStack.length;
  $('draw-redo').disabled = !redoStack.length;
  $('draw-clear').disabled = !strokes.length;
}

export { updateButtons as updateDrawingButtons };

$('draw-undo').addEventListener('click', () => {
  if (!undoStack.length) return;
  redoStack.push(strokes);
  strokes = undoStack.pop();
  repaint();
});

$('draw-redo').addEventListener('click', () => {
  if (!redoStack.length) return;
  undoStack.push(strokes);
  strokes = redoStack.pop();
  repaint();
});

$('draw-clear').addEventListener('click', async () => {
  const ok = await askConfirm({
    title: 'Clear the drawing?',
    text: 'Removes every line from this map. Undo brings it back; the Sheikah Slate changes when you tap Save.',
    confirm: 'Clear drawing',
    danger: true,
  });
  if (ok) change([]);
});

/** Saves the drawing on the Sheikah Slate. Resolves true when it worked. */
export async function saveDrawing() {
  const sent = strokes;
  const res = await withLoading(saveButton, 'Saving...', () => postJson('/drawing/' + mapId(), { strokes: sent }));
  if (!res?.ok) await tell('Could not save the drawing', await errorText(res));
  else saved = sent;
  repaint();
  return Boolean(res?.ok);
}

/** Throws away the unsaved changes (Undo can't bring them back). */
export function discardDrawing() {
  loadDrawing(saved);
  repaint();
}

saveButton.addEventListener('click', saveDrawing);

// ---------- tools: pen or eraser, colour, size ----------

function selectMode(value) {
  mode = value;
  for (const b of $('draw-modes').children) {
    b.setAttribute('aria-checked', b.dataset.mode === value);
    if (b.dataset.mode === value) $('draw-tool-name').textContent = b.title;
  }
  updateCursor();
}

function selectColor(value) {
  color = value;
  for (const b of $('draw-colors').querySelectorAll('[data-color]')) {
    b.setAttribute('aria-checked', b.dataset.color === value);
  }
  $('draw-custom').classList.toggle('on', ![...$('draw-colors').querySelectorAll('[data-color]')].some(b => b.dataset.color === value));
  updateSizeDot();
  if (mode === 'erase') selectMode('draw'); // picking a colour means drawing again
}

function updateSizeDot() {
  $('draw-size-value').textContent = `${size} px`;
  const dot = $('draw-size-dot');
  dot.style.setProperty('--dot', `${Math.max(size / 2, 4)}px`);
  dot.style.setProperty('--dot-color', color);
  updateCursor();
}

$('draw-modes').addEventListener('click', e => {
  const button = e.target.closest('button');
  if (button) selectMode(button.dataset.mode);
});
$('draw-colors').addEventListener('click', e => {
  const button = e.target.closest('[data-color]');
  if (button) selectColor(button.dataset.color);
});
$('draw-color-input').addEventListener('input', e => selectColor(e.target.value));
sizeInput.addEventListener('input', () => {
  size = Number(sizeInput.value);
  updateSizeDot();
});

selectMode('draw');
selectColor(color);
size = Number(sizeInput.value);
updateSizeDot();
