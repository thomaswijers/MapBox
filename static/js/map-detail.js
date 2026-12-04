import { $, parseTags, screenUrl, thumbUrl } from './util.js';
import { openPreview } from './preview.js';
import { editMap } from './edit.js';
import { deleteMap } from './delete.js';

// A map's own page, like a compendium entry: tapping a tile opens it in place of
// the tiles. The arrows step through the maps in the order the tiles show them.
const GRID_NAMES = {
  light: 'White grid',
  dark: 'Black grid',
  sheikah: 'Sheikah grid',
  none: 'No grid',
};

const browse = $('map-browse');
const detail = $('map-detail');
const showForm = $('map-show-form');
const cards = [...document.querySelectorAll('.map-card')];

let index = -1; // the open map's place in `cards`, or -1 while the tiles show

function render() {
  const card = cards[index];
  $('map-detail-title').textContent = `${card.dataset.number} ${card.dataset.name}`;
  $('map-detail-image').querySelector('img').src = thumbUrl(card.dataset.id);

  const tags = parseTags(card.dataset.tags);
  $('map-detail-tags').replaceChildren(...tags.map(tag => {
    const span = document.createElement('span');
    span.textContent = tag;
    return span;
  }));
  if (!tags.length) $('map-detail-tags').textContent = 'No tags';

  $('map-detail-grid').textContent = GRID_NAMES[card.dataset.grid] || card.dataset.grid;
  renderStatus();

  showForm.action = '/show/' + card.dataset.id;
  showForm.dataset.mapId = card.dataset.id;
  $('map-prev').disabled = index <= 0;
  $('map-next').disabled = index >= cards.length - 1;
}

function renderStatus() {
  const live = cards[index].classList.contains('live');
  const status = $('map-detail-status');
  if (live) {
    const badge = document.createElement('span');
    badge.className = 'row-badge';
    badge.textContent = 'On screen';
    status.replaceChildren(badge);
  } else {
    status.textContent = 'Not on screen';
  }
}

function open(i) {
  index = i;
  render();
  browse.hidden = true;
  detail.hidden = false;
  window.scrollTo({ top: 0 });
}

function close() {
  const card = cards[index];
  index = -1;
  detail.hidden = true;
  browse.hidden = false;
  card?.scrollIntoView({ block: 'center' });
}

cards.forEach((card, i) => card.querySelector('.open-map').addEventListener('click', () => open(i)));

$('map-back').addEventListener('click', close);
$('map-prev').addEventListener('click', () => open(index - 1));
$('map-next').addEventListener('click', () => open(index + 1));
$('map-edit').addEventListener('click', () => editMap(cards[index]));
$('map-delete').addEventListener('click', () => deleteMap(cards[index]));

// The big picture opens the preview: the map exactly as the Sheikah Slate shows it.
$('map-detail-image').addEventListener('click', () => {
  const card = cards[index];
  const img = new Image();
  img.alt = card.dataset.name;
  img.src = screenUrl(card.dataset.id, card.dataset.grid);
  openPreview(card.dataset.name, img, card.dataset.id);
});

document.addEventListener('screenchange', () => {
  if (index >= 0) renderStatus();
});

// Arrow keys step through the maps on a computer.
document.addEventListener('keydown', e => {
  if (detail.hidden || detail.closest('[hidden]') || document.querySelector('dialog[open]')) return;
  if (e.key === 'ArrowLeft' && index > 0) open(index - 1);
  if (e.key === 'ArrowRight' && index < cards.length - 1) open(index + 1);
  if (e.key === 'Escape') close();
});
