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

  show({title, note, accept, acceptClass, destructive = false, fields = [], actionContent, value = () => true}) {
    this.active = true;
    this.title.textContent = title;
    this.note.textContent = note ?? "";
    this.note.hidden = !note;
    this.accept.textContent = accept;
    this.accept.classList.toggle('destructive', destructive);
    if (acceptClass) this.accept.classList.add(acceptClass);
    this.accept.disabled = false;
    this.error.hidden = true;
    this.fields.replaceChildren(...fields);
    if (actionContent) this.accept.parentElement.prepend(actionContent);
    this.dialog.returnValue = 'cancel';
    return new Promise(resolve => {
      this.dialog.addEventListener('close', () => {
        const response = this.dialog.returnValue === 'accept' ? value() : null;
        if (acceptClass) this.accept.classList.remove(acceptClass);
        this.fields.replaceChildren();
        actionContent?.remove();
        this.active = false;
        resolve(response);
      }, {once: true});
      this.dialog.showModal();
      if (destructive) this.dialog.querySelector('[value="cancel"]').focus();
    });
  }
}
