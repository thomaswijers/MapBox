import { $, CONFIG, withLoading } from './util.js';
import { confirmDelete, errorText, tell } from './dialogs.js';
import { postJson } from './api.js';
import { current, removeOverlay, setOverlay } from './overlays.js';
import { setTabCount } from './tabs.js';

// The Notes tab. The tab itself is for showing: what's on the Sheikah Slate now (top) and
// the saved notes. Writing happens in a popup (New note / Edit), which only
// saves: nothing goes on the Sheikah Slate from there, except that editing the note that's
// already on screen updates it.
const NAME = 'note';

const dialog = $('note-dialog');
const form = $('note-form');
const titleInput = $('note-title');
const textInput = $('note-text');
const sides = $('note-sides');
const error = $('note-error');
const screenBox = $('note-screen');
const preview = $('note-preview');
const flipped = $('note-preview-flipped');
const savedList = $('saved-notes');

let saved = [...CONFIG.notes];
let editingId = null; // the saved note open in the popup, or null for a new one
let side = 'right';

const sideOf = note => note?.side || (note?.corner?.endsWith('left') ? 'left' : 'right');
const liveId = () => current[NAME]?.id || null;
const toOverlay = note => ({
  type: 'note', id: note.id, title: note.title, text: note.text, side: note.side, show_title: note.show_title !== false,
});

// ---------- on screen ----------

function renderLive() {
  const note = current[NAME];
  $('note-live').classList.toggle('showing', Boolean(note));
  $('note-live-note').hidden = !note;
  $('note-live-none').hidden = Boolean(note);
  $('notes-tab').classList.toggle('live', Boolean(note));
  // Its title, or the first line when it has none; the full note is on the table.
  if (note) $('note-live-name').textContent = note.title || note.text.split('\n')[0];
}

async function show(note, button) {
  const res = await withLoading(button, 'Showing...', () => setOverlay(NAME, toOverlay(note)));
  if (!res?.ok) await tell('Could not show the note', await errorText(res));
  render();
}

async function hide(button) {
  const res = await withLoading(button, 'Removing...', () => removeOverlay(NAME));
  if (!res?.ok) await tell('Could not remove the note', await errorText(res));
  render();
}

$('note-remove').addEventListener('click', e => hide(e.currentTarget));

// ---------- saved notes ----------

function renderSaved() {
  savedList.replaceChildren(...saved.map(note => {
    const card = $('saved-note-template').content.firstElementChild.cloneNode(true);
    const isLive = note.id === liveId();
    card.classList.toggle('live', isLive);
    card.querySelector('.sn-title').textContent = note.title;
    card.querySelector('.sn-title').hidden = !note.title;
    card.querySelector('.sn-text').textContent = note.text;
    const showButton = card.querySelector('.sn-show');
    showButton.textContent = isLive ? 'Hide' : 'Show';
    showButton.addEventListener('click', e => (isLive ? hide(e.currentTarget) : show(note, e.currentTarget)));
    card.querySelector('.sn-edit').addEventListener('click', () => openEditor(note));
    card.querySelector('.sn-delete').addEventListener('click', () => deleteNote(note));
    return card;
  }));
  $('saved-empty').hidden = saved.length > 0;
  setTabCount('notes', saved.length);
}

function render() {
  renderLive();
  renderSaved();
}

async function deleteNote(note) {
  const deleted = await confirmDelete({
    title: 'Delete this note?',
    text: (note.title || note.text) + (note.id === liveId() ? ' (it stays on the screen until you remove it)' : ''),
    url: `/notes/${note.id}/delete`,
    failed: 'Could not delete the note',
  });
  if (!deleted) return;
  saved = saved.filter(n => n.id !== note.id);
  render();
}

// ---------- the editor popup ----------

function openEditor(note) {
  editingId = note?.id || null;
  $('note-dialog-title').textContent = note ? 'Edit note' : 'New note';
  titleInput.value = note?.title || '';
  $('note-show-title').checked = note?.show_title !== false;
  textInput.value = note?.text || '';
  setSide(note ? sideOf(note) : side);
  $('note-live-hint').hidden = !note || note.id !== liveId();
  error.hidden = true;
  dialog.showModal();
  textInput.focus();
}

function setSide(value) {
  side = value;
  for (const b of sides.children) b.classList.toggle('on', b.dataset.side === value);
  updatePreview();
}

// Upright at the bottom of the chosen side, upside down at the top of the
// other side, as overlays.py draws it.
function updatePreview() {
  $('note-preview-title').textContent = $('note-show-title').checked ? titleInput.value.trim() : '';
  $('note-preview-text').textContent = textInput.value.trim() || 'Your note';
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
  screenBox.style.setProperty('--s', screenBox.clientWidth / CONFIG.screen.width);
}).observe(screenBox);

function showMapBehindPreview(mapId) {
  screenBox.style.backgroundImage = mapId ? `url("/thumbs/${mapId}")` : '';
}

document.addEventListener('screenchange', e => showMapBehindPreview(e.detail));

/** Saves the note in the popup. Resolves with the saved note, or null on failure. */
async function save(button) {
  if (!form.reportValidity()) return null;
  const res = await withLoading(button, 'Saving...',
    () => postJson('/notes', {
      id: editingId, title: titleInput.value, text: textInput.value, side, show_title: $('note-show-title').checked,
    }));
  if (!res?.ok) {
    error.textContent = await errorText(res);
    error.hidden = false;
    return null;
  }
  const { id, note } = await res.json();
  const savedNote = { id, title: note.title, text: note.text, side: note.side, show_title: note.show_title };
  const index = saved.findIndex(n => n.id === id);
  if (index >= 0) saved[index] = savedNote;
  else saved.push(savedNote);
  return savedNote;
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const button = $('note-save');
  const note = await save(button);
  if (!note) return;
  dialog.close();
  // Editing the note that's on the Sheikah Slate updates the Sheikah Slate too, so it never shows an old version.
  if (note.id === liveId()) await show(note, button);
  else render();
});

$('note-new').addEventListener('click', () => openEditor(null));
sides.addEventListener('click', e => {
  const button = e.target.closest('button');
  if (button) setSide(button.dataset.side);
});
titleInput.addEventListener('input', updatePreview);
$('note-show-title').addEventListener('change', updatePreview);
textInput.addEventListener('input', updatePreview);

// ---------- start ----------

showMapBehindPreview(CONFIG.current);
render();
