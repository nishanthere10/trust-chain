const catalog = [
  { id: "docs-index", title: "Developer docs", group: "Start here", description: "A focused map of setup, SDK, API, and security guidance.", source: "developer-docs.md" },
  { id: "getting-started", title: "Get started", group: "Start here", description: "Run Docket locally and capture your first explicit trace with the TrustChain SDK.", source: "getting-started.md" },
  { id: "agent-guide", title: "Agents & MCP", group: "Start here", description: "Agent integration modes, MCP resources, setup, and gotchas.", source: "agent-guide.md" },
  { id: "developer-guide", title: "Integration guide", group: "Guides", description: "Instrument SDK calls, record measured telemetry, and keep data safe.", source: "developer-guide.md" },
  { id: "typescript-sdk", title: "TypeScript SDK", group: "SDKs", description: "Install from the checkout and instrument an existing TypeScript app.", source: "../trustchain/packages/sdk-ts/README.md" },
  { id: "python-sdk", title: "Python SDK", group: "SDKs", description: "Install from the checkout and instrument an existing Python app.", source: "../trustchain/packages/sdk-py/README.md" },
  { id: "api-design", title: "Trace API", group: "Trace reference", description: "HTTP routes, payloads, authentication, and request limits.", source: "api-design.md" },
  { id: "trace-contract", title: "Trace event contract", group: "Trace reference", description: "Event fields, privacy defaults, signing, and retention.", source: "adr/0001-domain-agnostic-debug-traces.md" },
  { id: "schema", title: "Storage schema", group: "Trace reference", description: "Persisted trace records and integrity-chain behavior.", source: "schema.md" },
  { id: "rbi-rag-chatbot", title: "Local RAG example", group: "Examples", description: "Interactive RBI compliance RAG app instrumented with the TrustChain Python SDK.", source: "../apps/rbi-rag-chatbot/README.md" },
  { id: "linked-decision-example", title: "Linked decision example", group: "Examples", description: "Run and inspect the explicitly linked synthetic decision/outcome journey.", source: "../examples/rbi-decision-agent/README.md" },
  { id: "threat-model", title: "Security & privacy", group: "Security", description: "Data minimization, redaction limits, keys, and deployment boundaries.", source: "threat-model.md" }
];

const byId = new Map(catalog.map((entry) => [entry.id, entry]));
const portalBase = new URL("./", window.location.href);
const sourceToEntry = new Map(catalog.map((entry) => [new URL(entry.source, portalBase).pathname, entry]));
const sourceCache = new Map();
const elements = {
  nav: document.getElementById("docs-navigation"),
  content: document.getElementById("markdown-content"),
  status: document.getElementById("article-status"),
  error: document.getElementById("article-error"),
  errorMessage: document.getElementById("article-error-message"),
  breadcrumb: document.getElementById("breadcrumb-current"),
  source: document.getElementById("source-link"),
  toc: document.getElementById("table-of-contents"),
  mobileToc: document.getElementById("mobile-table-of-contents"),
  sidebar: document.getElementById("sidebar-disclosure"),
  tocDisclosure: document.getElementById("toc-disclosure"),
  mobileTocDisclosure: document.getElementById("mobile-toc"),
  copyAnnouncement: document.getElementById("copy-announcement"),
  searchDialog: document.getElementById("docs-search"),
  searchInput: document.getElementById("docs-search-input"),
  searchStatus: document.getElementById("search-status"),
  searchResults: document.getElementById("search-results"),
};
let activeEntry = null;
let renderGeneration = 0;
let announcementTimer;
let searchIndexPromise;
let searchGeneration = 0;
let searchMatches = [];
let selectedSearchIndex = -1;

function routeFor(id) {
  return `?page=${encodeURIComponent(id)}`;
}

function currentId() {
  return new URLSearchParams(window.location.search).get("page") || "docs-index";
}

