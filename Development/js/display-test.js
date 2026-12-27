// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem, technicalDetails} from './user-messages.js';
const names = ['Standard C64 Colors','Neutral Grayscale','Precision Crosshatch','Checkerboard',
  'Brightness and Contrast','Pure Black','Pure White','Pure Red','Pure Green','Pure Blue','Scrolling Grid — Left to Right','18% Neutral Gray Card',
  'Scrolling Grid — Right to Left','Scrolling Grid — Top to Bottom','Scrolling Grid — Bottom to Top'];
const order = [0,2,3,4,1,5,6,7,8,9,11,10,12,13,14];
const scrolling = n => n===10 || n>=12;
const guides = [
  'Top row · CTRL 1–8     Bottom row · C= 1–8',
  'Compare all 16 neutral steps from 0 to 255 in increments of 17.',
  'Check that each line stays straight and that spacing is uniform across the screen.',
  'Compare adjacent black and white blocks for distortion or changes in brightness.',
  'Separate near-black patches above and near-white patches below without clipping.',
  ...Array(5).fill('Inspect the whole screen for uneven lighting, tint and stuck pixels.'),
  'Follow the vertical lines moving from left to right.',
  'Adjust color balance until the gray appears neutral, without any visible color tint.',
  'Follow the vertical lines moving from right to left.',
  'Follow the horizontal lines moving from top to bottom.',
  'Follow the horizontal lines moving from bottom to top.',
];
const gray = values => values.map(v=>'rgb('+[v,v,v].join(',')+')');
const neutral = gray(Array.from({length:16},(_,i)=>i*17));
const levels = gray([0,4,8,12,16,20,24,32,223,231,235,239,243,247,251,255]);
const primaries = ['#000','#fff','#f00','#0ff','#f0f','#0f0','#00f','#ff0','#767676'];
function calibration(n) {
  if (n===1) return neutral;
  if (n===4) return levels;
  if ((n>=5 && n<=9) || n===11) return primaries;
  return null;
}
const fallback = ['000000','ffffff','883932','67b6bd','8b3f96','55a049','40318d','bfce72',
  '8b5429','574200','b86962','505050','787878','94e089','7869c4','9f9f9f'].map(hex=>'#'+hex);

function previewColors(rgb) {
  return Array.from({length:16},(_,i)=>'rgb('+rgb.slice(i*3,i*3+3).join(',')+')');
}

