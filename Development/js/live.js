// SPDX-License-Identifier: CC0-1.0
const headers = {'X-C64UE-Request': '1'};

export class LiveFilesystem {
  constructor(status) {
    this.status = status;
  }

  result(payload, reportConnection = true) {
    if (reportConnection && typeof payload.connected === 'boolean') {
      this.status(payload.connected, Boolean(payload.error), payload.deviceAddress);
    }
    if (payload.error) throw new Error(payload.error);
    return payload.value;
  }

  async request(command, args = {}, progress, signal) {
    // A printer API failure does not establish that the C64U is offline.
    const reportConnection = !command.startsWith('printer-') && command !== 'system-info';
    let response;
    try {
      response = await fetch('api/' + command, {
        method: 'POST', headers: {...headers, 'Content-Type': 'application/json'}, body: JSON.stringify(args), signal
      });
    } catch {
      signal?.throwIfAborted();
      if (reportConnection) this.status(false, true);
      throw new Error('The local 64U Manager backend could not be reached.');
    }
    const type = response.headers.get('Content-Type');
    if (type === 'application/json') return this.result(await response.json(), reportConnection);
    if (type !== 'application/x-ndjson') {
      if (command === 'search-tree' && response.status === 404) {
        throw new Error('Restart the local 64U Manager backend to use recursive search.');
      }
      if (reportConnection) this.status(false, true);
      if (!reportConnection && response.status === 404) {
        throw new Error('The running backend does not support Printer Manager. Restart the development server and refresh.');
      }
      throw new Error('The local backend returned an unexpected response.');
    }
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let pending = '';
    let complete = false;
    try {
      for (;;) {
        const {done, value} = await reader.read();
        if (done) break;
        pending += value;
        let boundary;
        while ((boundary = pending.indexOf('\n')) !== -1) {
          const item = JSON.parse(pending.slice(0, boundary));
          pending = pending.slice(boundary + 1);
          if (item.progress) progress?.(...item.progress);
          else {
            complete = true;
            return this.result(item, reportConnection);
          }
        }
      }
      throw new Error('The backend did not confirm completion. Refresh before retrying.');
    } finally {
      if (!complete && !signal?.aborted && reportConnection) this.status(false, true);
      await reader.cancel().catch(() => {});
    }
  }

  systemInfo() { return this.request('system-info'); }
  volumes() { return this.request('volumes'); }
  list(location) { return this.request('list', {location}); }
  searchFolders(location, report, signal) { return this.request('search-tree', {location}, report, signal); }
  disk(action, location, name, options = {}) { return this.request(action, {location, name, ...options}); }
  runner(action, location, name) { return this.request(action, {location, name}); }
  mkdir(location, name) { return this.request('mkdir', {location, name}); }
  rename(location, old, name, replacement) { return this.request('rename', {location, old, name, replacement}); }
  duplicate(location, names, progress) { return this.request('duplicate', {location, names}, progress); }
  remove(location, names, progress) { return this.request('remove', {location, names}, progress); }
  transfer(location, names, destination, move, progress, replacements) {
    return this.request('transfer', {location, names, destination, move, replacements}, progress);
  }

  async upload(location, files, progress, replacements = {}) {
    for (const [index, file] of files.entries()) {
      const query = new URLSearchParams({metadata: JSON.stringify({location, name: file.name, replacement: replacements[file.name]})});
      try {
        await this.binary('upload?' + query, file, progress);
      } catch (error) {
        if (!index) throw error;
        throw new Error(`Uploaded ${index} of ${files.length} files before stopping. ${error.message}`);
      }
      progress(index + 1, files.length, 'items');
    }
  }

  download(location, names, progress, {downloadId, signal} = {}) {
    return this.binary('download', JSON.stringify({location, names, downloadId}), progress, signal);
  }

  cancelDownload(downloadId) { return this.request('download-cancel', {downloadId}); }

  binary(command, body, progress, signal) {
    return new Promise((resolve, reject) => {
      const request = new XMLHttpRequest();
      const upload = command.startsWith('upload?');
      request.open('POST', 'api/' + command);
      request.setRequestHeader('X-C64UE-Request', '1');
      if (!upload) request.setRequestHeader('Content-Type', 'application/json');
      request.responseType = 'blob';
      const movement = upload ? request.upload : request;
      movement.onprogress = event => {
        if (signal?.aborted) return;
        if (event.lengthComputable && event.total) {
          progress?.(event.loaded, event.total, upload ? 'bytes to backend' : 'bytes');
        }
      };
      if (upload) request.upload.onload = () => progress?.(null);
      request.onerror = () => {
        if (signal?.aborted) {
          reject(signal.reason);
          return;
        }
        this.status(false, true);
        reject(new Error(upload ? 'The upload outcome could not be confirmed. Refresh before retrying.' :
          'The local 64U Manager backend could not be reached.'));
      };
      request.onload = async () => {
        try {
          signal?.throwIfAborted();
          const header = request.getResponseHeader('Content-Disposition');
          if (request.status === 200 && header) {
            this.status(true);
            resolve({name: decodeURIComponent(header.split("''")[1]), data: request.response});
          } else if (request.response?.type === 'application/json') {
            resolve(this.result(JSON.parse(await request.response.text())));
          } else {
            this.status(false, true);
            reject(new Error('The local backend returned an unexpected response.'));
          }
        } catch (error) {
          reject(error);
        }
      };
      request.send(body);
    });
  }
}
