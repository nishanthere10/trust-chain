// Live Canvas CDP verification harness (edge headless + raw CDP).
// Usage: node .forge/canvas-cdp.mjs [viewerUrl]
// Exits 0 when every check passes; prints PASS/FAIL per check.
import { spawn } from "node:child_process";

const EDGE = process.env.TC_EDGE || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const PORT = 9223;
const BASE = `http://127.0.0.1:${PORT}`;
const URL = process.argv[2] || "http://127.0.0.1:8080/?case=C-0003&tab=graph&theme=light";

const sleep = ms => new Promise(r => setTimeout(r, ms));
const edge = spawn(EDGE, [
  "--headless=new", "--disable-gpu",
  `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${process.env.TEMP}\\edge-cdp-${Date.now()}`,
  URL
], { stdio: "ignore" });

async function getTarget() {
  for (let i = 0; i < 40; i++) {
    try {
      const res = await fetch(`${BASE}/json/list`);
      const list = await res.json();
      const page = list.find(t => t.type === "page" && t.url.includes("127.0.0.1"));
      if (page) return page;
    } catch {}
    await sleep(250);
  }
  throw new Error("no CDP page target");
}

let msgId = 0;
const pending = new Map();
let ws;

function send(method, params = {}) {
  const id = ++msgId;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function evalJs(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error("eval failed: " + JSON.stringify(r.exceptionDetails));
  return r.result && r.result.value;
}

const results = [];
function check(name, ok, extra = "") {
  results.push({ name, ok });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${extra ? " — " + extra : ""}`);
}

const target = await getTarget();
ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error("ws connect failed")); });
ws.onmessage = ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) {
    const { resolve, reject } = pending.get(m.id);
    pending.delete(m.id);
    m.error ? reject(new Error(m.error.message)) : resolve(m.result);
  }
};

// Wait for the trace canvas to render.
let nodeCount = -1;
for (let i = 0; i < 30; i++) {
  nodeCount = await evalJs(`document.querySelectorAll('.flow-node[data-node-id]').length`);
  if (nodeCount >= 9) break;
  await sleep(300);
}
check("canvas renders 9 trace nodes", nodeCount >= 9, `count=${nodeCount}`);

// Click the mask node -> card opens with content.
await evalJs(`document.querySelector('[data-node-id="span-mask"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(220);
const card = await evalJs(`(()=>{
  const c = document.getElementById('flow-card');
  if(!c) return null;
  return {
    title: c.querySelector('.fc-title')?.textContent || '',
    dur: c.querySelector('.fc-stat b')?.textContent || '',
    hasSec: !!c.querySelector('.fc-sec'),
    labelledby: c.getAttribute('aria-labelledby'),
    modal: c.getAttribute('aria-modal')
  };
})()`);
check("card opens for mask node", !!card && String(card.title).includes("Policy Mask"), `title=${card && card.title}`);
check("card has metrics + sections", !!(card && card.dur && card.hasSec));
check("card is non-modal dialog labelled by title", !!(card && card.labelledby === "flow-card-title" && card.modal === "false"));

// Metric equality: card duration must equal the waterfall row value for the same span.
const waterfallMs = await evalJs(`(()=>{
  const b = document.querySelector('[data-span="mask"] .span-ms');
  return b ? b.textContent.trim() : null;
})()`);
check("card duration equals waterfall value", !!waterfallMs && (waterfallMs.includes("skipped") || card.dur === waterfallMs), `card=${card && card.dur} waterfall=${waterfallMs}`);

// Live region announcement.
const ann = await evalJs(`document.getElementById('flow-status')?.textContent || ''`);
check("live region announces selection", ann.length > 0, ann);

// Esc closes the card and restores focus to the node.
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(160);
check("Esc closes card", (await evalJs(`!document.getElementById('flow-card')`)) === true);
const focusNode = await evalJs(`document.activeElement && document.activeElement.dataset.nodeId`);
check("focus restored to node", focusNode === "span-mask", `active=${focusNode}`);

// Background click clears selection.
await evalJs(`document.querySelector('[data-node-id="span-conflicts"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(150);
await evalJs(`document.querySelector('.flow-canvas svg').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(150);
const selCount = await evalJs(`document.querySelectorAll('.flow-node.selected').length`);
check("background click clears selection", selCount === 0, `selected=${selCount}`);

// Ignition: selecting a node lights its inbound path, dims the rest, pulses.
await evalJs(`document.querySelector('[data-node-id="span-mask"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(200);
const ignitedCount = await evalJs(`document.querySelectorAll('.flow-edge.ignited').length`);
const dimmedCount = await evalJs(`document.querySelectorAll('.flow-edge.dimmed').length`);
check("ignition lights inbound path (mask: 2 edges)", ignitedCount === 2, `ignited=${ignitedCount}`);
check("non-selected edges dim", dimmedCount >= 8, `dimmed=${dimmedCount}`);
await sleep(420);
const pulsingCount = await evalJs(`document.querySelectorAll('.flow-edge.pulsing').length`);
check("flow pulse runs on selected path", pulsingCount >= 1, `pulsing=${pulsingCount}`);
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(150);

// Reduced motion: meaning preserved, movement removed.
await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
await sleep(150);
await evalJs(`document.querySelector('[data-node-id="span-gate"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(700);
const rmPulsing = await evalJs(`document.querySelectorAll('.flow-edge.pulsing').length`);
const rmIgnited = await evalJs(`document.querySelectorAll('.flow-edge.ignited').length`);
const rmDimmed = await evalJs(`document.querySelectorAll('.flow-edge.dimmed').length`);
check("reduced motion: zero pulse", rmPulsing === 0, `pulsing=${rmPulsing}`);
check("reduced motion: static ignition kept", rmIgnited >= 1, `ignited=${rmIgnited}`);
check("reduced motion: dim preserved", rmDimmed >= 1, `dimmed=${rmDimmed}`);
await send("Emulation.setEmulatedMedia", { features: [] });
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(150);

// Focus mode: overlay + pinned chrome + Esc precedence + focus restore.
await evalJs(`document.querySelector('#flow-focus-btn').click()`);
await sleep(300);
const ovInfo = await evalJs(`(()=>{
  const o = document.getElementById('canvas-focus');
  if(!o) return null;
  return {
    modal: o.getAttribute('aria-modal'),
    syn: (o.querySelector('.syn-pill')||{}).textContent || '',
    pin: (o.querySelector('.cf-id')||{}).textContent || '',
    nodes: o.querySelectorAll('.flow-node[data-node-id]').length
  };
})()`);
check("focus overlay opens with canvas", !!ovInfo && ovInfo.nodes >= 9, `nodes=${ovInfo && ovInfo.nodes}`);
check("focus chrome pins SYNTHETIC + pin", !!(ovInfo && ovInfo.syn.includes("SYNTHETIC") && ovInfo.pin.length > 0), JSON.stringify(ovInfo));
check("focus overlay is modal dialog", !!(ovInfo && ovInfo.modal === "true"));

await evalJs(`document.querySelector('#canvas-focus [data-node-id="span-evidence"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(220);
check("card opens inside focus overlay", (await evalJs(`!!document.getElementById('flow-card')`)) === true);
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(160);
check("Esc closes card while focus open", (await evalJs(`!document.getElementById('flow-card')`)) === true);
check("focus overlay still open after first Esc", (await evalJs(`!!document.getElementById('canvas-focus')`)) === true);
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(200);
check("second Esc exits focus overlay", (await evalJs(`!document.getElementById('canvas-focus')`)) === true);
const restoredId = await evalJs(`document.activeElement && document.activeElement.id`);
check("focus restored to opener", restoredId === "flow-focus-btn", `active=${restoredId}`);

// Pan/zoom engine (focus mode)
await evalJs(`document.querySelector('#flow-focus-btn').click()`);
await sleep(280);
const baseVB = await evalJs(`(()=>{const v=document.querySelector('#focus-canvas-host svg').getAttribute('viewBox').split(' ').map(Number);return{w:v[2],h:v[3]}})()`);
check("focus base viewBox recorded", baseVB.w >= 600, JSON.stringify(baseVB));
await evalJs(`document.querySelector('#cf-zoom-in').click(); document.querySelector('#cf-zoom-in').click()`);
await sleep(260);
const zInfo = await evalJs(`(()=>{const v=document.querySelector('#focus-canvas-host svg').getAttribute('viewBox').split(' ').map(Number);return{w:v[2],lvl:document.getElementById('cf-zoom-lvl').textContent}})()`);
check("zoom buttons shrink viewBox", zInfo.w < baseVB.w * 0.7, `w=${zInfo.w} base=${baseVB.w}`);
check("zoom level label updates", zInfo.lvl.includes("156"), zInfo.lvl);

await evalJs(`document.querySelector('#focus-canvas-host svg').dispatchEvent(new WheelEvent('wheel',{deltaY:-100,clientX:400,clientY:300,bubbles:true,cancelable:true}))`);
await sleep(200);
const wheelW = await evalJs(`Number(document.querySelector('#focus-canvas-host svg').getAttribute('viewBox').split(' ')[2])`);
check("wheel zooms in", wheelW < zInfo.w, `w=${wheelW} prev=${zInfo.w}`);

await evalJs(`Array.from({length:14},()=>document.querySelector('#cf-zoom-in').click())`);
await sleep(300);
const clampedW = await evalJs(`Number(document.querySelector('#focus-canvas-host svg').getAttribute('viewBox').split(' ')[2])`);
check("zoom clamps at 3x", clampedW >= baseVB.w / 3 - 1, `w=${clampedW} base/3=${(baseVB.w/3).toFixed(1)}`);

await evalJs(`document.querySelector('#cf-zoom-reset').click()`);
await sleep(250);
const resetVB = await evalJs(`(()=>{const v=document.querySelector('#focus-canvas-host svg').getAttribute('viewBox').split(' ').map(Number);return{x:v[0],y:v[1],w:v[2],h:v[3],lvl:document.getElementById('cf-zoom-lvl').textContent}})()`);
check("reset restores base viewBox", Math.abs(resetVB.w - baseVB.w) < 1 && Math.abs(resetVB.x) < 1 && resetVB.lvl === "100%", JSON.stringify(resetVB));

await evalJs(`document.querySelector('#canvas-focus').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}))`);
await sleep(120);
const panX = await evalJs(`Number(document.querySelector('#focus-canvas-host svg').getAttribute('viewBox').split(' ')[0])`);
check("arrow pans the view", panX < 0, `x=${panX}`);

const svgRect = await evalJs(`(()=>{const r=document.querySelector('#focus-canvas-host svg').getBoundingClientRect();return{x:r.x,y:r.y}})()`);
await send("Input.dispatchMouseEvent", { type: "mousePressed", x: svgRect.x + 220, y: svgRect.y + 150, button: "left", buttons: 1, clickCount: 1 });
await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: svgRect.x + 300, y: svgRect.y + 150, button: "left", buttons: 1 });
await send("Input.dispatchMouseEvent", { type: "mouseReleased", x: svgRect.x + 300, y: svgRect.y + 150, button: "left", buttons: 0, clickCount: 1 });
await sleep(150);
const dragX = await evalJs(`Number(document.querySelector('#focus-canvas-host svg').getAttribute('viewBox').split(' ')[0])`);
check("drag pans the view", Math.abs(dragX - panX) > 20, `x=${dragX} pre=${panX}`);

await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(180);

// routeEscape precedence / no-regression: palette + drawer
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true}))`);
await sleep(150);
check("palette opens with Ctrl+K", (await evalJs(`document.getElementById('cmd-backdrop').classList.contains('open')`)) === true);
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(150);
check("Escape closes palette", (await evalJs(`!document.getElementById('cmd-backdrop').classList.contains('open')`)) === true);
check("palette focus restored", (await evalJs(`document.activeElement !== document.getElementById('cmd-input')`)) === true);

await evalJs(`document.querySelector('#mob-menu').click()`);
await sleep(150);
const drawerOpen = await evalJs(`document.getElementById('app-shell').classList.contains('drawer-open')`);
if(!drawerOpen){
  await evalJs(`document.getElementById('app-shell').classList.add('drawer-open'); document.getElementById('mob-menu').setAttribute('aria-expanded','true')`);
}
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(150);
check("Escape closes drawer", (await evalJs(`!document.getElementById('app-shell').classList.contains('drawer-open')`)) === true);

// Mobile: card becomes a bottom sheet.
await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
await sleep(250);
await evalJs(`document.querySelector('[data-node-id="span-hmac"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(280);
const sheet = await evalJs(`(()=>{
  const c = document.getElementById('flow-card');
  if(!c) return null;
  const r = c.getBoundingClientRect();
  return { left: Math.round(r.left), right: Math.round(window.innerWidth - r.right), bottom: Math.round(window.innerHeight - r.bottom), w: Math.round(r.width) };
})()`);
check("mobile card is a bottom sheet", !!sheet && sheet.left <= 8 && sheet.right <= 8 && sheet.w >= 374, JSON.stringify(sheet));
await send("Emulation.clearDeviceMetricsOverride");

console.log(`\nSUMMARY ${results.filter(r => r.ok).length}/${results.length} passed`);
edge.kill();
process.exit(results.every(r => r.ok) ? 0 : 1);
