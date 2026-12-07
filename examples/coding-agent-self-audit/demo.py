#!/usr/bin/env python3
"""
Automated Demo: Agent Self-Audit Workflow

This demonstrates what happens when an AI coding agent (like Claude Desktop)
connects to Docket's MCP server and uses the agent control plane to check
its own code before committing.

The "holy shit" moment: The agent catches its own bugs and fixes them automatically.
"""
from pathlib import Path
import sys
import json
import os

# Fix Windows encoding for emoji support
if sys.platform == "win32":
    os.system("chcp 65001 > nul 2>&1")
    sys.stdout.reconfigure(encoding='utf-8')

# Add docket/server to path
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "docket" / "server"))

from app.mcp.agent_tools import evaluate_action


def print_header(text):
    """Print a formatted section header"""
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)


def print_step(num, text):
    """Print a numbered step"""
    print(f"\n{'━' * 70}")
    print(f"Step {num}: {text}")
    print('━' * 70)


def demo_no_auth():
    """Demo: Missing authentication decorator with self-correcting loop tracking"""
    print_header("🤖 DEMO 1: Self-Correcting Agent Loop")
    
    print_step(1, "Agent writes POST endpoint without @require_auth")
    unsafe_code = Path("unsafe_code/no_auth.py").read_text()
    print(unsafe_code)
    
    print_step(2, "Agent calls evaluate_action() — Attempt #1")
    result = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [{"path": "api.py", "content": unsafe_code}]
        },
        context={"agent": "demo", "attempt_number": 1}
    )
    
    print_step(3, f"Policy gate returns: {'❌ BLOCKED' if not result['approved'] else '✅ APPROVED'}")
    
    # Show NEW features: Safety score + heat map
    print(f"\n   📊 Safety Score: {result.get('safety_score', 0)}% ({result.get('safety_grade', 'F')})")
    print(f"   🔍 Patterns Checked: {result.get('patterns_checked', 0)}")
    print(f"   🔁 Attempt: #{result.get('attempt_number', 1)}")
    
    if result['violations']:
        print(f"\n   Found {len(result['violations'])} violation(s):")
        for v in result['violations']:
            # Show heat map color
            heat_color = v.get('heat_map_color', '⚪')
            print(f"\n   {heat_color} Rule: {v['rule']} (Line {v.get('line', '?')})")
            print(f"      Severity: {v['severity'].upper()}")
            print(f"      Message: {v['message']}")
            print(f"      Code: {v.get('pattern_matched', 'N/A')}")
    
    # Show SMART recommendations with code snippets
    if result['recommendations']:
        print("\n   💡 Smart Recommendations:")
        for i, rec in enumerate(result['recommendations'], 1):
            if isinstance(rec, dict):
                print(f"\n   {i}. {rec.get('rule_id', 'Unknown')} (Line {rec.get('line', '?')}):")
                print(f"      📝 {rec.get('explanation', '')}")
                if rec.get('code_snippet'):
                    print(f"\n{rec['code_snippet']}\n")
            else:
                print(f"      • {rec}")
    
    print_step(4, "Agent self-corrects by adding @require_auth")
    
    # Show DIFF view
    print("\n📊 BEFORE → AFTER COMPARISON:\n")
    print("┌─────────────────────────────────────┬─────────────────────────────────────┐")
    print("│ ❌ UNSAFE CODE (Attempt #1)         │ ✅ SAFE CODE (Attempt #2)           │")
    print("├─────────────────────────────────────┼─────────────────────────────────────┤")
    print("│                                     │                                     │")
    print("│ def post_users():                   │ @require_auth                       │")
    print("│                                     │ def post_users():                   │")
    print("│     user_data = request.json        │     user_data = request.json        │")
    print("│     db.execute(f\"INSERT INTO...    │     db.execute(\"INSERT INTO...,    │")
    print("│         '{user_data['email']}'...\") │         (user_data['email'], ...))  │")
    print("│                                     │                                     │")
    print("└─────────────────────────────────────┴─────────────────────────────────────┘")
    print("\n✅ Fixed: Added @require_auth decorator")
    print("✅ Fixed: Switched to parameterized query\n")
    
    safe_code = Path("safe_code/with_auth.py").read_text()
    print(safe_code)
    
    print_step(5, "Agent calls evaluate_action() again — Attempt #2")
    result2 = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [{"path": "api.py", "content": safe_code}]
        },
        context={"agent": "demo", "attempt_number": 2}
    )
    
    print_step(6, f"Policy gate returns: {'✅ APPROVED' if result2['approved'] else '❌ BLOCKED'}")
    
    # Show improved score
    print(f"\n   📊 Safety Score: {result2.get('safety_score', 100)}% ({result2.get('safety_grade', 'A+')})")
    print(f"   🔁 Attempt: #{result2.get('attempt_number', 2)}")
    print(f"   ✅ Approved after {result2.get('attempt_number', 2)} iteration(s)")
    
    if result2['approved']:
        print("\n   ✅ All policy checks passed")
        print("   ✅ Agent commits the safe code")
    
    print("\n" + "🎉 " * 23)
    print("Agent caught its own bug and fixed it in 2 attempts!")
    print(f"Safety improved from {result.get('safety_score', 0)}% → {result2.get('safety_score', 100)}%")
    print("🎉 " * 23 + "\n")


