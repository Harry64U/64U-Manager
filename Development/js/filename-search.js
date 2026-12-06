// SPDX-License-Identifier: CC0-1.0
import {FileManager} from './model.js';

export function createFilenameSearch(backend, update) {
  const results = new FileManager(backend, entry => JSON.stringify([...entry.searchPath, entry.name]));
  let scan;

  async function walk(location, report, signal) {
    if (backend.searchFolders) return backend.searchFolders(location, report, signal);
    const pending = [location.path];
    while (pending.length) {
      signal.throwIfAborted();
      const path = pending.pop();
      const entries = await backend.list({...location, path});
      signal.throwIfAborted();
      report(path, entries.filter(entry => !entry.directory));
      for (const entry of entries) {
        if (entry.directory) pending.push([...path, entry.name]);
      }
      // A simulator walk can otherwise run entirely in the microtask queue.
      await new Promise(resolve => setTimeout(resolve, 0));
    }
  }

  async function start(current) {
    try {
      await walk(current.location, (path, entries) => {
        if (scan !== current || current.controller.signal.aborted) return;
        for (const entry of entries) current.entries.push({...entry, searchPath: path});
        current.folders++;
        update('progress');
      }, current.controller.signal);
    } catch (error) {
      if (scan !== current || current.controller.signal.aborted) return;
      current.error = error.message;
    }
    if (scan !== current || current.controller.signal.aborted) return;
    current.running = false;
    results.entries = current.entries;
    update('complete');
  }

  function stop() {
    if (!scan) return;
    clearTimeout(scan.timer);
    scan.controller.abort();
  }

  return {
    results,
    get scan() { return scan; },
    filter(location, query, type, immediate = false) {
      if (!query.trim()) {
        this.clear();
        return;
      }
      results.filter(query, type);
      if (scan?.location === location && !immediate) {
        if (scan.timer) this.schedule(scan);
        return;
      }
      stop();
      results.entries = [];
      results.selectAll(false);
      scan = {location, controller: new AbortController(), entries: [], folders: 0, running: true};
      if (immediate) void start(scan);
      else this.schedule(scan);
    },
    schedule(current) {
      clearTimeout(current.timer);
      current.timer = setTimeout(() => {
        current.timer = null;
        void start(current);
      }, 350);
    },
    cancel() {
      if (!scan?.running) return;
      stop();
      scan.running = false;
      scan.cancelled = true;
      scan.timer = null;
      results.entries = scan.entries;
      update('complete');
    },
    clear() {
      stop();
      scan = undefined;
      results.entries = [];
      results.selectAll(false);
    }
  };
}
