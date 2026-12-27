// SPDX-License-Identifier: CC0-1.0
// Use only paired bytes delivered by the existing validated paddle stream.
export function bindCurveAnalyzer(panel, saveDownload) {
  const root = panel.querySelector('.curve');
  root.innerHTML = `
    <div class="curve-row ui-button-group">
      <select aria-label="Controller port"><option>Port 1</option><option>Port 2</option></select>
      <select aria-label="Paddle channels">
        <option>X circuit · Y reference</option><option>Y circuit · X reference</option>
      </select>
      <span class="raw"></span>
      <button type="button">Set CCW</button><button type="button">Set CW</button>
    </div>
    <div class="curve-row ui-button-group">
      <input maxlength="48" placeholder="Resistors / circuit (optional)" aria-label="Trace label">
      <select aria-label="Sweep direction"><option>Clockwise</option><option>Counterclockwise</option></select>
      <button type="button">Start</button><button type="button">Stop</button>
      <button type="button" title="Clear the preview or unsaved sweep. Recording continues.">Clear Plot</button><button type="button">Save</button>
    </div>
    <div class="curve-row ui-button-group">
      <p class="guide"></p>
      <button type="button">Export PNG</button><button type="button">Export CSV</button>
    </div>
    <div class="curve-plot"><canvas aria-label="Circuit reading versus calibrated shaft rotation"></canvas></div>
    <div class="curve-traces"></div>`;
  const [tester, analyzer] = panel.querySelectorAll('.paddle-workspace > .ui-button-group button');
  const [port, mapping, direction] = root.querySelectorAll('select');
  const label = root.querySelector('input');
  const [ccw, cw, start, stop, clear, save, png, csv] = root.querySelectorAll('button');
  const raw = root.querySelector('.raw');
  const guide = root.querySelector('.guide');
  const legend = root.querySelector('.curve-traces');
  const canvas = root.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const saved = [];
  let low, high, latest, current, recording = false, serial = 0;

  const preview = {color: '#59d9ff', points: []};
  const calibrated = () => low != null && high != null && low !== high;

  function switchView(show) {
    root.hidden = !show;
    panel.querySelector('.test-ports').hidden = show;
    tester.setAttribute('aria-pressed', String(!show));
    analyzer.setAttribute('aria-pressed', String(show));
    panel.querySelector('[data-test=reset]').hidden = show;
    refresh();
  }
  tester.onclick = () => switchView(false);
  analyzer.onclick = () => switchView(true);

  function refresh() {
    ccw.textContent = 'Set CCW · ' + (low ?? '—');
    cw.textContent = 'Set CW · ' + (high ?? '—');
    tester.disabled = recording;
    port.disabled = mapping.disabled = direction.disabled = label.disabled = !!current;
    ccw.disabled = cw.disabled = !!current || !latest;
    start.disabled = !!current || !latest || !calibrated();
    stop.disabled = !recording;
    clear.disabled = !current && !latest;
    save.disabled = recording || !current?.points.length;
    png.disabled = csv.disabled = recording || !(saved.length || current?.points.length);
    guide.textContent = recording ? 'Recording · Sweep slowly, then select Stop.'
      : current ? 'Save until reload or Clear Plot. Export before leaving.'
      : !latest ? 'Start Test below to receive paddle readings.'
      : !calibrated() && saved.length ? 'Set distinct endpoints to preview against saved sweeps.'
      : !calibrated() ? 'Raw preview · Set CCW and CW at opposite stops.'
      : 'Live preview · Select Start to record a sweep.';
  }
  port.onchange = mapping.onchange = () => {
    low = high = undefined;
    disconnect();
    drawGraph();
  };
  function setEndpoint(clockwise) {
    if (clockwise) high = latest.ref;
    else low = latest.ref;
    preview.points.length = 0;
    drawGraph();
    refresh();
  }
  ccw.onclick = () => setEndpoint(false);
  cw.onclick = () => setEndpoint(true);
  function emptySweep() {
    return {
      points: [], min: Infinity, max: -Infinity, left: Infinity, right: -Infinity,
      midDistance: Infinity, started: performance.now()
    };
  }
  start.onclick = () => {
    const id = ++serial;
    current = {
      id, name: label.value.trim(), port: port.selectedIndex + 1,
      circuit: mapping.selectedIndex ? 'Y' : 'X', direction: direction.value,
      low, high, color: `hsl(${(154 + (id - 1) * 137.5) % 360} 85% 70%)`,
      ...emptySweep()
    };
    preview.points.length = 0;
    recording = true;
    redraw();
    refresh();
  };
  function finish() {
    recording = false;
    if (!current?.points.length) current = undefined;
    redraw();
    refresh();
  }
  stop.onclick = finish;
  clear.onclick = () => {
    preview.points.length = 0;
    current = recording ? {...current, ...emptySweep()} : undefined;
    redraw();
    refresh();
  };
  save.onclick = () => { saved.push(current); current = undefined; finish(); };

  function title(t) {
    return `#${t.id} ${t.name} · P${t.port} POT ${t.circuit} · ${t.direction} · Ref ${t.low} → ${t.high}`;
  }
  function stats(t) {
    if (!t.points.length) return 'Waiting for samples';
    const span = t.right - t.left;
    const range = t.max - t.min;
    const sensitivity = span > 0 ? (range / span).toFixed(2) : '—';
    return `${t.points.length} samples · Min ${t.min} · Max ${t.max} · Mid ${t.mid ?? '—'} · Range ${range}/255 · Travel ${span.toFixed(1)}% · Sensitivity ${sensitivity} counts/%`;
  }
  function traces() {
    return current ? [...saved, current] : saved;
  }

  // Draw in logical pixels so resizing the graph never stretches the labels.
  let drawPoint;
  function plot(g, width, height, fontSize) {
    const rawAxis = g === ctx && !calibrated() && !saved.length;
    const bottom = height - 46;
    const right = width - 28;
    const xAt = percent => 66 + percent * (right - 66) / 100;
    const yAt = value => bottom - value * (bottom - 26) / 255;
    function dot(t, p) {
      g.fillStyle = t.color;
      g.fillRect(xAt(p.rotation) - 2, yAt(p.value) - 2, 4, 4);
    }
    g.fillStyle = '#080810';
    g.fillRect(0, 0, width, height);
    g.font = fontSize + 'px sans-serif';
    g.fillStyle = '#ddd';
    g.textAlign = 'center';
    g.fillText('Circuit · raw POT', 100, 19);
    g.fillText(rawAxis ? 'Reference · raw POT' : 'Shaft rotation · CCW to CW (%)', width / 2, height - 5);
    g.strokeStyle = '#454559';
    for (let i = 0; i <= 4; i++) {
      const x = xAt(i * 25), y = yAt(i * 255 / 4);
      g.fillText(rawAxis ? i * 255 / 4 : i * 25, x, bottom + 20);
      g.fillText((i * 255 / 4).toString(), 32, y + 5);
      g.beginPath();
      g.moveTo(x, 26); g.lineTo(x, bottom);
      g.moveTo(66, y); g.lineTo(right, y);
      g.stroke();
    }
    g.strokeStyle = '#eee';
    g.setLineDash([9, 7]);
    g.beginPath();
    g.moveTo(66, bottom); g.lineTo(right, 26);
    g.stroke();
    g.setLineDash([]);
    for (const t of traces()) {
      for (const p of t.points) dot(t, p);
    }
    if (g === ctx) {
      for (const p of preview.points) dot(preview, p);
    }
    return dot;
  }
  function drawGraph() {
    if (!canvas.clientWidth || !canvas.clientHeight) return;
    const scale = window.devicePixelRatio;
    canvas.width = Math.round(canvas.clientWidth * scale);
    canvas.height = Math.round(canvas.clientHeight * scale);
    ctx.scale(scale, scale);
    drawPoint = plot(ctx, canvas.width / scale, canvas.height / scale, 16);
  }
  new ResizeObserver(drawGraph).observe(canvas);

  function redraw() {
    drawGraph();
    legend.replaceChildren();
    for (const t of traces()) {
      const row = document.createElement('div');
      row.className = "curve-row ui-button-group";
      row.style.borderColor = t.color;
      const name = document.createElement('strong');
      name.textContent = title(t);
      const summary = document.createElement('span');
      summary.textContent = stats(t);
      row.append(name, summary);
      if (t !== current) {
        const remove = document.createElement('button');
        remove.type = 'button';
        remove.textContent = 'Remove #' + t.id;
        remove.disabled = recording;
        remove.onclick = () => { saved.splice(saved.indexOf(t), 1); finish(); };
        row.append(remove);
      }
      legend.append(row);
    }
  }

  function sample(data, time) {
    const i = port.selectedIndex * 2;
    const x = data[i], y = data[i + 1];
    const [value, ref] = mapping.selectedIndex ? [y, x] : [x, y];
    const first = !latest;
    latest = {ref};
    raw.textContent = `X ${x} · Y ${y}`;
    if (first) refresh();
    if (!recording) {
      // A stopped capture stays frozen. Never overlay raw units on calibrated sweeps.
      if (root.hidden || current || (!calibrated() && saved.length)) return;
      const percent = calibrated() ? 100 * (ref - low) / (high - low) : 100 * ref / 255;
      const point = {value, rotation: Math.max(0, Math.min(100, percent))};
      preview.points.push(point);
      if (preview.points.length > 512) {
        preview.points.splice(0, 64);
        drawGraph();
      } else {
        drawPoint?.(preview, point);
      }
      return;
    }
    const t = current;
    // Keep endpoint overshoot in the CSV while displaying it at the graph edge.
    const percent = 100 * (ref - t.low) / (t.high - t.low);
    const rotation = Math.max(0, Math.min(100, percent));
    const p = {ms: time - t.started, x, y, value, percent, rotation};
    t.points.push(p);
    t.min = Math.min(t.min, value);
    t.max = Math.max(t.max, value);
    t.left = Math.min(t.left, rotation);
    t.right = Math.max(t.right, rotation);
    const distance = Math.abs(rotation - 50);
    if (distance <= 1 && distance < t.midDistance) {
      t.midDistance = distance;
      t.mid = value;
    }
    drawPoint?.(t, p);
    legend.lastElementChild.querySelector('span').textContent = stats(t);
  }
  function disconnect() {
    if (preview.points.length) {
      preview.points.length = 0;
      drawGraph();
    }
    latest = undefined;
    raw.textContent = 'X — · Y —';
    if (recording) finish();
    else refresh();
  }

  function download(blob, ext) {
    saveDownload(blob, "64U-Paddle-Curves." + ext);
  }
  png.onclick = () => {
    const output = document.createElement('canvas');
    output.width = 1200;
    output.height = 400 + traces().length * 64;
    const g = output.getContext('2d');
    g.fillStyle = '#080810';
    g.fillRect(0, 0, output.width, output.height);
    plot(g, 1200, 400, 20);
    g.textAlign = "left";
    g.font = '20px sans-serif';
    traces().forEach((t, i) => {
      g.fillStyle = t.color;
      g.fillText(title(t), 24, 425 + i * 64, 1150);
      g.fillText(stats(t), 24, 450 + i * 64, 1150);
    });
    output.toBlob(blob => {
      if (blob) download(blob, 'png');
      else guide.textContent = 'PNG export failed. Try fewer overlays.';
    });
  };
  csv.onclick = () => {
    const rows = ['trace,label,port,circuit,direction,ref_ccw,ref_cw,elapsed_ms,pot_x,pot_y,rotation_pct,circuit_raw'];
    for (const t of traces()) {
      const safe = t.name.replace(/^[=+@-]/, "'$&").replaceAll('"', '""');
      const prefix = [t.id, '"' + safe + '"', t.port, t.circuit, t.direction, t.low, t.high];
      for (const p of t.points) {
        rows.push([...prefix, p.ms.toFixed(2), p.x, p.y, p.percent.toFixed(4), p.value].join(','));
      }
    }
    download(new Blob([rows.join('\r\n')], {type: 'text/csv;charset=utf-8'}), 'csv');
  };
  redraw();
  disconnect();
  return {sample, disconnect};
}
