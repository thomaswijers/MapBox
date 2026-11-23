// The page's tabs. The open tab is kept in the address ("#sessions"), so it
// stays open after the page reloads, e.g. after saving a session.
const tabs = document.querySelectorAll('.tabs [data-tab]');

function openTab(name) {
  for (const tab of tabs) {
    const on = tab.dataset.tab === name;
    tab.setAttribute('aria-selected', on);
    document.getElementById('tab-' + tab.dataset.tab).hidden = !on;
  }
}

for (const tab of tabs) {
  tab.addEventListener('click', () => {
    openTab(tab.dataset.tab);
    history.replaceState(null, '', tab.dataset.tab === 'maps' ? location.pathname + location.search : '#' + tab.dataset.tab);
  });
}

const fromAddress = location.hash === '#groups' ? 'sessions' : location.hash.slice(1); // #groups: from before the rename
openTab([...tabs].some(t => t.dataset.tab === fromAddress) ? fromAddress : 'maps');
