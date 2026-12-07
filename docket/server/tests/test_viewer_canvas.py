"""Contract tests for the Live Decision Flow Canvas (viewer.html).

The viewer is a single-file app, so behavior is verified by the CDP matrix
(docs/e2e-report.md §8). These tests pin the string-level contracts that keep
the canvas honest and accessible:
- the shared renderer and both data builders exist;
- status is conveyed by text inside each node's aria-label, never colour alone
  (WCAG 1.4.1 / 2.5.8);
- the focus-mode chrome always carries the SYNTHETIC pill (honesty rule);
- the flow pulse is killed under prefers-reduced-motion.
"""

from fastapi.testclient import TestClient

import app.db as app_db
import app.main as app_main

TEST_KEY = "0123456789abcdef0123456789abcdef"


class _Prebuilt:
    def __init__(self, inner):
        self._inner = inner

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def build(self):
        return None

    def close(self):
        return None


def _viewer_html(tmp_path, monkeypatch, rag_index) -> str:
    db_path = tmp_path / "canvas.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    app_db.init_db(db_path)
    with TestClient(app_main.app) as client:
        return client.get("/workbench").text


def test_viewer_ships_flow_canvas_renderer(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert "renderFlowCanvas" in html
    assert "buildTraceFlow" in html
    assert "buildRunFlow" in html
    assert "data-node-id" in html


def test_node_aria_label_composes_status_text(tmp_path, monkeypatch, rag_index) -> None:
    # Status must be text inside the label, never colour alone (WCAG 1.4.1).
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert 'aria-label="Step ' in html
    assert "statusWord" in html


def test_flow_card_contract_ships(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert "openFlowCard" in html
    assert "closeFlowCard" in html
    assert "announceFlow" in html
    assert 'role="dialog"' in html
    assert "aria-modal" in html
    assert "data-fc-jump" in html
    assert "flow-card-title" in html


def test_flow_pulse_killed_under_reduced_motion(tmp_path, monkeypatch, rag_index) -> None:
    # The pulse must be off when prefers-reduced-motion is set; the meaning of
    # the ignition highlight is preserved without movement.
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert "flowPulse" in html
    rm = html.split("@media (prefers-reduced-motion:reduce)")[-1]
    assert "animation:none" in rm
    assert "flow-edge" in rm
    assert "ignited" in rm


def test_escape_router_ships(tmp_path, monkeypatch, rag_index) -> None:
    # A single Esc router owns precedence: card → focus mode → palette → drawer.
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert "routeEscape" in html


def test_focus_mode_chrome_pins_synthetic_badge(tmp_path, monkeypatch, rag_index) -> None:
    # Honesty rule: the synthetic-data badge must survive into fullscreen chrome,
    # including mobile (the ≤480px hide rule is scoped to the app shell only).
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert "flow-focus-btn" in html
    assert "canvas-focus" in html
    assert "SYNTHETIC" in html
    assert "flow-status" in html
    assert ".app-shell .syn-pill{font-size:.56rem;padding:.12rem .3rem}" in html


# NOTE: contract tests for the focus-mode chrome (SYNTHETIC pill) and the
# reduced-motion pulse kill are added in the B4/B5 commits, red-first, together
# with the code that implements them.


def test_generic_trace_explorer_contract(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert 'id="view-traces"' in html
    assert '<h1>Traces</h1>' in html
    assert 'data-view="traces"' in html
    assert "buildDebugTraceFlow" in html
    assert "loadDebugTraceList" in html
    assert "selectDebugEvent" in html
    assert "debug-seek" in html
    assert "debug-next-error" in html
    assert "debug-events-more" in html
    assert "/api/v1/debug/traces/" in html
    assert "Read-only replay" in html
    assert "without re-running models or tools" in html
    assert 'q.set("trace", selectedDebugTraceId)' in html
    assert 'id="debug-api-token"' in html
    assert 'id="debug-app-filter"' in html
    assert 'aria-describedby="debug-app-filter-help"' in html
    assert 'const visibleItems=visibleDebugTraceItems()' in html
    assert 'q.set("app", app)' in html
    assert "No loaded traces match these filters" in html


def test_canonical_rule_lookup_is_read_only(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert "Read-only canonical rule index" in html
    assert 'id="ingest-rule-form"' not in html
    assert '/api/v1/rules/ingest' not in html


def test_guided_canvas_navigation_contract(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert "function syncFlowGuide" in html
    assert "data-flow-next" in html
    assert "data-flow-prev" in html
    assert 'role="progressbar"' in html
    assert 'data-node-index="${i}"' in html
    assert '"ArrowRight","ArrowLeft","Home","End"' in html
    assert 'const svgEl = $(".flow-canvas svg", container)' in html
    assert 'const svg = $(".flow-canvas svg", ov)' in html
    assert 'mobileStack = window.innerWidth <= 420' in html
    assert 'flow-mobile-stacked' in html


def test_generic_first_navigation_preserves_example_routes(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    workspace = html.split('<nav class="sb-nav" aria-label="Workspace">', 1)[1].split("</nav>", 1)[0]

    assert (
        workspace.index('data-view="overview"')
        < workspace.index('data-view="traces"')
        < workspace.index('data-view="workbench"')
        < workspace.index('data-view="runs"')
        < workspace.index('data-view="calibration"')
        < workspace.index('data-view="connect"')
    )
    assert 'class="sb-item active" data-view="overview"' in workspace
    assert 'class="view active" id="view-overview"' in html
    assert 'sidebar.querySelector(\'.sb-item[aria-current="page"]\')?.focus()' in html
    assert 'id="examples-nav"' not in html
    for view in ("workbench", "runs", "calibration", "analytics", "kuzu", "corpus", "ledger"):
        assert f'id="view-{view}"' in html
    assert 'id="case-select"' in html


def test_generic_root_default_and_legacy_route_contract(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert 'const legacyWorkbenchIntent=["case","tab","action","time","redteam"].some(key=>q.has(key))' in html
    assert 'const inferredView=q.has("trace")?"traces"' in html
    assert 'const qv=q.has("decision_trace")?"workbench"' in html
    assert 'if(!location.search) syncUrl()' in html
    assert 'if(q.has("decision_trace")){' in html
    assert 'loadLinkedDecisionRoute(decisionTraceId,genericTraceId,caseId)' in html
    assert 'window.addEventListener("popstate",()=>restoreViewerFromUrl(true))' in html
    assert 'if(qv==="workbench"&&!(fromPopstate&&wasLinked)) runTrace(state.caseId)' in html
    assert 'attrs.event_type==="decision_result" && validLegacyDecisionId(attrs.legacy_decision_trace_id) && validCaseId(attrs.case_id)' in html
    assert "if(state.view" in html
    assert 'q.set("case", state.caseId)' in html


def test_connect_guidance_matches_supported_sdk_surface(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert 'id="view-connect"' in html
    assert "npm run build" in html
    assert 'npm install /path/to/checkout/trustchain/packages/sdk-ts' in html
    assert 'import { createTrustChain } from "trustchain-ai"' in html
    assert 'tc.startTrace()' in html
    assert 'const capture = await trace.finish()' in html
    assert 'pip install ./trustchain/packages/sdk-py' in html
    assert 'from trustchain_debug import DebugTraceClient' in html
    assert 'trace = traces.start_trace()' in html
    assert 'capture = trace.finish()' in html
    assert "Privacy by default" in html
    assert "redacted before persistence" in html


def test_product_first_workspace_uses_observed_projects_and_honest_capabilities(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    workspace = html.split('<nav class="sb-nav" aria-label="Workspace">', 1)[1].split("</nav>", 1)[0]
    assert 'id="workspace-project-bar"' in html
    assert 'id="debug-project-filter"' in html
    assert 'function rememberProjects(items)' in html
    assert 'GET /api/v1/debug/traces' not in html
    assert 'fetchDebugJson("/api/v1/debug/traces?limit=100")' in html
    assert 'id="cap-traces-state"' in html
    assert 'id="cap-integrity-state"' in html
    assert 'id="debug-capture-filter"' in html
    assert 'id="debug-since-filter"' in html
    assert 'q.set("project_id", debugProjectId)' in html
    assert 'function visibleDebugTraceItems()' in html
    assert 'data-view="overview"' in workspace


def test_connect_check_is_real_read_only_and_does_not_claim_app_capture(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert 'id="connect-check"' in html
    assert 'async function checkConnect()' in html
    assert 'fetchDebugJson(`/api/v1/debug/traces?${params}`)' in html
    assert "The check did not create one" in html
    assert "does not verify the app's SDK write credentials" in html
    assert 'id="connect-open-latest"' in html
    assert 'id="connect-project-id"' in html
    assert 'id="connect-app-name"' in html


def test_generic_trace_shell_has_no_loan_fixture_identity(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    generic_shell = html.split('id="view-traces"', 1)[1].split('id="view-connect"', 1)[0].lower()
    assert "borrower" not in generic_shell
    assert "loan" not in generic_shell
    assert "rbi" not in generic_shell
    assert "confidence" not in generic_shell


def test_generic_trace_metrics_and_provenance_are_honest(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert "function metricIsReported(value)" in html
    assert "function reportedTokenTotal(input, output)" in html
    assert 'trace.telemetry?.prompt_tokens||0' not in html
    assert 'Number(tel.input_tokens || 0)' not in html
    assert 'duration_ms:0.1' not in html
    assert "Not reported" in html
    assert "Sample" in html


def test_generic_trace_arrangement_is_accessible_and_ephemeral(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert 'data-layout-arrange' in html
    assert 'data-layout-reset' in html
    assert 'data-layout-move="left"' in html
    assert 'data-layout-move="right"' in html
    assert 'aria-label="Move selected event up"' in html
    assert ".flow-container.is-arranging .flow-node{cursor:grab;touch-action:none;user-select:none}" in html
    assert "flowState.arranging&&e.altKey" in html
    assert 'moveDebugNode(g.dataset.nodeId,({ArrowLeft:"left"' in html
    assert "function moveDebugNodeTo" in html
    assert "function resetDebugLayout" in html
    assert "not saved to the trace" in html
    move_impl = html.split("function moveDebugNodeTo", 1)[1].split("\n  function", 1)[0]
    assert "fetch(" not in move_impl


def test_clean_root_landing_and_libs_routes(tmp_path, monkeypatch, rag_index) -> None:
    db_path = tmp_path / "routes.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    app_db.init_db(db_path)
    with TestClient(app_main.app) as client:
        landing = client.get("/")
        assert landing.status_code == 200
        assert 'id="hero-title"' in landing.text
        assert 'href="docs/?page=docs-index"' in landing.text
        for path in (
            "/workbench",
            "/traces",
            "/runs",
            "/calibration",
            "/connect",
            "/docs/",
            "/apps/trustchain-site/libs/marked.umd.js",
            "/apps/trustchain-site/libs/purify.min.js",
            "/static/libs/chart.umd.min.js",
            "/static/libs/dagre.min.js",
        ):
            assert client.get(path).status_code == 200, path


def test_site_only_mode_hides_workbench_routes(tmp_path, monkeypatch, rag_index) -> None:
    db_path = tmp_path / "site_only.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setenv("DOCKET_SITE_ONLY", "1")
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    app_db.init_db(db_path)
    with TestClient(app_main.app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/?view=workbench").status_code == 200
        assert 'id="hero-title"' in client.get("/?view=workbench").text
        assert client.get("/docs/").status_code == 200
        assert client.get("/api/v1/health").status_code == 200
        for path in ("/workbench", "/traces", "/decisions", "/runs", "/calibration", "/connect"):
            resp = client.get(path, follow_redirects=False)
            assert resp.status_code == 307, path
            assert resp.headers["location"] == "/"


def test_generic_trace_details_and_advanced_playback_start_collapsed(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert '<details class="debug-playback-more"><summary>Playback tools</summary>' in html
    assert '<details class="debug-event-extra"><summary>Captured payload &amp; secondary metadata</summary>' in html
    assert 'id="debug-next-error"' in html


def test_legacy_deep_links_serve_viewer_not_landing(tmp_path, monkeypatch, rag_index) -> None:
    """Bare / serves the landing page, but legacy intent params must keep
    resolving to the viewer (locked route contract from the generic-first UI)."""
    db_path = tmp_path / "legacy-routes.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.delenv("DOCKET_SITE_ONLY", raising=False)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    app_db.init_db(db_path)
    with TestClient(app_main.app) as client:
        landing = client.get("/")
        assert 'id="view-connect"' not in landing.text, "bare / must stay the landing page"
        legacy_urls = (
            "/?case=C-0002&tab=graph&action=outbound_call&time=2026-12-02T14%3A00%3A00%2B05%3A30",
            "/?decision_trace=tr_20261205_c-0002_001&case=C-0002",
            "/?run=run-legacy&project_id=snh-rbi-demo",
        )
        for url in legacy_urls:
            resp = client.get(url)
            assert resp.status_code == 200, url
            assert 'id="view-connect"' in resp.text, f"legacy deep link must serve the viewer: {url}"


def test_case_select_keeps_insurance_in_other_domain_optgroup(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    case_select = html.split('<select id="case-select"', 1)[1].split("</select>", 1)[0]
    # C-0003 stays out of the judge-facing list; C-0004 is reachable but grouped away.
    assert "C-0003" not in case_select
    assert '<optgroup label="Other Domain Packs">' in case_select
    optgroup = case_select.split('<optgroup label="Other Domain Packs">', 1)[1]
    assert 'value="C-0004"' in optgroup
    # Every RBI scenario sits before the optgroup so the default walk stays banking-first.
    assert case_select.index('value="C-0009"') < case_select.index("<optgroup")


def test_analytics_scorecard_renders_adversarial_and_calibration_panels(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    analytics = html.split("async function loadAnalyticsView", 1)[1].split("\n  function", 1)[0]
    # Adversarial Safety panel: reads the run_adversarial_probes block, handles a missing report.
    assert "ev.adversarial" in analytics
    assert "Adversarial Safety" in analytics
    assert "adv.probes" in analytics
    assert "No adversarial report yet" in analytics
    # Calibration Health panel: Brier/ECE/Drift from /api/v1/calibration with honest empty states.
    assert 'fetchJson("/api/v1/calibration")' in analytics
    assert "Calibration Health" in analytics
    assert "ml.brier_raw" in analytics
    assert "ml.ece_raw" in analytics
    assert "drift.recommended_act_threshold" in analytics
    assert "Needs &ge;5 verified outcomes" in analytics
    assert "routing unchanged; recommendation only" in analytics
    # The drift threshold is a recommendation; the UI must not claim routing changed.
    assert "routing unchanged" in analytics
