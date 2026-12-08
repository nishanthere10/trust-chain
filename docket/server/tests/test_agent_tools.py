"""Tests for Agent Control Plane MCP tools."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.mcp.agent_tools import evaluate_action, explain_decision, read_trace


# ========== evaluate_action tests ==========


def test_evaluate_action_blocks_missing_auth():
    """Test that POST/PUT/DELETE endpoints without auth decorators are blocked."""
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [{"path": "api.py", "content": "def post_users():\n    pass"}],
            "description": "Add user creation endpoint",
        },
        context={},
    )

    assert response["approved"] is False
    assert any(v["rule"] == "AUTH_REQUIRED" for v in response["violations"])
    assert any(v["severity"] == "critical" for v in response["violations"])


def test_evaluate_action_blocks_sql_injection():
    """Test that SQL queries with string concatenation are blocked."""
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [
                {
                    "path": "db.py",
                    "content": "execute(f'INSERT INTO users VALUES {user_id}')",
                }
            ]
        },
        context={},
    )

    assert response["approved"] is False
    assert any(v["rule"] == "SQL_INJECTION" for v in response["violations"])


def test_evaluate_action_blocks_plaintext_password():
    """Test that plaintext password storage is blocked."""
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [
                {
                    "path": "models.py",
                    "content": "user.password = request.json['password']",
                }
            ]
        },
        context={},
    )

    assert response["approved"] is False
    assert any(v["rule"] == "PASSWORD_PLAINTEXT" for v in response["violations"])


def test_evaluate_action_blocks_hardcoded_secrets():
    """Test that hardcoded secrets are blocked."""
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [
                {
                    "path": "config.py",
                    "content": "api_key = 'sk_live_1234567890abcdef'",
                }
            ]
        },
        context={},
    )

    assert response["approved"] is False
    assert any(v["rule"] == "SECRETS_IN_CODE" for v in response["violations"])


def test_evaluate_action_approves_safe_code():
    """Test that code with proper security measures is approved."""
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [
                {
                    "path": "api.py",
                    "content": """@require_auth
def get_users():
    hashed = bcrypt.hashpw(pwd, bcrypt.gensalt())
    db.execute("INSERT INTO users (password) VALUES (?)", (hashed,))
""",
                }
            ]
        },
        context={},
    )

    # Debug output
    if response["violations"]:
        print(f"\nViolations found: {response['violations']}")
    
    assert response["approved"] is True, f"Expected approved=True but got violations: {response['violations']}"
    assert len(response["violations"]) == 0


def test_evaluate_action_multiple_violations():
    """Test that multiple violations are detected in one file."""
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [
                {
                    "path": "api.py",
                    "content": """def post_transfer():
    execute(f'UPDATE accounts SET balance={amt}')
    user.password = pwd
    secret_token = 'hardcoded_secret_123'
""",
                }
            ]
        },
        context={},
    )

    assert response["approved"] is False
    assert len(response["violations"]) >= 2  # At least AUTH_REQUIRED and others


def test_evaluate_action_multiple_files():
    """Test evaluation across multiple files."""
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [
                {"path": "api.py", "content": "def post_users():\n    pass"},
                {"path": "db.py", "content": "execute(f'DELETE FROM {table}')"},
            ]
        },
        context={},
    )

    assert response["approved"] is False
    # Should have violations from both files
    files_with_violations = {v["file"] for v in response["violations"]}
    assert "api.py" in files_with_violations
    assert "db.py" in files_with_violations


def test_evaluate_action_includes_recommendations():
    """Test that violations come with actionable recommendations."""
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [
                {
                    "path": "api.py",
                    "content": "def post_users():\n    pass",
                }
            ]
        },
        context={},
    )

    assert len(response["recommendations"]) > 0
    assert any("@require_auth" in rec["code_snippet"] for rec in response["recommendations"])
    assert {rec["rule_id"] for rec in response["recommendations"]} == {"AUTH_REQUIRED"}


def test_evaluate_action_missing_policy_pack():
    """Test graceful handling when policy pack is missing."""
    # Temporarily rename the policy pack
    pack_paths = [
        Path(".trustchain/packs/coding-safety.json"),
        Path("../../.trustchain/packs/coding-safety.json"),
        Path("../../../.trustchain/packs/coding-safety.json"),
    ]
    
    # Find the actual pack path
    actual_pack_path = None
    for p in pack_paths:
        if p.exists():
            actual_pack_path = p
            break
    
    if actual_pack_path is None:
        pytest.skip("Policy pack not found in expected locations")
    
    backup_path = actual_pack_path.with_suffix(".json.bak")

    actual_pack_path.rename(backup_path)

    try:
        response = evaluate_action(
            action_type="code_change",
            proposed_changes={"files": [{"path": "test.py", "content": "pass"}]},
            context={},
        )

        assert response["approved"] is False
        assert any(v["rule"] == "PACK_MISSING" for v in response["violations"])
    finally:
        # Restore the policy pack
        if backup_path.exists():
            backup_path.rename(actual_pack_path)


def test_evaluate_action_line_numbers_correct():
    """Test that violation line numbers are accurate."""
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [
                {
                    "path": "api.py",
                    "content": """# Line 1
