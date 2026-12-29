/* Original example: this asset receives only a pre-authorized per-role bundle. */
'use strict';
const payload = JSON.parse(document.getElementById('authorized-catalog').textContent);
const input = document.getElementById('search');
const results = document.getElementById('results');
const suggestions = document.getElementById('suggestions');
const groups = document.getElementById('groups');
const count = document.getElementById('count');
// This check narrows the already-authorized exact URL map; it grants no role.
const entries = payload.entries.filter(item => payload.destinations[item.id] === item.href);
function render() {
  const query = input.value.toLowerCase().trim();
  const hits = entries.filter(item => [item.name, item.description, item.group].join(' ').toLowerCase().includes(query));
  const score = item => item.name.toLowerCase() === query ? 3 : item.name.toLowerCase().startsWith(query) ? 2 : 1;
  hits.sort((a, b) => score(b) - score(a) || a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  results.replaceChildren(); suggestions.replaceChildren();
  for (const item of hits) {
    const li = document.createElement('li');
    const link = document.createElement('a'); link.href = item.href;
    link.rel = 'noopener noreferrer'; link.textContent = item.name;
    const description = document.createElement('p'); description.textContent = item.description;
    const state = document.createElement('small'); state.textContent = `${item.state} · synthetic`;
    li.append(link, description, state); results.append(li);
  }
  for (const item of hits.slice(0, 3)) {
    const li = document.createElement('li'); li.textContent = item.name; suggestions.append(li);
  }
  const totals = {};
  for (const item of entries) totals[item.group] = (totals[item.group] || 0) + 1;
  groups.textContent = Object.entries(totals).sort().map(([group, total]) => `${group}: ${total}`).join(' · ');
  count.textContent = `${hits.length} results`;
}
input.addEventListener('input', render);
render();
