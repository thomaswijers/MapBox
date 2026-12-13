// The page's tabs. The open tab is kept in the address ("#sessions"), so it
// stays open after the page reloads, e.g. after saving a session.
const tabs = [...document.querySelectorAll('.tabs [data-tab]')];
const bar = document.querySelector('.tabs');
const nameText = document.getElementById('tab-name');

const MAX_DOTS = 5;

/** Shows how many things a tab holds as dots above its icon, like the compendium. */
export function setTabCount(name, count) {
  const tab = tabs.find(t => t.dataset.tab === name);
  tab.querySelector('.tab-dots').textContent = '◆'.repeat(Math.min(count, MAX_DOTS));
}

const leaveChecks = {};

/** `check` runs before the tab `name` is left; it resolves false to stay there. */
export function beforeLeaving(name, check) {
  leaveChecks[name] = check;
}

const currentTab = () => tabs.find(t => t.getAttribute('aria-selected') === 'true').dataset.tab;

function openTab(name) {
  tabs.forEach((tab, i) => {
    const on = tab.dataset.tab === name;
    tab.setAttribute('aria-selected', on);
    document.getElementById('tab-' + tab.dataset.tab).hidden = !on;
    if (on) {
      bar.style.setProperty('--tab', i); // moves the slider line under it
      nameText.textContent = tab.getAttribute('aria-label');
    }
  });
}

for (const tab of tabs) {
  if (tab.dataset.count) setTabCount(tab.dataset.tab, Number(tab.dataset.count));
  tab.addEventListener('click', async () => {
    const leaving = currentTab();
    if (leaving !== tab.dataset.tab && leaveChecks[leaving] && !await leaveChecks[leaving]()) return;
    openTab(tab.dataset.tab);
    history.replaceState(null, '', tab.dataset.tab === 'maps' ? location.pathname + location.search : '#' + tab.dataset.tab);
  });
}

const fromAddress = location.hash.slice(1);
openTab(tabs.some(t => t.dataset.tab === fromAddress) ? fromAddress : 'maps');
