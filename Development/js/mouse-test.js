// SPDX-License-Identifier: CC0-1.0
const shell = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="185 71.5 534 930" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Two-button mouse" class="mouse64-wired" data-left="0" data-right="0">
  <defs>
    <clipPath id="mouse64-viewport"><rect x="185" y="161" width="534" height="751"/></clipPath>
    <linearGradient id="mouse64-press" x2="0" y2="1">
      <stop stop-color="#17120e" stop-opacity=".67"/>
      <stop offset=".054" stop-color="#17120e" stop-opacity=".38"/>
      <stop offset=".071" stop-color="var(--mouse64-light)" stop-opacity=".82"/>
      <stop offset=".12" stop-color="var(--mouse64-light)" stop-opacity=".68"/>
      <stop offset=".86" stop-color="var(--mouse64-light)" stop-opacity=".57"/>
      <stop offset=".89" stop-color="var(--mouse64-light)" stop-opacity=".8"/>
      <stop offset="1" stop-color="var(--mouse64-light)" stop-opacity=".4"/>
    </linearGradient>
    <path id="mouse64-cap" d="M14 1 H91 Q104 1 104 16 L105 178 Q105 193 93 193 H11 Q0 193 0 180 L1 15 Q1 1 14 1Z"/>
    <image id="mouse64-sprite" href="icons/mouse-sprite.png" width="1536" height="1024"/>
    <clipPath id="mouse64-buttons">
      <use href="#mouse64-cap" x="317.5" y="214"/>
      <use href="#mouse64-cap" x="483" y="214"/>
    </clipPath>
    <filter id="mouse64-housing" color-interpolation-filters="sRGB" x="185" y="161" width="534" height="751" filterUnits="userSpaceOnUse">
      <feColorMatrix type="matrix" values=".299 .587 .114 0 0
                                           .299 .587 .114 0 0
                                           .299 .587 .114 0 0
                                           0 0 0 1 0"/>
      <!-- Level the flat plastic midtones while retaining the darker facets and rim highlights. -->
      <feComponentTransfer result="shading">
        ${['R', 'G', 'B'].map(channel => `<feFunc${channel} type="table"
          tableValues="0 .0556 .1111 .1667 .2222 .2778 .3333 .3889 .4444 .5 .5556 .6111 .6667 .7222 .7778 .86 .86 .9444 1"/>`).join('')}
      </feComponentTransfer>
      <feFlood flood-color="var(--housing-base)"/>
      <!-- Normalize the leveled midtones to the shared case color after SVG filter rounding. -->
      <feComposite in2="shading" operator="arithmetic" k1="1.17"/>
    </filter>
  </defs>
  <g clip-path="url(#mouse64-viewport)">
    <use href="#mouse64-sprite" filter="url(#mouse64-housing)"/>
    <use href="#mouse64-sprite" clip-path="url(#mouse64-buttons)"/>
    <use href="#mouse64-cap" x="317.5" y="214" class="mouse64-lamp mouse64-left"/>
    <use href="#mouse64-cap" x="483" y="214" class="mouse64-lamp mouse64-right"/>
  </g>
