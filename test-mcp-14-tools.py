#!/usr/bin/env python3
"""Verify MCP server exposes 14 tools (was 11, now +3)"""

import json
import subprocess
import sys

print("\n" + "=" * 70)
print("  MCP SERVER TOOL COUNT VERIFICATION")
print("=" * 70 + "\n")

# Start MCP server
proc = subprocess.Popen(
    ["uv", "run", "--project", "docket/server", "trustchain-mcp", "--transport", "stdio"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True
)

# Send tools/list request
request = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/list",
    "params": {}
}

proc.stdin.write(json.dumps(request) + "\n")
proc.stdin.flush()

# Read response
response = proc.stdout.readline()
proc.terminate()

try:
    data = json.loads(response)
    tools = data.get("result", {}).get("tools", [])
    
    print(f"MCP server exposes {len(tools)} tools:\n")
    
    # Group by category
    agent_tools = []
    trustchain_tools = []
    
    for tool in tools:
        name = tool['name']
        if name in ['evaluate_action', 'read_trace', 'explain_decision', 'check_dependencies', 'estimate_risk', 'detect_anti_patterns']:
            agent_tools.append(name)
        else:
            trustchain_tools.append(name)
    
    print("Agent Control Plane Tools (6):")
    for name in agent_tools:
        print(f"  - {name}")
    
    print(f"\nTrustChain Domain Tools ({len(trustchain_tools)}):")
    for name in trustchain_tools[:5]:
        print(f"  - {name}")
    if len(trustchain_tools) > 5:
        print(f"  ... and {len(trustchain_tools) - 5} more")
    
    print(f"\n{'=' * 70}")
    if len(tools) >= 14:
        print("SUCCESS - 14+ tools exposed (was 11, added 3)")
    else:
        print(f"WARNING - Expected 14+ tools, found {len(tools)}")
    print("=" * 70 + "\n")
    
    sys.exit(0 if len(tools) >= 14 else 1)
    
except Exception as e:
    print(f"ERROR: {e}")
    print(f"Response: {response}")
    sys.exit(1)
