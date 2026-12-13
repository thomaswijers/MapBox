import { $, CONFIG, thumbUrl, withLoading } from './util.js';
import { askToSave, confirmDelete, errorText, tell } from './dialogs.js';
import { postJson } from './api.js';
import { current, removeOverlay, setOverlay } from './overlays.js';
import { beforeLeaving, setTabCount } from './tabs.js';

// The Notes tab, like an adventure log: the saved notes in a list, the open one next to it
// to write in. Save only saves, except that the note on screen is updated there too.
// Show saves first, so the screen always gets what was typed.
const NAME = 'note';
const PLACES = { 'top-bottom': ['bottom', 'top'], 'left-right': ['left', 'right'] }; // the edges with a copy

const log = $('note-log');
const form = $('note-form');
const list = $('note-list');
const titleInput = $('note-title');
const textInput = $('note-text');
const status = $('note-status');
const saveButton = $('note-save');
const showButton = $('note-show');
const deleteButton = $('note-delete');
const screenBox = $('note-screen');
const preview = $('note-preview');
const flipped = $('note-preview-flipped');
const moveButtons = [...screenBox.querySelectorAll('.note-move')]; // one on each free edge

let saved = [...CONFIG.notes];
let openId = null;       // the saved note that's open, or null for a new one
let place = 'top-bottom'; // or 'left-right'
let showTitle = true;
let busy = false;        // saving or showing: the open note can't change meanwhile

const liveId = () => current[NAME]?.id || null;
const openNote = () => saved.find(n => n.id === openId);
const nameOf = note => note.title || note.text.split('\n')[0]; // old notes can have no title

// ---------- the open note ----------

/** A note's contents as the form holds them. Notes from before there were centres have a corner as side. */
const contents = note => ({
  title: note?.title || '',
  text: note?.text || '',
  side: note?.side in PLACES ? note.side : 'top-bottom',
  show_title: note?.show_title !== false,
});
const typed = () => ({ title: titleInput.value, text: textInput.value, side: place, show_title: showTitle });
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const hasChanges = () => !same(typed(), contents(openNote()));

function fillForm() {
  const note = contents(openNote());
  titleInput.value = note.title;
  textInput.value = note.text;
  place = note.side;
  showTitle = note.show_title;
}

function open(id) {
  openId = id;
  fillForm();
  render();
}

/** Asks about unsaved changes before the open note goes away. Resolves false to stay. */
async function mayLeave() {
  if (busy) return false;
  if (!hasChanges()) return true;
  const choice = await askToSave('Save your note?', "What you typed isn't saved yet.");
  if (choice === 'save') return Boolean(await save(saveButton));
  if (choice === 'discard') open(openId);
  return choice === 'discard';
}

async function openFromList(id) {
  // A phone shows only the list: the open note may be tapped again there.
  if (id !== openId && !await mayLeave()) return;
  if (id !== openId) open(id);
  log.classList.add('writing');
}

// ---------- drawing the tab ----------

function renderList() {
  list.replaceChildren(...saved.map(note => {
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'note-entry';
    button.textContent = nameOf(note);
    button.setAttribute('aria-current', note.id === openId);
    if (note.id === liveId()) {
      button.classList.add('live');
      button.setAttribute('aria-label', nameOf(note) + ', on screen');
    }
    button.addEventListener('click', () => openFromList(note.id));
    item.append(button);
    return item;
  }));
  $('note-new').setAttribute('aria-current', openId === null);
  setTabCount('notes', saved.length);
  $('notes-tab').classList.toggle('live', Boolean(current[NAME]));
  $('note-orphan').hidden = !current[NAME] || saved.some(n => n.id === liveId());
}

/** What follows from what's typed: the preview, the title switch and the buttons. */
function renderPage() {
  const live = openId !== null && openId === liveId();
  const changed = hasChanges();
  $('note-show-title').setAttribute('aria-checked', showTitle);
  showButton.textContent = live ? 'Hide' : 'Show';
  deleteButton.hidden = openId === null;
  saveButton.disabled = !changed || busy;
  status.className = 'note-status' + (changed ? ' unsaved' : '');
  status.textContent = changed ? 'Unsaved changes' : live ? 'On screen' : '';
  renderPreview();
}

const otherPlace = () => (place === 'top-bottom' ? 'left-right' : 'top-bottom');

function render() {
  renderList();
  renderPage();
}

// In the middle of two opposite edges, each copy facing outward, as overlays.py draws it.
function renderPreview() {
  $('note-preview-title').textContent = showTitle ? titleInput.value.trim() : '';
  $('note-preview-text').textContent = textInput.value.trim() || 'Your note';
  const [edge, oppositeEdge] = PLACES[place];
  preview.className = 'note-preview ' + edge;
  flipped.replaceChildren(...[...preview.children].map(child => {
    const copy = child.cloneNode(true);
    copy.removeAttribute('id');
    return copy;
  }));
  flipped.className = 'note-preview ' + oppositeEdge;
  PLACES[otherPlace()].forEach((freeEdge, i) => {
    moveButtons[i].className = 'note-move ' + freeEdge;
    moveButtons[i].setAttribute('aria-label', 'Move the note to the ' + PLACES[otherPlace()].join(' and '));
  });
}

