import { $, CONFIG, mapName, thumbUrl, withLoading } from './util.js';
import { confirmDelete, errorText } from './dialogs.js';
import { postJson } from './api.js';
import { playingId, startSession, stopSession } from './session-play.js';

// Sessions: the tiles, a session's own page and the editor.

const dialog = $('session-dialog');
const form = $('session-form');
const title = $('session-dialog-title');
const nameInput = $('session-name-input');
const orderList = $('session-order');
const emptyText = $('session-order-empty');
const addList = $('session-add');
const itemTemplate = $('session-item-template');
const addTemplate = $('session-add-template');

let editingId = null; // null while making a new session
let chosen = [];      // map ids, in playing order

function orderItem(mapId, i) {
  const li = itemTemplate.content.firstElementChild.cloneNode(true);
  li.querySelector('img').src = thumbUrl(mapId);
  li.querySelector('.session-item-name').textContent = `${i + 1}. ${mapName(mapId)}`;
  li.querySelector('.drag-handle').addEventListener('pointerdown', e => startDrag(e, li, i));
  li.querySelector('.remove-from-session').addEventListener('click', () => {
    chosen.splice(i, 1);
    render();
  });
  return li;
}

// ---------- drag to reorder (mouse and touch) ----------

function startDrag(e, li, from) {
  e.preventDefault();
  const items = [...orderList.children];
  const middles = items.map(el => {
    const r = el.getBoundingClientRect();
    return r.top + r.height / 2;
  });
  const step = items.length > 1 ? middles[1] - middles[0] : 0; // item height plus the gap
  const startY = e.clientY;
  let to = from;

  li.classList.add('dragging');
  li.setPointerCapture(e.pointerId);

  const onMove = ev => {
    const dy = ev.clientY - startY;
    li.style.transform = `translateY(${dy}px)`;
    const center = middles[from] + dy;
    to = middles.filter((m, i) => i !== from && m < center).length;
    // Slide the items between the old and new place out of the way.
    items.forEach((el, i) => {
      if (i === from) return;
      let shift = 0;
      if (from < to && i > from && i <= to) shift = -step;
      if (from > to && i < from && i >= to) shift = step;
      el.style.transform = shift ? `translateY(${shift}px)` : '';
    });
  };

  const onEnd = () => {
    li.removeEventListener('pointermove', onMove);
    li.removeEventListener('pointerup', onEnd);
    li.removeEventListener('pointercancel', onEnd);
    const [moved] = chosen.splice(from, 1);
    chosen.splice(to, 0, moved);
    render();
  };

  li.addEventListener('pointermove', onMove);
  li.addEventListener('pointerup', onEnd);
  li.addEventListener('pointercancel', onEnd);
}

function addItem(map) {
  const button = addTemplate.content.firstElementChild.cloneNode(true);
  button.querySelector('img').src = thumbUrl(map.id);
  button.querySelector('.session-add-name').textContent = map.name;
  button.addEventListener('click', () => {
    chosen.push(map.id);
    render();
  });
  return button;
}

function render() {
  orderList.replaceChildren(...chosen.map(orderItem));
  emptyText.hidden = chosen.length > 0;
  addList.replaceChildren(...CONFIG.maps.filter(m => !chosen.includes(m.id)).map(addItem));
}

function openEditor(session) {
  editingId = session?.id ?? null;
  chosen = [...(session?.maps ?? [])];
  title.textContent = session ? 'Edit session' : 'New session';
  nameInput.value = session?.name ?? '';
  $('session-error').hidden = true;
  render();
  dialog.showModal();
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const res = await withLoading($('session-save'), 'Saving...',
    () => postJson('/sessions', { id: editingId, name: nameInput.value, maps: chosen }));
  if (res?.ok) {
    location.reload();
    return;
  }
  $('session-error').textContent = await errorText(res);
  $('session-error').hidden = false;
});

async function deleteSession(session) {
  const deleted = await confirmDelete({
    title: 'Delete this session?',
    text: `"${session.name}" will be removed. Its maps stay on the Sheikah Slate.`,
    confirm: 'Delete session',
    url: `/sessions/${session.id}/delete`,
    failed: 'Could not delete the session',
  });
  if (!deleted) return;
  if (playingId() === session.id) stopSession();
  location.reload();
}

$('new-session').addEventListener('click', () => openEditor(null));

// ---------- the tiles and a session's own page ----------

const cards = [...document.querySelectorAll('.session-card')];
let openSession = null; // the session whose page is open, or null while the tiles show
let onScreen = CONFIG.current;

function miniTile(mapId, i) {
  const li = document.createElement('li');
  li.className = 'mini-tile';
  li.classList.toggle('selected', mapId === onScreen);
  li.title = mapName(mapId);
  const img = document.createElement('img');
  img.src = thumbUrl(mapId);
  img.alt = '';
  const number = document.createElement('span');
  number.className = 'tile-number';
  number.textContent = i + 1;
  li.append(img, number);
  return li;
}

function renderDetail() {
  if (!openSession) return;
  $('session-detail-title').textContent = openSession.name;
  $('session-detail-maps').replaceChildren(...openSession.maps.map(miniTile));
  $('session-detail-empty').hidden = openSession.maps.length > 0;
  const playing = playingId() === openSession.id;
  $('session-detail-playing').hidden = !playing;
  $('session-play').textContent = playing ? 'Stop' : 'Play';
  $('session-play').disabled = !openSession.maps.length;
}

function openDetail(session) {
  openSession = session;
  renderDetail();
  $('session-browse').hidden = true;
  $('session-detail').hidden = false;
  window.scrollTo({ top: 0 });
}

function closeDetail() {
  openSession = null;
  $('session-detail').hidden = true;
  $('session-browse').hidden = false;
}

cards.forEach(card => {
  const session = CONFIG.sessions.find(s => s.id === card.dataset.id);
  card.querySelector('.open-session').addEventListener('click', () => openDetail(session));
});

$('session-back').addEventListener('click', closeDetail);
$('session-edit').addEventListener('click', () => openEditor(openSession));
$('session-delete').addEventListener('click', () => deleteSession(openSession));
$('session-play').addEventListener('click', () => {
  if (playingId() === openSession.id) stopSession();
  else startSession(openSession.id);
});

// The session being played gets a sage mark on its tile and "Playing" on its page.
function markPlaying(id) {
  for (const card of cards) card.classList.toggle('live', card.dataset.id === id);
  renderDetail();
}

document.addEventListener('sessionchange', e => markPlaying(e.detail));
document.addEventListener('screenchange', e => {
  onScreen = e.detail;
  renderDetail();
});
markPlaying(playingId());
