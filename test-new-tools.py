#!/usr/bin/env python3
"""Test the 3 new MCP tools"""

import json
import sys
sys.path.insert(0, "docket/server")

from app.mcp.agent_tools import check_dependencies, estimate_risk, detect_anti_patterns

print("=" * 70)
print("TESTING NEW MCP TOOLS")
print("=" * 70)
print()

# Test 1: check_dependencies
print("[1/3] Testing check_dependencies...")
requirements = """
django==3.2.15
flask==2.2.0
requests==2.28.0
pillow==9.5.0
"""

result = check_dependencies(requirements)
print(f"  Vulnerable: {len(result['vulnerable_packages'])}")
print(f"  Summary: {result['summary']}")
for vuln in result['vulnerable_packages']:
    print(f"    - {vuln['package']}: {vuln['cve']} ({vuln['severity']})")
print()

# Test 2: estimate_risk
print("[2/3] Testing estimate_risk...")
code_change = {
    'files': [
        {
            'path': 'auth/login.py',
            'content': 'password = "secret123"\ndef authenticate(user, pwd):\n    return user.password == pwd'
        }
    ]
}

result = estimate_risk(
    code_change=code_change,
    deployment_environment="production",
    affected_systems=["auth", "security"]
)
print(f"  Risk: {result['risk_level']} ({result['risk_score']}/10)")
print(f"  Factors: {len(result['factors'])}")
for factor in result['factors'][:3]:
    print(f"    - {factor}")
print(f"  Mitigation: {result['mitigation'][0]}")
print()

# Test 3: detect_anti_patterns
print("[3/3] Testing detect_anti_patterns...")
bad_code = """
class GodClass:
    def method1(self): pass
    def method2(self): pass
    def method3(self): pass
    def method4(self): pass
    def method5(self): pass
    def method6(self): pass
    def method7(self): pass
    def method8(self): pass
    def method9(self): pass
    def method10(self): pass
    def method11(self): pass
    def method12(self): pass
    def method13(self): pass
    def method14(self): pass
    def method15(self): pass
    def method16(self): pass
    def method17(self): pass
    def method18(self): pass
    def method19(self): pass
    def method20(self): pass
    def method21(self): pass

try:
    result = do_something()
except:
    pass

x = y * 42 + 999
"""

result = detect_anti_patterns(bad_code, language="python")
print(f"  Anti-patterns: {len(result['anti_patterns'])}")
print(f"  Maintainability: {result['maintainability_score']}/100 (Grade: {result['grade']})")
print(f"  High: {result['severity_counts']['high']}, Medium: {result['severity_counts']['medium']}, Low: {result['severity_counts']['low']}")
for pattern in result['anti_patterns'][:3]:
    print(f"    - {pattern['pattern']}: {pattern['description']}")
print()

print("=" * 70)
print("SUCCESS - All 3 new tools working!")
print("Tool count: 11 → 14 MCP tools")
print("=" * 70)
