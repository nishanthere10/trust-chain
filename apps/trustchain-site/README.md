# TrustChain website

A static landing page and curated developer docs portal. The landing page is at the repository root (`index.html`); the documentation shell is `docs/index.html`, and their CSS/JavaScript plus local Markdown renderer assets live here. The portal renders selected Markdown sources instead of copying their contents, so repository docs remain authoritative while planning, submission, and internal reference material stays out of the public docs menu. The agent integration guide is also available to connected MCP clients at `trustchain://docs/agent-guide`; root `llms.txt` is a static discovery index, not an MCP server.

## Preview locally

From the repository root:

```powershell
python -m http.server 4173
```

Open <http://127.0.0.1:4173/> for the landing page or <http://127.0.0.1:4173/docs/> for the developer docs portal. Open pages directly, for example <http://127.0.0.1:4173/docs/?page=getting-started> or <http://127.0.0.1:4173/docs/?page=agent-guide>. Keep the server rooted at the repository so Markdown sources, SDK READMEs, and assets resolve. Stop it with `Ctrl+C`.

## Verify in headless Edge

From the repository root:

```powershell
node .forge/site-browser-check.mjs
```

The check serves the repository locally and exercises landing/docs routes, the caller-linked decision example subroute, curated developer-only navigation, agent-guide discovery, Markdown emphasis and syntax-colored code, document navigation, search, copy behavior, mobile navigation, responsive overflow, reduced motion, and browser errors. The focused MCP server test also verifies the `trustchain://docs/agent-guide` resource. If Edge is installed in a non-default location, set `TC_EDGE` to its executable path before running the script.

No npm install or build step is required for the website; the browser renderer and sanitizer are vendored and served locally with their notices in `THIRD_PARTY_NOTICES.md`. Public site deployment and npm publication are separate release actions and are not performed here.