// The preview uses the screen's pixel sizes from overlays.py, scaled to its width.
new ResizeObserver(() => {
  screenBox.style.setProperty('--s', screenBox.clientWidth / CONFIG.screen.width);
}).observe(screenBox);

function showMapBehindPreview(mapId) {
  screenBox.style.backgroundImage = mapId ? `url("${thumbUrl(mapId)}")` : '';
}

// ---------- saving, showing, deleting ----------

function showError(text) {
  status.className = 'note-status error';
  status.textContent = text;
}

/** Runs `work` with a spinner on `button`, one at a time. */
async function working(button, busyText, work) {
  busy = true;
  try {
    return await withLoading(button, busyText, work);
  } finally {
    busy = false;
  }
}

const putOnScreen = note => setOverlay(NAME, { type: 'note', id: note.id, ...contents(note) });

/** Saves the open note, and updates the screen if it's there. Resolves with the saved note, or null. */
async function save(button) {
  const empty = [titleInput, textInput].find(field => !field.value.trim());
  if (empty) {
    showError(empty === titleInput ? 'Give the note a title.' : 'Type something for the note.');
    empty.focus();
    return null;
  }
  const sent = typed();
  let notShown = null; // what went wrong updating the screen
  const note = await working(button, 'Saving...', async () => {
    const res = await postJson('/notes', { id: openId, ...sent });
    if (!res?.ok) {
      showError(await errorText(res));
      return null;
    }
    const answer = await res.json();
    const result = { id: answer.id, ...contents(answer.note) };
    if (result.id === liveId()) {
      const shown = await putOnScreen(result);
      if (!shown?.ok) notShown = await errorText(shown);
    }
    return result;
  });
  if (!note) {
    saveButton.disabled = false;
    return null;
  }
  const index = saved.findIndex(n => n.id === note.id);
  if (index >= 0) saved[index] = note;
  else saved.push(note);
  openId = note.id;
  if (same(typed(), sent)) fillForm(); // as the Sheikah Slate tidied it, unless typed on meanwhile
  render();
  if (notShown) await tell('Saved, but the screen still shows the old note', notShown);
  return note;
}

async function hide(button) {
  const res = await working(button, 'Hiding...', () => removeOverlay(NAME));
  render();
  if (!res?.ok) await tell('Could not hide the note', await errorText(res));
}

async function show() {
  const note = hasChanges() || openId === null ? await save(showButton) : openNote();
  if (!note) return;
  const res = await working(showButton, 'Showing...', () => putOnScreen(note));
  render();
  if (!res?.ok) await tell('Could not show the note', await errorText(res));
}

async function deleteNote() {
  const note = openNote();
  const live = note.id === liveId();
  const deleted = await confirmDelete({
    title: 'Delete this note?',
    text: nameOf(note) + (live ? ' (it also disappears from the screen)' : ''),
    url: `/notes/${note.id}/delete`,
    failed: 'Could not delete the note',
  });
  if (!deleted) return;
  if (live) delete current[NAME]; // the Sheikah Slate took it off the screen
  saved = saved.filter(n => n.id !== note.id);
  open(saved[0]?.id ?? null);
  log.classList.remove('writing');
}

// ---------- buttons and fields ----------

form.addEventListener('submit', e => {
  e.preventDefault();
  if (!busy && hasChanges()) save(saveButton);
});
showButton.addEventListener('click', () => {
  if (busy) return;
  if (openId !== null && openId === liveId()) hide(showButton);
  else show();
});
deleteButton.addEventListener('click', () => {
  if (!busy) deleteNote();
});
$('note-orphan-hide').addEventListener('click', e => hide(e.currentTarget));
$('note-back').addEventListener('click', async () => {
  if (await mayLeave()) log.classList.remove('writing');
});
$('note-new').addEventListener('click', async () => {
  await openFromList(null);
  if (openId === null) titleInput.focus();
});
for (const button of moveButtons) {
  button.addEventListener('click', () => {
    if (busy) return;
    place = otherPlace();
    renderPage();
  });
}
$('note-show-title').addEventListener('click', () => {
  if (busy) return;
  showTitle = !showTitle;
  renderPage();
});
// While saving, the busy button keeps its spinner; the page is drawn again afterwards.
for (const input of [titleInput, textInput]) {
  input.addEventListener('input', () => (busy ? renderPreview() : renderPage()));
}
document.addEventListener('screenchange', e => showMapBehindPreview(e.detail));
beforeLeaving('notes', mayLeave);

// ---------- start ----------

showMapBehindPreview(CONFIG.current);
open((saved.find(n => n.id === liveId()) ?? saved[0])?.id ?? null);
