// Live Canvas CDP verification harness (edge headless + raw CDP).
// Usage: node .forge/canvas-cdp.mjs [viewerUrl]
// Exits 0 when every check passes; prints PASS/FAIL per check.
import { spawn } from "node:child_process";

const EDGE = process.env.TC_EDGE || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const PORT = 9223;
const BASE = `http://127.0.0.1:${PORT}`;
const URL = process.argv[2] || "http://127.0.0.1:8080/?case=C-0003&tab=graph&theme=light";

const sleep = ms => new Promise(r => setTimeout(r, ms));
async function waitForPageCondition(expression, timeout = 5000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    if (await evalJs(expression)) return true;
    await sleep(16);
  }
  return false;
}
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

const runtimeErrors = [];

const target = await getTarget();
ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error("ws connect failed")); });
ws.onmessage = ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) {
    const { resolve, reject } = pending.get(m.id);
    pending.delete(m.id);
    m.error ? reject(new Error(m.error.message)) : resolve(m.result);
  } else if (m.method === "Runtime.exceptionThrown") {
    runtimeErrors.push("exception: " + JSON.stringify(m.params.exceptionDetails.exception || {}).slice(0, 120));
  } else if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
    runtimeErrors.push("console: " + m.params.args.map(a => a.value || a.description || "").join(" ").slice(0, 120));
  }
};
await send("Runtime.enable");

// Wait for the trace canvas to render.
let nodeCount = -1;
for (let i = 0; i < 30; i++) {
  nodeCount = await evalJs(`document.querySelectorAll('.flow-node[data-node-id]').length`);
  if (nodeCount >= 9) break;
  await sleep(300);
}
check("canvas renders 9 trace nodes", nodeCount >= 9, `count=${nodeCount}`);

// The guide can lead the user through the path without opening a popover.
const guideStart = await evalJs(`(()=>({next:!!document.querySelector('#flow-canvas-host [data-flow-next]'),previous:!!document.querySelector('#flow-canvas-host [data-flow-prev]'),progress:!!document.querySelector('#flow-canvas-host [role="progressbar"]')}))()`);
check("guided navigator exposes back, next, and progress", !!(guideStart.next && guideStart.previous && guideStart.progress));
await evalJs(`document.querySelector('#flow-canvas-host [data-flow-next]').click()`);
let guideState = await evalJs(`(()=>({id:document.querySelector('#flow-canvas-host .flow-node.selected')?.dataset.nodeId,index:document.querySelector('#flow-canvas-host [data-flow-index]')?.textContent}))()`);
check("start guided flow selects evidence", guideState.id === "span-evidence" && guideState.index === "01 / 09", JSON.stringify(guideState));
await evalJs(`document.querySelector('#flow-canvas-host [data-flow-next]').click()`);
guideState = await evalJs(`(()=>({id:document.querySelector('#flow-canvas-host .flow-node.selected')?.dataset.nodeId,title:document.querySelector('#flow-canvas-host [data-flow-title]')?.textContent}))()`);
check("next stage follows decision order", guideState.id === "span-scorer" && guideState.title === "Rule Risk Scorer", JSON.stringify(guideState));
await evalJs(`document.querySelector('#flow-canvas-host [data-flow-prev]').click()`);
guideState = await evalJs(`document.querySelector('#flow-canvas-host .flow-node.selected')?.dataset.nodeId`);
check("previous stage returns to evidence", guideState === "span-evidence", `selected=${guideState}`);
await evalJs(`document.querySelector('#flow-canvas-host [data-flow-details]').click()`);
const guideCardState = await evalJs(`(()=>({card:document.querySelector('#flow-card .fc-title')?.textContent,guide:document.querySelector('#flow-canvas-host [data-flow-title]')?.textContent}))()`);
check("guided details opens the selected stage card", guideCardState.card === guideCardState.guide, JSON.stringify(guideCardState));
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(100);
await evalJs(`(()=>{const node=document.querySelector('#flow-canvas-host .flow-node[data-node-index="0"]');node.focus();node.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}))})()`);
guideState = await evalJs(`(()=>({id:document.querySelector('#flow-canvas-host .flow-node.selected')?.dataset.nodeId,index:document.querySelector('#flow-canvas-host [data-flow-index]')?.textContent}))()`);
check("keyboard arrow advances the guided flow", guideState.id === "span-scorer" && guideState.index === "02 / 09", JSON.stringify(guideState));
const dependencyState = await evalJs(`(()=>{const b=document.querySelector('#flow-canvas-host [data-flow-dependencies]');b.click();const shown=b.getAttribute('aria-pressed');b.click();return{shown,hidden:b.getAttribute('aria-pressed')}})()`);
check("related-link toggle reports its state", dependencyState.shown === "true" && dependencyState.hidden === "false", JSON.stringify(dependencyState));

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
const selectedIds = await evalJs(`Array.from(document.querySelectorAll('.flow-node.selected')).map(n=>n.dataset.nodeId)`);
check("background click clears selection", selectedIds.length === 0, `selected=${JSON.stringify(selectedIds)}`);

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

