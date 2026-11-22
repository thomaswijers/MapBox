import { $ } from './util.js';

const MAX_RESULTS = 3;

const input = $('search');
const list = $('suggest');

// Lowercase without accents, so "dragon" finds "Drágon".
const normalize = text => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

const maps = [...document.querySelectorAll('.map-card')].map(card => ({
  card,
  name: card.dataset.name,
  key: normalize(card.dataset.name),
}));

let results = [];
let active = -1;

const startsAWord = (text, token) => text.split(/[\s\-_.,()]+/).some(word => word.startsWith(token));

// Lower is better: exact name, then name starts with the query,
// then every word of the query starts a word in the name, then anything else.
function score(map, query, tokens) {
  if (map.key === query) return 0;
  if (map.key.startsWith(query)) return 1;
  if (tokens.every(t => startsAWord(map.key, t))) return 2;
  return 3;
}

function search(query) {
  const tokens = query.split(/\s+/).filter(Boolean);
  return maps
    .filter(m => tokens.every(t => m.key.includes(t)))
    .map(m => ({ ...m, score: score(m, query, tokens) }))
    .sort((a, b) => a.score - b.score || a.key.length - b.key.length || a.key.localeCompare(b.key))
    .slice(0, MAX_RESULTS);
}

function choose(map) {
  input.value = map.name;
  list.hidden = true;
  map.card.scrollIntoView({ behavior: 'smooth', block: 'center' });
  map.card.classList.add('highlight');
  setTimeout(() => map.card.classList.remove('highlight'), 2000);
}

function setActive(i) {
  active = i;
  [...list.children].forEach((li, j) => li.classList.toggle('active', j === i));
}

function resultItem(map) {
  const li = document.createElement('li');
  li.textContent = map.name;
  li.tabIndex = 0;
  li.addEventListener('mousedown', e => {
    e.preventDefault(); // keep focus in the search box
    choose(map);
  });
  li.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      choose(map);
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      li.nextElementSibling?.focus();
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      (li.previousElementSibling || input).focus();
    } else if (e.key === 'Escape') {
      list.hidden = true;
      input.focus();
    }
  });
  return li;
}

function render() {
  const query = normalize(input.value).trim();
  active = -1;
  results = query ? search(query) : [];
  if (!query) {
    list.hidden = true;
    return;
  }
  if (results.length) {
    list.replaceChildren(...results.map(resultItem));
  } else {
    const none = document.createElement('li');
    none.className = 'none';
    none.textContent = 'No matches';
    list.replaceChildren(none);
  }
  list.hidden = false;
}

input.addEventListener('input', render);
input.addEventListener('focus', render);
input.addEventListener('keydown', e => {
  if (e.key === 'ArrowDown') {
    e.preventDefault();
    setActive(Math.min(active + 1, results.length - 1));
  } else if (e.key === 'ArrowUp') {
    e.preventDefault();
    setActive(Math.max(active - 1, 0));
  } else if (e.key === 'Enter') {
    e.preventDefault();
    const map = results[Math.max(active, 0)];
    if (map) choose(map);
  } else if (e.key === 'Escape') {
    list.hidden = true;
  }
});

// Hide the suggestions once focus leaves the search box and its list.
$('search-box').addEventListener('focusout', e => {
  if (!e.currentTarget.contains(e.relatedTarget)) list.hidden = true;
});
