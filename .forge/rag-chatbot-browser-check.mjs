import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createServer } from "node:net";

const siteUrl = process.env.RBI_CHATBOT_URL;
const trustChainUrl = process.env.TRUSTCHAIN_URL;
const edgePath = process.env.TC_EDGE || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
if (!siteUrl || !trustChainUrl) throw new Error("RBI_CHATBOT_URL and TRUSTCHAIN_URL are required");

async function freePort() {
  const probe = createServer();
  await new Promise((resolve, reject) => probe.once("error", reject).listen(0, "127.0.0.1", resolve));
  const port = probe.address().port;
  await new Promise(resolve => probe.close(resolve));
  return port;
}

async function waitFor(fn, timeout = 15000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    try {
      const value = await fn();
      if (value) return value;
    } catch {}
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw new Error("Timed out waiting for chatbot browser state");
}

const cdpPort = await freePort();
const profile = mkdtempSync(join(tmpdir(), "trustchain-rag-browser-"));
let edge;
let socket;
let sequence = 0;
const pending = new Map();
const errors = [];

function send(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const response = await send("Runtime.evaluate", {
    expression,
    returnByValue: true,
    awaitPromise: true,
    userGesture: true,
  });
  if (response.exceptionDetails) throw new Error(response.exceptionDetails.text);
  return response.result?.value;
}

try {
  edge = spawn(edgePath, [
    "--headless=new",
    "--disable-gpu",
    "--disable-sync",
    "--no-first-run",
    "--no-default-browser-check",
    `--remote-debugging-port=${cdpPort}`,
    "--remote-allow-origins=*",
    `--user-data-dir=${profile}`,
    siteUrl,
  ], { stdio: "ignore" });

  const target = await waitFor(async () => {
    const response = await fetch(`http://127.0.0.1:${cdpPort}/json/list`);
    return (await response.json()).find(item => item.type === "page" && item.url.startsWith(siteUrl));
  });
  socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve, { once: true });
    socket.addEventListener("error", reject, { once: true });
  });
  socket.addEventListener("message", event => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      const task = pending.get(message.id);
      pending.delete(message.id);
      if (message.error) task.reject(new Error(message.error.message));
      else task.resolve(message.result);
    }
    if (message.method === "Runtime.exceptionThrown") errors.push(message.params.exceptionDetails.text);
  });

  await send("Runtime.enable");
  await send("Page.enable");
  await send("Page.navigate", { url: siteUrl });
  await waitFor(async () => (await evaluate("document.readyState")) === "complete");
  const page = await evaluate("JSON.stringify({ title: document.title, heading: document.querySelector('h1')?.textContent, form: !!document.querySelector('#chat-form'), input: !!document.querySelector('#question'), send: !!document.querySelector('#send') })");
  const pageState = JSON.parse(page);
  if (!pageState.form || !pageState.input || !pageState.send || !pageState.heading) {
    throw new Error(`Chat page did not initialize: ${JSON.stringify(pageState)}`);
  }

  await evaluate(`(() => {
    const field = document.querySelector('#question');
    field.value = 'What are the permitted contact hours in the RBI circular?';
    document.querySelector('#chat-form').requestSubmit();
    return true;
  })()`);
  await waitFor(async () => await evaluate("document.querySelector('#trace-status a')?.href || ''"));
  const result = JSON.parse(await evaluate("JSON.stringify({ answer: document.querySelector('.message.assistant div')?.textContent, status: document.querySelector('#trace-status')?.textContent, href: document.querySelector('#trace-status a')?.href, metrics: Array.from(document.querySelectorAll('#stage-list dt'), item => item.textContent) })"));
  if (!result.answer?.trim() || !result.status.includes("complete")) {
    throw new Error(`Chat UI did not complete: ${JSON.stringify(result)}`);
  }
  if (result.href !== `${trustChainUrl}/`) {
    throw new Error(`Trace link used ${result.href}, expected ${trustChainUrl}/`);
  }
  if (!result.metrics.includes("TrustChain capture") || !result.metrics.includes("Request total")) {
    throw new Error(`Expected request/capture timings were not rendered: ${JSON.stringify(result.metrics)}`);
  }
  if (errors.length) throw new Error(`Browser exceptions: ${errors.join(" | ")}`);

  console.log(`PASS: headless Edge submitted a synthetic chat turn and linked to the configured TrustChain viewer ${result.href}`);
  console.log(`PASS: assistant reply, ${result.metrics.length} metric rows, metadata-only trace status, and no uncaught browser exceptions`);
} finally {
  socket?.close();
  if (edge && edge.exitCode === null) {
    edge.kill();
    await new Promise(resolve => {
      if (edge.exitCode !== null) return resolve();
      edge.once("exit", resolve);
      setTimeout(resolve, 5000).unref();
    });
  }
  rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}