function announce(message) {
  elements.copyAnnouncement.textContent = message;
  elements.copyAnnouncement.classList.add("is-visible");
  window.clearTimeout(announcementTimer);
  announcementTimer = window.setTimeout(() => elements.copyAnnouncement.classList.remove("is-visible"), 2200);
}

async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.append(textarea);
  textarea.select();
  const copied = document.execCommand("copy");
  textarea.remove();
  if (!copied) throw new Error("Clipboard access is unavailable");
}

function renderNavigation() {
  const groups = new Map();
  for (const entry of catalog) {
    if (!groups.has(entry.group)) groups.set(entry.group, []);
    groups.get(entry.group).push(entry);
  }
  const fragment = document.createDocumentFragment();
  for (const [groupName, entries] of groups) {
    const section = document.createElement("section");
    section.className = "sidebar-group";
    const heading = document.createElement("h2");
    heading.textContent = groupName;
    const list = document.createElement("ul");
    for (const entry of entries) {
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.className = "sidebar-link";
      link.href = routeFor(entry.id);
      link.dataset.docRoute = entry.id;
      link.textContent = entry.title;
      item.append(link);
      list.append(item);
    }
    section.append(heading, list);
    fragment.append(section);
  }
  elements.nav.replaceChildren(fragment);
}

async function loadSource(entry) {
  if (sourceCache.has(entry.id)) return sourceCache.get(entry.id);
  const request = fetch(new URL(entry.source, portalBase)).then(async (response) => {
    if (!response.ok) throw new Error(`The Markdown source returned HTTP ${response.status}.`);
    return response.text();
  });
  sourceCache.set(entry.id, request);
  try {
    return await request;
  } catch (error) {
    sourceCache.delete(entry.id);
    throw error;
  }
}

