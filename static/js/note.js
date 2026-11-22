import { $, CONFIG, withLoading } from './util.js';
import { askConfirm, errorText, tell } from './dialogs.js';
import { current, removeOverlay, setOverlay } from './overlays.js';

// The Notes tab: write a note, see where it lands on the screen, show it,
// and keep notes you use often.
const NAME = 'note';
const SCREEN_WIDTH = CONFIG.screen.width;

const form = $('note-form');
const titleInput = $('note-title');
const textInput = $('note-text');
const sides = $('note-sides');
const error = $('note-error');
const screenBox = $('note-screen');
const preview = $('note-preview');
const flipped = $('note-preview-flipped');
const savedList = $('saved-notes');
const saveButton = $('note-save');
const newButton = $('note-new');

let saved = [...CONFIG.notes];
const sideOf = note => note?.side || (note?.corner?.endsWith('left') ? 'left' : note?.corner && 'right');
let side = sideOf(current[NAME]) || 'right';
let editingId = null; // the saved note being edited, or null for a new one

const noteFromForm = () => ({ type: 'note', title: titleInput.value, text: textInput.value, side });

function fillForm(note) {
  titleInput.value = note?.title || '';
  textInput.value = note?.text || '';
  setSide(sideOf(note) || side);
  error.hidden = true;
}

function setSide(value) {
  side = value;
  for (const b of sides.children) b.classList.toggle('on', b.dataset.side === value);
  updatePreview();
}

// ---------- preview of the box's screen ----------

function updatePreview() {
  $('note-preview-title').textContent = titleInput.value.trim();
  $('note-preview-text').textContent = textInput.value.trim() || 'Your note';
  // Bottom corner on the chosen side, and upside down at the top on the other side (as overlays.py).
  preview.className = 'note-preview bottom-' + side;
  flipped.replaceChildren(...[...preview.children].map(child => {
    const copy = child.cloneNode(true);
    copy.removeAttribute('id');
    return copy;
  }));
  flipped.className = 'note-preview flipped top-' + (side === 'left' ? 'right' : 'left');
}

// The preview uses the screen's pixel sizes from overlays.py, scaled to its width.
new ResizeObserver(() => {
  screenBox.style.setProperty('--s', screenBox.clientWidth / SCREEN_WIDTH);
}).observe(screenBox);

function showMapBehindPreview(mapId) {
  screenBox.style.backgroundImage = mapId ? `url("/thumbs/${mapId}")` : '';
}

document.addEventListener('screenchange', e => showMapBehindPreview(e.detail));

// ---------- on the screen ----------

function updateLive() {
  const live = Boolean(current[NAME]);
  $('note-live').hidden = !live;
  $('notes-tab').classList.toggle('live', live);
}

async function showNote(note, button) {
  const res = await withLoading(button, 'Showing...', () => setOverlay(NAME, note));
  if (res?.ok) {
    updateLive();
    return true;
  }
  await tell('Could not show the note', await errorText(res));
  return false;
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  await showNote(noteFromForm(), $('note-show'));
});

$('note-remove').addEventListener('click', async e => {
  const res = await withLoading(e.currentTarget, 'Removing...', () => removeOverlay(NAME));
  if (res?.ok) updateLive();
  else await tell('Could not remove the note', await errorText(res));
});

// ---------- saved notes ----------

function startNew() {
  editingId = null;
  fillForm(null);
  saveButton.textContent = 'Save note';
  newButton.hidden = true;
}

function startEditing(note) {
  editingId = note.id;
  fillForm(note);
  saveButton.textContent = 'Save changes';
  newButton.hidden = false;
  form.scrollIntoView({ behavior: 'smooth' });
  textInput.focus();
}

function renderSaved() {
  savedList.replaceChildren(...saved.map(note => {
    const card = $('saved-note-template').content.firstElementChild.cloneNode(true);
    card.classList.toggle('editing', note.id === editingId);
    card.querySelector('.sn-title').textContent = note.title;
    card.querySelector('.sn-title').hidden = !note.title;
    card.querySelector('.sn-text').textContent = note.text;
    card.querySelector('.sn-show').addEventListener('click', e => showNote({ ...note, type: 'note' }, e.currentTarget));
    card.querySelector('.sn-edit').addEventListener('click', () => { startEditing(note); renderSaved(); });
    card.querySelector('.sn-delete').addEventListener('click', () => deleteNote(note));
    return card;
  }));
  $('saved-empty').hidden = saved.length > 0;
}

saveButton.addEventListener('click', async () => {
  if (!form.reportValidity()) return;
  const body = JSON.stringify({ ...noteFromForm(), id: editingId });
  const res = await withLoading(saveButton, 'Saving...', () => fetch('/notes', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body,
  }).catch(() => null));
  if (!res?.ok) {
    error.textContent = await errorText(res);
    error.hidden = false;
    return;
  }
  const { id, note } = await res.json();
  const index = saved.findIndex(n => n.id === id);
  if (index >= 0) saved[index] = { ...note, id };
  else saved.push({ ...note, id });
  startNew();
  renderSaved();
});

newButton.addEventListener('click', () => { startNew(); renderSaved(); });

async function deleteNote(note) {
  const ok = await askConfirm({
    title: 'Delete this note?', text: note.title || note.text, confirm: 'Delete', danger: true,
  });
  if (!ok) return;
  const res = await fetch(`/notes/${note.id}/delete`, { method: 'POST' }).catch(() => null);
  if (!res?.ok) {
    await tell('Could not delete the note', await errorText(res));
    return;
  }
  saved = saved.filter(n => n.id !== note.id);
  if (editingId === note.id) startNew();
  renderSaved();
}

// ---------- start ----------

sides.addEventListener('click', e => {
  const button = e.target.closest('button');
  if (button) setSide(button.dataset.side);
});
titleInput.addEventListener('input', updatePreview);
textInput.addEventListener('input', updatePreview);

fillForm(current[NAME]);
showMapBehindPreview(CONFIG.current);
updateLive();
renderSaved();
