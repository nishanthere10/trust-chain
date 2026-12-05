# Agent guide: TrustChain and MCP

This guide is for coding agents and developers integrating TrustChain. A connected TrustChain MCP server exposes this same fixed guide as the read-only resource **`trustchain://docs/agent-guide`**. It is not a file browser. [`llms.txt`](../llms.txt) is a static Markdown discovery index, not an MCP endpoint.

## Choose the right integration

| Goal | Use | What it does |
|---|---|---|
| Inspect steps in an existing AI app | Python or TypeScript SDK | Explicitly records instrumented spans; passive and metadata-only by default |
| Track an agent run and evaluate a proposed action | TrustChain MCP tools | Separate run/evidence/policy/commit/outcome workflow |
| Inspect an upstream stdio MCP server through a proxy | `trustchain-mcp proxy` | Wraps another MCP server; not required for SDK capture |
| Read general repository documentation | Checked-in Markdown or a filesystem/docs MCP | The TrustChain MCP server exposes only its named resources, not all of `/docs/` |

**Do not combine these paths by assumption.** An SDK trace does not start an agent run, call a policy gate, or infer decision semantics. The generic SDK is passive; it does not call a model or change the host application's result.

## Read the agent resource

When connected to the TrustChain MCP server, read the fixed resource URI `trustchain://docs/agent-guide`. For local setup details, use the checked-in [Get started guide](getting-started.md), [SDK integration guide](developer-guide.md), and the SDK-specific READMEs.

## Connect to the local MCP server

From the repository root, run a local stdio server:

```powershell
uv run --project ./trustchain/server trustchain-mcp --transport stdio
```

A representative client configuration follows. Replace the checkout path and adapt the field names to your MCP client:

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

The server also supports Streamable HTTP at `http://127.0.0.1:8000/mcp/`. Keep local development on loopback. Non-loopback access requires `TRUSTCHAIN_API_TOKEN` and network controls; do not expose an unauthenticated server.

## Available agent-run tools

The `trustchain-ai` MCP server exposes these tools for its separate agent-run workflow:

- `trustchain_list_packs` — list registered packs.
- `trustchain_start_run` — start a tracked run.
- `trustchain_record_evidence` — attach typed observations to a run.
- `trustchain_evaluate_action` — apply the pre-execution gate to a proposed action.
- `trustchain_commit_step` — commit a signed run step.
- `trustchain_record_outcome` — record an outcome.
- `trustchain_explain_run` — explain the recorded run lineage.
- `trustchain_verify_chain` — verify the signed run chain.

`trustchain_evaluate_action` is a distinct deterministic pre-execution gate; it is not model-generated scoring and is not invoked by passive SDK traces. Available MCP resources are `trustchain://packs`, `trustchain://runs/{run_id}`, `trustchain://calibration`, and `trustchain://docs/agent-guide`.

## MCP proxy is a separate tool

`trustchain-mcp proxy` wraps an **upstream stdio MCP server**. Use it only when you intend to inspect or mediate another server. On Windows, pass command arguments individually instead of building one shell command string with backslashes:

```powershell
uv run --project ./trustchain/server trustchain-mcp proxy --upstream-arg python --upstream-arg path/to/upstream_server.py
```

## Integration checklist for agents

1. Confirm whether the developer wants passive trace capture, an MCP agent-run workflow, or an upstream-server proxy.
2. For passive traces, use the supported SDK and wrap only calls the application already makes. Preserve return values and exception behavior.
3. Keep capture metadata-only unless the developer explicitly approves a reviewed content-capture flow. Do not send prompts, answers, retrieved passages, secrets, or personal data by default.
4. Record token counts, durations, and custom metrics only when measured or provider-reported. Missing values are **unavailable**, not zero.
5. Inspect `capture_status` and the saved trace. Do not claim that uninstrumented steps were captured.
6. Treat HMAC as stored-record integrity, not proof that the source data is true or complete.

## MCP gotchas

- **Working directory matters.** Agent-run tools resolve `.trustchain/pack.json` and the development HMAC key relative to the MCP process working directory. Set the client’s working directory deliberately for the project you intend to operate on.
- **Keep secrets out of configuration files.** Supply `TRUSTCHAIN_HMAC_KEY` and API tokens through the process environment or a secret manager. Never commit real keys or include them in observations, attributes, or screenshots.
- **Stdio is a protocol stream.** Use `stdio` when the MCP client spawns a local process. Use the HTTP endpoint only when you intentionally configure Streamable HTTP.
- **The docs portal is not an MCP server.** `/docs/` is a static website. The TrustChain MCP server exposes the named resources above, not arbitrary Markdown paths.
- **Minimize content.** Metadata-only is the default, but attributes are still developer-supplied data and can contain sensitive content. Review them before sending.
- **Integrity has limits.** HMAC checks stored signed bytes; it does not prove telemetry truthfulness, capture completeness, actor identity, or application correctness.
- **Treat examples as examples.** Decision cases, chatbot interactions, and outcome labels are synthetic. The RBI source text is public source material, not synthetic.

## When changing TrustChain itself

Read `AGENTS.md`, `current-update.md`, `requirements/01-prd.md`, and `docs/README.md` first. Follow `.forge/plan.md`, preserve existing work, keep `TRUSTCHAIN_HMAC_KEY` in the environment, and report only checks you actually ran.
