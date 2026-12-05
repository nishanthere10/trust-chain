import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { createServer } from "node:net";

const BASE = process.argv[2];
const CASE_ID = process.argv[3];
const DECISION_ID = process.argv[4];
const GENERIC_ID = process.argv[5];
const SAMPLE_BEFORE = Number(process.argv[6]);
const SAMPLE_AFTER = Number(process.argv[7]);
const EXPECTED_SPANS = Number(process.argv[8]);
const TOKEN = process.env.TC_TEST_TOKEN || "";
const EDGE = process.env.TC_EDGE || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const results = [];
const browserErrors = [];
const badResponses = [];
const expectedAuthFailures = [];
const requests = [];
let ws;
let edge;
let nextId = 0;
const pending = new Map();

function check(name, ok, detail = "") {
  results.push(Boolean(ok));
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` — ${detail}` : ""}`);
}

async function freePort() {
  const server = createServer();
  await new Promise((resolve, reject) => server.once("error", reject).listen(0, "127.0.0.1", resolve));
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}

async function waitForTarget(port) {
  const deadline = Date.now() + 15000;
  while (Date.now() < deadline) {
    try {
      const pages = await fetch(`http://127.0.0.1:${port}/json/list`).then(response => response.json());
      const page = pages.find(item => item.type === "page");
      if (page) return page;
    } catch {}
    await sleep(100);
  }
  throw new Error("Edge did not expose a CDP page");
}

function send(method, params = {}) {
  const id = ++nextId;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const response = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (response.exceptionDetails) throw new Error(response.exceptionDetails.text || "Browser evaluation failed");
  return response.result?.value;
}

async function waitFor(expression, label, timeout = 20000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    try {
      const value = await evaluate(expression);
      if (value) return value;
    } catch {}
    await sleep(150);
  }
  throw new Error(`Timed out waiting for ${label}`);
}

async function keyPress(key, code, windowsVirtualKeyCode) {
  const params = { key, code, windowsVirtualKeyCode };
  await send("Input.dispatchKeyEvent", { type: "keyDown", ...params });
  await send("Input.dispatchKeyEvent", { type: "keyUp", ...params });
}

