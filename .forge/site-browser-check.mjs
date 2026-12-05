import { spawn } from "node:child_process";
import { createServer } from "node:net";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const ROOT = resolve(import.meta.dirname, "..");
const EDGE = process.env.TC_EDGE || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const checks = [];
const errors = [];
const badResponses = [];
const requestDetails = new Map();
let server;
let edge;
let socket;
let profile;

async function freePort() {
  const probe = createServer();
  await new Promise((ok, fail) => probe.once("error", fail).listen(0, "127.0.0.1", ok));
  const port = probe.address().port;
  await new Promise((ok) => probe.close(ok));
  return port;
}

async function waitFor(read, timeout = 15000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    try {
      const value = await read();
      if (value) return value;
    } catch {}
    await new Promise((resolveWait) => setTimeout(resolveWait, 150));
  }
  throw new Error("Timed out waiting for the static site or browser");
}

function check(name, passed, detail = "") {
  checks.push(Boolean(passed));
  console.log(`${passed ? "PASS" : "FAIL"} ${name}${detail ? ` — ${detail}` : ""}`);
}

try {
  const httpPort = await freePort();
  const cdpPort = await freePort();
  const siteUrl = `http://127.0.0.1:${httpPort}/`;
  const cdpUrl = `http://127.0.0.1:${cdpPort}`;
  profile = mkdtempSync(join(tmpdir(), "trustchain-site-edge-"));

  server = spawn("python", ["-m", "http.server", String(httpPort), "--bind", "127.0.0.1"], { cwd: ROOT, stdio: "ignore" });
  await waitFor(async () => {
    const response = await fetch(siteUrl);
    await response.arrayBuffer();
    return response.status === 200;
  });

  edge = spawn(EDGE, [
    "--headless=new", "--disable-gpu", "--disable-sync", "--no-first-run", "--no-default-browser-check",
    `--remote-debugging-port=${cdpPort}`, "--remote-allow-origins=*", `--user-data-dir=${profile}`, siteUrl,
  ], { stdio: "ignore" });

  const page = await waitFor(async () => {
    const response = await fetch(`${cdpUrl}/json/list`);
    if (!response.ok) {
      await response.arrayBuffer();
      return null;
    }
    return (await response.json()).find((target) => target.type === "page" && target.url.startsWith(siteUrl));
  });

  socket = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((ok, fail) => {
    socket.addEventListener("open", ok, { once: true });
    socket.addEventListener("error", fail, { once: true });
  });

  let commandId = 0;
  const pending = new Map();
  socket.addEventListener("message", (event) => {
    const message = JSON.parse(String(event.data));
    if (message.id) {
      const waiter = pending.get(message.id);
      if (!waiter) return;
      pending.delete(message.id);
      if (message.error) waiter.reject(new Error(message.error.message));
      else waiter.resolve(message.result);
      return;
    }
    if (message.method === "Runtime.exceptionThrown") errors.push(message.params.exceptionDetails.text);
    if (message.method === "Network.requestWillBeSent") {
      const { requestId, request, initiator } = message.params;
      const frame = initiator.stack?.callFrames?.[0];
      requestDetails.set(requestId, `${initiator.type}${frame ? ` at ${frame.url}:${frame.lineNumber + 1}` : ""}`);
    }
    if (message.method === "Network.responseReceived" && message.params.response.status >= 400) {
      const detail = requestDetails.get(message.params.requestId);
      badResponses.push(`${message.params.response.status} ${message.params.response.url}${detail ? ` (initiated by ${detail})` : ""}`);
    }
  });

  function send(method, params = {}) {
    const id = ++commandId;
    return new Promise((ok, fail) => {
      pending.set(id, { resolve: ok, reject: fail });
      socket.send(JSON.stringify({ id, method, params }));
    });
  }

  async function evaluate(expression) {
    const response = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true, userGesture: true });
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.text);
    return response.result?.value;
  }

  await send("Runtime.enable");
  await send("Network.enable");
  await send("Page.enable");
  await send("Page.navigate", { url: siteUrl });
  await waitFor(async () => (await evaluate("document.readyState")) === "complete");

  const pageInfo = JSON.parse(await evaluate("JSON.stringify({ title: document.title, h1: document.querySelectorAll('h1').length, copyButtons: document.querySelectorAll('[data-copy]').length, targetsExist: Array.from(document.querySelectorAll('[data-copy]')).every(button => document.getElementById(button.dataset.copy)) })"));
  check("page has the TrustChain title, one h1, and working copy targets", pageInfo.title.startsWith("TrustChain") && pageInfo.h1 === 1 && pageInfo.copyButtons >= 5 && pageInfo.targetsExist, JSON.stringify(pageInfo));
  const sectionRhythm = JSON.parse(await evaluate("JSON.stringify(['.how-section', '.install-section', '.quickstart-section', '.capabilities-section', '.docs-section'].map(selector => getComputedStyle(document.querySelector(selector)).paddingBlockStart))"));
  check("landing content sections share a consistent spacing rhythm", new Set(sectionRhythm).size === 1, JSON.stringify(sectionRhythm));

  const docRoutes = JSON.parse(await evaluate("JSON.stringify(Array.from(document.querySelectorAll('.doc-row'), link => ({ href: link.getAttribute('href'), status: 200 })))"));
  const docStatuses = await evaluate("Promise.all(Array.from(document.querySelectorAll('.doc-row')).map(async link => (await fetch(link.href)).status)).then(JSON.stringify)").then(JSON.parse);
  const developerDocSlugs = new Set(["getting-started", "agent-guide", "developer-guide", "typescript-sdk", "python-sdk", "api-design", "trace-contract", "schema", "threat-model"]);
  const linkedDocSlugs = docRoutes.map((route) => new URL(route.href, siteUrl).searchParams.get("page"));
  check("landing docs section links only to developer pages and resolves over HTTP", linkedDocSlugs.length === developerDocSlugs.size && linkedDocSlugs.every((slug) => developerDocSlugs.has(slug)) && docStatuses.every((status) => status === 200), JSON.stringify({ routes: linkedDocSlugs, statuses: docStatuses }));
  const footerInfo = JSON.parse(await evaluate("JSON.stringify({ groups: document.querySelectorAll('.footer-group').length, links: Array.from(document.querySelectorAll('.footer-group a'), link => link.getAttribute('href')), status: document.querySelector('.footer-note')?.textContent })"));
  check("landing page has grouped footer navigation and truthful package status", footerInfo.groups === 3 && footerInfo.links.every((href) => href.startsWith('docs/?page=')) && footerInfo.status.includes('pending'), JSON.stringify(footerInfo));

  await evaluate(`Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: async (value) => { window.__copiedText = value; } } }); document.querySelector('[data-copy="ts-build"]').click()`);
  await waitFor(async () => (await evaluate("window.__copiedText !== undefined")) === true);
  const copyResult = JSON.parse(await evaluate("JSON.stringify({ copied: window.__copiedText, expected: document.getElementById('ts-build').textContent, status: document.querySelector('.copy-status').textContent })"));
  check("copy button sends the exact command text and announces success", copyResult.copied === copyResult.expected && copyResult.status === "Code copied to clipboard.");
  await evaluate(`document.querySelector('[data-copy="ts-tarball-install"]').click()`);
  await waitFor(async () => (await evaluate("window.__copiedText === document.getElementById('ts-tarball-install').textContent")) === true);
  check("local npm tarball install command is copyable", await evaluate("window.__copiedText") === "npm install ./trustchain-ai-0.2.0.tgz");

  await send("Page.navigate", { url: `${siteUrl}docs/?page=getting-started` });
  await waitFor(async () => (await evaluate("document.readyState === 'complete' && document.querySelector('#markdown-content h1')?.textContent.includes('Get started') && document.querySelector('#markdown-content[aria-busy=\\\"false\\\"]') !== null")) === true);
  const docsInfo = JSON.parse(await evaluate("JSON.stringify({ title: document.title, h1: document.querySelectorAll('#markdown-content h1').length, sidebarLinks: document.querySelectorAll('.sidebar-link').length, sidebarRoutes: Array.from(document.querySelectorAll('.sidebar-link'), link => link.dataset.docRoute), tocLinks: document.querySelectorAll('#table-of-contents a').length, source: document.querySelector('#source-link').pathname, route: location.pathname + location.search, codeCopy: document.querySelectorAll('.code-copy').length, unsafeNodes: document.querySelectorAll('#markdown-content script, #markdown-content iframe, #markdown-content [onerror]').length, internalDocLinks: document.querySelectorAll('#markdown-content a[data-doc-route]').length, codeTranslationDisabled: Array.from(document.querySelectorAll('#markdown-content code')).every(code => code.getAttribute('translate') === 'no') })"));
  const excludedDocSlugs = ["benchmark", "verification", "submission-checklist", "project-readme", "product-requirements"];
  check("docs portal exposes only the curated developer catalog", docsInfo.sidebarLinks === 11 && !excludedDocSlugs.some((slug) => docsInfo.sidebarRoutes.includes(slug)), JSON.stringify({ count: docsInfo.sidebarLinks, routes: docsInfo.sidebarRoutes }));
  check("docs subroute renders the quickstart with outline, source link, safe markup, and untranslated code", docsInfo.title.includes('Get started') && docsInfo.h1 === 1 && docsInfo.tocLinks > 0 && docsInfo.source.endsWith('/docs/getting-started.md') && docsInfo.route === '/docs/?page=getting-started' && docsInfo.codeCopy > 0 && docsInfo.unsafeNodes === 0 && docsInfo.internalDocLinks > 0 && docsInfo.codeTranslationDisabled, JSON.stringify(docsInfo));
  const llmsInfo = JSON.parse(await evaluate("fetch('/llms.txt').then(async response => JSON.stringify({ status: response.status, text: await response.text() }))"));
  check("agent discovery index is served and points to the MCP guide", llmsInfo.status === 200 && llmsInfo.text.includes('docs/agent-guide.md') && llmsInfo.text.includes('trustchain://docs/agent-guide'));
  const codeThemeInfo = JSON.parse(await evaluate("(() => { const code = document.querySelector('#markdown-content pre code.language-python'); const frame = code?.closest('.code-frame'); const tokenColor = (selector) => { const token = code?.querySelector(selector); return token ? getComputedStyle(token).color : null; }; return JSON.stringify({ label: frame?.querySelector('.code-language')?.textContent, keyword: tokenColor('.syntax-keyword'), string: tokenColor('.syntax-string'), fn: tokenColor('.syntax-function'), base: code ? getComputedStyle(code).color : null, panel: frame ? getComputedStyle(frame).backgroundColor : null }); })()"));
  check("fenced examples use a dark code panel, language label, and distinct syntax colors", codeThemeInfo.label === 'Python' && codeThemeInfo.keyword && codeThemeInfo.string && codeThemeInfo.fn && codeThemeInfo.keyword !== codeThemeInfo.base && codeThemeInfo.string !== codeThemeInfo.base && codeThemeInfo.fn !== codeThemeInfo.base && codeThemeInfo.panel !== 'rgb(255, 255, 255)', JSON.stringify(codeThemeInfo));
  check("docs article uses the intended reading width", await evaluate("getComputedStyle(document.querySelector('.article-column')).maxWidth === '780px'") === true);
  const docsControlLabels = JSON.parse(await evaluate("JSON.stringify({ shortcut: document.querySelector('.search-trigger kbd').textContent.trim(), mobileToc: document.querySelector('.mobile-toc summary').textContent.trim() })"));
  check("search shortcut and mobile TOC labels stay inside their controls", docsControlLabels.shortcut === "Ctrl K" && docsControlLabels.mobileToc === "On this page", JSON.stringify(docsControlLabels));
  const colorPairs = JSON.parse(await evaluate("JSON.stringify({ text: ['.markdown-body p', '.markdown-body a', '.sidebar-link'].map(selector => { const element = document.querySelector(selector); return { selector, foreground: getComputedStyle(element).color, background: getComputedStyle(document.body).backgroundColor }; }), controls: ['.search-trigger', '.code-copy', '.utility-button'].map(selector => { const element = document.querySelector(selector); const style = getComputedStyle(element); return { selector, border: style.borderTopColor, background: style.backgroundColor === 'rgba(0, 0, 0, 0)' ? getComputedStyle(document.body).backgroundColor : style.backgroundColor }; }) })"));
  const luminance = (color) => color.match(/[0-9.]+/g).slice(0, 3).map(Number).map((channel) => { const value = channel / 255; return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4; }).reduce((sum, value, index) => sum + value * [0.2126, 0.7152, 0.0722][index], 0);
  const contrastRatio = (foreground, background) => { const [lighter, darker] = [luminance(foreground), luminance(background)].sort((a, b) => b - a); return (lighter + 0.05) / (darker + 0.05); };
  const textRatios = colorPairs.text.map((pair) => contrastRatio(pair.foreground, pair.background));
  const boundaryRatios = colorPairs.controls.map((pair) => contrastRatio(pair.border, pair.background));
  const syntaxRatios = [codeThemeInfo.keyword, codeThemeInfo.string, codeThemeInfo.fn].map((foreground) => contrastRatio(foreground, codeThemeInfo.panel));
  check("docs text meets 4.5:1 and key control boundaries meet 3:1", textRatios.every((ratio) => ratio >= 4.5) && boundaryRatios.every((ratio) => ratio >= 3), JSON.stringify({ textMinimum: Math.min(...textRatios).toFixed(2), boundaryMinimum: Math.min(...boundaryRatios).toFixed(2) }));
  check("highlighted code tokens meet 4.5:1 contrast", syntaxRatios.every((ratio) => ratio >= 4.5), JSON.stringify(syntaxRatios.map((ratio) => ratio.toFixed(2))));
  await send("Page.reload", { ignoreCache: true });
  await waitFor(async () => (await evaluate("document.readyState === 'complete' && location.search.includes('page=getting-started') && document.querySelector('#markdown-content h1')?.textContent.includes('Get started')")) === true);
  check("direct docs route survives refresh", await evaluate("location.pathname === '/docs/' && location.search === '?page=getting-started'") === true);

  const unknownDocUrl = new URL('docs/', siteUrl);
  unknownDocUrl.searchParams.set('page', '../../requirements/01-prd.md');
  await send("Page.navigate", { url: unknownDocUrl.href });
  await waitFor(async () => (await evaluate("document.readyState === 'complete' && document.querySelector('#article-error h2')?.textContent.includes('index')")) === true);
  const unknownDocInfo = JSON.parse(await evaluate("JSON.stringify({ title: document.title, route: new URL(location.href).searchParams.get('page'), error: document.querySelector('#article-error h2').textContent, sourceHidden: document.querySelector('#source-link').hidden, unlistedFetch: performance.getEntriesByType('resource').some(entry => new URL(entry.name).pathname === '/requirements/01-prd.md') })"));
  check("unknown docs slugs show a safe not-found state without arbitrary fetches", unknownDocInfo.title.includes('Page not found') && unknownDocInfo.route === '../../requirements/01-prd.md' && unknownDocInfo.error.includes('index') && unknownDocInfo.sourceHidden && !unknownDocInfo.unlistedFetch, JSON.stringify(unknownDocInfo));
  const removedDocUrl = new URL('docs/', siteUrl);
  removedDocUrl.searchParams.set('page', 'benchmark');
  await send("Page.navigate", { url: removedDocUrl.href });
  await waitFor(async () => (await evaluate("document.querySelector('#article-error h2')?.textContent.includes('index')")) === true);
  check("removed project/metrics docs are not fetchable as portal pages", await evaluate("document.title.includes('Page not found') && !performance.getEntriesByType('resource').some(entry => new URL(entry.name).pathname === '/docs/benchmark.md')") === true);

  await send("Page.navigate", { url: `${siteUrl}docs/?page=getting-started` });
  await waitFor(async () => (await evaluate("document.querySelector('#markdown-content h1')?.textContent.includes('Get started')")) === true);

  await evaluate("document.querySelector('.sidebar-link[data-doc-route=\\\"api-design\\\"]').click()");
  await waitFor(async () => (await evaluate("location.search.includes('page=api-design') && document.querySelector('#markdown-content .table-scroll') !== null")) === true);
  check("sidebar and section navigation update for the API reference", await evaluate("document.querySelector('.sidebar-link[data-doc-route=\\\"api-design\\\"]').getAttribute('aria-current') === 'page' && Array.from(document.querySelectorAll('.docs-section-nav a[data-doc-pages]')).some(link => link.dataset.docPages.split(',').includes('api-design') && link.getAttribute('aria-current') === 'page') && document.querySelectorAll('#table-of-contents a').length > 0") === true);
  await evaluate("history.back()");
  await waitFor(async () => (await evaluate("location.search.includes('page=getting-started') && document.querySelector('#markdown-content h1')?.textContent.includes('Get started')")) === true);
  await evaluate("history.forward()");
  await waitFor(async () => (await evaluate("location.search.includes('page=api-design') && document.querySelector('#markdown-content .table-scroll') !== null")) === true);
  check("browser back and forward restore the selected document", await evaluate("location.search.includes('page=api-design')") === true);

  await evaluate("Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (value) => { window.__copiedDocsText = value; } } }); document.querySelector('#copy-page-link').click()");
  await waitFor(async () => (await evaluate("window.__copiedDocsText !== undefined")) === true);
  check("copy page action copies a permalink", await evaluate("window.__copiedDocsText === location.href && document.querySelector('#copy-announcement').textContent === 'Page link copied.'") === true);
  await evaluate("document.querySelector('.code-copy').click()");
  await waitFor(async () => (await evaluate("window.__copiedDocsText && document.querySelector('.code-copy').textContent === 'Copied'")) === true);
  check("Markdown code blocks copy their exact source text", await evaluate("window.__copiedDocsText === document.querySelector('#markdown-content pre code').textContent") === true);

  await evaluate("document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', ctrlKey: true, bubbles: true }))");
  check("Ctrl+K opens the native search dialog", await evaluate("document.querySelector('#docs-search').open && document.activeElement.id === 'docs-search-input'") === true);
  check("search dialog close control meets 44px touch size", await evaluate("document.querySelector('.search-close').getBoundingClientRect().height >= 44") === true);
  const searchA11y = JSON.parse(await evaluate("JSON.stringify({ triggerLabel: document.querySelector('#open-search').getAttribute('aria-label'), inputName: document.querySelector('#docs-search-input').getAttribute('name'), inputRole: document.querySelector('#docs-search-input').getAttribute('role'), listRole: document.querySelector('#search-results').getAttribute('role'), expanded: document.querySelector('#docs-search-input').getAttribute('aria-expanded'), focusRing: getComputedStyle(document.querySelector('.search-field-wrap')).boxShadow })"));
  check("search has an accessible mobile name, named combobox/listbox semantics, and visible focus", searchA11y.triggerLabel === 'Search developer documentation' && searchA11y.inputName === 'docs-query' && searchA11y.inputRole === 'combobox' && searchA11y.listRole === 'listbox' && searchA11y.expanded === 'true' && searchA11y.focusRing.includes('3px'), JSON.stringify(searchA11y));
  await evaluate("document.querySelector('#docs-search-input').value = 'SDK'; document.querySelector('#docs-search-input').dispatchEvent(new Event('input', { bubbles: true }))");
  await waitFor(async () => (await evaluate("document.querySelectorAll('#search-results [role=\\\"option\\\"]').length >= 2")) === true);
  await evaluate("document.querySelector('#docs-search-input').dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowUp', bubbles: true }))");
  const arrowUpInfo = JSON.parse(await evaluate("JSON.stringify({ options: Array.from(document.querySelectorAll('#search-results [role=\\\"option\\\"]'), option => ({ id: option.id, selected: option.getAttribute('aria-selected') })), active: document.querySelector('#docs-search-input').getAttribute('aria-activedescendant') })"));
  check("initial ArrowUp selects the final accessible search option", arrowUpInfo.options.at(-1)?.id === arrowUpInfo.active && arrowUpInfo.options.at(-1)?.selected === 'true', JSON.stringify(arrowUpInfo));
  await evaluate("document.querySelector('#docs-search-input').value = 'MCP gotchas'; document.querySelector('#docs-search-input').dispatchEvent(new Event('input', { bubbles: true }))");
  await waitFor(async () => (await evaluate("document.querySelector('#search-results [data-slug=\\\"agent-guide\\\"]') !== null")) === true);
  const searchInfo = JSON.parse(await evaluate("JSON.stringify({ matches: document.querySelectorAll('#search-results [data-slug]').length, status: document.querySelector('#search-status').textContent })"));
  check("search indexes curated developer guidance", searchInfo.matches > 0 && searchInfo.status.includes('matching'), JSON.stringify(searchInfo));
  await evaluate("document.querySelector('#search-results [data-slug=\\\"agent-guide\\\"]').click()");
  await waitFor(async () => (await evaluate("location.search.includes('page=agent-guide') && document.querySelector('#markdown-content h1')?.textContent.includes('Agent guide')")) === true);
  check("agent guide route exposes MCP setup and gotchas", await evaluate("document.title.includes('Agents & MCP') && document.querySelector('#markdown-content').textContent.includes('trustchain://docs/agent-guide') && !document.querySelector('#docs-search').open") === true);

  const sanitizerResult = await evaluate("(() => { const box = document.createElement('div'); box.innerHTML = DOMPurify.sanitize('<img onerror=alert(1)><script>alert(2)</script><a href=\\\"javascript:alert(3)\\\">bad</a>'); return box.querySelector('script, img[onerror], a[href^=\\\"javascript:\\\"]') === null; })()");
  check("local sanitizer strips script, event-handler, and javascript URL payloads", sanitizerResult === true);

  for (const width of [1440, 1024, 768, 390, 320]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: false });
    const dimensions = JSON.parse(await evaluate("JSON.stringify({ viewport: document.documentElement.clientWidth, page: document.documentElement.scrollWidth, menu: getComputedStyle(document.querySelector('.top-mobile-menu')).display, toc: getComputedStyle(document.querySelector('.mobile-toc')).display })"));
    check(`${width}px docs layout has no page overflow`, dimensions.page <= dimensions.viewport, JSON.stringify(dimensions));
  }
  await send("Emulation.setDeviceMetricsOverride", { width: 320, height: 800, deviceScaleFactor: 1, mobile: false });
  await evaluate("document.querySelector('#sidebar-disclosure summary').click()");
  check("mobile docs sidebar opens with its native disclosure control", await evaluate("document.querySelector('#sidebar-disclosure').open") === true);
  const mobileTouchTargets = JSON.parse(await evaluate("JSON.stringify(Array.from(document.querySelectorAll('#sidebar-disclosure summary, .sidebar-link, .docs-section-nav a, .top-mobile-menu summary, .search-trigger, #copy-page-link, #source-link, .mobile-toc summary, #markdown-content .code-copy, .docs-footer-brand, .docs-footer nav a')).filter(element => element.getClientRects().length).map(element => ({ label: element.getAttribute('aria-label') || element.textContent.trim().slice(0, 30), height: Math.round(element.getBoundingClientRect().height) })))"));
  check("visible mobile docs controls and navigation meet 44px touch size", mobileTouchTargets.every((target) => target.height >= 44), JSON.stringify(mobileTouchTargets));
  await evaluate("document.querySelector('.top-mobile-menu summary').click()");
  check("mobile docs menu links meet 44px touch size", await evaluate("Array.from(document.querySelectorAll('.top-mobile-menu nav a')).every(link => link.getBoundingClientRect().height >= 44)") === true);
  await evaluate("document.querySelector('.top-mobile-menu summary').click()");
  await evaluate("document.querySelector('.mobile-toc summary').click()");
  check("mobile article outline links meet 44px touch size", await evaluate("Array.from(document.querySelectorAll('.mobile-toc a')).every(link => link.getBoundingClientRect().height >= 44)") === true);
  await evaluate("document.querySelector('.mobile-toc summary').click()");
  await evaluate("document.querySelector('.sidebar-link[data-doc-route=\\\"python-sdk\\\"]').click()");
  await waitFor(async () => (await evaluate("location.search.includes('page=python-sdk') && document.querySelector('#markdown-content h1')?.textContent.includes('Python')")) === true);
  check("mobile route selection closes the sidebar and moves focus to the article", await evaluate("!document.querySelector('#sidebar-disclosure').open && document.activeElement.id === 'article'") === true);
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  check("docs portal uses instant scroll for keyboard navigation", await evaluate("getComputedStyle(document.documentElement).scrollBehavior === 'auto'") === true);

  await send("Page.navigate", { url: siteUrl });
  await waitFor(async () => (await evaluate("document.readyState === 'complete' && document.querySelector('.site-footer') !== null")) === true);
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
  const desktopWidth = JSON.parse(await evaluate("JSON.stringify({ viewport: document.documentElement.clientWidth, page: document.documentElement.scrollWidth })"));
  check("1440px layout has no horizontal overflow", desktopWidth.page <= desktopWidth.viewport, JSON.stringify(desktopWidth));

  await send("Emulation.setDeviceMetricsOverride", { width: 768, height: 900, deviceScaleFactor: 1, mobile: false });
  const tabletWidth = JSON.parse(await evaluate("JSON.stringify({ viewport: document.documentElement.clientWidth, page: document.documentElement.scrollWidth })"));
  check("768px layout has no horizontal overflow", tabletWidth.page <= tabletWidth.viewport, JSON.stringify(tabletWidth));

  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: false });
  const phoneWidth = JSON.parse(await evaluate("JSON.stringify({ viewport: document.documentElement.clientWidth, page: document.documentElement.scrollWidth, menuOpen: document.querySelector('.mobile-nav').open, menuPosition: getComputedStyle(document.querySelector('.mobile-nav nav')).position, menuRect: (() => { const r = document.querySelector('.mobile-nav nav').getBoundingClientRect(); return {left: Math.round(r.left), right: Math.round(r.right)}; })(), overflow: Array.from(document.querySelectorAll('body *')).map(element => ({element, rect: element.getBoundingClientRect()})).filter(({element, rect}) => !element.closest('pre') && (rect.right > document.documentElement.clientWidth + 1 || rect.left < -1)).map(({element, rect}) => ({tag: element.tagName, className: element.className, id: element.id, href: element.getAttribute('href'), text: element.textContent.trim().slice(0, 80), left: Math.round(rect.left), right: Math.round(rect.right), width: Math.round(rect.width)})).slice(0, 12) })"));
  check("390px phone layout has no horizontal overflow", phoneWidth.page <= phoneWidth.viewport && phoneWidth.overflow.length === 0, JSON.stringify(phoneWidth));

  await send("Emulation.setDeviceMetricsOverride", { width: 320, height: 800, deviceScaleFactor: 1, mobile: false });
  const mobileWidth = JSON.parse(await evaluate("JSON.stringify({ viewport: document.documentElement.clientWidth, page: document.documentElement.scrollWidth, menuOpen: document.querySelector('.mobile-nav').open, menuPosition: getComputedStyle(document.querySelector('.mobile-nav nav')).position, menuRect: (() => { const r = document.querySelector('.mobile-nav nav').getBoundingClientRect(); return {left: Math.round(r.left), right: Math.round(r.right)}; })(), navVisible: getComputedStyle(document.querySelector('.mobile-nav')).display !== 'none', copyButtonsReachable: Array.from(document.querySelectorAll('.copy-button')).every(button => { const rect = button.getBoundingClientRect(); return rect.width >= 44 && rect.height >= 44; }), overflow: Array.from(document.querySelectorAll('body *')).map(element => ({element, rect: element.getBoundingClientRect()})).filter(({element, rect}) => !element.closest('pre') && (rect.right > document.documentElement.clientWidth + 1 || rect.left < -1)).map(({element, rect}) => ({tag: element.tagName, className: element.className, id: element.id, href: element.getAttribute('href'), text: element.textContent.trim().slice(0, 80), left: Math.round(rect.left), right: Math.round(rect.right), width: Math.round(rect.width)})).slice(0, 12) })"));
  check("320px layout has no overflow, mobile navigation, and 44px copy targets", mobileWidth.page <= mobileWidth.viewport && mobileWidth.overflow.length === 0 && mobileWidth.navVisible && mobileWidth.copyButtonsReachable, JSON.stringify(mobileWidth));
  const mobileSectionRhythm = JSON.parse(await evaluate("JSON.stringify(['.how-section', '.install-section', '.quickstart-section', '.capabilities-section', '.docs-section'].map(selector => Math.round(parseFloat(getComputedStyle(document.querySelector(selector)).paddingBlockStart))) )"));
  check("320px landing sections use the compact spacing rhythm", mobileSectionRhythm.every((spacing) => spacing === 56), JSON.stringify(mobileSectionRhythm));
  await evaluate("document.querySelector('.mobile-nav summary').click()");
  check("mobile navigation opens from its native summary control", await evaluate("document.querySelector('.mobile-nav').open") === true);
  const menuBounds = JSON.parse(await evaluate("JSON.stringify({ viewport: document.documentElement.clientWidth, links: Array.from(document.querySelectorAll('.mobile-nav nav a')).map(link => { const rect = link.getBoundingClientRect(); return { href: link.getAttribute('href'), left: Math.round(rect.left), right: Math.round(rect.right), height: Math.round(rect.height) }; }) })"));
  check("open mobile navigation links stay within the viewport and meet touch size", menuBounds.links.every((link) => link.left >= 0 && link.right <= menuBounds.viewport && link.height >= 44), JSON.stringify(menuBounds));
  const siteTouchTargets = JSON.parse(await evaluate("JSON.stringify(Array.from(document.querySelectorAll('.brand, .desktop-nav a, .header-cta, .mobile-nav summary, .mobile-nav nav a, .doc-row, .footer-group a')).filter(element => element.getClientRects().length).map(element => ({ label: element.textContent.trim().slice(0, 32), height: Math.round(element.getBoundingClientRect().height) })))"));
  check("visible landing navigation, docs, and footer links meet 44px touch size", siteTouchTargets.every((target) => target.height >= 44), JSON.stringify(siteTouchTargets));

  await send("Emulation.setEmulatedMedia",  { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  check("reduced-motion preference disables smooth scrolling", await evaluate("getComputedStyle(document.documentElement).scrollBehavior") === "auto");

  await waitFor(() => new Promise((resolveWait) => setTimeout(() => resolveWait(true), 300)));
  check("browser reports no page exceptions or HTTP errors", errors.length === 0 && badResponses.length === 0, JSON.stringify({ errors, badResponses }));
} catch (error) {
  console.error(error);
  process.exitCode = 1;
} finally {
  try { socket?.close(); } catch {}
  try { edge?.kill(); } catch {}
  try { server?.kill(); } catch {}
  try { if (profile) rmSync(profile, { recursive: true, force: true }); } catch {}
  const passed = checks.filter(Boolean).length;
  console.log(`SITE BROWSER CHECK: ${passed}/${checks.length} checks passed`);
  if (passed !== checks.length) process.exitCode = 1;
}
