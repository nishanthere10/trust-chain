import { spawn, spawnSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { createServer } from "node:net";
import { fileURLToPath } from "node:url";
import { DebugTraceClient } from "../trustchain/packages/sdk-ts/dist/index.js";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const API = "http://127.0.0.1:8091";
async function freePort() {
  const probe = createServer();
  await new Promise((resolveListen, rejectListen) => probe.once("error", rejectListen).listen(0, "127.0.0.1", resolveListen));
  const port = probe.address().port;
  await new Promise(resolveClose => probe.close(resolveClose));
  return port;
}
const CDP_PORT = await freePort();
const CDP = `http://127.0.0.1:${CDP_PORT}`;
const EDGE = process.env.TC_EDGE || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const PYTHON = resolve(ROOT, "trustchain/server/.venv/Scripts/python.exe");
const sleep = ms => new Promise(resolveSleep => setTimeout(resolveSleep, ms));
const results = [];
const errors = [];
const networkDebug = [];
const unexpectedHttpErrors = [];
const requestAuth = new Map();
const providerRequests = [];
const artifactTag = new Date().toISOString().replace(/[:.]/g, "-");
let ws;
let edge;
let server;

function check(name, ok, detail = "") {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${detail}` : ""}`);
}

async function waitFor(fn, timeout = 12000) {
  const until = Date.now() + timeout;
  while (Date.now() < until) {
    try {
      const value = await fn();
      if (value) return value;
    } catch {}
    await sleep(150);
  }
  throw new Error("Timed out waiting for browser/server state");
}

