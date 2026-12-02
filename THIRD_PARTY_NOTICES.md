# Third-Party Notices

TrustChain AI is MIT-licensed (see [LICENSE](LICENSE)). It uses the following
third-party components. Each entry names the license published by the project;
re-check with the installed package metadata if a version changes.

## Models (run locally, not redistributed)

| Component | Use | License |
|---|---|---|
| Qwen2.5-1.5B-Instruct (Ollama tag `qwen2.5:1.5b`) | Drafts the borrower message | Apache-2.0 |
| BAAI/bge-small-en-v1.5 (via FastEmbed) | Dense embeddings for retrieval | MIT |

Model weights are downloaded at runtime and are not committed to this repository.

## Python packages

| Package | Use | License |
|---|---|---|
| FastAPI | HTTP API | MIT |
| Starlette | ASGI toolkit under FastAPI | BSD-3-Clause |
| Pydantic | Request/response validation | MIT |
| Uvicorn | ASGI server | BSD-3-Clause |
| NumPy | Numeric scoring | BSD-3-Clause |
| bm25s | Lexical retrieval | MIT |
| fastembed | Dense embeddings | Apache-2.0 |
| psutil | Benchmark memory measurement | BSD-3-Clause |
| httpx | HTTP client (tests + demo) | BSD-3-Clause |
| pytest | Test runner | MIT |
| ragas (dev-only, optional) | Retrieval evaluation | Apache-2.0 |

## Data and rules

| Source | Use | Note |
|---|---|---|
| RBI/2026-27/223 circular | 26 verbatim policy clauses in `requirements/05-rbi-guidelines.json` | Public regulatory text; cited by exact clause ID. Not a reproduction of the full circular. |
| Synthetic case data | All borrower, claim and outcome records | Generated for this project. No real bank or borrower data. |

## Fonts and visual assets

The viewer uses system font stacks only; no webfont is bundled. Colour tokens
were adapted from a public design-system analysis (`docs/DESIGN.md`); no code
or assets are copied from it.
