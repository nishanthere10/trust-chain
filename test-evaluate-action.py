"""Test evaluate_action tool directly."""
import subprocess
import json
import time

def test_evaluate_action():
    """Test the evaluate_action MCP tool."""
    
    print()
    print("=" * 70)
    print("TEST: evaluate_action on unsafe-sql.py")
    print("=" * 70)
    print()
    
    # Read the unsafe code
    with open("examples/unsafe-sql.py", "r") as f:
        unsafe_code = f.read()
    
    print("Unsafe code loaded:")
    print("-" * 70)
    print(unsafe_code[:300] + "...")
    print("-" * 70)
    print()
    
    # Start MCP server
    cmd = [
        "uv", "run",
        "--project", "docket/server",
        "trustchain-mcp",
        "--transport", "stdio"
    ]
    
    print("Starting MCP server...")
    process = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1
    )
    
    time.sleep(2)
    
    if process.poll() is not None:
        print(f"[ERROR] Server exited with code {process.returncode}")
        return False
    
    print("[OK] Server started")
    print()
    
    # Initialize
    init_request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1.0"}
        }
    }
    
    process.stdin.write(json.dumps(init_request) + "\n")
    process.stdin.flush()
    response = process.stdout.readline()
    
    if not response:
        print("[ERROR] No initialize response")
        process.terminate()
        return False
    
    print("[OK] Server initialized")
    print()
    
    # Call evaluate_action
    evaluate_request = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": "evaluate_action",
            "arguments": {
                "action_type": "code_change",
                "proposed_changes": {
                    "files": [
                        {
                            "path": "examples/unsafe-sql.py",
                            "content": unsafe_code
                        }
                    ],
                    "description": "Test security evaluation"
                },
                "context": {
                    "attempt_number": 1
                }
            }
        }
    }
    
    print("Calling evaluate_action tool...")
    process.stdin.write(json.dumps(evaluate_request) + "\n")
    process.stdin.flush()
    
    response = process.stdout.readline()
    
    if not response:
        print("[ERROR] No response from evaluate_action")
        process.terminate()
        return False
    
    try:
        result = json.loads(response)
        
        if "error" in result:
            print(f"[ERROR] Tool returned error: {result['error']}")
            process.terminate()
            return False
        
        tool_result = result.get("result", {}).get("content", [{}])[0].get("text", "{}")
        evaluation = json.loads(tool_result)
        
        print("[OK] evaluation_action completed!")
        print()
        print("=" * 70)
        print("RESULTS")
        print("=" * 70)
        print()
        print(f"Approved: {evaluation.get('approved')}")
        print(f"Safety Score: {evaluation.get('safety_score')}/100")
        print(f"Safety Grade: {evaluation.get('safety_grade')}")
        print(f"Violations: {len(evaluation.get('violations', []))}")
        print()
        
        violations = evaluation.get("violations", [])
        if violations:
            print("=" * 70)
            print("VIOLATIONS DETECTED")
            print("=" * 70)
            print()
            
            for v in violations[:5]:  # Show first 5
                print(f"{v.get('heat_map_color', '🔴')} {v.get('severity', 'unknown').upper()}: {v.get('rule', 'UNKNOWN')}")
                print(f"   File: {v.get('file', 'unknown')}:{v.get('line', 0)}")
                print(f"   {v.get('message', 'No message')}")
                print(f"   Code: {v.get('pattern_matched', '')[:60]}")
                print(f"   Method: {v.get('method', 'regex')}")
                print()
        
        recommendations = evaluation.get("recommendations", [])
        if recommendations:
            print("=" * 70)
            print("RECOMMENDATIONS")
            print("=" * 70)
            print()
            
            for rec in recommendations[:3]:  # Show first 3
                print(f"Rule: {rec.get('rule_id', 'unknown')}")
                print(f"Fix:")
                print(rec.get('code_snippet', 'No snippet')[:300])
                print()
                print(f"Why: {rec.get('explanation', 'No explanation')[:100]}...")
                print()
        
        # Check for AST-based detection
        ast_violations = [v for v in violations if v.get('method') == 'AST']
        if ast_violations:
            print("=" * 70)
            print(f"✅ AST ANALYSIS WORKING ({len(ast_violations)} AST violations)")
            print("=" * 70)
            print()
            print("This proves we're using REAL static analysis, not just regex!")
            print()
        
        process.terminate()
        return True
        
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse response: {e}")
        print(f"Raw: {response}")
        process.terminate()
        return False

if __name__ == "__main__":
    success = test_evaluate_action()
    
    if success:
        print("=" * 70)
        print("SUCCESS - evaluate_action works!")
        print("=" * 70)
        print()
        print("Ready for Agy CLI demo:")
        print('  agy chat "Evaluate examples/unsafe-sql.py for security"')
        print()
    else:
        print("FAILED")
