// SPDX-License-Identifier: CC0-1.0
export function renderBreadcrumb(host, segments, openParent) {
  host.classList.add('ui-directory-path');
  const label = document.createElement('strong');
  label.textContent = 'Path:';
  const trail = document.createElement('span');
  trail.className = 'ui-directory-trail';

  segments.forEach((name, index) => {
    if (index) {
      const slash = document.createElement('span');
      slash.className = 'ui-directory-separator';
      slash.textContent = '/';
      slash.setAttribute('aria-hidden', 'true');
      trail.append(slash);
    }
    const current = index === segments.length - 1;
    const crumb = document.createElement(!current && openParent ? 'button' : 'span');
    crumb.textContent = name;
    if (current) crumb.setAttribute('aria-current', 'location');
    else if (openParent) {
      crumb.type = 'button';
      crumb.addEventListener('click', () => openParent(index));
    }
    trail.append(crumb);
  });

  host.title = segments.join(' / ');
  host.replaceChildren(label, trail);
  trail.scrollLeft = trail.scrollWidth;
}