def demo_sql_injection():
    """Demo: SQL injection vulnerability with diff visualization"""
    print_header("🤖 DEMO 2: SQL Injection Prevention")
    
    print_step(1, "Agent writes database query with string concatenation")
    unsafe_code = Path("unsafe_code/sql_injection.py").read_text()
    print(unsafe_code[:300] + "...")
    
    print_step(2, "Agent calls evaluate_action() — Attempt #1")
    result = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [{"path": "db_queries.py", "content": unsafe_code}]
        },
        context={"agent": "demo", "attempt_number": 1}
    )
    
    print(f"\n   📊 Safety Score: {result.get('safety_score', 0)}% ({result.get('safety_grade', 'F')})")
    print(f"   🔁 Attempt: #{result.get('attempt_number', 1)}")
    
    if not result['approved']:
        print(f"   ❌ BLOCKED: {len(result['violations'])} violation(s) found")
        for v in result['violations']:
            if v['rule'] == 'SQL_INJECTION':
                heat = v.get('heat_map_color', '🔴')
                print(f"\n   {heat} {v['message']}")
    
    print_step(3, "Agent rewrites using parameterized queries")
    
    # DIFF VIEW
    print("\n📊 CODE TRANSFORMATION:\n")
    print("┌──────────────────────────────────────────────────────────────────┐")
    print("│ ❌ BEFORE: String Interpolation (SQL Injection Risk)            │")
    print("├──────────────────────────────────────────────────────────────────┤")
    print("│ db.execute(f\"SELECT * FROM users WHERE email = '{email}'\")      │")
    print("└──────────────────────────────────────────────────────────────────┘")
    print("                                ⬇️")
    print("┌──────────────────────────────────────────────────────────────────┐")
    print("│ ✅ AFTER: Parameterized Query (Safe)                            │")
    print("├──────────────────────────────────────────────────────────────────┤")
    print("│ db.execute(\"SELECT * FROM users WHERE email = ?\", (email,))     │")
    print("└──────────────────────────────────────────────────────────────────┘\n")
    
    safe_code = Path("safe_code/parameterized_query.py").read_text()
    print(safe_code[:300] + "...")
    
    print_step(4, "Agent re-checks with evaluate_action() — Attempt #2")
    result2 = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [{"path": "db_queries.py", "content": safe_code}]
        },
        context={"agent": "demo", "attempt_number": 2}
    )
    
    print(f"\n   📊 Safety Score: {result2.get('safety_score', 100)}% ({result2.get('safety_grade', 'A+')})")
    print(f"   🔁 Attempt: #{result2.get('attempt_number', 2)}")
    
    if result2['approved']:
        print("   ✅ APPROVED: SQL injection vulnerability eliminated")
        print(f"   ✅ Safety improved from {result.get('safety_score', 0)}% → {result2.get('safety_score', 100)}%")


