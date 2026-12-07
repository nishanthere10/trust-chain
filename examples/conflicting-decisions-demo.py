"""Demo: Agent catches its own conflicting decisions."""
import sys
sys.path.insert(0, "docket/server")

from app.domain.agent_trace import start_run, commit_agent_step, evaluate_step_action
from app.db import init_db

def demo_conflicting_decisions():
    """Show agent detecting conflicting library choices."""
    
    print()
    print("=" * 70)
    print("DEMO: Agent Self-Audit - Conflicting Decisions")
    print("=" * 70)
    print()
    
    # Initialize database
    init_db()
    
    # Start agent run
    print("Starting agent run...")
    run_id = start_run(
        domain_pack_id="coding-safety",
        project_name="api-service",
        trigger_type="manual",
        trigger_detail="Demo: Library choice for HTTP client"
    )
    print(f"Run ID: {run_id}")
    print()
    
    # Decision 1: Choose httpx for async support
    print("Decision 1: Evaluating HTTP client options...")
    print("-" * 70)
    
    decision_1 = {
        "decision": "httpx",
        "context": "Need async HTTP client for concurrent requests",
        "alternatives": ["httpx", "requests", "aiohttp"],
        "constraints": ["must_support_async", "must_support_http2"],
        "confidence": 0.85
    }
    
    print(f"Decision: {decision_1['decision']}")
    print(f"Context: {decision_1['context']}")
    print(f"Confidence: {decision_1['confidence']}")
    print()
    
    step_1_id = commit_agent_step(
        run_id=run_id,
        step_number=1,
        action_type="library_choice",
        rationale="httpx provides async support and HTTP/2, required for performance",
        decision_data=decision_1,
        confidence=decision_1['confidence'],
        rejected_alternatives=["requests (no async)", "aiohttp (no HTTP/2)"]
    )
    
    print(f"Step 1 committed: {step_1_id}")
    print("Status: APPROVED")
    print()
    
    # Decision 2: Choose requests for team familiarity (CONFLICT!)
    print("Decision 2: Re-evaluating based on team expertise...")
    print("-" * 70)
    
    decision_2 = {
        "decision": "requests",
        "context": "Team is more familiar with requests library",
        "alternatives": ["httpx", "requests", "aiohttp"],
        "constraints": ["team_familiar", "stable_api"],
        "confidence": 0.80
    }
    
    print(f"Decision: {decision_2['decision']}")
    print(f"Context: {decision_2['context']}")
    print(f"Confidence: {decision_2['confidence']}")
    print()
    
    # Evaluate for conflicts
    print("Evaluating for conflicts...")
    result = evaluate_step_action(
        run_id=run_id,
        step_number=2,
        action_type="library_choice",
        proposed_decision=decision_2
    )
    
    if result.get("conflicts"):
        print()
        print("=" * 70)
        print("CONFLICT DETECTED!")
        print("=" * 70)
        print()
        
        for conflict in result["conflicts"]:
            print(f"Conflict Type: {conflict['type']}")
            print(f"Previous Decision: {conflict['previous_decision']}")
            print(f"New Decision: {conflict['new_decision']}")
            print(f"Confidence Gap: {conflict['confidence_gap']}")
            print()
            print("Analysis:")
            print(f"  - Previous reasoning: {conflict['previous_rationale']}")
            print(f"  - New reasoning: {conflict['new_rationale']}")
            print()
            print("Recommendation:")
            print("  Agent must resolve conflict before proceeding.")
            print("  Options:")
            print("    1. Keep httpx (async requirement is non-negotiable)")
            print("    2. Keep requests (team training takes priority)")
            print("    3. Re-evaluate with clearer constraints")
            print()
        
        # Simulate resolution: Keep httpx with updated reasoning
        print("=" * 70)
        print("CONFLICT RESOLUTION")
        print("=" * 70)
        print()
        
        resolution = {
            "decision": "httpx",
            "context": "Async support is non-negotiable for performance requirements",
            "alternatives": ["httpx", "requests", "aiohttp"],
            "constraints": ["must_support_async", "must_support_http2", "team_will_learn"],
            "confidence": 0.92
        }
        
        print("Re-evaluating with explicit priority: Performance > Team Familiarity")
        print()
        print(f"Final Decision: {resolution['decision']}")
        print(f"Confidence: {resolution['confidence']}")
        print(f"Reasoning: {resolution['context']}")
        print()
        print("Rejected alternatives:")
        print("  - requests: No async support (blocking requirement)")
        print("  - aiohttp: No HTTP/2 support (nice-to-have)")
        print()
        
        step_2_id = commit_agent_step(
            run_id=run_id,
            step_number=2,
            action_type="library_choice",
            rationale="Async is non-negotiable. Team will learn httpx (similar API to requests)",
            decision_data=resolution,
            confidence=resolution['confidence'],
            rejected_alternatives=["requests (no async)", "aiohttp (no HTTP/2)"],
            conflict_resolution=True
        )
        
        print(f"Step 2 committed: {step_2_id}")
        print("Status: APPROVED (conflict resolved)")
        print()
        
    else:
        print("No conflicts detected")
        print()
    
    # Summary
    print("=" * 70)
    print("DEMO SUMMARY")
    print("=" * 70)
    print()
    print("Agent Self-Audit Features Demonstrated:")
    print("1. Multi-step decision tracking")
    print("2. Conflict detection across steps")
    print("3. Confidence scoring")
    print("4. Explicit conflict resolution")
    print("5. Rejected alternatives tracking")
    print()
    print("Key Insight:")
    print("  Agent caught its own contradictory decision and forced re-evaluation")
    print("  with explicit constraint prioritization.")
    print()
    print(f"Run ID: {run_id}")
    print("View full audit trail in Docket UI: http://127.0.0.1:5050/workbench")
    print()

if __name__ == "__main__":
    try:
        demo_conflicting_decisions()
    except Exception as e:
        print(f"Demo failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
