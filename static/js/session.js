import { $, CONFIG } from './util.js';
import { post } from './api.js';
import { markOnScreen } from './screen.js';

// Playing a session (a "group" in the code and files): a bar with Previous and
// Next, and a small picture of the next map. The session being played is
// remembered in this browser, so the bar survives a reload.
const STORAGE_KEY = 'mapbox-session';

const bar = $('session-bar');
const nameText = $('session-name');
const positionText = $('session-position');
const prevButton = $('session-prev');
const nextButton = $('session-next');
const upNext = $('session-upnext');
const mapNames = new Map(CONFIG.maps.map(m => [m.id, m.name]));

let group = null;
let current = CONFIG.current;
let busy = false;

function remember(groupId) {
  try {
    if (groupId) localStorage.setItem(STORAGE_KEY, groupId);
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    // private browsing: the bar just won't survive a reload
  }
}

function remembered() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function update() {
  bar.hidden = !group;
  document.body.classList.toggle('in-session', Boolean(group));
  document.dispatchEvent(new CustomEvent('sessionchange', { detail: group?.id ?? null }));
  if (!group) return;

  const i = group.maps.indexOf(current);
  const total = group.maps.length;
  nameText.textContent = group.name;
  if (i >= 0) positionText.textContent = `${i + 1} of ${total}: ${mapNames.get(current)}`;
  else if (current) positionText.textContent = 'Showing a map from outside this session';
  else positionText.textContent = total ? `${total} maps, screen is blank` : 'This session has no maps yet';

  prevButton.disabled = busy || i <= 0;
  nextButton.disabled = busy || i >= total - 1;

  // Next shows the map after the current one, or the first when none of them is showing.
  const next = group.maps[i + 1];
  upNext.hidden = !next;
  if (next) {
    const src = '/thumbs/' + next;
    if (upNext.dataset.mapId !== next) $('session-upnext-img').src = src;
    upNext.dataset.mapId = next;
    upNext.title = 'Next: ' + mapNames.get(next);
  }
}

async function send(url, button, busyText, mapId) {
  busy = true;
  const content = button.innerHTML; // its icon too
  button.classList.add('loading');
  button.textContent = busyText;
  update();

  const res = await post(url);

  busy = false;
  button.classList.remove('loading');
  button.innerHTML = content;
  if (res?.ok) markOnScreen(mapId); // fires 'screenchange', which updates the bar
  else update();
}

function showAt(index, button) {
  const mapId = group.maps[index];
  send('/show/' + mapId, button, 'Showing...', mapId);
}

/** Starts playing a session: shows the bar and puts its first map on the screen. */
export function startSession(groupId) {
  group = CONFIG.groups.find(g => g.id === groupId) || null;
  remember(group?.id);
  update();
  if (group?.maps.length) showAt(0, nextButton);
}

prevButton.addEventListener('click', () => showAt(group.maps.indexOf(current) - 1, prevButton));
nextButton.addEventListener('click', () => showAt(group.maps.indexOf(current) + 1, nextButton));
/** Stops playing: hides the bar (the screen keeps showing what it shows). */
export function stopSession() {
  group = null;
  remember(null);
  update();
}

/** The id of the session being played, or null. */
export const playingId = () => group?.id ?? null;

$('session-stop').addEventListener('click', stopSession);

document.addEventListener('screenchange', e => {
  current = e.detail;
  // Blank screen or Welcome screen ends the session (the bar itself only shows maps).
  if (!current && group) stopSession();
  else update();
});

group = CONFIG.groups.find(g => g.id === remembered()) || null;
update();
