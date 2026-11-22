import { CONFIG } from './util.js';

/**
 * Draws `image` (a canvas or loaded <img>) the way the box's screen shows it:
 * fitted onto a black screen-shaped canvas `width` pixels wide, with the grid
 * over the map. `grid` is "light", "dark" or "none" (see GRID_STYLES in config.py).
 * Mirrors render_for_screen in images.py.
 */
export function renderScreen(image, width, grid) {
  const screenW = CONFIG.screen.width;
  const screenH = CONFIG.screen.height;
  const k = width / screenW; // preview pixels per screen pixel

  const canvas = document.createElement('canvas');
  canvas.width = Math.round(screenW * k);
  canvas.height = Math.round(screenH * k);
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = 'black';
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  // From here on, draw in screen pixels.
  ctx.scale(k, k);
  const fit = Math.min(screenW / image.width, screenH / image.height);
  const w = Math.round(image.width * fit);
  const h = Math.round(image.height * fit);
  const x0 = Math.floor((screenW - w) / 2);
  const y0 = Math.floor((screenH - h) / 2);
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(image, x0, y0, w, h);

  if (CONFIG.gridStyles[grid]) drawGrid(ctx, CONFIG.gridStyles[grid], x0, y0, w, h, k);
  return canvas;
}

// Pillow replaces pixels instead of blending them, so on the box the narrow line
// fully covers the edge under it. To match, the grid gets its own layer
// where the edge is cut away before the narrow line goes on.
// `ctx` draws in screen pixels; `k` is preview pixels per screen pixel.
export function drawGrid(ctx, style, x0, y0, w, h, k) {
  const layer = document.createElement('canvas');
  layer.width = ctx.canvas.width;
  layer.height = ctx.canvas.height;
  const g = layer.getContext('2d');
  g.scale(k, k);

  const grid = { x0, y0, w, h, k };
  strokeGrid(g, style.edge, grid);
  g.globalCompositeOperation = 'destination-out';
  strokeGrid(g, { ...style.line, color: 'black' }, grid);
  g.globalCompositeOperation = 'source-over';
  strokeGrid(g, style.line, grid);

  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(layer, 0, 0);
  ctx.restore();
}

function strokeGrid(g, style, { x0, y0, w, h, k }) {
  // Pillow centres a line on the middle of its pixel, and an even-width line
  // half a pixel further right/down; this puts the browser's lines on the same pixels.
  const c = style.width % 2 ? 0.5 : 1;
  g.beginPath();
  for (let x = x0; x <= x0 + w; x += CONFIG.gridPx) {
    g.moveTo(x + c, y0);
    g.lineTo(x + c, y0 + h + 1);
  }
  for (let y = y0; y <= y0 + h; y += CONFIG.gridPx) {
    g.moveTo(x0, y + c);
    g.lineTo(x0 + w + 1, y + c);
  }
  g.strokeStyle = style.color;
  g.lineWidth = Math.max(style.width, 1 / k); // at least one preview pixel, so small previews still show it
  g.stroke();
}
