// SPDX-License-Identifier: CC0-1.0
import {manualSections} from './help-manual.js';

export function bindHelpManual(page) {
  const search = page.querySelector('#help-search');
  const status = page.querySelector('#help-search-status');
  const contents = page.querySelector('#help-contents');
  const sections = page.querySelector('#help-sections');
  let openBeforeSearch;

  const entries = manualSections.map(({id, title, html}, index) => {
    const section = document.createElement('details');
    section.className = 'drive-card ui-help-section';
    section.id = 'manual-' + id;
    const summary = document.createElement('summary');
    summary.className = 'ui-help-summary';
    summary.textContent = title;
    const body = document.createElement('div');
    body.className = 'ui-panel-content ui-help-copy';
    body.innerHTML = html;
    section.append(summary, body);
    sections.append(section);

    const item = document.createElement('li');
    const link = document.createElement('a');
    item.value = index + 1;
    link.href = '#' + section.id;
    link.textContent = title;
    item.append(link);
    contents.append(item);
    link.addEventListener('click', event => {
      event.preventDefault();
      section.open = true;
      summary.focus({preventScroll: true});
      section.scrollIntoView({block: 'start'});
    });
    return {section, item, text: (title + ' ' + body.textContent).toLowerCase()};
  });

  search.addEventListener('input', () => {
    const terms = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (terms.length && !openBeforeSearch) openBeforeSearch = entries.map(({section}) => section.open);
    let matches = 0;
    entries.forEach(({section, item, text}, index) => {
      const visible = terms.every(term => text.includes(term));
      section.hidden = item.hidden = !visible;
      if (terms.length) section.open = visible;
      else if (openBeforeSearch) section.open = openBeforeSearch[index];
      if (visible) matches++;
    });
    if (!terms.length) openBeforeSearch = undefined;
    status.hidden = !terms.length;
    status.textContent = matches ? `${matches} matching ${matches === 1 ? 'section' : 'sections'}.` : 'No matching sections.';
  });

  function setExpanded(open) {
    for (const {section} of entries) {
      if (!section.hidden) section.open = open;
    }
  }
  page.querySelector('#help-expand').addEventListener('click', () => setExpanded(true));
  page.querySelector('#help-collapse').addEventListener('click', () => setExpanded(false));
}
