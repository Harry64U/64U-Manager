// SPDX-License-Identifier: CC0-1.0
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

  show({title, note, accept, acceptClass, actionsClass, destructive = false, fields = [], actionContent, alternate, choices = [], acceptDisabled = false, value = () => true}) {
    this.active = true;
    this.title.textContent = title;
    this.note.textContent = note ?? "";
    this.note.hidden = !note;
    this.accept.textContent = accept;
    this.accept.classList.toggle('destructive', destructive);
    if (acceptClass) this.accept.classList.add(acceptClass);
    this.accept.disabled = acceptDisabled;
    this.error.hidden = true;
    this.fields.replaceChildren(...fields);
    const actions = this.accept.parentElement;
    if (actionsClass) actions.classList.add(actionsClass);
    if (actionContent) actions.prepend(actionContent);
    const cancel = this.dialog.querySelector('[value="cancel"]');
    cancel.before(...choices);
    if (alternate) {
      this.accept.before(alternate);
      this.accept.after(cancel);
    }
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
        if (acceptClass) this.accept.classList.remove(acceptClass);
        this.fields.replaceChildren();
        actionContent?.remove();
        if (actionsClass) actions.classList.remove(actionsClass);
        this.active = false;
        resolve(response);
      }, {once: true});
      this.dialog.showModal();
      if (destructive) cancel.focus();
    });
  }
}
