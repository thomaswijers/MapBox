import { $, CONFIG, withLoading } from './util.js';
import { askConfirm, errorText, tell, waitForChoice } from './dialogs.js';
import { drawGrid, gridLines } from './screen-preview.js';
import { get, postJson } from './api.js';

// The Effects tab: paint fog, fire, ... on the grid squares of the map on screen.
// Changes stay on the phone until Save effects; then the box redraws once.
// Squares are "col,row" from the map's top-left corner, as in effects.py.
const MAX_PER_SQUARE = 2;
const ERASE_SQUARE = 'erase';
const ERASE_AREA = 'erase-area';

const canvas = $('fx-canvas');
const ctx = canvas.getContext('2d');
const tools = $('fx-tools');
const saveButton = $('fx-save');

let map = null;       // {id, rect: [x0, y0, w, h], size: [cols, rows], grid}
let background = null; // the map as the box shows it, without grid
let saved = {};       // effects as last saved on the box
let effects = {};     // effects being edited
let tool = Object.keys(CONFIG.effects)[0];
let stroke = null;    // during a drag: {squares already done, last pointer position}
let onScreen = CONFIG.current; // the map the box shows now

const copy = value => JSON.parse(JSON.stringify(value));
const rgba = ([r, g, b, a]) => `rgba(${r}, ${g}, ${b}, ${a / 255})`;

// ---------- tools ----------

function addTool(value, label, swatch) {
  const button = document.createElement('button');
  button.type = 'button';
  button.dataset.tool = value;
  button.setAttribute('role', 'radio');
  if (swatch) {
    const chip = document.createElement('span');
    chip.className = 'swatch' + (swatch.stripes ? ' striped' : '');
    chip.style.setProperty('--fill', rgba(swatch.fill));
    if (swatch.stripes) chip.style.setProperty('--stripes', rgba(swatch.stripes));
    button.append(chip);
  }
  button.append(label);
  tools.append(button);
}

function selectTool(value) {
  tool = value;
  for (const b of tools.children) b.setAttribute('aria-checked', b.dataset.tool === value);
}

for (const [name, e] of Object.entries(CONFIG.effects)) addTool(name, e.label, e);
addTool(ERASE_SQUARE, 'Erase square');
addTool(ERASE_AREA, 'Erase area');
tools.addEventListener('click', e => {
  const button = e.target.closest('button');
  if (button) selectTool(button.dataset.tool);
});
selectTool(tool);

// ---------- loading the map ----------

async function load(mapId) {
  $('fx-none').hidden = Boolean(mapId);
  $('fx-editor').hidden = !mapId;
  $('fx-elsewhere').hidden = true;
  if (!mapId) {
    map = null;
    return;
  }
  $('fx-map-name').textContent = CONFIG.maps.find(m => m.id === mapId)?.name || 'this map';
  $('fx-loading').hidden = false;
  const res = await get('/effects/' + mapId);
  if (!res?.ok) {
    $('fx-loading').hidden = true;
    await tell('Could not load the effects', await errorText(res));
    return;
  }
  const data = await res.json();
  const image = new Image();
  image.src = `/screen/${mapId}?grid=none`;
  await image.decode().catch(() => {});
  map = { id: mapId, rect: data.rect, size: data.size, grid: data.grid };
  background = image;
  saved = data.effects;
  effects = copy(saved);
  $('fx-loading').hidden = true;
  paint();
}

// Follow the box: load the new map, unless there are unsaved changes for this one.
document.addEventListener('screenchange', e => {
  onScreen = e.detail;
  if (map && hasChanges()) {
    $('fx-elsewhere').hidden = e.detail === map.id;
  } else {
    load(e.detail);
  }
});

// ---------- drawing (mirrors draw_effects and draw_grid in images.py) ----------

