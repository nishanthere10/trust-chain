import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { createServer } from "node:net";
import { fileURLToPath } from "node:url";
import { DebugTraceClient } from "../packages/sdk-ts/dist/index.js";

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
const PYTHON = resolve(ROOT, "trustchain-ai/.venv/Scripts/python.exe");
const sleep = ms => new Promise(resolveSleep => setTimeout(resolveSleep, ms));
const results = [];
const errors = [];
const networkDebug = [];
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
      durationMs: 6,
      provider: index % 3 === 0 ? "synthetic-provider" : undefined,
      model: index % 3 === 0 ? "fixture-model" : undefined,
      inputTokens: index % 3 === 0 ? 12 : undefined,
      outputTokens: index % 3 === 0 ? 8 : undefined,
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
  check("SDK writes a complete 45-event trace over authenticated HTTP", complete.captureStatus === "complete" && !!complete.traceId, `${complete.captureStatus}, ${complete.traceId}`);
  check("SDK writes an explicitly partial trace", partial.captureStatus === "partial" && !!partial.traceId, `${partial.captureStatus}, ${partial.traceId}`);

  const verifyResponse = await fetch(`${API}/api/v1/debug/traces/${complete.traceId}/verify`, { headers: { Authorization: "Bearer trace-replay-test-token" } });
  const verifyData = await verifyResponse.json();
  check("FastAPI verifies stored event chain and reports completeness separately", verifyData.integrity_verified === true && verifyData.complete === true && verifyData.event_count === 45);

  edge = spawn(EDGE, [
    "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-sync", `--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${join(tmpdir(), `trustchain-trace-cdp-${Date.now()}`)}`,
    `${API}/?view=traces&trace=${encodeURIComponent(complete.traceId)}&theme=light`,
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
    } else if (message.method === "Network.requestWillBeSent" && message.params.request.url.includes("/api/v1/debug/traces")) {
      networkDebug.push({ url: message.params.request.url, hasAuth: !!message.params.request.headers.Authorization });
    } else if (message.method === "Network.responseReceived" && message.params.response.url.includes("/api/v1/debug/traces")) {
      networkDebug.push({ url: message.params.response.url, status: message.params.response.status });
    }
  };
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Network.enable");
  await waitFor(async () => await evaluate(`document.querySelector('#debug-trace-list-count')?.textContent === 'Unavailable'`));
  await evaluate(`document.querySelector('#debug-api-token').value='trace-replay-test-token'; document.querySelector('#debug-api-token').dispatchEvent(new Event('input',{bubbles:true})); document.querySelector('#debug-traces-refresh').click()`);
  try {
    await waitFor(async () => (await evaluate(`document.querySelectorAll('#debug-event-list .debug-event-item').length`)) === 45);
  } catch (error) {
    console.error("viewer diagnostic", { errors, networkDebug, body: await evaluate(`document.body.innerText.slice(0,1600)`), pageUrl: await evaluate("location.href") });
    throw error;
  }
  check("URL restores the selected trace and all 45 events remain in the event list", await evaluate(`new URL(location.href).searchParams.get('trace') === ${JSON.stringify(complete.traceId)} && document.querySelectorAll('#debug-event-list .debug-event-item').length === 45`));
  check("canvas renders a bounded, explicit 40-event window", await evaluate(`document.querySelectorAll('#debug-flow-canvas .flow-node').length === 40 && document.querySelector('#debug-canvas-window').textContent.includes('of 45')`));

  await evaluate(`document.querySelector('#debug-next-error').click()`);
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
      viewportResults.push(await evaluate(`document.documentElement.scrollWidth <= window.innerWidth`));
    }
  }
  check("responsive layout has no horizontal overflow at 320/768/1024/1440 in light and dark themes", viewportResults.every(Boolean));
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
  const [lighter, darker] = [luminance(visualState.heroColor), luminance(visualState.heroBg)].sort((a, b) => b - a);
  const heroContrast = (lighter + 0.05) / (darker + 0.05);
  check("settled Traces heading and hero meet AA contrast", visualState.theme === "light" && visualState.title === "Recorded traces" && Number(visualState.activeOpacity) >= 0.99 && heroContrast >= 4.5, `contrast ${heroContrast.toFixed(2)}:1, opacity ${visualState.activeOpacity}, title ${visualState.title}`);
  console.log("settled screenshot state", { ...visualState, heroContrast: `${heroContrast.toFixed(2)}:1` });
  const screenshot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  writeFileSync(resolve(ROOT, ".forge/trace-replay-preview.png"), Buffer.from(screenshot.data, "base64"));
  check("browser has no console or uncaught JavaScript errors", errors.length === 0, errors.join("; "));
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
