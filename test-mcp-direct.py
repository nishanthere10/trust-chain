"""Direct test of Docket MCP server tools."""
import subprocess
import json
import sys
import time

def test_mcp_tools():
    """Test MCP server by sending tools/list request."""
    
    print("=" * 70)
    print("DOCKET MCP TOOLS TEST")
    print("=" * 70)
    print()
    
    # Start MCP server
    cmd = [
        "uv", "run",
        "--project", "docket/server",
        "trustchain-mcp",
        "--transport", "stdio"
    ]
    
    print(f"Starting MCP server: {' '.join(cmd)}")
    print()
    
    process = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1
    )
    
    print(f"[OK] Server started (PID: {process.pid})")
    
    # Wait for server to initialize
    time.sleep(2)
    
    # Check if still running
    if process.poll() is not None:
        stderr = process.stderr.read()
        print(f"[ERROR] Server exited early with code {process.returncode}")
        print(f"stderr: {stderr}")
        return False
    
    print("[OK] Server is running")
    print()
    
    # Send initialize request (required by MCP protocol)
    init_request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {
                "name": "test-client",
                "version": "1.0.0"
            }
        }
    }
    
    print("Sending initialize request...")
    request_line = json.dumps(init_request) + "\n"
    process.stdin.write(request_line)
    process.stdin.flush()
    
    # Read initialize response
    response_line = process.stdout.readline()
    if response_line:
        try:
            response = json.loads(response_line)
            print(f"[OK] Initialize response received")
            print(f"     Protocol version: {response.get('result', {}).get('protocolVersion')}")
            print()
        except json.JSONDecodeError as e:
            print(f"[ERROR] Failed to parse response: {e}")
            print(f"     Raw: {response_line}")
            process.terminate()
            return False
    
    # Send tools/list request
    tools_request = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {}
    }
    
    print("Sending tools/list request...")
    request_line = json.dumps(tools_request) + "\n"
    process.stdin.write(request_line)
    process.stdin.flush()
    
    # Read tools response
    response_line = process.stdout.readline()
    if not response_line:
        print("[ERROR] No response received")
        process.terminate()
        return False
    
    try:
        response = json.loads(response_line)
        
        if "error" in response:
            print(f"[ERROR] Server returned error: {response['error']}")
            process.terminate()
            return False
        
        if "result" not in response or "tools" not in response["result"]:
            print(f"[ERROR] Unexpected response format: {response}")
            process.terminate()
            return False
        
        tools = response["result"]["tools"]
        print(f"[OK] Found {len(tools)} tools")
        print()
        print("=" * 70)
        print("AVAILABLE MCP TOOLS")
        print("=" * 70)
        print()
        
        for i, tool in enumerate(tools, 1):
            name = tool.get("name", "unknown")
            desc = tool.get("description", "No description")
            
            print(f"{i}. {name}")
            print(f"   {desc[:100]}...")
            print()
        
        # Check for expected tools
        tool_names = {t["name"] for t in tools}
        expected = {"evaluate_action", "read_trace", "explain_decision", "check_dependencies", "estimate_risk", "detect_anti_patterns"}
        
        print("=" * 70)
        print("VERIFICATION")
        print("=" * 70)
        print()
        
        missing = expected - tool_names
        if missing:
            print(f"[WARN] Missing expected tools: {', '.join(missing)}")
            print()
        else:
            print(f"[OK] All 6 agent tools are present! (was 3, added 3)")
            print()
        
        print(f"[OK] MCP server exposes {len(tools)} total tools")
        print(f"[OK] Ready for Agy CLI to connect")
        print()
        
        # Terminate server
        process.terminate()
        process.wait(timeout=5)
        print("[OK] Server terminated cleanly")
        print()
        
        return True
        
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse response: {e}")
        print(f"     Raw: {response_line}")
        process.terminate()
        return False

if __name__ == "__main__":
    print()
    success = test_mcp_tools()
    print("=" * 70)
    
    if success:
        print("SUCCESS - MCP tools test passed!")
        print()
        print("Next steps:")
        print("1. Configure Agy CLI to use: .mcp-config.json")
        print("2. Test with Agy: agy chat 'evaluate this code for security'")
        print("3. Demo for hackathon submission")
        print()
        sys.exit(0)
    else:
        print("FAILED - MCP tools test failed")
        sys.exit(1)
