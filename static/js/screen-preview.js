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

/**
 * Where the grid lines go on a map at x0, y0, w, h (screen pixels): {xs, ys},
 * from its left/top edge to its right/bottom edge. The squares fill the map
 * exactly, as close to 1 inch as possible. Same as grid_lines in images.py.
 */
export function gridLines(x0, y0, w, h) {
  const cols = Math.max(1, Math.round(w / CONFIG.gridPx));
  const rows = Math.max(1, Math.round(h / CONFIG.gridPx));
  const xs = Array.from({ length: cols + 1 }, (_, i) => x0 + Math.round(i * w / cols));
  const ys = Array.from({ length: rows + 1 }, (_, i) => y0 + Math.round(i * h / rows));
  return { xs, ys };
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
  // The frame is drawn inward, as in images.py: the edge 3 px wide, the line 2 px.
  const edgeFrame = (style.edge.width + style.line.width) / 2;
  strokeGrid(g, style.edge, grid, edgeFrame);
  g.globalCompositeOperation = 'destination-out';
  strokeGrid(g, { ...style.line, color: 'black' }, grid, style.line.width);
  g.globalCompositeOperation = 'source-over';
  strokeGrid(g, style.line, grid, style.line.width);

  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(layer, 0, 0);
  ctx.restore();
}

// The lines inside the map, plus a frame `frameWidth` pixels wide drawn inward along its edge.
function strokeGrid(g, style, { x0, y0, w, h, k }, frameWidth) {
  // Pillow centres a line on the middle of its pixel, and an even-width line
  // half a pixel further right/down; this puts the browser's lines on the same pixels.
  const c = style.width % 2 ? 0.5 : 1;
  const { xs, ys } = gridLines(x0, y0, w, h);
  g.beginPath();
  for (const x of xs.slice(1, -1)) {
    g.moveTo(x + c, y0);
    g.lineTo(x + c, y0 + h);
  }
  for (const y of ys.slice(1, -1)) {
    g.moveTo(x0, y + c);
    g.lineTo(x0 + w, y + c);
  }
  g.strokeStyle = style.color;
  g.lineWidth = Math.max(style.width, 1 / k); // at least one preview pixel, so small previews still show it
  g.stroke();

  const f = Math.max(frameWidth, 1 / k);
  g.lineWidth = f;
  g.strokeRect(x0 + f / 2, y0 + f / 2, w - f, h - f);
}
