// SPDX-License-Identifier: CC0-1.0

const pillSelector = '.ui-labeled-field';
const groupSelector = '.ui-combined-fields, .config-editor-fields';

function ensureSeparator(pill, label) {
  // Older fields may already supply punctuation in their display label.
  if (label.textContent.trimEnd().endsWith(':')) {
    const walker = document.createTreeWalker(label, NodeFilter.SHOW_TEXT);
    let lastText;
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (node.data.trim()) lastText = node;
    }
    lastText.data = lastText.data.replace(/:\s*$/, '');
  }
  if (!label.nextElementSibling?.classList.contains('ui-field-colon')) {
    const separator = document.createElement('span');
    separator.className = 'ui-field-colon';
    separator.setAttribute('aria-hidden', 'true');
    separator.textContent = ':';
    label.after(separator);
  }
}

// Match intrinsic label widths without changing the structure of the controls.
export function bindCombinedFieldAlignment(root) {
  let frame;
  function align() {
    frame = undefined;
    const groups = new Map();
    for (const pill of root.querySelectorAll(pillSelector)) {
      const label = pill.firstElementChild;
      if (!label?.matches('span:not(.ui-select), label') || pill.matches('.ui-centered-select-pill') ||
          !pill.getClientRects().length) continue;

      ensureSeparator(pill, label);
      const group = pill.closest('[data-combined-field-group]') ?? pill.closest(groupSelector) ?? pill.parentElement;
      const peer = group.dataset.combinedFieldPeer;
      const owner = peer ? group.parentElement : group;
      if (!groups.has(owner)) groups.set(owner, new Map());
      const peers = groups.get(owner);
      if (!peers.has(peer)) peers.set(peer, []);
      peers.get(peer).push(label);
    }

    const range = document.createRange();
    const measured = [];
    for (const columns of groups.values()) {
      for (const labels of columns.values()) {
        let width = 0;
        let colonWidth = 0;
        for (const label of labels) {
          range.selectNodeContents(label);
          width = Math.max(width, range.getBoundingClientRect().width);
          range.selectNodeContents(label.nextElementSibling);
          colonWidth = Math.max(colonWidth, range.getBoundingClientRect().width);
        }
        measured.push({labels, width, colonWidth});
      }
    }
    for (const {labels, width, colonWidth} of measured) {
      for (const label of labels) {
        label.style.setProperty('--ui-combined-label-width', `${width}px`);
        label.nextElementSibling.style.setProperty('--ui-combined-colon-width', `${colonWidth}px`);
      }
    }
  }

  function schedule() {
    frame ??= requestAnimationFrame(align);
  }
  function hasPills(node) {
    return node.nodeType === Node.ELEMENT_NODE && (node.matches(pillSelector) || node.querySelector(pillSelector));
  }
  new MutationObserver(records => {
    if (records.some(({type, target, addedNodes, removedNodes}) => {
      if (type === 'attributes') return hasPills(target);
      if (type === 'characterData') return target.parentElement?.closest(`${pillSelector} > :first-child`);
      if (addedNodes.length === 1 && !removedNodes.length && addedNodes[0].classList?.contains('ui-field-colon')) return false;
      return target.closest?.(`${pillSelector} > :first-child`) ||
        target.matches?.(pillSelector) || [...addedNodes, ...removedNodes].some(hasPills);
    })) schedule();
  }).observe(root, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['hidden', 'open']});
  window.addEventListener('resize', schedule);
  void document.fonts.ready.then(schedule);
  schedule();
}