export function bindDisplayTest(page,backend,dialog,deviceAddress = () => undefined) {
  const panel = page.querySelector('#test-display-tests');
  const find = selector => panel.querySelector(selector);
  const monitor = find('.display-monitor');
  const screen = find('.display-preview');
  const canvas = find('canvas'), ctx = canvas.getContext('2d');
  const start = find('[data-test=start]'), stop = find('[data-test=stop]');
  const status = find('[role=status]'), options = find('select');
  let system, labelRow, native = fallback;
  let address, measured, paletteVerified, modeRequest = 0;
  const cacheKey = () => '64u.display-preview.'+address;
  function useProfile(profile) {
    system = profile?.system;
    native = profile?.palette?.length===48 ? previewColors(profile.palette) : fallback;
    labelRow = profile?.labelRow?.length===40 ? profile.labelRow : null;
  }
  function selectDevice(next) {
    if (next===address) return;
    address = next;
    measured = null;
    if (address) {
      try { measured = JSON.parse(localStorage.getItem(cacheKey())); } catch {}
    }
    useProfile(measured);
  }
  async function idlePreview() {
    if (token) return;
    const request = ++modeRequest;
    selectDevice(deviceAddress());
    preview();
    // System Mode is read-only here. Match the sampler's raster length,
    // including 60 Hz PAL and 50 Hz NTSC variants.
    try {
      const mode = (await backend.request('video-status'))?.current;
      if (request!==modeRequest || token || page.hidden || panel.hidden) return;
      selectDevice(deviceAddress());
      const timing = {'PAL':'PAL','NTSC-50':'PAL','NTSC-50/L':'PAL',
        'NTSC':'NTSC','PAL-60':'NTSC','PAL-60/L':'NTSC'}[mode];
      if (timing) system = timing;
      preview();
    } catch { /* Keep the last measured preview when status is unavailable. */ }
  }
  let frames, token, stopping, timer;
  // Keep existing hardware frame IDs independent of menu order.
  order.forEach(id => options.add(new Option(names[id],String(id))));
  const selected = () => Number(options.value);
  let animation, motionStart = 0;
  // Redraw the geometry patterns on a device-pixel canvas. Stretching
  // the 320 x 200 native bitmap to the preview box would distort its pitch.
  function squares(n) {
    const scale = window.devicePixelRatio || 1;
    // Snap each edge separately, matching the browser's device-pixel box.
    const rect = canvas.getBoundingClientRect();
    const width = Math.round((rect.right-canvas.clientLeft)*scale) - Math.round((rect.left+canvas.clientLeft)*scale);
    const height = Math.round((rect.bottom-canvas.clientTop)*scale) - Math.round((rect.top+canvas.clientTop)*scale);
    if (width<=0 || height<=0) return;
    canvas.width = width;
    canvas.height = height;
    const [cols,rows] = system==='NTSC' ? [11,9] : [10,6];
    const side = Math.floor(Math.min((width-1)/cols,(height-1)/rows));
    if (scrolling(n)) {
      if (side<1) return;
      cancelAnimationFrame(animation);
      const [pitch,fps] = system==='NTSC' ? [28,60] : [31,50];
      const left = Math.floor(((width-1)%side)/2);
      const top = Math.floor(((height-1)%side)/2);
      const startTime = motionStart;
      let previous = -1;
      canvas.style.borderColor = native[0];
      function scroll(now) {
        if (panel.hidden || page.hidden || selected()!==n) return;
        const direction = n===12 || n===14 ? -1 : 1;
        const cells = Math.max(0,now-startTime)*fps/(2000*pitch);
        const offset = (side+Math.round(direction*(cells%1)*side))%side;
        if (previous!==offset) {
          ctx.fillStyle = native[0];
          ctx.fillRect(0,0,width,height);
          ctx.fillStyle = native[1];
          const x0 = (left+(n<13 ? offset : 0))%side;
          const y0 = (top+(n>=13 ? offset : 0))%side;
          for (let x=x0;x<width;x+=side) ctx.fillRect(x,0,1,height);
          for (let y=y0;y<height;y+=side) ctx.fillRect(0,y,width,1);
          previous = offset;
        }
        animation = requestAnimationFrame(scroll);
      }
      scroll(startTime);
      return;
    }
    const left = Math.floor((width-cols*side)/2);
    const top = Math.floor((height-rows*side)/2);
    canvas.style.borderColor = '#000';
    ctx.fillStyle = '#000';
    ctx.fillRect(0,0,width,height);
    ctx.fillStyle = '#fff';
    if (n===2) {
      for (let i=0;i<=cols;i++) ctx.fillRect(left+i*side,top,1,rows*side+1);
      for (let i=0;i<=rows;i++) ctx.fillRect(left,top+i*side,cols*side+1,1);
    } else {
      for (let y=0;y<rows;y++) for (let x=0;x<cols;x++) {
        const corner = (x===0 || x===cols-1) && (y===0 || y===rows-1);
        if ((x+y)%2===0 || corner) ctx.fillRect(left+x*side,top+y*side,side,side);
      }
    }
  }
  new ResizeObserver(()=>{
    const n = selected();
    if (n===2 || n===3 || scrolling(n)) squares(n);
  }).observe(canvas);
  function preview() {
    cancelAnimationFrame(animation);
    const n = selected();
    find('.test-note').textContent = guides[n] ?? 'Inspect the full screen for uneven brightness, tint or stuck pixels. Change colors manually.';
    canvas.setAttribute('aria-label',names[n]+' preview');
    screen.style.removeProperty('--vic-border');
    screen.classList.remove('full-bleed');
    if (!frames) return;
    if (n===2 || n===3 || scrolling(n)) return squares(n);
    if (canvas.width!==320 || canvas.height!==200) {
      canvas.width = 320;
      canvas.height = 200;
    }
    const palette = calibration(n) ?? native;
    const base = n*9001;
    const border = palette[frames[base]];
    if (n===0 || (n>=5 && n<=9) || n===11) {
      // Continue the palette color under the transparent border to the molded opening.
      screen.style.setProperty('--vic-border', border);
      screen.classList.add('full-bleed');
      canvas.style.borderColor = 'transparent';
    } else {
      canvas.style.borderColor = border;
    }
    for (let i=0;i<1000;i++) {
      const colors = n===0 && labelRow && i>=920 && i<960 ? labelRow[i-920] : frames[base+1+i];
      const x = i%40*8, y = Math.floor(i/40)*8;
      ctx.fillStyle = palette[colors&15];
      ctx.fillRect(x,y,8,8);
      ctx.fillStyle = palette[colors>>4];
      for (let r=0;r<8;r++) {
        const bits = frames[base+1001+i*8+r];
        for (let b=0;b<8;b++) if (bits & (128>>b)) ctx.fillRect(x+b,y+r,1,1);
      }
    }
  }
  new IntersectionObserver(entries=>{
    if (!entries[0].isIntersecting) return;
    if (!token) void idlePreview();
    else if (scrolling(selected())) preview();
  }).observe(canvas);
  function control() {
    if (!token) return;
    void backend.request('display-control',{token,stop:stopping,pattern:selected()}).catch(()=>{
      if (token) {
        monitor.classList.remove('is-active');
        status.textContent = 'Connection interrupted · Check BASIC';
      }
    });
  }
  function change() {
    motionStart = performance.now();
    preview();
    if (token && !stopping) {
      status.textContent = 'Switching pattern…';
      control();
    }
  }
  options.onchange = change;
  for (const button of panel.querySelectorAll('[data-step]')) button.onclick = () => {
    options.selectedIndex = (options.selectedIndex+Number(button.dataset.step)+order.length)%order.length;
    change();
  };
  function finish() {
    if (!token || stopping) return;
    stopping = true;
    monitor.classList.remove('is-active');
    stop.disabled = true;
    status.textContent = 'Restoring BASIC…';
    control();
  }
  stop.onclick = finish;
  start.onclick = async () => {
    if (token || dialog.active || !frames) return;
    const ok = await dialog.show({actionsClass:'ui-button-group',title:'Display Tests',accept:'Start Test',focusCancel:true,
      note:'Save your work and leave BASIC at READY. The test temporarily changes the screen colors and needs free memory. Check Technical Details first. Release all keys. Avoid remote input, settings changes, RESTORE and reset. A lost connection may leave test data behind.',
      fields:[technicalDetails('Save work and leave standard BASIC at READY. Reserve free RAM $0C00–$0FE7, $2000–$3F3F, $4C00–$4FE7, $6000–$7F3F, $8000–$868F and $9000–$90FF. Calibration patterns temporarily change the hardware palette. Restoration is verified by readback. Do not change settings during testing. Release all keys and avoid RESTORE, reset and remote input. Lost contact can leave temporary data in RAM.')]});
    if (!ok || document.hidden || page.hidden || panel.hidden || token) return;
    ++modeRequest;
    paletteVerified = false;
    panel.observation={started:new Date().toISOString(),count:0,configuration:names[selected()]};
    token = crypto.randomUUID();
    stopping = false;
    start.disabled = true;
    stop.disabled = false;
    status.textContent = 'Preparing display…';
    timer = setInterval(control,850);
    try {
      await backend.request('display-test',{token,confirmed:true,pattern:selected()}, n=>{
        if (stopping) return;
        if (n?.system) {
          selectDevice(deviceAddress());
          paletteVerified = n.palette?.length===48;
          measured = {system:n.system, palette:n.palette ?? measured?.palette,
            labelRow:n.palette ? n.labelRow : measured?.labelRow};
          useProfile(measured);
          motionStart = performance.now();
          if (address) {
            try { localStorage.setItem(cacheKey(),JSON.stringify(measured)); } catch {}
          }
          preview();
        } else if (n?.unavailable===selected()) {
          status.textContent = 'Pattern unavailable · Enable the Command Interface before starting · Output unchanged';
        } else if (n===selected()) {
          panel.observation.count++;
          panel.observation.lastPattern=names[n];
          panel.observation.profile=measured;
          monitor.classList.add('is-active');
          const detail = calibration(n) ? 'Palette verified' : paletteVerified ? 'Active palette' : 'Approximate preview';
          status.textContent = 'C64U · '+system+' · '+names[n]+' · '+detail;
        }
      });
      Object.assign(panel.observation,{finished:true,restoration:panel.observation.count?true:undefined,
        recoveryScope:'Display test recovery and the return to BASIC were confirmed.'});
      status.textContent = 'Stopped · BASIC and display restored';
    } catch (error) {
      panel.observation.error=error.message;
      presentProblem(status, error.message, 'display');
    } finally {
      monitor.classList.remove('is-active');
      clearInterval(timer);
      token = null;
      stop.disabled = true;
      start.disabled = false;
    }
  };
  preview();
  fetch('display-patterns.bin').then(response=>response.arrayBuffer()).then(data=>{
    if (data.byteLength !== 15*9001) throw new Error();
    frames = new Uint8Array(data);
    preview();
    start.disabled = false;
  }).catch(()=>{ status.textContent = 'Manager could not load the test pictures. Check the installation and reopen Display Tests.'; });
  return finish;
}