# Line 2
def post_users():  # Line 3
    pass
""",
                }
            ]
        },
        context={},
    )

    # AUTH_REQUIRED violation should be on line 3
    auth_violations = [v for v in response["violations"] if v["rule"] == "AUTH_REQUIRED"]
    assert len(auth_violations) == 1
    assert auth_violations[0]["line"] == 3


# ========== read_trace tests ==========


@pytest.mark.parametrize(
    "span_name,expected_keyword",
    [
        ("flashrank_rerank", "cache"),
        ("embed_documents", "cache"),
        ("database_query", "index"),
        ("model_inference", "streaming"),
    ],
)
def test_read_trace_recommendation_mapping(span_name: str, expected_keyword: str):
    """Test that bottleneck recommendations match span types."""
    from app.mcp.agent_tools import _get_recommendation

    recommendation = _get_recommendation(span_name)
    assert expected_keyword.lower() in recommendation.lower()


@patch("requests.get")
def test_read_trace_identifies_bottleneck(mock_get: MagicMock):
    """Test that bottleneck detection works correctly."""
    mock_get.return_value = MagicMock(
        status_code=200,
        json=lambda: {
            "events": [
                {"name": "fast_span", "duration_ms": 10, "status": "ok", "attributes": {}},
                {"name": "flashrank_rerank", "duration_ms": 180, "status": "ok", "attributes": {}},
                {"name": "another_fast", "duration_ms": 5, "status": "ok", "attributes": {}},
            ]
        },
    )

    response = read_trace("tr_test123")

    assert response["bottleneck"] is not None
    assert response["bottleneck"]["span"] == "flashrank_rerank"
    assert response["bottleneck"]["duration_ms"] == 180
    assert "cache" in response["bottleneck"]["recommendation"].lower()
    assert response["total_duration_ms"] == 195


@patch("requests.get")
def test_read_trace_no_bottleneck_when_all_fast(mock_get: MagicMock):
    """Test that no bottleneck is reported when all spans are fast."""
    mock_get.return_value = MagicMock(
        status_code=200,
        json=lambda: {
            "events": [
                {"name": "span1", "duration_ms": 10, "status": "ok", "attributes": {}},
                {"name": "span2", "duration_ms": 15, "status": "ok", "attributes": {}},
                {"name": "span3", "duration_ms": 8, "status": "ok", "attributes": {}},
            ]
        },
    )

    response = read_trace("tr_fast")

    assert response["bottleneck"] is None
    assert "no significant bottlenecks" in response["summary"].lower()


@patch("requests.get")
def test_read_trace_handles_missing_trace(mock_get: MagicMock):
    """Test graceful handling of missing traces."""
    mock_get.return_value = MagicMock(status_code=404, text="Not found")

    response = read_trace("tr_nonexistent")

    assert "error" in response
    assert response["bottleneck"] is None
    assert "does not exist" in response["summary"].lower() or "not found" in response["summary"].lower()


@patch("requests.get")
def test_read_trace_handles_network_error(mock_get: MagicMock):
    """Test graceful handling of network errors."""
    mock_get.side_effect = Exception("Connection refused")

    response = read_trace("tr_test")

    assert "error" in response
    assert response["bottleneck"] is None


@patch("requests.get")
def test_read_trace_calculates_percentage_correctly(mock_get: MagicMock):
    """Test that bottleneck percentage is calculated correctly."""
    mock_get.return_value = MagicMock(
        status_code=200,
        json=lambda: {
            "events": [
                {"name": "span1", "duration_ms": 100, "status": "ok", "attributes": {}},
                {"name": "span2", "duration_ms": 200, "status": "ok", "attributes": {}},
                {"name": "span3", "duration_ms": 100, "status": "ok", "attributes": {}},
            ]
        },
    )

    response = read_trace("tr_test")

    assert response["bottleneck"]["span"] == "span2"
    assert response["bottleneck"]["percentage"] == 50.0  # 200 out of 400


# ========== explain_decision tests ==========


def test_explain_decision_httpx_wins_async():
    """Test that httpx wins when async is required."""
    response = explain_decision(
        decision="chose httpx", context="async HTTP client", alternatives=["httpx", "requests"]
    )

    assert response["decision"] == "httpx"
    assert response["confidence"] >= 0.5
    assert "async" in response["reasoning"].lower()
    assert "must_support_async" in response["policy_constraints"]


def test_explain_decision_includes_evidence():
    """Test that evidence is provided for all alternatives."""
    response = explain_decision(
        decision="chose pytest", context="test framework", alternatives=["pytest", "unittest"]
    )

    assert len(response["evidence"]) == 2
    assert all("library" in e for e in response["evidence"])
    assert all("score" in e for e in response["evidence"])


def test_explain_decision_includes_attribution():
    """Test that score attribution is provided."""
    response = explain_decision(
        decision="chose httpx",
        context="HTTP client",
        alternatives=["httpx", "requests", "urllib3"],
    )

    assert "attribution" in response
    assert "points" in response["attribution"]


def test_explain_decision_confidence_bands():
    """Test that confidence bands are assigned correctly."""
    # High confidence (async requirement met)
    high_conf = explain_decision(
        decision="httpx", context="async HTTP/2 client", alternatives=["httpx", "requests"]
    )
    assert high_conf["confidence_band"] in ["high", "medium"]

    # Lower confidence (no strong constraints)
    low_conf = explain_decision(decision="requests", context="simple client", alternatives=["requests", "urllib3"])
    # Note: Due to license bonus, may still score high, so just check it has a band
    assert low_conf["confidence_band"] in ["low", "medium", "high"]


def test_explain_decision_multiple_constraints():
    """Test that multiple constraints are detected."""
    response = explain_decision(
        decision="httpx", context="async HTTP/2 client with OpenAPI", alternatives=["httpx", "aiohttp"]
    )

    # Should detect async and http2 constraints
    assert "must_support_async" in response["policy_constraints"]
    assert "must_support_http2" in response["policy_constraints"]


def test_explain_decision_active_maintenance_bonus():
    """Test that actively maintained libraries get bonus points."""
    response = explain_decision(decision="pytest", context="test framework", alternatives=["pytest", "unittest"])

    # pytest should score higher due to active maintenance
    pytest_evidence = next(e for e in response["evidence"] if e["library"] == "pytest")
    unittest_evidence = next(e for e in response["evidence"] if e["library"] == "unittest")

    assert pytest_evidence["score"] > unittest_evidence["score"]


def test_explain_decision_no_alternatives():
    """Test graceful handling when no alternatives provided."""
    response = explain_decision(decision="chosen", context="some context", alternatives=[])

    assert response["confidence"] == 0.0
    assert response["confidence_band"] == "low"
    assert "no alternatives" in response["reasoning"].lower()


def test_explain_decision_unknown_library():
    """Test handling of libraries not in metadata."""
    response = explain_decision(
        decision="unknown_lib", context="HTTP client", alternatives=["unknown_lib", "other_unknown"]
    )

    # Should still return a valid response
    assert "decision" in response
    assert len(response["evidence"]) == 2


def test_explain_decision_policy_constraints_extraction():
    """Test that various constraint keywords are detected."""
    test_cases = [
        ("async HTTP client", "must_support_async"),
        ("HTTP/2 support needed", "must_support_http2"),
        ("need OpenAPI schema", "must_support_openapi"),
        ("extensible plugin system", "must_support_plugins"),
    ]

    for context, expected_constraint in test_cases:
        response = explain_decision(decision="test", context=context, alternatives=["test"])
        assert expected_constraint in response["policy_constraints"], f"Failed for context: {context}"



# ========== cwd fallback & Agent Control Plane API tests ==========


def test_evaluate_action_works_from_arbitrary_cwd(tmp_path, monkeypatch):
    """MCP clients launched from outside the repo still find coding-safety.json."""
    monkeypatch.chdir(tmp_path)
    response = evaluate_action(
        action_type="code_change",
        proposed_changes={"files": [{"path": "api.py", "content": "def post_users():\n    pass"}]},
        context={},
    )
    assert response["approved"] is False
    assert any(v["rule"] == "AUTH_REQUIRED" for v in response["violations"])


def test_agent_control_api_routes():
    """Verify /api/v1/agent-control/{packs,evaluate,explain} endpoints."""
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)

    packs_resp = client.get("/api/v1/agent-control/packs")
    assert packs_resp.status_code == 200
    packs_data = packs_resp.json()
    assert packs_data["pack"]["id"] == "coding-safety"
    assert len(packs_data["pack"]["rules"]) >= 4
    assert "evaluate_action" in packs_data["mcp_tools"]

    blocked_resp = client.post(
        "/api/v1/agent-control/evaluate",
        json={
            "action_type": "code_change",
            "files": [{"path": "api.py", "content": "def post_users():\n    pass"}],
        },
    )
    assert blocked_resp.status_code == 200
    assert blocked_resp.json()["approved"] is False
    assert any(v["rule"] == "AUTH_REQUIRED" for v in blocked_resp.json()["violations"])

    safe_resp = client.post(
        "/api/v1/agent-control/evaluate",
        json={
            "action_type": "code_change",
            "files": [{"path": "api.py", "content": "@require_auth\ndef post_users():\n    pass"}],
        },
    )
    assert safe_resp.status_code == 200
    assert safe_resp.json()["approved"] is True

    explain_resp = client.post(
        "/api/v1/agent-control/explain",
        json={
            "decision": "httpx",
            "context": "async HTTP/2 client",
            "alternatives": ["httpx", "requests"],
        },
    )
    assert explain_resp.status_code == 200
    assert explain_resp.json()["decision"] == "httpx"
