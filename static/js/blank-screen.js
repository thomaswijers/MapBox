import { $, withLoading } from './util.js';
import { post } from './api.js';
import { errorText, tell } from './dialogs.js';
import { MAX_IMAGE_PX, renderImage, toJpeg } from './image.js';
import { openCrop } from './crop.js';

// Settings: the picture Blank screen shows.
const preview = $('blank-preview');
const fileInput = $('blank-file');
const resetButton = $('blank-reset');

const refreshPreview = () => { preview.src = '/blank-screen?t=' + Date.now(); };

fileInput.addEventListener('change', async () => {
  const file = fileInput.files[0];
  fileInput.value = '';
  if (!file) return;

  let bitmap;
  try {
    bitmap = await createImageBitmap(file);
  } catch {
    await tell('Could not use this picture', "This picture can't be opened.");
    return;
  }
  const crop = await openCrop(bitmap, 0, null);
  if (crop === undefined) { // cancelled: keep the current blank screen
    bitmap.close();
    return;
  }

  fileInput.disabled = true;
  const res = await withLoading($('blank-choose'), 'Saving...', async () => {
    const body = new FormData();
    body.append('file', await toJpeg(renderImage(bitmap, 0, crop, MAX_IMAGE_PX, MAX_IMAGE_PX)), 'blank.jpg');
    return post('/blank-screen', body);
  });
  bitmap.close();
  fileInput.disabled = false;
  if (res?.ok) {
    resetButton.hidden = false;
    refreshPreview();
  } else {
    await tell('Could not use this picture', await errorText(res));
  }
});

resetButton.addEventListener('click', async () => {
  const res = await withLoading(resetButton, 'Resetting...', () => post('/blank-screen/reset'));
  if (res?.ok) {
    resetButton.hidden = true;
    refreshPreview();
  } else {
    await tell('Could not reset the blank screen', await errorText(res));
  }
});
