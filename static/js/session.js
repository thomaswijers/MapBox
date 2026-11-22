import { $, CONFIG, post } from './util.js';
import { markOnScreen } from './screen.js';

// The group being played is remembered in this browser, so the bar survives a reload.
const STORAGE_KEY = 'mapbox-session';

const bar = $('session-bar');
const nameText = $('session-name');
const positionText = $('session-position');
const prevButton = $('session-prev');
const nextButton = $('session-next');
const blankButton = $('session-blank');
const buttons = [prevButton, nextButton, blankButton];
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
  if (!group) return;

  const i = group.maps.indexOf(current);
  const total = group.maps.length;
  nameText.textContent = group.name;
  if (i >= 0) positionText.textContent = `${i + 1} of ${total}: ${mapNames.get(current)}`;
  else if (current) positionText.textContent = 'Showing a map from outside this group';
  else positionText.textContent = total ? `${total} maps, screen is blank` : 'This group has no maps yet';

  prevButton.disabled = busy || i <= 0;
  nextButton.disabled = busy || i >= total - 1;
  blankButton.disabled = busy || !current;
}

async function send(url, button, busyText, mapId) {
  busy = true;
  const text = button.textContent;
  button.classList.add('loading');
  button.textContent = busyText;
  update();

  const res = await post(url);

  busy = false;
  button.classList.remove('loading');
  button.textContent = text;
  if (res?.ok) markOnScreen(mapId); // fires 'screenchange', which updates the bar
  else update();
}

function showAt(index, button) {
  const mapId = group.maps[index];
  send('/show/' + mapId, button, 'Showing...', mapId);
}

/** Starts playing a group: shows the bar and puts its first map on the screen. */
export function startSession(groupId) {
  group = CONFIG.groups.find(g => g.id === groupId) || null;
  remember(group?.id);
  update();
  if (group?.maps.length) showAt(0, nextButton);
}

prevButton.addEventListener('click', () => showAt(group.maps.indexOf(current) - 1, prevButton));
nextButton.addEventListener('click', () => showAt(group.maps.indexOf(current) + 1, nextButton));
blankButton.addEventListener('click', () => send('/blank', blankButton, 'Blanking...', null));
$('session-stop').addEventListener('click', () => {
  group = null;
  remember(null);
  update();
});

document.addEventListener('screenchange', e => {
  current = e.detail;
  update();
});

group = CONFIG.groups.find(g => g.id === remembered()) || null;
update();
