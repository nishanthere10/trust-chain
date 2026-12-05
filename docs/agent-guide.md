# Agent guide: TrustChain and MCP

This page is for coding agents and developers wiring an agent to TrustChain. It is also available from a connected TrustChain MCP server as the read-only resource **`trustchain://docs/agent-guide`**. Other repository documentation remains available from the checked-in Markdown sources and [`llms.txt`](../llms.txt); the MCP resource is not a general file browser.

## Pick the integration that matches your job

### Passive application traces

Use the **Python or TypeScript SDK** to wrap calls your application already makes. This is the generic trace path: it records explicitly instrumented events, defaults to metadata-only capture, and does not call a model or alter the application result. Start with [Get started](getting-started.md).

### Agent-run tools over MCP

The `trustchain-ai` MCP server exposes tools for a separate agent-run workflow:

- `trustchain_list_packs` — list registered packs.
- `trustchain_start_run` — start a tracked agent run.
- `trustchain_record_evidence` — attach typed observations to a run.
- `trustchain_evaluate_action` — run the pre-execution gate for a proposed action.
- `trustchain_commit_step` — commit a signed run step.
- `trustchain_record_outcome` — record the observed outcome.
- `trustchain_explain_run` — explain recorded run lineage.
- `trustchain_verify_chain` — verify the signed run chain.

This is **not the passive SDK API**. In particular, `trustchain_evaluate_action` is a separate pre-execution gate; do not describe it as model-generated scoring or infer that an SDK trace automatically invokes it.

The server resources are `trustchain://packs`, `trustchain://runs/{run_id}`, `trustchain://calibration`, and this fixed guide at `trustchain://docs/agent-guide`. The guide resource returns Markdown from the repository file; it does not grant access to arbitrary file paths.

### MCP firewall proxy

`trustchain-mcp proxy` is a different command: it wraps an **upstream stdio MCP server**. It is not needed for SDK traces or for directly connecting an agent to the TrustChain MCP server. On Windows, prefer repeated `--upstream-arg` options over a shell command string with backslashes:

```powershell
uv run --project ./trustchain/server trustchain-mcp proxy --upstream-arg python --upstream-arg path/to/upstream_server.py
```

## Connect to the MCP server

From the repository root, run the local stdio server with:

```powershell
uv run --project ./trustchain/server trustchain-mcp --transport stdio
```

A representative MCP client configuration looks like this; use the actual absolute checkout path and follow your client's own config schema:

```json
{
  "mcpServers": {
    "trustchain-ai": {
      "command": "uv",
      "args": [
        "run",
        "--project",
        "C:/path/to/checkout/trustchain/server",
        "trustchain-mcp",
        "--transport",
        "stdio"
      ]
    }
  }
}
```

The server also supports Streamable HTTP. Run the TrustChain server on loopback and connect to `http://127.0.0.1:8000/mcp/`. Non-loopback access requires `TRUSTCHAIN_API_TOKEN`; do not expose an unauthenticated server to a network.

## MCP gotchas

- **Set the working directory deliberately.** The run tools resolve `.trustchain/pack.json` and the development HMAC key relative to the MCP process working directory. Point the client at the intended project/repository directory.
- **Keep secrets out of config files.** Set `TRUSTCHAIN_HMAC_KEY` and any API token in the process environment or a secret manager. Never commit real keys or include them in observations, attributes, or screenshots.
- **Stdio is a protocol stream.** The MCP client owns the server process. Use the `stdio` transport for a spawned local process; use the mounted HTTP endpoint only when you intentionally configure Streamable HTTP.
- **The docs portal is not an MCP server.** The TrustChain MCP server exposes the named tools/resources above, not every page in `/docs/`. Use the repository Markdown or a separate filesystem/docs MCP server for other pages.
- **Do not infer missing telemetry.** An absent duration or token count is unavailable, not zero. Record only values measured by your app/provider.
- **Minimize content.** Metadata-only capture is the default. Developer-supplied attributes can still contain prompts, output, secrets, or personal data; review them before sending.
- **Integrity has a limit.** HMAC verifies stored signed bytes under the configured key; it does not prove the original event was truthful or fully captured.
- **Treat examples as examples.** Demo interactions and fixtures are synthetic. Do not present them as real customer or bank data.

## Agent workflow in this repository

When changing TrustChain itself, read `AGENTS.md`, `current-update.md`, `requirements/01-prd.md`, and `docs/README.md` first. Follow the phase checklist in `.forge/plan.md`, preserve existing work, keep `TRUSTCHAIN_HMAC_KEY` in the environment, and never claim an unrun check passed.