try {
  if (!BASE || !DECISION_ID || !GENERIC_ID || !Number.isInteger(SAMPLE_BEFORE) || !Number.isInteger(SAMPLE_AFTER)) {
    throw new Error("Expected server URL, decision/SDK trace IDs, and integer sample counts");
  }
  const cdpPort = await freePort();
  edge = spawn(EDGE, [
    "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
    `--remote-debugging-port=${cdpPort}`,
    `--user-data-dir=${join(tmpdir(), `tc-sdk-linked-${Date.now()}`)}`,
    "about:blank"
  ], { stdio: "ignore" });
  const page = await waitForTarget(cdpPort);
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = () => reject(new Error("Edge CDP websocket failed"));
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
      browserErrors.push(message.params.args.map(arg => arg.value || arg.description || "").join(" ").slice(0, 180));
    }
    if (message.method === "Network.requestWillBeSent") {
      const { url, method } = message.params.request;
      requests.push({ url, method });
    }
    if (message.method === "Network.responseReceived" && message.params.response.status >= 400 && message.params.response.url.startsWith(BASE)) {
      const detail = `${message.params.response.status} ${message.params.response.url}`;
      if (message.params.response.status === 401 && message.params.response.url.includes("/api/v1/debug/traces")) expectedAuthFailures.push(detail);
      else badResponses.push(detail);
    }
  };
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Page.enable");
  const directUrl = `${BASE}/?view=workbench&case=${encodeURIComponent(CASE_ID)}&decision_trace=${encodeURIComponent(DECISION_ID)}`;
  await send("Page.navigate", { url: directUrl });
  await waitFor("document.readyState === 'complete' && document.querySelector('#linked-decision-banner:not([hidden])')", "read-only linked decision route");
  await waitFor(`document.querySelector('#hero-title')?.innerText !== 'Loading saved decision…' && document.querySelector('#panel-outcome').innerText.includes('Outcome verification')`, "saved decision and outcome records");
  check("direct decision route does not invent SDK spans", await evaluate("document.querySelector('#span-list').innerText.includes('No SDK spans are linked')"));
  const directText = await evaluate("document.querySelector('#view-workbench').innerText");
  const directSyntheticLabel = await evaluate("document.querySelector('#global-data-label').innerText");
  check("direct decision deep link opens a saved, synthetic decision", directText.includes(DECISION_ID) && directSyntheticLabel.includes("SYNTHETIC"));
  check("direct decision route is read-only", await evaluate("document.querySelector('#whatif-bar').hidden === true"));
  check("initial route does not POST a new decision", requests.filter(request => request.method === "POST" && request.url.includes("/api/v1/decisions/run")).length === 0);

  for (const width of [320, 768, 1440]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width < 768 });
    const overflow = await evaluate("document.documentElement.scrollWidth > window.innerWidth");
    check(`linked decision has no horizontal overflow at ${width}px`, overflow === false);
  }
  await send("Emulation.clearDeviceMetricsOverride");

  await evaluate("document.querySelector('[data-view=traces]').click()");
  await waitFor("document.querySelector('#debug-traces-retry') || document.querySelector('#debug-trace-list [data-debug-trace-id]')", "trace list authorization state");
  if (await evaluate("Boolean(document.querySelector('#debug-traces-retry'))")) {
    await evaluate(`(() => { const input = document.querySelector('#debug-api-token'); input.value = ${JSON.stringify(TOKEN)}; input.dispatchEvent(new Event('input', { bubbles: true })); document.querySelector('#debug-traces-retry').click(); return true; })()`);
  }
  await waitFor("document.querySelector('#debug-trace-list [data-debug-trace-id]')", "authenticated generic trace list");
  await evaluate(`(() => { const item = [...document.querySelectorAll('#debug-trace-list [data-debug-trace-id]')].find(node => node.dataset.debugTraceId === ${JSON.stringify(GENERIC_ID)}); if (!item) throw new Error('SDK trace is not in the loaded trace list'); item.click(); return true; })()`);
  await waitFor(`document.querySelector('#debug-trace-detail .debug-summary') && document.querySelector('#debug-trace-detail').innerText.includes(${JSON.stringify(GENERIC_ID)})`, "selected SDK trace details");
  const linkedCta = await waitFor("document.querySelector('#debug-open-linked-decision')", "correlated decision link");
  check("SDK event resolves its distinct legacy decision ID", Boolean(linkedCta));
  check("decision link is a keyboard-operable anchor", await evaluate("document.querySelector('#debug-open-linked-decision')?.tagName === 'A'"));
  await evaluate("document.querySelector('#debug-open-linked-decision').focus()");
  await keyPress("Enter", "Enter", 13);
  await waitFor("document.querySelector('#linked-decision-banner:not([hidden])') && document.querySelector('#hero-title')?.innerText !== 'Loading saved decision…'", "linked decision opened from SDK trace");
  await waitFor(`document.querySelectorAll('#span-list .span-row').length === ${EXPECTED_SPANS}`, "actual API-returned stage spans");

  const banner = await evaluate("document.querySelector('#linked-decision-banner').innerText");
  check("viewer shows both IDs as separate records", banner.includes(DECISION_ID) && banner.includes(GENERIC_ID));
  check("viewer does not execute decisions while navigating", requests.filter(request => request.method === "POST" && request.url.includes("/api/v1/decisions/run")).length === 0);
  check("viewer does not append outcomes while navigating", requests.filter(request => request.method === "POST" && request.url.includes("/api/v1/outcomes")).length === 0);

  for (const [tab, expected] of [["overview", "confidence"], ["graph", "evidence"], ["ai", "drafted communication"], ["audit", "HMAC-SHA256"]]) {
    await evaluate(`document.querySelector('#tab-${tab}').click()`);
    await waitFor(`document.querySelector('#panel-${tab}').innerText.length > 0`, `${tab} panel content`);
    const text = await evaluate(`document.querySelector('#panel-${tab}').innerText`);
    check(`${tab} surface displays saved decision evidence`, text.toLowerCase().includes(expected.toLowerCase()), text.slice(0, 120));
  }
  const ruleShown = await evaluate(`document.querySelector('#view-workbench').innerText.includes('RBI/2026-27/223:454L')`);
  check("viewer displays the canonical RBI rule ID for the selected case", ruleShown);
  await evaluate("document.querySelector('#tab-outcome').click()");
  await waitFor("document.querySelector('#panel-outcome').innerText.includes('Outcome verification')", "outcome verification panel");
  const outcomeText = await evaluate("document.querySelector('#panel-outcome').innerText");
  check("outcome is explicitly labeled synthetic and verified", outcomeText.includes("Synthetic test outcome") && outcomeText.includes("Outcome verification: verified"), outcomeText.slice(0, 180));
  check("calibration delta is verified against the outcome ledger", outcomeText.includes(`Verified synthetic sample count for this recorded bucket: ${SAMPLE_BEFORE} → ${SAMPLE_AFTER}.`), outcomeText.slice(0, 240));

  await evaluate("document.querySelector('#linked-return-trace').click()");
  await waitFor(`document.querySelector('#view-traces').classList.contains('active') && document.querySelector('#debug-trace-detail').innerText.includes(${JSON.stringify(GENERIC_ID)})`, "return to original SDK trace");
  await evaluate("history.back()");
  await waitFor("document.querySelector('#view-workbench').classList.contains('active') && document.querySelector('#linked-decision-banner:not([hidden])')", "browser back restores saved decision route");
  check("browser back/forward restores the linked route without a new decision", requests.filter(request => request.method === "POST" && request.url.includes("/api/v1/decisions/run")).length === 0);
  await evaluate("history.forward()");
  await waitFor("document.querySelector('#view-traces').classList.contains('active')", "browser forward navigates to SDK traces", 5000);
  await waitFor(`[...document.querySelectorAll('#debug-trace-list [data-debug-trace-id]')].some(node => node.classList.contains('active') && node.dataset.debugTraceId === ${JSON.stringify(GENERIC_ID)}) && document.querySelector('#debug-trace-detail .debug-summary') && document.querySelector('#debug-trace-detail').innerText.includes(${JSON.stringify(GENERIC_ID)})`, "browser forward restores selected SDK trace and detail");

  await evaluate("history.back()");
  await waitFor("document.querySelector('#view-workbench').classList.contains('active') && document.querySelector('#linked-decision-banner:not([hidden])')", "saved decision restored for calibration CTA");
  await evaluate("document.querySelector('#tab-outcome').click()");
  await evaluate("document.querySelector('#panel-outcome [data-open-view=calibration]').click()");
  await waitFor("document.querySelector('#view-calibration').classList.contains('active')", "calibration view navigation", 5000);
  await waitFor("document.querySelector('#cal-view-body').innerText.includes('Outcome ledger: verified')", "verified outcome ledger", 20000);
  const calibrationText = await evaluate("document.querySelector('#cal-view-body').innerText");
  check("dynamic calibration CTA opens the real verified calibration view", calibrationText.includes("Outcome ledger: verified"));
  check("browser has no unexpected API failures", badResponses.length === 0, badResponses.join("; "));
  check("browser has no console errors", browserErrors.length === 0, browserErrors.join("; "));

  if (process.env.TC_VERIFY_ARTIFACT_DIR) {
    const screenshot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    const path = join(process.env.TC_VERIFY_ARTIFACT_DIR, `linked-decision-${Date.now()}.png`);
    writeFileSync(path, Buffer.from(screenshot.data, "base64"));
    console.log(`SCREENSHOT ${path}`);
  }
} catch (error) {
  check("SDK-linked decision browser flow", false, error.stack || error.message);
} finally {
  try { ws?.close(); } catch {}
  edge?.kill();
  await sleep(200);
  const failures = results.filter(ok => !ok).length;
  console.log(`EXPECTED_AUTH_FAILURES ${expectedAuthFailures.length}`);
  console.log(`RESULT ${results.length - failures}/${results.length}`);
  process.exitCode = failures ? 1 : 0;
}
