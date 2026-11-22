import { $, CONFIG, withLoading } from './util.js';
import { askConfirm, errorText, tell } from './dialogs.js';
import { startSession } from './session.js';

const dialog = $('group-dialog');
const form = $('group-form');
const title = $('group-title');
const nameInput = $('group-name');
const orderList = $('group-order');
const emptyText = $('group-empty');
const addList = $('group-add');
const deleteButton = $('group-delete');
const itemTemplate = $('group-item-template');
const addTemplate = $('group-add-template');
const mapNames = new Map(CONFIG.maps.map(m => [m.id, m.name]));

let editingId = null; // null while making a new group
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
  title.textContent = group ? 'Edit group' : 'New group';
  nameInput.value = group?.name ?? '';
  deleteButton.hidden = !group;
  $('group-error').hidden = true;
  render();
  dialog.showModal();
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const res = await withLoading($('group-save'), 'Saving...', () => fetch('/groups', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: editingId, name: nameInput.value, maps: chosen }),
  }).catch(() => null));
  if (res?.ok) {
    location.reload();
    return;
  }
  $('group-error').textContent = await errorText(res);
  $('group-error').hidden = false;
});

$('group-cancel').addEventListener('click', () => dialog.close());

deleteButton.addEventListener('click', async () => {
  const sure = await askConfirm({
    title: 'Delete this group?',
    text: `"${nameInput.value}" will be removed. Its maps stay on the box.`,
    confirm: 'Delete group',
    danger: true,
  });
  if (!sure) return;
  const res = await fetch(`/groups/${editingId}/delete`, { method: 'POST' }).catch(() => null);
  if (res?.ok) location.reload();
  else await tell('Could not delete the group', await errorText(res));
});

$('new-group').addEventListener('click', () => openEditor(null));

document.querySelectorAll('.group-card').forEach(card => {
  const group = CONFIG.groups.find(g => g.id === card.dataset.id);
  card.querySelector('.edit-group').addEventListener('click', () => openEditor(group));
  card.querySelector('.play-group').addEventListener('click', () => startSession(group.id));
});
