// SPDX-License-Identifier: GPL-2.0-or-later
// Only the server decides when to restore. The browser displays its deadline.
export function confirmPicture(backend, applied) {
  const {token} = applied.videoConfirmation;
  const dialog = document.createElement('dialog');
  dialog.className = 'ui-dialog--main ui-dialog--panel';
  dialog.setAttribute('aria-labelledby', 'picture-question');
  dialog.style.cssText = 'width:min(560px,94vw);height:fit-content;min-height:0;margin:auto;translate:none;grid-template-rows:auto auto auto;overflow:auto;padding:20px';
  dialog.innerHTML = `<header class="ui-dialog-panel-header">
    <h2 id="picture-question" style="white-space:normal">Can you see the picture on your C64U monitor?</h2>
    </header><p style="margin:16px 0">Checking the remaining time…</p>
    <footer style="display:flex;gap:12px;justify-content:flex-end;flex-wrap:wrap">
    <button type="button" class="ui-action-button">Keep Changes</button>
    <button type="button" class="ui-action-button" autofocus>Revert Changes</button></footer>`;
  const [keep, revert] = dialog.querySelectorAll('button');
  const message = dialog.querySelector('p');
  document.body.append(dialog);
  dialog.showModal();
  return new Promise((resolve, reject) => {
    let timer, busy = false, finished = false;
    async function check(action) {
      if (busy || finished) return;
      clearTimeout(timer);
      busy = action !== 'status';
      if (busy) keep.disabled = revert.disabled = true;
      try {
        const reply = await backend.request('video-confirm', {token, action});
        if (finished || (busy && action === 'status')) return;
        if (reply.state === 'pending') {
          const seconds = Math.ceil(reply.remainingMs / 1000);
          message.textContent = seconds ? `Previous settings return automatically in ${seconds} seconds.` : 'Restoring previous settings…';
          keep.disabled = !seconds;
          timer = setTimeout(() => check('status'), Math.min(1000, reply.remainingMs + 30));
          return;
        }
        if (reply.state === 'failed') {
          message.textContent = 'Manager could not confirm the previous picture. Check the C64U connection, then choose Revert Changes again.';
          keep.disabled = true;
          revert.disabled = busy = false;
          return;
        }
        finished = true;
        dialog.close();
        dialog.remove();
        resolve(reply.state === 'kept' ? applied : {...reply.result, videoReverted:true});
      } catch (error) {
        if (finished || (busy && action === 'status')) return;
        finished = true;
        dialog.close();
        dialog.remove();
        reject(error);
      }
    }
    keep.onclick = () => check('keep');
    revert.onclick = () => check('revert');
    dialog.oncancel = event => { event.preventDefault(); check('revert'); };
    check('status');
  });
}
