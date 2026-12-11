// SPDX-License-Identifier: CC0-1.0
export function activityAnchor(invoker) {
  return invoker?.closest('dialog, .drive-card, .browser, .settings-categories, .ui-page');
}

function positionPopup(popup, anchor, minTop = 0) {
  const target = anchor.getBoundingClientRect();
  const {width, height} = popup.getBoundingClientRect();
  const left = Math.max(0, Math.min(target.left + (target.width - width) / 2, innerWidth - width));
  const top = Math.max(minTop, Math.min(target.top + (target.height - height) / 2, innerHeight - height));
  Object.assign(popup.style, {inset: `${top}px auto auto ${left}px`, margin: '0'});
}

export function showPanelActivity(host, anchor, title, message) {
  const popup = document.createElement('div');
  popup.className = 'ui-popup-surface ui-panel-activity';
  popup.popover = 'manual';
  popup.setAttribute('role', 'status');
  const header = document.createElement('header');
  header.className = 'ui-dialog-panel-header ui-dialog-panel-header--inline-actions';
  const heading = document.createElement('h2');
  heading.textContent = title;
  header.append(heading);
  const body = document.createElement('div');
  body.className = 'ui-dialog-panel-menu';
  body.textContent = message;
  popup.append(header, body);
  host.append(popup);
  popup.showPopover();
  const position = () => {
    const target = anchor();
    popup.style.visibility = target?.getClientRects().length ? '' : 'hidden';
    if (target?.getClientRects().length) positionPopup(popup, target);
  };
  position();
  window.addEventListener('resize', position);
  window.addEventListener('scroll', position, true);
  return {
    update: text => {
      body.textContent = text;
      position();
    },
    close: () => {
      window.removeEventListener('resize', position);
      window.removeEventListener('scroll', position, true);
      popup.remove();
    }
  };
}

export class OperationDialog {
  constructor(dialog) {
    this.dialog = dialog;
    this.active = false;
    this.title = dialog.querySelector('#dialog-title');
    this.note = dialog.querySelector('#dialog-note');
    this.fields = dialog.querySelector('#dialog-fields');
    this.accept = dialog.querySelector('#dialog-accept');
    this.error = dialog.querySelector('#dialog-error');
  }

  show({title, note, accept, acceptClass, actionsClass, centered = false, destructive = false, fields = [], actionContent, alternate, choices = [], acceptDisabled = false, focusCancel = false, panelChrome = false, footerActions = false, anchor, minTop, dismissOnly = false, value = () => true}) {
    this.active = true;
    this.dialog.classList.toggle('ui-dialog--error', dismissOnly);
    this.dialog.classList.toggle('ui-dialog--centered-copy', centered);
    this.title.textContent = title;
    this.note.textContent = note ?? "";
    this.note.hidden = !note;
    this.accept.textContent = accept;
    this.accept.classList.toggle('destructive', destructive);
    if (dismissOnly) this.accept.classList.add('ui-action-button');
    if (acceptClass) this.accept.classList.add(acceptClass);
    this.accept.disabled = acceptDisabled;
    this.error.hidden = true;
    this.fields.replaceChildren(...fields);
    const actions = this.accept.parentElement;
    if (actionsClass) actions.classList.add(actionsClass);
    if (actionContent) actions.prepend(actionContent);
    const cancel = this.dialog.querySelector('[value="cancel"]');
    cancel.before(...choices);
    cancel.hidden = dismissOnly;
    if (alternate) {
      this.accept.before(alternate);
      this.accept.after(cancel);
    }
    let header;
    const form = this.title.parentElement;
    if (panelChrome || footerActions) {
      header = document.createElement('header');
      header.className = 'ui-dialog-panel-header ui-dialog-panel-header--inline-actions';
      form.prepend(header);
      header.append(this.title);
      if (footerActions) {
        if (centered) this.note.classList.add('ui-dialog-panel-menu');
        actions.classList.add('ui-panel-footer');
        cancel.classList.add('ui-action-button');
        this.accept.classList.add('ui-action-button');
        cancel.after(...choices, this.accept);
        form.append(actions);
      } else {
        header.append(actions);
        this.accept.after(cancel);
      }
      if (!dismissOnly && !footerActions) {
        this.note.classList.add('ui-panel-footer', 'ui-panel-footer--centered');
        form.append(this.note);
      }
    }
    const position = () => positionPopup(this.dialog, anchor, minTop?.());
    const sizeObserver = anchor && new ResizeObserver(position);
    this.dialog.returnValue = 'cancel';
    return new Promise(resolve => {
      this.dialog.addEventListener('close', () => {
        const selection = this.dialog.returnValue;
        const response = selection === 'accept' || (alternate && selection === alternate.value) ||
          choices.some(choice => selection === choice.value)
          ? value(selection) : null;
        for (const choice of choices) choice.remove();
        if (alternate) {
          alternate.remove();
          this.accept.before(cancel);
        }
        if (header) {
          form.prepend(this.title, this.note);
          form.append(actions);
          this.accept.before(cancel);
          this.note.classList.remove('ui-panel-footer', 'ui-panel-footer--centered');
          header.remove();
        }
        if (footerActions) {
          this.note.classList.remove('ui-dialog-panel-menu');
          actions.classList.remove('ui-panel-footer');
          cancel.classList.remove('ui-action-button');
          this.accept.classList.remove('ui-action-button');
        }
        if (acceptClass) this.accept.classList.remove(acceptClass);
        this.fields.replaceChildren();
        actionContent?.remove();
        if (actionsClass) actions.classList.remove(actionsClass);
        cancel.hidden = false;
        if (dismissOnly) {
          this.dialog.classList.remove('ui-dialog--error');
          this.accept.classList.remove('ui-action-button');
        }
        if (anchor) {
          sizeObserver.disconnect();
          window.removeEventListener('resize', position);
          this.dialog.style.removeProperty('inset');
          this.dialog.style.removeProperty('margin');
        }
        this.active = false;
        resolve(response);
      }, {once: true});
      if (focusCancel) cancel.setAttribute('autofocus', '');
      this.dialog.showModal();
      if (focusCancel) cancel.removeAttribute('autofocus');
      if (anchor) {
        position();
        sizeObserver.observe(this.dialog);
        window.addEventListener('resize', position);
      }
      if (destructive) cancel.focus();
    });
  }
}