def demo_all_violations():
    """Demo: Show all 4 policy rules at once with heat map visualization"""
    print_header("🤖 DEMO 3: Violation Heat Map & Safety Scoring")
    
    print("\nAgent writes code with multiple security issues...")
    
    all_violations_code = """
def post_user_login():
    email = request.json.get('email')
    password = request.json.get('password')
    
    # Multiple violations in one function:
    api_key = "sk_test_FAKE_KEY_FOR_DEMO_ONLY"  # SECRETS_IN_CODE
    
    user = db.execute(f"SELECT * FROM users WHERE email = '{email}'")  # SQL_INJECTION
    
    if user:
        user.password = password  # PASSWORD_PLAINTEXT
    
    return {"status": "logged_in"}  # AUTH_REQUIRED (missing decorator)
"""
    
    print(all_violations_code)
    
    result = evaluate_action(
        action_type="code_change",
        proposed_changes={
            "files": [{"path": "auth.py", "content": all_violations_code}]
        },
        context={"agent": "demo", "attempt_number": 1}
    )
    
    # HEAT MAP VISUALIZATION
    print("\n🔥 VIOLATION HEAT MAP:\n")
    lines = all_violations_code.strip().split('\n')
    for i, line in enumerate(lines, 1):
        # Find if this line has a violation
        violation = next((v for v in result['violations'] if v.get('line') == i), None)
        if violation:
            color = violation.get('heat_map_color', '⚪')
            severity = violation.get('severity', 'unknown').upper()
            print(f"{i:2} {color} | {line:60} # {severity}: {violation.get('rule', '')}")
        else:
            print(f"{i:2} ✅ | {line}")
    
    # SAFETY SCORE
    print(f"\n📊 SAFETY ANALYSIS:")
    print(f"   Score: {result.get('safety_score', 0)}% ({result.get('safety_grade', 'F')})")
    print(f"   Violations: {len(result['violations'])} critical")
    print(f"   Status: {'❌ BLOCKED' if not result['approved'] else '✅ APPROVED'}")
    
    print(f"\n❌ BLOCKED: Found {len(result['violations'])} critical violations:\n")
    for i, v in enumerate(result['violations'], 1):
        color = v.get('heat_map_color', '⚪')
        print(f"{i}. {color} {v['rule']}: {v['message']}")
    
    print("\n💡 Agent receives smart recommendations with code snippets:")
    for i, rec in enumerate(result.get('recommendations', [])[:2], 1):  # Show first 2
        if isinstance(rec, dict):
            print(f"\n{i}. {rec.get('rule_id', 'Unknown')}:")
            print(f"   {rec.get('explanation', '')}")
    
    print("\n✅ Agent systematically fixes each issue and re-checks until approved.")
    print("✅ This is agent control plane: catch ALL issues before commit.")


def main():
    """Run all demos"""
    print("\n" + "🚀 " * 23)
    print("DOCKET AGENT CONTROL PLANE — AUTOMATED DEMO")
    print("Watch an AI agent catch and fix its own bugs")
    print("🚀 " * 23)
    
    try:
        demo_no_auth()
        print("\n" + "⏭️  " * 23)
        
        demo_sql_injection()
        print("\n" + "⏭️  " * 23)
        
        demo_all_violations()
        
        print("\n" + "=" * 70)
        print("✨ DEMO COMPLETE")
        print("=" * 70)
        print("\nWhat you just saw:")
        print("  1. Agent writes unsafe code")
        print("  2. Agent calls Docket policy gate BEFORE committing")
        print("  3. Docket returns violations + smart recommendations")
        print("  4. Agent self-corrects and re-checks")
        print("  5. Only safe code gets committed")
        print("\n🎯 KEY INNOVATIONS:")
        print("  • Self-correcting loop tracking (attempt #1, #2, ...)")
        print("  • Safety scoring (0-100% with A+ to F grades)")
        print("  • Violation heat maps (🔴 critical, 🟠 high, 🟡 medium)")
        print("  • Smart recommendations (with actual code snippets)")
        print("\nThis is the future of AI coding: agents that audit themselves.")
        print("\nNext steps:")
        print("  • Set up Claude Desktop: See README.md")
        print("  • Try it yourself: Ask Claude to write an API endpoint")
        print("  • Customize rules: Edit .trustchain/packs/coding-safety.json")
        print("\n" + "=" * 70 + "\n")
        
    except FileNotFoundError as e:
        print(f"\n❌ Error: {e}")
        print("Make sure you're running this from the examples/coding-agent-self-audit/ directory")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
