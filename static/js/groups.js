import { $, CONFIG, withLoading } from './util.js';
import { confirmDelete, errorText } from './dialogs.js';
import { postJson } from './api.js';
import { playingId, startSession, stopSession } from './session.js';

// Sessions: the list and the editor. In the code and files a session is a
// "group", so existing data and backups keep working.

const dialog = $('group-dialog');
const form = $('group-form');
const title = $('group-title');
const nameInput = $('group-name');
const orderList = $('group-order');
const emptyText = $('group-empty');
const addList = $('group-add');
const itemTemplate = $('group-item-template');
const addTemplate = $('group-add-template');
const mapNames = new Map(CONFIG.maps.map(m => [m.id, m.name]));

let editingId = null; // null while making a new session
let chosen = [];      // map ids, in playing order

function thumbnail(img, mapId) {
  img.src = '/thumbs/' + mapId;
  img.alt = '';
}

function orderItem(mapId, i) {
  const li = itemTemplate.content.firstElementChild.cloneNode(true);
  thumbnail(li.querySelector('img'), mapId);
  li.querySelector('.group-item-name').textContent = `${i + 1}. ${mapNames.get(mapId)}`;
  li.querySelector('.drag-handle').addEventListener('pointerdown', e => startDrag(e, li, i));
  li.querySelector('.remove-from-group').addEventListener('click', () => {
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
  thumbnail(button.querySelector('img'), map.id);
  button.querySelector('.group-add-name').textContent = map.name;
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

function openEditor(group) {
  editingId = group?.id ?? null;
  chosen = [...(group?.maps ?? [])];
  title.textContent = group ? 'Edit session' : 'New session';
  nameInput.value = group?.name ?? '';
  $('group-error').hidden = true;
  render();
  dialog.showModal();
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const res = await withLoading($('group-save'), 'Saving...',
    () => postJson('/groups', { id: editingId, name: nameInput.value, maps: chosen }));
  if (res?.ok) {
    location.reload();
    return;
  }
  $('group-error').textContent = await errorText(res);
  $('group-error').hidden = false;
});

async function deleteGroup(group) {
  const deleted = await confirmDelete({
    title: 'Delete this session?',
    text: `"${group.name}" will be removed. Its maps stay on the Sheikah Slate.`,
    confirm: 'Delete session',
    url: `/groups/${group.id}/delete`,
    failed: 'Could not delete the session',
  });
  if (!deleted) return;
  if (playingId() === group.id) stopSession();
  location.reload();
}

$('new-group').addEventListener('click', () => openEditor(null));

// ---------- the tiles and a session's own page ----------

const cards = [...document.querySelectorAll('.session-card')];
let openGroup = null; // the session whose page is open, or null while the tiles show
let onScreen = CONFIG.current;

function miniTile(mapId, i) {
  const li = document.createElement('li');
  li.className = 'mini-tile';
  li.classList.toggle('selected', mapId === onScreen);
  li.title = mapNames.get(mapId);
  const img = document.createElement('img');
  thumbnail(img, mapId);
  const number = document.createElement('span');
  number.className = 'tile-number';
  number.textContent = i + 1;
  li.append(img, number);
  return li;
}

function renderDetail() {
  if (!openGroup) return;
  $('group-detail-title').textContent = openGroup.name;
  $('group-detail-maps').replaceChildren(...openGroup.maps.map(miniTile));
  $('group-detail-empty').hidden = openGroup.maps.length > 0;
  const playing = playingId() === openGroup.id;
  $('group-detail-playing').hidden = !playing;
  $('group-play').textContent = playing ? 'Stop' : 'Play';
  $('group-play').disabled = !openGroup.maps.length;
}

function openDetail(group) {
  openGroup = group;
  renderDetail();
  $('group-browse').hidden = true;
  $('group-detail').hidden = false;
  window.scrollTo({ top: 0 });
}

function closeDetail() {
  openGroup = null;
  $('group-detail').hidden = true;
  $('group-browse').hidden = false;
}

cards.forEach(card => {
  const group = CONFIG.groups.find(g => g.id === card.dataset.id);
  card.querySelector('.open-group').addEventListener('click', () => openDetail(group));
});

$('group-back').addEventListener('click', closeDetail);
$('group-edit').addEventListener('click', () => openEditor(openGroup));
$('group-delete').addEventListener('click', () => deleteGroup(openGroup));
$('group-play').addEventListener('click', () => {
  if (playingId() === openGroup.id) stopSession();
  else startSession(openGroup.id);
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
