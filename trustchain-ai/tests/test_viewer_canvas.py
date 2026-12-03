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

import app.db as app_db
import app.main as app_main
from fastapi.testclient import TestClient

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
        return client.get("/").text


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
    assert ".app-shell .syn-pill{display:none}" in html


# NOTE: contract tests for the focus-mode chrome (SYNTHETIC pill) and the
# reduced-motion pulse kill are added in the B4/B5 commits, red-first, together
# with the code that implements them.


def test_generic_trace_explorer_contract(tmp_path, monkeypatch, rag_index) -> None:
    html = _viewer_html(tmp_path, monkeypatch, rag_index)
    assert 'id="view-traces"' in html
    assert '<h1 class="hero-title">Recorded traces</h1>' in html
    assert 'data-view="traces"' in html
    assert "buildDebugTraceFlow" in html
    assert "loadDebugTraceList" in html
    assert "selectDebugEvent" in html
    assert "debug-seek" in html
    assert "debug-next-error" in html
    assert "debug-events-more" in html
    assert "/api/v1/debug/traces/" in html
    assert "Playback changes the inspection view only" in html
    assert "Integrity cannot prove every app event was instrumented" in html
    assert 'q.set("trace", selectedDebugTraceId)' in html
    assert 'id="debug-api-token"' in html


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