function squarePolygons(key, count, { xs, ys }) {
  const [col, row] = key.split(',').map(Number);
  const l = xs[col], r = xs[col + 1], t = ys[row], b = ys[row + 1];
  if (count === 1) return [[[l, t], [r, t], [r, b], [l, b]]];
  return [[[l, t], [r, t], [l, b]], [[r, t], [r, b], [l, b]]]; // the older effect gets the top-left half
}

function drawEffects() {
  const [x0, y0, w, h] = map.rect;
  const lines = gridLines(x0, y0, w, h);
  const shapes = {};
  for (const [key, names] of Object.entries(effects)) {
    squarePolygons(key, names.length, lines).forEach((polygon, i) => {
      (shapes[names[i]] ||= []).push(polygon);
    });
  }
  for (const [name, polygons] of Object.entries(shapes)) {
    const effect = CONFIG.effects[name];
    ctx.save();
    ctx.beginPath();
    ctx.rect(x0, y0, w, h);
    ctx.clip(); // cut off at the map's edge
    ctx.beginPath();
    for (const polygon of polygons) {
      polygon.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      ctx.closePath();
    }
    ctx.clip();
    ctx.fillStyle = rgba(effect.fill);
    ctx.fillRect(0, 0, CONFIG.screen.width, CONFIG.screen.height);
    if (effect.stripes) {
      const H = CONFIG.screen.height;
      ctx.beginPath();
      for (let x = 0; x < CONFIG.screen.width + H; x += CONFIG.stripe.gap) {
        ctx.moveTo(x, 0);
        ctx.lineTo(x - H, H);
      }
      ctx.strokeStyle = rgba(effect.stripes);
      ctx.lineWidth = CONFIG.stripe.width;
      ctx.stroke();
    }
    ctx.restore();
  }
}

function paint() {
  const width = canvas.clientWidth;
  if (!map || !width) return; // the tab is hidden: the ResizeObserver paints once it opens
  const k = (width * devicePixelRatio) / CONFIG.screen.width; // canvas pixels per screen pixel
  canvas.width = Math.round(CONFIG.screen.width * k);
  canvas.height = Math.round(CONFIG.screen.height * k);
  ctx.setTransform(k, 0, 0, k, 0, 0);
  ctx.fillStyle = 'black';
  ctx.fillRect(0, 0, CONFIG.screen.width, CONFIG.screen.height);
  ctx.drawImage(background, 0, 0, CONFIG.screen.width, CONFIG.screen.height);
  drawEffects();
  const style = CONFIG.gridStyles[map.grid];
  if (style) drawGrid(ctx, style, ...map.rect, k);
  updateButtons();
}

new ResizeObserver(paint).observe(canvas);

// ---------- changes ----------

const hasChanges = () => JSON.stringify(effects) !== JSON.stringify(saved);

function updateButtons() {
  const changed = hasChanges();
  $('fx-unsaved').hidden = !changed;
  $('fx-undo').hidden = !changed;
  saveButton.disabled = !changed;
  $('fx-clear').disabled = Object.keys(effects).length === 0;
}

function paintSquare(key) {
  const names = effects[key] || [];
  if (names.includes(tool)) return;
  if (names.length >= MAX_PER_SQUARE) names.shift(); // replace the oldest
  effects[key] = [...names, tool];
}

// Clears `name` from the square and every square connected to it (sharing a side) that has it.
function eraseArea(start, name) {
  const todo = [start];
  while (todo.length) {
    const key = todo.pop();
    if (!effects[key]?.includes(name)) continue;
    effects[key] = effects[key].filter(n => n !== name);
    if (!effects[key].length) delete effects[key];
    const [col, row] = key.split(',').map(Number);
    todo.push(`${col + 1},${row}`, `${col - 1},${row}`, `${col},${row + 1}`, `${col},${row - 1}`);
  }
}