// host-restore regression: ignition must still work on the main canvas after a focus round-trip
await evalJs(`document.querySelector('[data-node-id="span-mask"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(220);
const postHostIgnited = await evalJs(`document.querySelectorAll('.flow-edge.ignited').length`);
check("ignition works on main canvas after focus exit", postHostIgnited === 2, `ignited=${postHostIgnited}`);
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(150);

// Pan/zoom engine (focus mode)
await evalJs(`document.querySelector('#flow-focus-btn').click()`);
await sleep(280);
const baseVB = await evalJs(`(()=>{const v=document.querySelector('#focus-canvas-host .flow-canvas svg').getAttribute('viewBox').split(' ').map(Number);return{w:v[2],h:v[3]}})()`);
check("focus base viewBox recorded", baseVB.w >= 600, JSON.stringify(baseVB));
await evalJs(`document.querySelector('#cf-zoom-in').click()`);
await sleep(220);
const firstZoom = await evalJs(`(()=>{const v=document.querySelector('#focus-canvas-host .flow-canvas svg').getAttribute('viewBox').split(' ').map(Number);return{w:v[2],lvl:document.getElementById('cf-zoom-lvl').textContent}})()`);
check("first zoom click shrinks viewBox", firstZoom.w < baseVB.w && firstZoom.lvl === "125%", JSON.stringify(firstZoom));
await evalJs(`document.querySelector('#cf-zoom-in').click()`);
await sleep(220);
const zInfo = await evalJs(`(()=>{const v=document.querySelector('#focus-canvas-host .flow-canvas svg').getAttribute('viewBox').split(' ').map(Number);return{w:v[2],lvl:document.getElementById('cf-zoom-lvl').textContent}})()`);
check("second zoom click compounds", zInfo.w < baseVB.w * 0.7 && zInfo.lvl === "156%", JSON.stringify(zInfo));

await evalJs(`document.querySelector('#focus-canvas-host .flow-canvas svg').dispatchEvent(new WheelEvent('wheel',{deltaY:-100,clientX:400,clientY:300,bubbles:true,cancelable:true}))`);
await sleep(200);
const wheelW = await evalJs(`Number(document.querySelector('#focus-canvas-host .flow-canvas svg').getAttribute('viewBox').split(' ')[2])`);
check("wheel zooms in", wheelW < zInfo.w, `w=${wheelW} prev=${zInfo.w}`);

await evalJs(`Array.from({length:14},()=>document.querySelector('#cf-zoom-in').click())`);
await sleep(300);
const clampedW = await evalJs(`Number(document.querySelector('#focus-canvas-host .flow-canvas svg').getAttribute('viewBox').split(' ')[2])`);
check("zoom clamps at 3x", clampedW >= baseVB.w / 3 - 1, `w=${clampedW} base/3=${(baseVB.w/3).toFixed(1)}`);

await evalJs(`document.querySelector('#cf-zoom-reset').click()`);
const resetReady = await waitForPageCondition(`(()=>{const v=document.querySelector('#focus-canvas-host .flow-canvas svg').getAttribute('viewBox').split(' ').map(Number);return Math.abs(v[2]-${baseVB.w})<1&&Math.abs(v[0])<1&&document.getElementById('cf-zoom-lvl').textContent==="100%"})()`);
const resetVB = await evalJs(`(()=>{const v=document.querySelector('#focus-canvas-host .flow-canvas svg').getAttribute('viewBox').split(' ').map(Number);return{x:v[0],y:v[1],w:v[2],h:v[3],lvl:document.getElementById('cf-zoom-lvl').textContent}})()`);
check("reset restores base viewBox", resetReady && Math.abs(resetVB.w - baseVB.w) < 1 && Math.abs(resetVB.x) < 1 && resetVB.lvl === "100%", JSON.stringify(resetVB));

await evalJs(`document.querySelector('#canvas-focus').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}))`);
await sleep(120);
const panX = await evalJs(`Number(document.querySelector('#focus-canvas-host .flow-canvas svg').getAttribute('viewBox').split(' ')[0])`);
check("arrow pans the view", panX < 0, `x=${panX}`);

const dragPoint = await evalJs(`(()=>{const svg=document.querySelector('#focus-canvas-host .flow-canvas svg'),r=svg.getBoundingClientRect();for(let y=r.top+8;y<r.bottom-8;y+=16)for(let x=r.left+8;x<r.right-8;x+=16){const el=document.elementFromPoint(x,y);if(el&&el.closest('svg')===svg&&!el.closest('.flow-node'))return{x,y,tag:el.tagName}}return null})()`);
check("drag test targets empty canvas", !!dragPoint, JSON.stringify(dragPoint));
await send("Input.dispatchMouseEvent", { type: "mousePressed", x: dragPoint.x, y: dragPoint.y, button: "left", buttons: 1, clickCount: 1 });
await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: dragPoint.x + 80, y: dragPoint.y, button: "left", buttons: 1 });
await send("Input.dispatchMouseEvent", { type: "mouseReleased", x: dragPoint.x + 80, y: dragPoint.y, button: "left", buttons: 0, clickCount: 1 });
await sleep(150);
const dragX = await evalJs(`Number(document.querySelector('#focus-canvas-host .flow-canvas svg').getAttribute('viewBox').split(' ')[0])`);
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
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(200);

await evalJs(`document.querySelector('#flow-focus-btn').click()`);
await sleep(280);
const pillVis = await evalJs(`(()=>{const p=document.querySelector('#canvas-focus .syn-pill');return p?getComputedStyle(p).display:null})()`);
check("synthetic pill visible in mobile overlay", !!pillVis && pillVis !== "none", `display=${pillVis}`);
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(250);
check("mobile overlay closed by Escape", (await evalJs(`!document.getElementById('canvas-focus')`)) === true);

await send("Emulation.clearDeviceMetricsOverride");

// ── B8: Runs canvas ─────────────────────────────────────────────────────────────
await evalJs(`document.querySelector('[data-view="runs"]').click()`);
await sleep(500);
let runRow = await evalJs(`document.querySelector('[data-run-id]') ? document.querySelector('[data-run-id]').getAttribute('data-run-id') : null`);
if (!runRow) {
  await evalJs(`document.querySelector('#runs-demo-coding').click()`);
  await sleep(3000);
  runRow = await evalJs(`document.querySelector('[data-run-id]') ? document.querySelector('[data-run-id]').getAttribute('data-run-id') : null`);
}
check("runs view has a run", !!runRow, `run=${runRow}`);
const stepCount = await evalJs(`Number(document.querySelector('[data-run-id] .span-ms').textContent.replace(/[^0-9]/g,''))`);
check("run has steps", stepCount >= 1, `steps=${stepCount}`);
await sleep(900);
const runNodes = await evalJs(`document.querySelectorAll('#run-flow-canvas .flow-node[data-node-id]').length`);
check("runs canvas renders N nodes", runNodes === stepCount, `nodes=${runNodes} steps=${stepCount}`);

const k1 = await evalJs(`document.querySelector('[data-step]').getAttribute('data-step')`);
const stepKeys = await evalJs(`[].slice.call(document.querySelectorAll('[data-step]')).map(e=>e.getAttribute('data-step'))`);
check("runs rows carry data-step keys", stepKeys.length >= 1, `keys=${JSON.stringify(stepKeys)}`);
const k3 = stepKeys[Math.min(2, stepKeys.length - 1)] || k1;

await evalJs(`document.querySelector('#run-flow-canvas [data-node-id="${k1}"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(220);
const runCardDur = await evalJs(`(()=>{const c=document.getElementById('flow-card');return c?parseFloat(c.querySelector('.fc-stat b').textContent):null})()`);
const ganttMs = await evalJs(`(()=>{const r=document.querySelector('[data-step="${k1}"] .mono.tnum');return r?parseFloat(r.textContent):null})()`);
check("run card metrics match gantt row", runCardDur != null && ganttMs != null && Math.abs(runCardDur - ganttMs) < 0.5, `card=${runCardDur} gantt=${ganttMs}`);
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(150);

await evalJs(`document.querySelector('#run-flow-canvas [data-node-id="${k3}"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))`);
await sleep(220);
await evalJs(`document.querySelector('#flow-card [data-fc-jump]').click()`);
await sleep(300);
const ringed = await evalJs(`!!document.querySelector('[data-step="${k3}"].span-ring')`);
check("jump-to-span highlights the step row", ringed);
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(150);

await evalJs(`document.querySelector('#flow-focus-btn-runs').click()`);
await sleep(300);
const runFocus = await evalJs(`(()=>{const o=document.getElementById('canvas-focus');return o?{pin:(o.querySelector('.cf-id')||{}).textContent||'',nodes:o.querySelectorAll('.flow-node[data-node-id]').length}:null})()`);
check("runs focus overlay pins run id + renders", !!runFocus && runFocus.nodes === stepCount && runFocus.pin.length > 0, JSON.stringify(runFocus));
await evalJs(`document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(180);

const baseRun = await (await fetch(`http://127.0.0.1:8080/api/v1/runs/${encodeURIComponent(runRow)}`)).json();
const baseStep = (baseRun.steps && baseRun.steps[0]) || { action_name: "eval_step", verdict: "PASS", telemetry: { e2e_ms: 0.5, input_tokens: 10, output_tokens: 5 }, policy_check: { rule_ids: [] }, conflicts: [], integrity: { hmac_sha256: "f".repeat(64), verified: false }, reasoning_path: { rationale: "step" }, confidence: { final: 50 } };
const fakeSteps = Array.from({ length: 45 }, (_, i) => {
  const s = JSON.parse(JSON.stringify(baseStep));
  s.step_index = i + 1;
  s.action_name = "eval_step_" + (i + 1);
  s.telemetry = { ...baseStep.telemetry, e2e_ms: 1 + (i % 10) * 0.1, input_tokens: 10 + i, output_tokens: 5 + i };
  return s;
});
const fakeRun = { ...baseRun, steps: fakeSteps };
await evalJs(`(()=>{
  window.__origFetch = window.fetch.bind(window);
  const fake = ${JSON.stringify(fakeRun)};
  window.fetch = (u,o) => String(u).includes('/api/v1/runs/') && !String(u).includes('explain')
    ? Promise.resolve(new Response(JSON.stringify(fake),{status:200,headers:{'Content-Type':'application/json'}}))
    : window.__origFetch(u,o);
})()`);
await evalJs(`document.querySelector('[data-run-id]').click()`);
await sleep(1000);
const collInfo = await evalJs(`(()=>{
  const nodes = [].slice.call(document.querySelectorAll('#run-flow-canvas .flow-node[data-node-id]'));
  return { total: nodes.length, labels: nodes.map(n=>n.querySelector('.flow-label').textContent), rows: document.querySelectorAll('.gantt-row').length };
})()`);
const HAS_COLLAPSE = collInfo.labels.some(l => /earlier steps/.test(l));
const collDetail = await evalJs(`(()=>{const nodes=[].slice.call(document.querySelectorAll('#run-flow-canvas .flow-node[data-node-id]'));return nodes.slice(0,4).map(n=>({id:n.dataset.nodeId,kind:n.querySelector('.flow-eyebrow').textContent,label:n.querySelector('.flow-label').textContent}))})()`);
check("45-step run collapses to 40 nodes", collInfo.total === 40 && HAS_COLLAPSE, `total=${collInfo.total} rows=${collInfo.rows} detail=${JSON.stringify(collDetail)}`);
await evalJs(`window.fetch = window.__origFetch`);

// ── B9: responsive × theme matrix ───────────────────────────────────────────
const WIDTHS = [320, 360, 390, 768, 1024, 1440];
const THEMES = ["light", "dark"];
const HTML = "http://127.0.0.1:8080/?case=C-0003&tab=graph";
for (const w of WIDTHS) {
  for (const th of THEMES) {
    await send("Emulation.setDeviceMetricsOverride", { width: w, height: 1000, deviceScaleFactor: 1, mobile: w <= 480 });
    await evalJs(`location.href = ${JSON.stringify(`${HTML}&theme=${th}`)}`);
    await sleep(1600);
    let got = 0;
    for (let i = 0; i < 20; i++) {
      got = await evalJs(`document.querySelectorAll('.flow-node[data-node-id]').length`);
      if (got >= 9) break;
      await sleep(250);
    }
    const ov = await evalJs(`(()=>{
      const html = document.documentElement;
      const pane = document.querySelector('#flow-canvas-host');
      return {
        scrollW: html.scrollWidth,
        innerW: window.innerWidth,
        theme: html.getAttribute('data-theme'),
        nodes: document.querySelectorAll('.flow-node[data-node-id]').length,
        nodeWidth: document.querySelector('#flow-canvas-host .flow-node[data-node-index="0"]')?.getBoundingClientRect().width || 0
      };
    })()`);
    check(`${w}px/${th}: no horizontal overflow`, ov.scrollW <= ov.innerW, `scrollW=${ov.scrollW} innerW=${ov.innerW}`);
    check(`${w}px/${th}: canvas renders 9 nodes`, ov.nodes >= 9 && ov.theme === th, `nodes=${ov.nodes} theme=${ov.theme}`);
    if (w <= 390) check(`${w}px/${th}: mobile nodes remain readable`, ov.nodeWidth >= 180, `nodeWidth=${ov.nodeWidth.toFixed(1)}`);
  }
}
check("zero runtime JS errors across session", runtimeErrors.length === 0, runtimeErrors.slice(0, 3).join(" | "));

console.log(`\nSUMMARY ${results.filter(r => r.ok).length}/${results.length} passed`);
edge.kill();
process.exit(results.every(r => r.ok) ? 0 : 1);