</svg>`;

// Subtract modular counters before applying scale. Y increases toward the top.
export function mouseDelta(data, last, digital) {
  const axis = i => ((data[i] - last[i] + ((data[i+2] - last[i+2]) << 8)) << 16) >> 16;
  const scale = digital ? 1 : .5;
  return [axis(0)*scale, axis(1)*scale, (data[5]-last[5]) & 255, digital ? 0 : (data[6]-last[6]) & 255];
}

export function createMouseDisplay(panel) {
  const find = selector => panel.querySelector(selector);
  find('.mouse-art').innerHTML = shell;
  const art = find('.mouse-art svg');
  const [left, right, horizontal, vertical] = panel.querySelectorAll('.mouse-values b');
  const [connection, port, mode] = panel.querySelectorAll('select');
  const digital = () => mode.value === 'joystick';
  const canvas = find('canvas');
  const ctx = canvas.getContext('2d');
  let x, y, totals, previous, frame;
  const trail = [];

  function paint() {
    cancelAnimationFrame(frame);
    const now = performance.now();
    const {width:w, height:h} = canvas;
    // Leave room for the entire arrow at the bottom and right edges.
    const px = n => 2 + n*Math.max(0,w-28);
    const py = n => 2 + n*Math.max(0,h-32);
    ctx.clearRect(0, 0, w, h);
    while (trail.length && now - trail[0].time >= 1100) trail.shift();
    ctx.lineCap = 'round';
    ctx.lineWidth = 4;
    ctx.strokeStyle = '#61cfff';
    for (const segment of trail) {
      ctx.globalAlpha = 1 - (now - segment.time)/1100;
      ctx.beginPath();
      ctx.moveTo(px(segment.x), py(segment.y));
      ctx.lineTo(px(segment.toX), py(segment.toY));
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    ctx.save();
    ctx.translate(px(x), py(y));
    ctx.lineWidth = 2;
    ctx.strokeStyle = '#091422';
    ctx.fillStyle = '#ffdf85';
    const pointer = new Path2D('M0 0L4 24L10 18L16 28L21 25L15 15L24 14Z');
    ctx.stroke(pointer);
    ctx.fill(pointer);
    ctx.restore();
    if (trail.length) frame = requestAnimationFrame(paint);
  }
  new ResizeObserver(() => {
    canvas.width = canvas.clientWidth;
    canvas.height = canvas.clientHeight;
    paint();
  }).observe(canvas);

  function clearTrail() {
    trail.length = 0;
    paint();
  }
  function center() {
    x = y = .5;
    paint();
  }
  find('[data-test=center]').onclick = center;
  find('[data-test=trail]').onclick = clearTrail;
  function render(bits) {
    left.textContent = totals[2];
    right.textContent = digital() ? 'N/A' : totals[3];
    horizontal.textContent = totals[0];
    vertical.textContent = totals[1];
    art.dataset.left = bits & 16 ? '1' : '0';
    art.dataset.right = !digital() && (bits & 1) ? '1' : '0';
    art.classList.toggle('tested-left', totals[2] > 0);
    art.classList.toggle('tested-right', totals[3] > 0);
  }
  function clear(reset) {
    if (reset) {
      totals = [0,0,0,0];
      center();
      clearTrail();
    }
    render(0);
  }
  function configure(active) {
    const usb = connection.value === 'usb';
    if (usb) {
      port.value = '1';
      mode.value = '1351';
    }
    connection.disabled = active;
    port.disabled = mode.disabled = active || usb;
  }
  for (const select of [connection, port, mode]) {
    select.onchange = () => {
      configure(false);
      clear(true);
    };
  }
  configure(false);
  clear(true);
  return {
    clear,
    begin() {
      previous = Array(7).fill(0);
      configure(true);
    },
    end() {
      configure(false);
      clear(false);
    },
    options: () => ({connection: connection.value, port: Number(port.value), mode: mode.value}),
    hint: () => digital() ? 'Joystick mode · Right button unavailable. Release controls before stopping.'
      : 'Green means held. Blue means tested. Release controls before stopping.',
    update(data) {
      const delta = mouseDelta(data, previous, digital());
      previous = data;
      totals = totals.map((n,i) => n + delta[i]);
      render(data[4]);
      if (!delta[0] && !delta[1]) return;
      const clamp = n => Math.max(.005, Math.min(.995, n));
      const toX = clamp(x + delta[0]*2 / Math.max(1,canvas.width));
      const toY = clamp(y - delta[1]*2 / Math.max(1,canvas.height));
      trail.push({x,y,toX,toY,time:performance.now()});
      x = toX;
      y = toY;
      paint();
    }
  };
}
