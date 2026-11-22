/**
 * Draws a bitmap rotated (0/90/180/270) and cropped onto a new canvas,
 * shrunk to fit maxW x maxH (never enlarged).
 * crop is {x, y, w, h} as fractions of the rotated image, or null for all of it.
 */
export function renderImage(bitmap, rotation, crop, maxW, maxH) {
  const sideways = rotation % 180 !== 0;
  const fullW = sideways ? bitmap.height : bitmap.width;
  const fullH = sideways ? bitmap.width : bitmap.height;
  const area = crop || { x: 0, y: 0, w: 1, h: 1 };
  const cropW = fullW * area.w;
  const cropH = fullH * area.h;
  const scale = Math.min(1, maxW / cropW, maxH / cropH);

  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(cropW * scale));
  canvas.height = Math.max(1, Math.round(cropH * scale));

  const ctx = canvas.getContext('2d');
  ctx.imageSmoothingQuality = 'high';
  ctx.scale(canvas.width / cropW, canvas.height / cropH);
  ctx.translate(-fullW * area.x, -fullH * area.y);
  ctx.translate(fullW / 2, fullH / 2);
  ctx.rotate(rotation * Math.PI / 180);
  ctx.drawImage(bitmap, -bitmap.width / 2, -bitmap.height / 2);
  return canvas;
}

// Maps are shrunk in the browser so the Pi 3 never has to decode huge files.
export const MAX_IMAGE_PX = 1920;

export const toJpeg = canvas => new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.9));
