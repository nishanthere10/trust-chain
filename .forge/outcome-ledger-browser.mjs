import { spawn } from "node:child_process";

const EDGE = process.env.TC_EDGE || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const BASE = process.argv[2] || "http://127.0.0.1:8080";
const CDP_PORT = 9224;
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const edge = spawn(EDGE, [
  "--headless=new", "--disable-gpu",
  `--remote-debugging-port=${CDP_PORT}`,
  `--user-data-dir=${process.env.TEMP}\\tc-outcome-${Date.now()}`,
  `${BASE}/?case=C-0003&theme=light`
], { stdio: "ignore" });
const results = [];
const browserErrors = [];
const badResponses = [];
let ws;
let messageId = 0;
const pending = new Map();

function check(name, ok, detail = "") {
  results.push({ name, ok: Boolean(ok) });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${detail}` : ""}`);
}

async function target() {
  for (let i = 0; i < 80; i += 1) {
    try {
      const pages = await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`).then(r => r.json());
      const page = pages.find(item => item.type === "page" && item.url.startsWith(BASE));
      if (page) return page;
    } catch {}
    await sleep(150);
  }
  throw new Error("Edge CDP page did not become ready");
}

function send(method, params = {}) {
  const id = ++messageId;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const response = await send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true
  });
  if (response.exceptionDetails) {
    throw new Error(response.exceptionDetails.text || "Browser evaluation failed");
  }
  return response.result?.value;
}

async function waitFor(expression, label, timeout = 20000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    try {
      const result = await evaluate(expression);
      if (result) return result;
    } catch {}
    await sleep(200);
  }
  throw new Error(`Timed out waiting for ${label}`);
}

try {
  const page = await target();
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = () => reject(new Error("CDP websocket failed"));
  });
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      const entry = pending.get(message.id);
      pending.delete(message.id);
      message.error ? entry.reject(new Error(message.error.message)) : entry.resolve(message.result);
      return;
    }
    if (message.method === "Runtime.exceptionThrown") browserErrors.push("uncaught exception");
    if (message.method === "Runtime.consoleAPICalled" && message.params.type === "error") {
      browserErrors.push(message.params.args.map(arg => arg.value || arg.description || "").join(" ").slice(0, 160));
    }
    if (message.method === "Network.responseReceived" && message.params.response.status >= 400 && message.params.response.url.startsWith(BASE)) {
      badResponses.push(`${message.params.response.status} ${message.params.response.url}`);
    }
  };
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Page.enable");
  await send("Page.navigate", { url: `${BASE}/?case=C-0003&theme=light` });
  await waitFor("document.readyState === 'complete' && document.querySelector('.case-btn[data-case-id=C-0003]')", "decision viewer");
  await evaluate("document.querySelector('[data-view=calibration]').click()");
  const emptyBrier = await waitFor("document.querySelector('#cal-kpi')?.innerText.includes('Brier: Not reported')", "empty calibration state");
  check("empty outcome calibration is not shown as zero", Boolean(emptyBrier));
  await send("Page.navigate", { url: `${BASE}/?case=C-0003&theme=light` });
  await waitFor("document.readyState === 'complete' && document.querySelector('.case-btn[data-case-id=C-0003]')", "decision viewer after empty-state check");
  await evaluate("document.querySelector('.case-btn[data-case-id=C-0003]').click()");
  await waitFor("document.querySelector('#span-list .span-row')", "synthetic decision trace", 30000);
  await evaluate("document.querySelector('#tab-outcome').click()");
  await waitFor("document.querySelector('#out-form')", "outcome form");
  await evaluate("document.querySelector('#out-act').value='paid'; document.querySelector('#out-notes').value='synthetic browser verification'; document.querySelector('#out-form').requestSubmit()");
  const recorded = await waitFor("document.querySelector('#out-res')?.innerText.includes('Outcome signature: verified')", "signed outcome confirmation");
  check("synthetic decision and outcome recorded in viewer", Boolean(recorded));
  check("viewer exposes direct outcome verification", await evaluate("Boolean(document.querySelector('#out-res a')?.getAttribute('href')?.includes('/outcomes/'))"));
  await evaluate("document.querySelector('[data-view=calibration]').click()");
  await waitFor("document.querySelector('#cal-view-body')?.innerText.includes('Outcome ledger: verified')", "calibration integrity panel");
  const integrityText = await evaluate("document.querySelector('#cal-view-body').innerText");
  check("calibration displays verified chain and signed count", /1 signed outcome/.test(integrityText), integrityText.slice(0, 180));
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  const overflow = await evaluate("document.documentElement.scrollWidth > window.innerWidth");
  check("mobile layout has no horizontal overflow", overflow === false, `scrollWidth=${await evaluate("document.documentElement.scrollWidth")}, viewport=${await evaluate("window.innerWidth")}`);
  check("browser has no console or network errors", browserErrors.length === 0 && badResponses.length === 0, [...browserErrors, ...badResponses].join("; "));
} catch (error) {
  check("outcome browser flow", false, error.message);
} finally {
  try { ws?.close(); } catch {}
  edge.kill();
  await sleep(200);
  const failures = results.filter(result => !result.ok).length;
  console.log(`RESULT ${results.length - failures}/${results.length}`);
  process.exitCode = failures ? 1 : 0;
}