async function pickEffect(names) {
  const buttons = $('fx-pick-buttons');
  buttons.replaceChildren(...names.map(name => {
    const button = document.createElement('button');
    button.value = name;
    button.textContent = CONFIG.effects[name].label;
    return button;
  }));
  const cancel = document.createElement('button');
  cancel.value = '';
  cancel.textContent = 'Cancel';
  buttons.prepend(cancel);
  return waitForChoice($('fx-pick-dialog'));
}

// ---------- pointer ----------

// The pointer's position in screen pixels.
function screenPoint(e) {
  const bounds = canvas.getBoundingClientRect();
  return {
    x: (e.clientX - bounds.left) * CONFIG.screen.width / bounds.width,
    y: (e.clientY - bounds.top) * CONFIG.screen.height / bounds.height,
  };
}

function squareAt({ x, y }) {
  const [x0, y0, w, h] = map.rect;
  if (x < x0 || y < y0 || x >= x0 + w || y >= y0 + h) return null;
  const { xs, ys } = gridLines(x0, y0, w, h);
  const col = xs.findLastIndex(edge => edge <= x);
  const row = ys.findLastIndex(edge => edge <= y);
  return `${col},${row}`;
}

/** Paints or erases one square, once per drag. Returns true if it was new. */
function applyTool(key) {
  if (!key || stroke.squares.has(key)) return false;
  stroke.squares.add(key);
  if (tool === ERASE_SQUARE) delete effects[key];
  else paintSquare(key);
  return true;
}

// A quick swipe can jump over squares between two pointer events, so walk
// the line between them in small steps.
function applyAlong(from, to) {
  const steps = Math.ceil(Math.hypot(to.x - from.x, to.y - from.y) / (CONFIG.gridPx / 4)) || 1;
  let changed = false;
  for (let i = 1; i <= steps; i++) {
    const point = { x: from.x + (to.x - from.x) * i / steps, y: from.y + (to.y - from.y) * i / steps };
    changed = applyTool(squareAt(point)) || changed;
  }
  return changed;
}

canvas.addEventListener('pointerdown', async e => {
  if (!map || !e.isPrimary) return;
  const point = screenPoint(e);
  const key = squareAt(point);
  if (tool === ERASE_AREA) {
    const names = effects[key] || [];
    const name = names.length > 1 ? await pickEffect(names) : names[0];
    if (name) {
      eraseArea(key, name);
      paint();
    }
    return;
  }
  stroke = { squares: new Set(), last: point };
  canvas.setPointerCapture(e.pointerId);
  applyTool(key);
  paint();
});

canvas.addEventListener('pointermove', e => {
  if (!stroke || !e.isPrimary) return;
  const point = screenPoint(e);
  const changed = applyAlong(stroke.last, point);
  stroke.last = point;
  if (changed) paint();
});

const endStroke = () => { stroke = null; };
canvas.addEventListener('pointerup', endStroke);
canvas.addEventListener('pointercancel', endStroke);

// ---------- buttons ----------

$('fx-undo').addEventListener('click', () => {
  if (map.id !== onScreen) {
    load(onScreen); // the changes were for a map that's no longer showing
    return;
  }
  effects = copy(saved);
  paint();
});

$('fx-clear').addEventListener('click', async () => {
  const ok = await askConfirm({
    title: 'Clear all effects?',
    text: 'Removes every effect from this map. The box changes when you tap Save effects.',
    confirm: 'Clear all',
    danger: true,
  });
  if (!ok) return;
  effects = {};
  paint();
});

saveButton.addEventListener('click', async () => {
  const sent = copy(effects);
  const res = await withLoading(saveButton, 'Saving...', () => postJson('/effects/' + map.id, { effects: sent }));
  if (!res?.ok) {
    await tell('Could not save the effects', await errorText(res));
    updateButtons();
    return;
  }
  saved = sent;
  const entry = CONFIG.maps.find(m => m.id === map.id);
  if (entry) entry.hasEffects = Object.keys(sent).length > 0;
  updateButtons();
  if (map.id !== onScreen) load(onScreen); // saved for a map that's no longer showing
});

load(onScreen);