function updateActiveNavigation(id) {
  elements.nav.querySelectorAll("[data-doc-route]").forEach((link) => {
    if (link.dataset.docRoute === id) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  document.querySelectorAll(".docs-section-nav a[data-doc-pages]").forEach((link) => {
    if (link.dataset.docPages.split(",").includes(id)) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
}

function fixMarkdownLinks(entry) {
  const sourceUrl = new URL(entry.source, portalBase);
  for (const link of elements.content.querySelectorAll("a[href]")) {
    const rawHref = link.getAttribute("href");
    if (rawHref.startsWith("#")) {
      link.href = `${routeFor(entry.id)}${rawHref}`;
      link.dataset.docRoute = entry.id;
      continue;
    }
    let destination;
    try {
      destination = new URL(rawHref, sourceUrl);
    } catch {
      link.removeAttribute("href");
      continue;
    }
    if (destination.origin === window.location.origin) {
      const targetEntry = sourceToEntry.get(destination.pathname);
      if (targetEntry) {
        link.href = `${routeFor(targetEntry.id)}${destination.hash}`;
        link.dataset.docRoute = targetEntry.id;
      } else {
        link.href = destination.href;
      }
      continue;
    }
    if (destination.protocol === "http:" || destination.protocol === "https:") {
      link.href = destination.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    } else if (destination.protocol === "mailto:") {
      link.href = destination.href;
    } else {
      link.removeAttribute("href");
    }
  }
}

function buildTableOfContents() {
  const headings = [...elements.content.querySelectorAll("h2, h3")];
  const createLinks = (target) => {
    target.replaceChildren();
    if (!headings.length) {
      const empty = document.createElement("p");
      empty.className = "toc-empty";
      empty.textContent = "No section headings in this document.";
      target.append(empty);
      return;
    }
    for (const heading of headings) {
      const link = document.createElement("a");
      link.href = `#${heading.id}`;
      link.dataset.level = heading.tagName === "H3" ? "3" : "2";
      link.textContent = heading.textContent;
      target.append(link);
    }
  };
  createLinks(elements.toc);
  createLinks(elements.mobileToc);
}

const CODE_KEYWORDS = {
  javascript: new Set("as async await break case catch class const continue debugger default delete do else export extends finally for from function if import in instanceof let new of return static super switch this throw try typeof var void while with yield".split(" ")),
  typescript: new Set("abstract as async await break case catch class const continue declare default delete do else enum export extends finally for from function if implements import in infer instanceof interface keyof let namespace never new of private protected public readonly return satisfies static super switch this throw try type typeof undefined unique var void while with yield".split(" ")),
  python: new Set("and as assert async await break class continue def del elif else except False finally for from global if import in is lambda None nonlocal not or pass raise return True try while with yield".split(" ")),
  bash: new Set("case coproc do done elif else esac fi for function if in select then time until while".split(" ")),
  powershell: new Set("begin break catch class continue data do dynamicparam else elseif end enum exit filter finally for foreach from function if in param process return switch throw trap try until using while".split(" ")),
  json: new Set(),
  yaml: new Set(),
  sql: new Set("add all alter and as asc begin between by case cast check column commit constraint create cross current_date current_timestamp database default delete desc distinct drop else end exists false fetch from full grant group having in index inner insert into is join left like limit not null offset on or order outer primary references right rollback row select set table then true union unique update values view when where with".split(" ")),
};
const CODE_ALIASES = { js: "javascript", jsx: "javascript", mjs: "javascript", ts: "typescript", tsx: "typescript", py: "python", sh: "bash", shell: "bash", ps1: "powershell", yml: "yaml", txt: "text", plaintext: "text" };
const CODE_LANGUAGE_LABELS = { javascript: "JavaScript", typescript: "TypeScript", python: "Python", bash: "Shell", powershell: "PowerShell", json: "JSON", yaml: "YAML", sql: "SQL", text: "Text" };
const codeTokenPattern = /\/\*[\s\S]*?\*\/|\/\/[^\n]*|"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|#[^\n]*|\b\d+(?:\.\d+)?\b|[A-Za-z_$][\w$]*|[=<>!:+*/%&|?~-]/g;

function codeLanguageInfo(code) {
  const languageClass = [...(code?.classList || [])].find((name) => name.startsWith("language-"));
  const rawLanguage = languageClass?.slice("language-".length).toLowerCase() || "text";
  const language = CODE_ALIASES[rawLanguage] || rawLanguage;
  const label = CODE_LANGUAGE_LABELS[language] || (rawLanguage === "text" ? "Code" : rawLanguage.replace(/[-_]+/g, " "));
  return { language, label };
}

function highlightCode(code, language) {
  if (!CODE_KEYWORDS[language]) return;
  const source = code.textContent;
  const fragment = document.createDocumentFragment();
  const keywords = CODE_KEYWORDS[language];
  const hashComments = ["python", "bash", "powershell", "yaml", "sql"].includes(language);
  let cursor = 0;
  for (const match of source.matchAll(codeTokenPattern)) {
    const token = match[0];
    const start = match.index;
    if (start > cursor) fragment.append(document.createTextNode(source.slice(cursor, start)));
    let kind = "";
    if (token.startsWith("//") || token.startsWith("/*") || (hashComments && token.startsWith("#"))) kind = "comment";
    else if (/^(?:\"|')/.test(token) || token.startsWith("`")) {
      kind = language === "json" && /^\s*:/.test(source.slice(start + token.length)) ? "property" : "string";
    } else if (/^\d/.test(token)) kind = "number";
    else if (/^[A-Za-z_$]/.test(token)) {
      if (keywords.has(token)) kind = "keyword";
      else if (["true", "false", "null", "undefined", "True", "False", "None"].includes(token)) kind = "literal";
      else if (language === "yaml" && /^\s*:/.test(source.slice(start + token.length))) kind = "property";
      else if (/^\s*\(/.test(source.slice(start + token.length))) kind = "function";
    } else if (/^[=<>!:+*/%&|?~-]$/.test(token)) kind = "operator";
    if (kind) {
      const span = document.createElement("span");
      span.className = `syntax-${kind}`;
      span.textContent = token;
      fragment.append(span);
    } else {
      fragment.append(document.createTextNode(token));
    }
    cursor = start + token.length;
  }
  if (cursor < source.length) fragment.append(document.createTextNode(source.slice(cursor)));
  code.replaceChildren(fragment);
}

function addCodeCopyButtons() {
  for (const pre of elements.content.querySelectorAll("pre")) {
    const code = pre.querySelector("code");
    const { language, label } = codeLanguageInfo(code);
    if (code) highlightCode(code, language);
    const frame = document.createElement("div");
    frame.className = "code-frame";
    frame.dataset.language = language;
    pre.before(frame);
    const languageLabel = document.createElement("span");
    languageLabel.className = "code-language";
    languageLabel.textContent = label;
    frame.append(languageLabel, pre);
    const button = document.createElement("button");
    button.className = "code-copy";
    button.type = "button";
    button.textContent = "Copy";
    button.setAttribute("aria-label", "Copy code block");
    button.addEventListener("click", async () => {
      const source = pre.querySelector("code")?.textContent || pre.textContent;
      try {
        await copyText(source);
        button.textContent = "Copied";
        announce("Code copied to clipboard.");
        window.setTimeout(() => { button.textContent = "Copy"; }, 1600);
      } catch {
        announce("Could not copy automatically. Select the code and copy it manually.");
      }
    });
    frame.append(button);
  }
}

function wrapTables() {
  for (const table of elements.content.querySelectorAll("table")) {
    const wrapper = document.createElement("div");
    wrapper.className = "table-scroll";
    wrapper.tabIndex = 0;
    wrapper.setAttribute("role", "region");
    wrapper.setAttribute("aria-label", "Scrollable documentation table");
    table.before(wrapper);
    wrapper.append(table);
  }
}

function syncResponsiveDisclosures() {
  const compact = window.matchMedia("(max-width: 820px)").matches;
  elements.sidebar.open = !compact;
  elements.tocDisclosure.open = !compact;
  elements.mobileTocDisclosure.open = false;
}

async function renderDocument({ focusArticle = false, targetHash = window.location.hash } = {}) {
  const generation = ++renderGeneration;
  const id = currentId();
  const entry = byId.get(id);
  activeEntry = entry || null;
  updateActiveNavigation(id);
  elements.content.replaceChildren();
  elements.content.setAttribute("aria-busy", "true");
  elements.error.hidden = true;
  elements.status.hidden = false;
  elements.status.textContent = "Loading documentation…";
  elements.breadcrumb.textContent = entry?.title || "Not found";
  if (!entry) {
    elements.content.setAttribute("aria-busy", "false");
    elements.status.hidden = true;
    elements.error.hidden = false;
    elements.error.querySelector("h2").textContent = "That document isn’t in the index";
    elements.errorMessage.textContent = "Choose a page from the documentation sidebar or open the full documentation index.";
    elements.source.hidden = true;
    document.title = "Page not found · Docket Docs";
    if (focusArticle) elements.article?.focus({ preventScroll: true });
    return;
  }

  elements.source.href = new URL(entry.source, portalBase).href;
  elements.source.hidden = false;
  document.title = `${entry.title} · Docket Docs`;
  try {
    const markdown = await loadSource(entry);
    if (generation !== renderGeneration) return;
    if (!window.marked?.parse || !window.DOMPurify?.sanitize) throw new Error("The local Markdown renderer could not start.");
    const rendered = window.marked.parse(markdown, { gfm: true, breaks: false });
    const sanitized = window.DOMPurify.sanitize(rendered, {
      USE_PROFILES: { html: true },
      FORBID_TAGS: ["style", "iframe", "object", "embed"],
      SANITIZE_NAMED_PROPS: true,
    });
    elements.content.innerHTML = sanitized;
    elements.content.querySelectorAll("code").forEach((code) => code.setAttribute("translate", "no"));
    fixMarkdownLinks(entry);
    wrapTables();
    addCodeCopyButtons();
    buildTableOfContents();
    elements.status.hidden = true;
    elements.content.setAttribute("aria-busy", "false");
    if (targetHash) {
      let targetId = targetHash.slice(1);
      try { targetId = decodeURIComponent(targetId); } catch {}
      const target = document.getElementById(targetId) || [...elements.content.querySelectorAll("[id]")].find((node) => node.id.endsWith(`-${targetId}`));
      if (target) {
        target.scrollIntoView({ block: "start" });
        if (focusArticle) {
          target.tabIndex = -1;
          target.focus({ preventScroll: true });
        }
      }
    } else if (focusArticle) {
      document.getElementById("article")?.focus({ preventScroll: true });
    }
  } catch (error) {
    if (generation !== renderGeneration) return;
    elements.content.setAttribute("aria-busy", "false");
    elements.status.hidden = true;
    elements.error.hidden = false;
    elements.error.querySelector("h2").textContent = "Couldn’t load this document";
    elements.errorMessage.textContent = `${error.message} Check that the site is served from the repository root and try again.`;
    if (focusArticle) document.getElementById("article")?.focus({ preventScroll: true });
  }
}

function navigate(id, { replace = false, focusArticle = true, hash = "" } = {}) {
  if (!byId.has(id)) return;
  const url = new URL(window.location.href);
  url.searchParams.set("page", id);
  url.hash = hash;
  if (replace) window.history.replaceState({ page: id }, "", url);
  else window.history.pushState({ page: id }, "", url);
  if (window.matchMedia("(max-width: 820px)").matches) {
    elements.sidebar.open = false;
    document.querySelector(".top-mobile-menu").open = false;
  }
  window.scrollTo(0, 0);
  renderDocument({ focusArticle, targetHash: hash });
}

async function ensureSearchIndex() {
  if (!searchIndexPromise) {
    searchIndexPromise = Promise.all(catalog.map(async (entry) => {
      try {
        const markdown = await loadSource(entry);
        return { ...entry, text: markdown.toLowerCase() };
      } catch {
        return { ...entry, text: "" };
      }
    }));
  }
  return searchIndexPromise;
}

function excerptFor(entry, query) {
  const text = entry.description || "";
  const index = entry.text.indexOf(query.toLowerCase());
  if (index < 0) return text;
  const clean = entry.text.replace(/[`*_>#|()[\]{}]/g, " ").replace(/\s+/g, " ");
  const start = Math.max(0, clean.indexOf(query.toLowerCase()) - 45);
  return `${clean.slice(start, start + 110).trim()}…`;
}

async function updateSearch(query) {
  const generation = ++searchGeneration;
  const term = query.trim().toLowerCase();
  elements.searchResults.replaceChildren();
  elements.searchInput.removeAttribute("aria-activedescendant");
  elements.searchInput.setAttribute("aria-expanded", "false");
  if (!term) {
    searchMatches = catalog.slice(0, 5).map((entry) => ({ ...entry, text: "" }));
    elements.searchStatus.textContent = "Popular starting points";
  } else {
    elements.searchStatus.textContent = "Searching documentation…";
    const index = await ensureSearchIndex();
    if (!elements.searchDialog.open || generation !== searchGeneration || term !== elements.searchInput.value.trim().toLowerCase()) return;
    const words = term.split(/\s+/).filter(Boolean);
    searchMatches = index.map((entry) => {
      const titleText = `${entry.title} ${entry.description} ${entry.group}`.toLowerCase();
      if (!words.every((word) => titleText.includes(word) || entry.text.includes(word))) return null;
      const score = words.reduce((sum, word) => sum + (titleText.includes(word) ? 8 : 0) + (entry.text.includes(word) ? 1 : 0), 0);
      return { ...entry, score };
    }).filter(Boolean).sort((a, b) => b.score - a.score || a.title.localeCompare(b.title)).slice(0, 8);
    elements.searchStatus.textContent = searchMatches.length ? `${searchMatches.length} matching documents` : "No documents match that search.";
  }
  selectedSearchIndex = -1;
  const fragment = document.createDocumentFragment();
  for (const entry of searchMatches) {
    const option = document.createElement("li");
    option.className = "search-result";
    option.id = `search-option-${entry.id}`;
    option.dataset.slug = entry.id;
    option.setAttribute("role", "option");
    option.setAttribute("aria-selected", "false");
    const title = document.createElement("strong");
    title.textContent = entry.title;
    const description = document.createElement("span");
    description.textContent = term ? excerptFor(entry, term) : entry.description;
    option.append(title, description);
    fragment.append(option);
  }
  elements.searchResults.append(fragment);
  elements.searchInput.setAttribute("aria-expanded", String(searchMatches.length > 0));
}

function openSearch() {
  if (elements.searchDialog.open) return;
  elements.searchDialog.showModal();
  elements.searchInput.value = "";
  elements.searchInput.focus();
  updateSearch("");
}

function selectSearchResult(index) {
  const options = [...elements.searchResults.querySelectorAll('[role="option"][data-slug]')];
  if (!options.length) return;
  selectedSearchIndex = (index + options.length) % options.length;
  options.forEach((option, position) => {
    option.setAttribute("aria-selected", String(position === selectedSearchIndex));
  });
  const selectedOption = options[selectedSearchIndex];
  elements.searchInput.setAttribute("aria-activedescendant", selectedOption.id);
  selectedOption.scrollIntoView({ block: "nearest" });
}

renderNavigation();
syncResponsiveDisclosures();
window.matchMedia("(max-width: 820px)").addEventListener("change", syncResponsiveDisclosures);
renderDocument();

window.addEventListener("popstate", () => renderDocument());
document.addEventListener("click", (event) => {
  const routeLink = event.target.closest("a[data-doc-route]");
  if (routeLink && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey && event.button === 0) {
    event.preventDefault();
    const target = new URL(routeLink.href);
    navigate(routeLink.dataset.docRoute, { hash: target.hash });
    return;
  }
  const queryLink = event.target.closest("a[href]");
  if (queryLink && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey && event.button === 0) {
    const target = new URL(queryLink.href);
    if (target.origin === location.origin && target.pathname === location.pathname && target.searchParams.has("page") && target.searchParams.get("page") !== currentId()) {
      event.preventDefault();
      navigate(target.searchParams.get("page"), { hash: target.hash });
    }
  }
});

document.getElementById("retry-document").addEventListener("click", () => {
  if (activeEntry) sourceCache.delete(activeEntry.id);
  renderDocument();
});
document.getElementById("copy-page-link").addEventListener("click", async () => {
  try {
    await copyText(window.location.href);
    announce("Page link copied.");
  } catch {
    announce("Could not copy automatically. Copy the page URL from your address bar.");
  }
});
document.getElementById("open-search").addEventListener("click", openSearch);
elements.searchDialog.addEventListener("close", () => document.getElementById("open-search").focus());
elements.searchInput.addEventListener("input", () => updateSearch(elements.searchInput.value));
elements.searchResults.addEventListener("click", (event) => {
  const result = event.target.closest('[role="option"][data-slug]');
  if (!result) return;
  elements.searchDialog.close();
  navigate(result.dataset.slug);
});
elements.searchInput.addEventListener("keydown", (event) => {
  if (event.key === "ArrowDown") { event.preventDefault(); selectSearchResult(selectedSearchIndex + 1); }
  if (event.key === "ArrowUp") { event.preventDefault(); selectSearchResult(selectedSearchIndex < 0 ? searchMatches.length - 1 : selectedSearchIndex - 1); }
  if (event.key === "Enter" && selectedSearchIndex >= 0 && searchMatches[selectedSearchIndex]) {
    event.preventDefault();
    const id = searchMatches[selectedSearchIndex].id;
    elements.searchDialog.close();
    navigate(id);
  }
});
document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    openSearch();
  }
});
