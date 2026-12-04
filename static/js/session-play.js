import { $, CONFIG, mapName, thumbUrl, withLoading } from './util.js';
import { post } from './api.js';
import { markOnScreen } from './screen.js';

// Playing a session: a bar with Previous and
// Next, and a small picture of the next map. The session being played is
// remembered in this browser, so the bar survives a reload.
const STORAGE_KEY = 'mapbox-session';

const bar = $('session-bar');
const nameText = $('session-name');
const positionText = $('session-position');
const prevButton = $('session-prev');
const nextButton = $('session-next');
const upNext = $('session-upnext');

let session = null;
let current = CONFIG.current;
let busy = false;

function remember(sessionId) {
  try {
    if (sessionId) localStorage.setItem(STORAGE_KEY, sessionId);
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
  bar.hidden = !session;
  document.body.classList.toggle('in-session', Boolean(session));
  document.dispatchEvent(new CustomEvent('sessionchange', { detail: session?.id ?? null }));
  if (!session) return;

  const i = session.maps.indexOf(current);
  const total = session.maps.length;
  nameText.textContent = session.name;
  if (i >= 0) positionText.textContent = `${i + 1} of ${total}: ${mapName(current)}`;
  else if (current) positionText.textContent = 'Showing a map from outside this session';
  else positionText.textContent = total ? `${total} maps, screen is blank` : 'This session has no maps yet';

  prevButton.disabled = busy || i <= 0;
  nextButton.disabled = busy || i >= total - 1;

  // Next shows the map after the current one, or the first when none of them is showing.
  const next = session.maps[i + 1];
  upNext.hidden = !next;
  if (next) {
    if (upNext.dataset.mapId !== next) $('session-upnext-img').src = thumbUrl(next);
    upNext.dataset.mapId = next;
    upNext.title = 'Next: ' + mapName(next);
  }
}

async function send(url, button, busyText, mapId) {
  busy = true;
  const res = await withLoading(button, busyText, () => {
    update(); // Previous and Next stay off until the map shows
    return post(url);
  });
  busy = false;
  if (res?.ok) markOnScreen(mapId); // fires 'screenchange', which updates the bar
  else update();
}

function showAt(index, button) {
  const mapId = session.maps[index];
  send('/show/' + mapId, button, 'Showing...', mapId);
}

/** Starts playing a session: shows the bar and puts its first map on the screen. */
export function startSession(sessionId) {
  session = CONFIG.sessions.find(s => s.id === sessionId) || null;
  remember(session?.id);
  update();
  if (session?.maps.length) showAt(0, nextButton);
}

prevButton.addEventListener('click', () => showAt(session.maps.indexOf(current) - 1, prevButton));
nextButton.addEventListener('click', () => showAt(session.maps.indexOf(current) + 1, nextButton));
/** Stops playing: hides the bar (the screen keeps showing what it shows). */
export function stopSession() {
  session = null;
  remember(null);
  update();
}

/** The id of the session being played, or null. */
export const playingId = () => session?.id ?? null;

$('session-stop').addEventListener('click', stopSession);

document.addEventListener('screenchange', e => {
  current = e.detail;
  // Blank screen or Welcome screen ends the session (the bar itself only shows maps).
  if (!current && session) stopSession();
  else update();
});

session = CONFIG.sessions.find(s => s.id === remembered()) || null;
update();