let commandId = 0;
const pending = new Map();
function send(method, params = {}) {
  const id = ++commandId;
  return new Promise((resolveSend, rejectSend) => {
    pending.set(id, { resolve: resolveSend, reject: rejectSend });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const response = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (response.exceptionDetails) throw new Error(JSON.stringify(response.exceptionDetails));
  return response.result?.value;
}

async function keyPress(key, code, windowsVirtualKeyCode, modifiers = 0) {
  const params = { key, code, windowsVirtualKeyCode, modifiers };
  await send("Input.dispatchKeyEvent", { type: "keyDown", ...params });
  await send("Input.dispatchKeyEvent", { type: "keyUp", ...params });
}

async function auditVisibleTextContrast(selector, label) {
  const result = await evaluate(`(() => {
    const root = document.querySelector(${JSON.stringify(selector)} + '.active');
    if (!root) return { failures: [{ text: 'active surface missing' }], unsupported: [], minimum: 0, count: 0 };
    const parse = value => {
      const channels = value.match(/[\\d.]+/g)?.map(Number) ?? [];
      if (channels.length < 3) return null;
      const modernSrgb = value.startsWith('color(srgb');
      return [channels[0] * (modernSrgb ? 255 : 1), channels[1] * (modernSrgb ? 255 : 1), channels[2] * (modernSrgb ? 255 : 1), channels[3] ?? 1];
    };
    const over = (front, back) => {
      const alpha = front[3];
      const outAlpha = alpha + back[3] * (1 - alpha);
      return outAlpha ? [0, 1, 2].map(index => (front[index] * alpha + back[index] * back[3] * (1 - alpha)) / outAlpha).concat(outAlpha) : [0, 0, 0, 0];
    };
    const luminance = color => {
      const linear = color.slice(0, 3).map(channel => {
        const value = channel / 255;
        return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
    };
    const failures = [];
    const unsupported = [];
    let minimum = Infinity;
    let count = 0;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const text = node.nodeValue.trim();
      const element = node.parentElement;
      if (!text || !element || !element.getClientRects().length) continue;
      let hidden = false;
      let opacity = 1;
      const ancestors = [];
      for (let current = element; current; current = current.parentElement) {
        const style = getComputedStyle(current);
        if (style.display === 'none' || style.visibility === 'hidden' || style.visibility === 'collapse' || current.hasAttribute('hidden')) hidden = true;
        if (current.closest('details:not([open])') && !current.closest('summary')) hidden = true;
        if (current.matches(':disabled') || current.closest(':disabled')) hidden = true;
        opacity *= Number(style.opacity);
        ancestors.push([current, style]);
      }
      if (hidden || opacity < 0.01) continue;
      const svgText = element.namespaceURI === 'http://www.w3.org/2000/svg';
      const imageLayers = ancestors.filter(([current, style]) => current.namespaceURI !== 'http://www.w3.org/2000/svg' && style.backgroundImage !== 'none');
      const unsupportedImages = imageLayers.filter(([, style]) => !style.backgroundImage.startsWith('radial-gradient('));
      if (unsupportedImages.length) {
        unsupported.push({ text: text.slice(0, 80), backgroundImages: unsupportedImages.map(([current, style]) => current.tagName.toLowerCase() + (current.id ? '#' + current.id : '') + '.' + style.backgroundImage) });
        continue;
      }
      let backgrounds = [[255, 255, 255, 1]];
      const ordered = ancestors.slice().reverse();
      for (const [current, style] of ordered) {
        if (current.namespaceURI !== 'http://www.w3.org/2000/svg') {
          const layer = parse(style.backgroundColor);
          if (layer) backgrounds = backgrounds.map(background => over(layer, background));
        }
        if (current.namespaceURI !== 'http://www.w3.org/2000/svg' && style.backgroundImage !== 'none') {
          const stops = (style.backgroundImage.match(/color\\(srgb[^)]+\\)|rgba?\\([^)]*\\)/g) ?? []).map(parse).filter(Boolean);
          if (!stops.length) {
            unsupported.push({ text: text.slice(0, 80), reason: 'unparsed radial gradient' });
            backgrounds = [];
            break;
          }
          backgrounds = backgrounds.flatMap(background => [background, ...stops.map(stop => over(stop, background))]);
        }
      }
      if (!backgrounds.length) continue;
      const svgNode = svgText ? element.closest('.flow-node') : null;
      const svgFill = svgText ? getComputedStyle(element).fill : null;
      const svgSurface = svgNode?.querySelector('.flow-node-shell');
      const surfaceFill = svgSurface ? parse(getComputedStyle(svgSurface).fill) : null;
      if (surfaceFill) backgrounds = backgrounds.map(background => over(surfaceFill, background));
      const foreground = parse(svgText ? svgFill : getComputedStyle(element).color);
      if (!foreground) {
        unsupported.push({ text: text.slice(0, 80), reason: 'unparsed text color' });
        continue;
      }
      foreground[3] *= opacity;
      const ratios = backgrounds.map(background => {
        const renderedForeground = over(foreground, background);
        const values = [luminance(renderedForeground), luminance(background)].sort((a, b) => b - a);
        return { ratio: (values[0] + 0.05) / (values[1] + 0.05), background };
      }).sort((a, b) => a.ratio - b.ratio);
      const { ratio, background } = ratios[0];
      const font = getComputedStyle(element);
      const size = parseFloat(font.fontSize);
      const large = size >= 24 || (size >= 18.66 && Number(font.fontWeight) >= 700);
      const required = large ? 3 : 4.5;
      count++;
      minimum = Math.min(minimum, ratio);
      if (ratio + 0.01 < required) failures.push({ text: text.slice(0, 80), ratio: Number(ratio.toFixed(2)), required, color: font.color, background: background.slice(0, 3).map(channel => Math.round(channel)).join(',') });
    }
    return { failures, unsupported, minimum: Number.isFinite(minimum) ? Number(minimum.toFixed(2)) : null, count };
  })()`);
  const details = `minimum ${result.minimum ?? 'n/a'}:1 across ${result.count} text runs`;
  check(`${label} rendered text meets WCAG AA`, result.failures.length === 0 && result.unsupported.length === 0, `${details}; failures ${JSON.stringify(result.failures.slice(0, 3))}; unsupported ${JSON.stringify(result.unsupported.slice(0, 3))}`);
}

try {
  server = spawn(PYTHON, [".forge/trace-replay-server.py"], { cwd: ROOT, stdio: "ignore" });
  await waitFor(async () => (await fetch(`${API}/api/v1/health`).then(response => response.ok).catch(() => false)));

  const client = new DebugTraceClient({
    baseUrl: API,
    projectId: "synthetic-trace-replay-fixture",
    appName: "trace-replay-sample",
    apiToken: "trace-replay-test-token",
    contentMode: "opt_in",
    metadata: { fixture: "synthetic", environment: "test" },
  });
  const trace = client.startTrace();
  for (let index = 0; index < 45; index++) {
    const eventId = `evt_${String(index + 1).padStart(3, "0")}`;
    trace.record({
      eventId,
      parentEventId: index ? `evt_${String(index).padStart(3, "0")}` : undefined,
      kind: index % 3 === 0 ? "model" : index % 3 === 1 ? "retrieval" : "tool",
      name: index === 20 ? "synthetic tool failure" : `sample step ${index + 1}`,
      status: index === 20 ? "error" : "ok",
      startedAt: new Date(Date.now() + index).toISOString(),
      endedAt: new Date(Date.now() + index + 6).toISOString(),
      durationMs: index === 0 ? 0 : index === 1 ? undefined : 6,
      provider: index % 3 === 0 ? "synthetic-provider" : undefined,
      model: index % 3 === 0 ? "fixture-model" : undefined,
      inputTokens: index === 0 ? 0 : index % 3 === 0 ? 12 : undefined,
      outputTokens: index === 0 ? 0 : index % 3 === 0 ? 8 : undefined,
      error: index === 20 ? "synthetic failure for navigation test" : undefined,
      input: { prompt: `synthetic input ${index + 1}` },
      output: { result: `synthetic output ${index + 1}` },
      attributes: { fixture: "synthetic", index },
    });
  }
  const complete = await trace.finish();
  const partialTrace = client.startTrace({ fixture: "synthetic partial state" });
  partialTrace.record({ kind: "tool", name: "partial sample", status: "ok" });
  const partial = await partialTrace.finish("partial");
  const pythonCaptureResult = spawnSync(PYTHON, [resolve(ROOT, ".forge/trace-replay-python.py")], {
    cwd: ROOT,
    encoding: "utf8",
    env: { ...process.env, TRACE_REPLAY_API: API, TRACE_REPLAY_TOKEN: "trace-replay-test-token" },
  });
  if (pythonCaptureResult.error || pythonCaptureResult.status !== 0) {
    throw new Error(`Python SDK live capture failed: ${pythonCaptureResult.error || pythonCaptureResult.stderr}`);
  }
  const pythonCapture = JSON.parse(pythonCaptureResult.stdout.trim().split(/\r?\n/).at(-1));
  check("Python SDK captures a synthetic trace through authenticated FastAPI", pythonCapture.capture_status === "complete" && !!pythonCapture.trace_id, `${pythonCapture.capture_status}, ${pythonCapture.trace_id}`);
  check("SDK writes a complete 45-event trace over authenticated HTTP", complete.captureStatus === "complete" && !!complete.traceId, `${complete.captureStatus}, ${complete.traceId}`);
  check("SDK writes an explicitly partial trace", partial.captureStatus === "partial" && !!partial.traceId, `${partial.captureStatus}, ${partial.traceId}`);

  const pythonVerifyResponse = await fetch(`${API}/api/v1/debug/traces/${pythonCapture.trace_id}/verify`, { headers: { Authorization: "Bearer trace-replay-test-token" } });
  const pythonVerifyData = await pythonVerifyResponse.json();
  check("Python SDK events persist and verify with integrity separate from completeness", pythonVerifyData.integrity_verified === true && pythonVerifyData.complete === true && pythonVerifyData.event_count === 2);

  const verifyResponse = await fetch(`${API}/api/v1/debug/traces/${complete.traceId}/verify`, { headers: { Authorization: "Bearer trace-replay-test-token" } });
  const verifyData = await verifyResponse.json();
  check("FastAPI verifies stored event chain and reports completeness separately", verifyData.integrity_verified === true && verifyData.complete === true && verifyData.event_count === 45);

  edge = spawn(EDGE, [
    "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-sync", `--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${join(tmpdir(), `trustchain-trace-cdp-${Date.now()}`)}`,
    `${API}/`,
  ], { stdio: "ignore" });

  const target = await waitFor(async () => {
    const targets = await fetch(`${CDP}/json/list`).then(response => response.json());
    return targets.find(item => item.type === "page" && item.url.includes(API));
  });
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolveOpen, rejectOpen) => {
    ws.onopen = resolveOpen;
    ws.onerror = () => rejectOpen(new Error("CDP websocket connection failed"));
  });
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      const entry = pending.get(message.id);
      pending.delete(message.id);
      message.error ? entry.reject(new Error(message.error.message)) : entry.resolve(message.result);
    } else if (message.method === "Runtime.exceptionThrown") {
      errors.push("exception " + JSON.stringify(message.params.exceptionDetails.exception || {}).slice(0, 160));
    } else if (message.method === "Runtime.consoleAPICalled" && message.params.type === "error") {
      errors.push("console " + message.params.args.map(arg => arg.value || arg.description || "").join(" ").slice(0, 160));
    } else if (message.method === "Network.requestWillBeSent") {
      const url = message.params.request.url;
      if (/openai|anthropic|elevenlabs|deepgram|cartesia|groq|generativelanguage/i.test(url)) providerRequests.push(url);
      if (url.includes("/api/v1/debug/traces")) {
        const hasAuth = !!message.params.request.headers.Authorization;
        requestAuth.set(message.params.requestId, hasAuth);
        networkDebug.push({ url, hasAuth });
      }
    } else if (message.method === "Network.responseReceived") {
      const status = message.params.response.status;
      const hasAuth = requestAuth.get(message.params.requestId) === true;
      if (message.params.response.url.includes("/api/v1/debug/traces")) {
        networkDebug.push({ url: message.params.response.url, status, hasAuth });
      }
      const expectedInitialAuth = status === 401 && !hasAuth;
      if (message.params.response.url.includes("/api/v1/debug/traces") && status >= 400 && !expectedInitialAuth) {
        unexpectedHttpErrors.push({ url: message.params.response.url, status });
      }
    }
  };
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Network.enable");
  await waitFor(async () => await evaluate(`document.querySelector('#debug-trace-list-count')?.textContent === 'Unavailable'`));
  check("bare root opens generic Traces without a legacy case in the URL", await evaluate(`document.querySelector('#view-traces').classList.contains('active') && new URL(location.href).searchParams.get('view') === 'traces' && !new URL(location.href).searchParams.has('case')`));
  await evaluate(`document.querySelector('[data-open-view="connect"]').click()`);
  check("Connect shows real TypeScript and Python setup without sample records", await evaluate(`document.querySelector('#view-connect').classList.contains('active') && document.querySelector('#view-connect').textContent.includes('createTrustChain') && document.querySelector('#view-connect').textContent.includes('DebugTraceClient') && document.querySelector('#view-connect').textContent.includes('metadata-only')`));
  check("opening onboarding makes no provider or TTS request", providerRequests.length === 0, providerRequests.join(", "));

  await evaluate(`location.href=${JSON.stringify(`${API}/?case=C-0002&tab=graph&action=outbound_call&time=2026-12-02T14%3A00%3A00%2B05%3A30`)}`);
  await waitFor(async () => await evaluate(`document.querySelector('#view-workbench').classList.contains('active') && new URL(location.href).searchParams.get('case') === 'C-0002'`));
  check("case-only legacy link still opens the decision example and restores its query state", await evaluate(`new URL(location.href).searchParams.get('view') === 'workbench' && new URL(location.href).searchParams.get('tab') === 'graph' && new URL(location.href).searchParams.get('action') === 'outbound_call' && new URL(location.href).searchParams.get('time') === '2026-12-02T14:00:00+05:30' && document.querySelector('#examples-nav').open`));

  await evaluate(`location.href=${JSON.stringify(`${API}/?view=traces&trace=${complete.traceId}&theme=light`)}`);
  await waitFor(async () => await evaluate(`document.querySelector('#debug-trace-list-count')?.textContent === 'Unavailable'`));
  await evaluate(`document.querySelector('#debug-api-token').value='trace-replay-test-token'; document.querySelector('#debug-api-token').dispatchEvent(new Event('input',{bubbles:true})); document.querySelector('#debug-traces-refresh').click()`);
  try {
    await waitFor(async () => (await evaluate(`document.querySelectorAll('#debug-event-list .debug-event-item').length`)) === 45);
  } catch (error) {
    console.error("viewer diagnostic", { errors, networkDebug, body: await evaluate(`document.body.innerText.slice(0,1600)`), pageUrl: await evaluate("location.href") });
    throw error;
  }
  check("URL restores the selected trace and all 45 events remain in the event list", await evaluate(`new URL(location.href).searchParams.get('trace') === ${JSON.stringify(complete.traceId)} && document.querySelectorAll('#debug-event-list .debug-event-item').length === 45`));
  check("explicit synthetic fixture metadata is labeled in the trace list and detail view", await evaluate(`document.querySelector('#debug-trace-list').textContent.includes('SYNTHETIC EXAMPLE') && document.querySelector('.debug-summary').textContent.includes('SYNTHETIC EXAMPLE') && document.querySelector('.debug-honesty').textContent.includes('does not independently measure or validate them')`));
  await evaluate(`document.querySelector('#debug-event-list [data-debug-event-seq="1"]').click()`);
  const zeroMetricText = await evaluate(`document.querySelector('#debug-event-detail').textContent`);
  check("reported numeric zero remains zero in event duration and token telemetry", zeroMetricText.includes('0.00 ms') && zeroMetricText.includes('Tokens in/out: 0 / 0'));
  await evaluate(`document.querySelector('#debug-event-list [data-debug-event-seq="2"]').click()`);
  check("missing duration and token telemetry is explicit and payload metadata starts collapsed", await evaluate(`document.querySelector('#debug-event-detail').textContent.includes('Duration: Not reported') && document.querySelector('#debug-event-detail').textContent.includes('Tokens in/out: Not reported / Not reported') && !document.querySelector('.debug-event-extra').open && !document.querySelector('.debug-playback-more').open`));
  const beforeArrangementTrace = await fetch(`${API}/api/v1/debug/traces/${complete.traceId}?after_seq=0&limit=100`, { headers: { Authorization: "Bearer trace-replay-test-token" } }).then(response => response.json());
  await evaluate(`window.__flowPointerLog=[]; const svg=document.querySelector('#debug-flow-canvas .flow-canvas svg'); ['pointerdown','pointermove','pointerup'].forEach(type=>svg.addEventListener(type,e=>window.__flowPointerLog.push({type,target:e.target.closest?.('.flow-node')?.dataset.nodeId||e.target.tagName,x:e.clientX,y:e.clientY}),true)); document.querySelector('[data-layout-arrange]').click()`);
  await evaluate(`document.querySelector('#debug-flow-canvas .flow-node[data-node-index="0"]').scrollIntoView({block:'center',inline:'center'})`);
  await sleep(180);
  const nodeBefore = await evaluate(`document.querySelector('#debug-flow-canvas .flow-node[data-node-index="0"]').getAttribute('transform')`);
  const edgeBefore = await evaluate(`document.querySelector('#debug-flow-canvas .flow-edge').getAttribute('d')`);
  const dragBox = JSON.parse(await evaluate(`JSON.stringify((()=>{const r=document.querySelector('#debug-flow-canvas .flow-node[data-node-index="0"]').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2,innerHeight}})())`));
  await send("Input.dispatchMouseEvent", { type: "mousePressed", x: dragBox.x, y: dragBox.y, button: "left", buttons: 1, clickCount: 1, pointerType: "mouse" });
  await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: dragBox.x + 70, y: dragBox.y + 26, button: "left", buttons: 1, pointerType: "mouse" });
  await send("Input.dispatchMouseEvent", { type: "mouseReleased", x: dragBox.x + 70, y: dragBox.y + 26, button: "left", buttons: 0, clickCount: 1, pointerType: "mouse" });
  await sleep(120);
  const nodeAfterDrag = await evaluate(`document.querySelector('#debug-flow-canvas .flow-node[data-node-index="0"]').getAttribute('transform')`);
  const edgeAfterDrag = await evaluate(`document.querySelector('#debug-flow-canvas .flow-edge').getAttribute('d')`);
  const pointerDiagnostic = await evaluate(`JSON.stringify({arranging:document.querySelector('[data-layout-arrange]').getAttribute('aria-pressed'),events:window.__flowPointerLog,position:document.querySelector('#debug-flow-canvas .flow-node[data-node-index="0"]').getAttribute('transform')})`);
  check("pointer arrangement moves a generic trace node and redraws its edge", nodeAfterDrag !== nodeBefore && edgeAfterDrag !== edgeBefore, `${nodeBefore} → ${nodeAfterDrag}; ${pointerDiagnostic}`);
  const beforeKeyboardMove = await evaluate(`document.querySelector('#debug-flow-canvas .flow-node[data-node-index="1"]').getAttribute('transform')`);
  await evaluate(`window.__layoutKeyLog=[]; const node=document.querySelector('#debug-flow-canvas .flow-node[data-node-index="1"]'); node.addEventListener('keydown',e=>window.__layoutKeyLog.push({key:e.key,altKey:e.altKey,target:e.currentTarget.dataset.nodeId})); node.focus()`);
  await keyPress("ArrowRight", "ArrowRight", 39, 1);
  const keyboardMoved = await evaluate(`document.querySelector('#debug-flow-canvas .flow-node[data-node-index="1"]').getAttribute('transform')`);
  const keyboardDiagnostic = await evaluate(`JSON.stringify({before:${JSON.stringify(beforeKeyboardMove)},after:${JSON.stringify(keyboardMoved)},active:document.activeElement?.getAttribute('data-node-id'),keyEvents:window.__layoutKeyLog,arranging:document.querySelector('[data-layout-arrange]').getAttribute('aria-pressed')})`);
  check("Alt+arrow keyboard alternative moves the focused event node", keyboardMoved !== beforeKeyboardMove, keyboardDiagnostic);
  await keyPress("Enter", "Enter", 13);
  await evaluate(`document.querySelector('[data-layout-move="right"]').focus()`);
  await keyPress(" ", "Space", 32);
  const afterMoveButton = await evaluate(`document.querySelector('#debug-flow-canvas .flow-node[data-node-index="1"]').getAttribute('transform')`);
  check("labeled Move control is keyboard-operable and has a 44px target", afterMoveButton !== keyboardMoved && await evaluate(`document.querySelector('[data-layout-move="right"]').getBoundingClientRect().height >= 44`));
  await evaluate(`document.querySelector('[data-layout-reset]').click()`);
  check("reset restores default positions and disables itself when clean", await evaluate(`document.querySelector('#debug-flow-canvas .flow-node[data-node-index="0"]').getAttribute('transform') === ${JSON.stringify(nodeBefore)} && document.querySelector('[data-layout-reset]').disabled`));
  const afterArrangementTrace = await fetch(`${API}/api/v1/debug/traces/${complete.traceId}?after_seq=0&limit=100`, { headers: { Authorization: "Bearer trace-replay-test-token" } }).then(response => response.json());
  check("presentation arrangement leaves signed event order, parents, and signatures unchanged", JSON.stringify(afterArrangementTrace.events) === JSON.stringify(beforeArrangementTrace.events));
  await evaluate(`document.querySelector('[data-layout-arrange]').click()`);
  await evaluate(`document.querySelector('#debug-app-filter').value='no-such-app'; document.querySelector('#debug-app-filter').dispatchEvent(new Event('input',{bubbles:true}))`);
  check("app filter has a clear no-match state and is shareable without exposing tokens", await evaluate(`document.querySelector('#debug-trace-list').textContent.includes('No loaded traces match this app') && document.querySelector('#debug-trace-list-count').textContent === '0 of 3 shown' && new URL(location.href).searchParams.get('app') === 'no-such-app' && !new URL(location.href).searchParams.has('api_token')`));
  await evaluate(`document.querySelector('#debug-app-filter').value=''; document.querySelector('#debug-app-filter').dispatchEvent(new Event('input',{bubbles:true}))`);
  check("clearing app filter restores traces and clears its URL state", await evaluate(`document.querySelectorAll('#debug-trace-list .debug-trace-item').length === 3 && !new URL(location.href).searchParams.has('app')`));

  await evaluate(`document.querySelector('[data-debug-trace-id="${pythonCapture.trace_id}"]').click()`);
  await waitFor(async () => (await evaluate(`document.querySelectorAll('#debug-event-list .debug-event-item').length`)) === 2);
  await evaluate(`document.querySelector('[data-debug-event-seq="2"]').click()`);
  await waitFor(async () => (await evaluate(`document.querySelector('#debug-play-position').textContent`)).startsWith('2 /'));
  check("viewer lists and replays the Python SDK trace with recorded event details", await evaluate(`document.querySelector('.debug-summary h2').textContent === 'python-trace-replay-sample' && document.querySelector('#debug-event-detail h3').textContent === 'synthetic response generation'`));
  await evaluate(`document.querySelector('#debug-verify').click()`);
  await waitFor(async () => await evaluate(`[...document.querySelectorAll('.debug-summary .pill.ok')].some(pill=>pill.textContent.includes('Integrity verified'))`));
  check("viewer verifies the Python SDK trace without re-execution", await evaluate(`document.querySelector('.debug-summary').textContent.includes('Capture complete') && document.querySelector('.debug-summary').textContent.includes('Integrity verified')`));
  await evaluate(`document.querySelector('[data-debug-trace-id="${complete.traceId}"]').click()`);
  await waitFor(async () => (await evaluate(`document.querySelectorAll('#debug-event-list .debug-event-item').length`)) === 45);
  check("canvas renders a bounded, explicit 40-event window", await evaluate(`document.querySelectorAll('#debug-flow-canvas .flow-node').length === 40 && document.querySelector('#debug-canvas-window').textContent.includes('of 45')`));

  await evaluate(`document.querySelector('[data-debug-event-seq="7"]').focus()`);
  await keyPress(" ", "Space", 32);
  await sleep(120);
  const keyboardSelect = JSON.parse(await evaluate(`JSON.stringify({active:document.activeElement.dataset.debugEventSeq||'',position:document.querySelector('#debug-play-position').textContent,name:document.querySelector('#debug-event-detail h3').textContent})`));
  check("keyboard Space selects a recorded event", keyboardSelect.active === '7' && keyboardSelect.position.startsWith('7 /') && keyboardSelect.name === 'sample step 7', JSON.stringify(keyboardSelect));
  await evaluate(`document.querySelector('#debug-play').focus()`);
  await keyPress(" ", "Space", 32);
  await sleep(1100);
  const keyboardPlayed = JSON.parse(await evaluate(`JSON.stringify({position:document.querySelector('#debug-play-position').textContent,pressed:document.querySelector('#debug-play').getAttribute('aria-pressed')})`));
  await keyPress(" ", "Space", 32);
  await sleep(100);
  const keyboardPaused = await evaluate(`document.querySelector('#debug-play').getAttribute('aria-pressed')`);
  check("keyboard Space plays and pauses recorded playback", (keyboardPlayed.position.startsWith('8 /') || keyboardPlayed.position.startsWith('9 /')) && keyboardPaused === 'false', JSON.stringify({played:keyboardPlayed,paused:keyboardPaused}));

  await evaluate(`document.querySelector('.debug-playback-more summary').click(); document.querySelector('#debug-next-error').click()`);
  await waitFor(async () => (await evaluate(`document.querySelector('#debug-play-position').textContent`)).startsWith("21 /"));
  check("Next error jumps to the recorded failing event", (await evaluate(`document.querySelector('#debug-event-detail h3').textContent`)).includes("failure"));

  await evaluate(`document.querySelector('[data-debug-event-seq="45"]').click()`);
  try {
    await waitFor(async () => (await evaluate(`document.querySelector('#debug-canvas-window').textContent`)).startsWith("Events 41–45"));
  } catch (error) {
    console.error("event window diagnostic", { window: await evaluate(`document.querySelector('#debug-canvas-window')?.textContent`), detail: await evaluate(`document.querySelector('#debug-event-detail h3')?.textContent`), seq: await evaluate(`document.querySelector('#debug-play-position')?.textContent`), errors });
    throw error;
  }
  check("event selection navigates later canvas windows without hiding list entries", await evaluate(`document.querySelectorAll('#debug-flow-canvas .flow-node').length === 5 && document.querySelector('#debug-event-detail h3').textContent === 'sample step 45'`));

  await evaluate(`document.querySelector('#debug-seek').value='1'; document.querySelector('#debug-seek').dispatchEvent(new Event('change',{bubbles:true}))`);
  await waitFor(async () => (await evaluate(`document.querySelector('#debug-play-position').textContent`)).startsWith("1 /"));
  await evaluate(`document.querySelector('#debug-play').click()`);
  await sleep(1100);
  const played = await evaluate(`document.querySelector('#debug-play-position').textContent`);
  await evaluate(`document.querySelector('#debug-play').click()`);
  check("play, pause, and seek advance recorded selection only", played.startsWith("2 /") || played.startsWith("3 /"), `position ${played}`);

  await evaluate(`document.querySelector('[data-debug-trace-id="${partial.traceId}"]').click()`);
  await waitFor(async () => (await evaluate(`document.querySelector('.debug-summary .pill').textContent`)).includes("partial"));
  check("partial capture is visibly distinct from integrity verification", await evaluate(`document.querySelector('.debug-summary').textContent.includes('Capture partial') && document.querySelector('.debug-summary').textContent.includes('Integrity verified')`));

  await evaluate(`location.href=${JSON.stringify(`${API}/?view=traces&trace=${complete.traceId}&theme=light`)}`);
  await waitFor(async () => await evaluate(`document.querySelector('#debug-trace-list-count')?.textContent === 'Unavailable'`));
  await evaluate(`document.querySelector('#debug-api-token').value='trace-replay-test-token'; document.querySelector('#debug-api-token').dispatchEvent(new Event('input',{bubbles:true})); document.querySelector('#debug-traces-refresh').click()`);
  await waitFor(async () => (await evaluate(`document.querySelectorAll('#debug-event-list .debug-event-item').length`)) === 45);
  const viewportResults = [];
  for (const width of [320, 768, 1024, 1440]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width <= 420 });
    for (const theme of ["light", "dark"]) {
      await evaluate(`document.documentElement.setAttribute('data-theme',${JSON.stringify(theme)})`);
      await sleep(360);
      viewportResults.push(await evaluate(`document.documentElement.scrollWidth <= window.innerWidth`));
      await auditVisibleTextContrast('#view-traces', `Traces ${width}px ${theme}`);
    }
  }
  check("responsive layout has no horizontal overflow at 320/768/1024/1440 in light and dark themes", viewportResults.every(Boolean));
  const traceDarkShot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  writeFileSync(resolve(ROOT, `.forge/trace-replay-polish-${artifactTag}-traces-dark.png`), Buffer.from(traceDarkShot.data, "base64"));

  await evaluate(`document.querySelector('[data-view="connect"]').focus()`);
  await keyPress(" ", "Space", 32);
  await waitFor(async () => await evaluate(`document.querySelector('#view-connect').classList.contains('active')`));
  check("keyboard Space navigates to Connect", await evaluate(`document.activeElement.matches('[data-view="connect"]') && document.querySelector('#view-connect').classList.contains('active')`));
  await evaluate(`document.querySelectorAll('#view-connect .connect-guide summary')[1].focus()`);
  await keyPress(" ", "Space", 32);
  check("keyboard Space opens the Python setup disclosure", await evaluate(`document.querySelectorAll('#view-connect .connect-guide')[1].open`));
  await keyPress(" ", "Space", 32);
  check("keyboard Space closes the Python setup disclosure", await evaluate(`!document.querySelectorAll('#view-connect .connect-guide')[1].open`));
  await evaluate(`document.querySelector('[data-view="traces"]').focus()`);
  await keyPress(" ", "Space", 32);
  await waitFor(async () => await evaluate(`document.querySelector('#view-traces').classList.contains('active')`));
  check("keyboard Space returns to recorded traces", await evaluate(`document.activeElement.matches('[data-view="traces"]') && document.querySelector('#view-traces').classList.contains('active')`));
  await evaluate(`document.querySelector('[data-view="connect"]').focus()`);
  await keyPress(" ", "Space", 32);
  await waitFor(async () => await evaluate(`document.querySelector('#view-connect').classList.contains('active')`));
  const connectViewportResults = [];
  const boundaryPairs = [];
  for (const width of [320, 768, 1440]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width <= 420 });
    await sleep(300);
    for (const theme of ["light", "dark"]) {
      await evaluate(`document.documentElement.setAttribute('data-theme',${JSON.stringify(theme)})`);
      await sleep(360);
      connectViewportResults.push(await evaluate(`document.documentElement.scrollWidth <= window.innerWidth && document.querySelector('#view-connect').classList.contains('active')`));
      await auditVisibleTextContrast('#view-connect', `Connect ${width}px ${theme}`);
      if (width === 320 && theme === "light" || width === 1440 && theme === "dark") {
        boundaryPairs.push(...JSON.parse(await evaluate(`JSON.stringify(['.connect-guide','.connect-guide pre','#debug-project-filter','#debug-app-filter','#debug-api-token','#debug-traces-refresh'].map(selector=>{const style=getComputedStyle(document.querySelector(selector));return [style.borderTopColor,style.backgroundColor]}))`)));
        const connectShot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
        const name = width === 320 ? "connect-mobile" : "connect-dark";
        writeFileSync(resolve(ROOT, `.forge/trace-replay-polish-${artifactTag}-${name}.png`), Buffer.from(connectShot.data, "base64"));
      }
    }
  }
  check("Connect setup stays readable without page overflow at 320/768/1440 in both themes", connectViewportResults.every(Boolean));
  check("Connect controls and SDK disclosures meet 44px touch target height", await evaluate(`[...document.querySelectorAll('#view-connect button,#view-connect summary')].every(el=>el.getBoundingClientRect().height>=44)`));

  await send("Emulation.setDeviceMetricsOverride", { width: 320, height: 900, deviceScaleFactor: 1, mobile: true });
  await evaluate(`document.documentElement.setAttribute('data-theme','light'); document.querySelector('#mob-menu').click()`);
  await waitFor(async () => await evaluate(`document.activeElement.matches('[data-view="traces"]')`));
  check("mobile nav opens as a labelled dialog and moves focus inside", await evaluate(`document.querySelector('#workspace-sidebar').getAttribute('role') === 'dialog' && document.querySelector('#workspace-sidebar').getAttribute('aria-modal') === 'true' && document.querySelector('#mob-menu').getAttribute('aria-expanded') === 'true'`));
  await evaluate(`document.querySelector('#mob-menu').focus()`);
  await keyPress("Tab", "Tab", 9);
  const drawerEntry = await evaluate(`(()=>{const side=document.querySelector('#workspace-sidebar');const f=[...side.querySelectorAll('button:not(:disabled),summary,[href],input,select,textarea,[tabindex]:not([tabindex="-1"])')].filter(el=>el.getClientRects().length&&getComputedStyle(el).visibility!=='hidden'&&!el.closest('[hidden],[inert],details:not([open])'));return document.querySelector('#app-shell').classList.contains('drawer-open')&&document.activeElement===f[0]})()`);
  check("mobile drawer traps Tab into its first visible control", drawerEntry);
  await sleep(300);
  const hasDrawerStops = await evaluate(`(()=>{const side=document.querySelector('#workspace-sidebar');const f=[...side.querySelectorAll('button:not(:disabled),summary,[href],input,select,textarea,[tabindex]:not([tabindex="-1"])')].filter(el=>el.getClientRects().length&&getComputedStyle(el).visibility!=='hidden'&&!el.closest('[hidden],[inert],details:not([open])'));f[0]?.focus();return f.length>0})()`);
  await keyPress("Tab", "Tab", 9, 8);
  const drawerReverseFocused = await evaluate(`(()=>{const side=document.querySelector('#workspace-sidebar');const f=[...side.querySelectorAll('button:not(:disabled),summary,[href],input,select,textarea,[tabindex]:not([tabindex="-1"])')].filter(el=>el.getClientRects().length&&getComputedStyle(el).visibility!=='hidden'&&!el.closest('[hidden],[inert],details:not([open])'));return document.activeElement===f.at(-1)})()`);
  check("mobile drawer wraps reverse Tab to its last visible control", hasDrawerStops && drawerReverseFocused);
  await keyPress("Escape", "Escape", 27);
  check("Escape closes mobile nav and restores its trigger focus", await evaluate(`!document.querySelector('#app-shell').classList.contains('drawer-open') && document.activeElement.id === 'mob-menu' && !document.querySelector('#workspace-sidebar').hasAttribute('aria-modal')`));
  await keyPress(" ", "Space", 32);
  await waitFor(async () => await evaluate(`document.activeElement.matches('[data-view="traces"]')`));
  await keyPress(" ", "Space", 32);
  check("keyboard route selection closes the drawer and focuses the destination heading", await evaluate(`!document.querySelector('#app-shell').classList.contains('drawer-open') && document.querySelector('#view-traces').classList.contains('active') && document.activeElement.matches('#view-traces h1')`));
  await evaluate(`document.querySelector('#view-traces [data-open-view="connect"]').click()`);

  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  check("reduced-motion preference removes movement animation", await evaluate(`getComputedStyle(document.querySelector('#view-connect')).animationDuration === '1e-05s' || getComputedStyle(document.querySelector('#view-connect')).animationName === 'none'`));
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "no-preference" }] });
  await evaluate(`document.querySelector('[data-view="traces"]').click()`);
  await waitFor(async () => (await evaluate(`document.querySelectorAll('#debug-event-list .debug-event-item').length`)) === 45);

  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
  await evaluate(`document.documentElement.setAttribute('data-theme','light')`);
  await sleep(300);
  const visualState = JSON.parse(await evaluate(`JSON.stringify((()=>{const hero=document.querySelector('#view-traces .hero');const title=document.querySelector('#view-traces h1');return {theme:document.documentElement.getAttribute('data-theme'),shell:document.querySelector('#app-shell').className,backdrop:getComputedStyle(document.querySelector('#sb-backdrop')).display,command:document.querySelector('#cmd-backdrop').className,focus:!!document.querySelector('#canvas-focus'),heroColor:getComputedStyle(hero).color,heroBg:getComputedStyle(hero).backgroundColor,title:title?.textContent.trim(),activeOpacity:getComputedStyle(document.querySelector('#view-traces')).opacity,bodyFilter:getComputedStyle(document.body).filter,rootFilter:getComputedStyle(document.documentElement).filter}})())`));
  const rgb = value => {
    const channels = value.match(/\d+(?:\.\d+)?/g)?.slice(0, 3).map(Number) ?? [];
    if (channels.length !== 3) throw new Error(`Could not parse computed RGB color: ${value}`);
    return channels.map(channel => {
      const normalized = channel / 255;
      return normalized <= 0.04045 ? normalized / 12.92 : ((normalized + 0.055) / 1.055) ** 2.4;
    });
  };
  const luminance = color => { const [r, g, b] = rgb(color); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const contrastRatio = (foreground, background) => {
    const [lighterValue, darkerValue] = [luminance(foreground), luminance(background)].sort((a, b) => b - a);
    return (lighterValue + 0.05) / (darkerValue + 0.05);
  };
  const boundaryRatios = boundaryPairs.map(([border, background]) => contrastRatio(border, background));
  check("interactive field, button, and code boundaries meet 3:1 in light and dark themes", boundaryRatios.length === 12 && boundaryRatios.every(ratio => ratio >= 3), `minimum ${Math.min(...boundaryRatios).toFixed(2)}:1`);
  const [lighter, darker] = [luminance(visualState.heroColor), luminance(visualState.heroBg)].sort((a, b) => b - a);
  const heroContrast = (lighter + 0.05) / (darker + 0.05);
  check("settled Traces heading and hero meet AA contrast", visualState.theme === "light" && visualState.title === "Recorded traces" && Number(visualState.activeOpacity) >= 0.99 && heroContrast >= 4.5, `contrast ${heroContrast.toFixed(2)}:1, opacity ${visualState.activeOpacity}, title ${visualState.title}`);
  console.log("settled screenshot state", { ...visualState, heroContrast: `${heroContrast.toFixed(2)}:1` });
  const screenshot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  writeFileSync(resolve(ROOT, `.forge/trace-replay-polish-${artifactTag}-preview.png`), Buffer.from(screenshot.data, "base64"));
  check("browser has no console or uncaught JavaScript errors", errors.length === 0, errors.join("; "));
  check("authenticated demo path has no unexpected API 4xx/5xx responses", unexpectedHttpErrors.length === 0, JSON.stringify(unexpectedHttpErrors));
} catch (error) {
  console.error("E2E ERROR", error);
  process.exitCode = 1;
} finally {
  try { ws?.close(); } catch {}
  try { edge?.kill(); } catch {}
  try { server?.kill(); } catch {}
  const passed = results.filter(Boolean).length;
  console.log(`TRACE REPLAY CDP: ${passed}/${results.length} checks passed`);
  if (passed !== results.length) process.exitCode = 1;
}
