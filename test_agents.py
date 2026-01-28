#!/usr/bin/env python3
"""Direct LLM + Supervisor test - bypasses graph to test core functionality"""

import asyncio
import sys
sys.path.insert(0, ".")

from src.config import get_settings
from src.core.llm import LLMClient
from src.agents.supervisor import SupervisorAgent
from src.agents.tester import TesterAgent
from src.agents.worker import WorkerAgent
from src.core.state import create_initial_state

async def test_direct_agents():
    print("=" * 70)
    print("AI² Direct Agent Test (bypasses graph)")
    print("=" * 70)
    
    settings = get_settings()
    
    # Test 1: LLM Client
    print("\n[1] Testing LLM Client...")
    try:
        client = LLMClient(settings)
        print(f"    Provider: {client.provider}")
        response = client.create_message(
            system="Be brief.",
            messages=[{"role": "user", "content": "Say hello"}],
            max_tokens=50,
        )
        print(f"    Response: {response[:100]}")
        print("    ✅ LLM Client works")
    except Exception as e:
        print(f"    ❌ FAILED: {e}")
        return False
    
    # Test 2: Supervisor planning
    print("\n[2] Testing Supervisor planning...")
    try:
        supervisor = SupervisorAgent(settings)
        state = create_initial_state(
            session_id="test-123",
            chat_id=12345,
            user_id=67890,
            requirements="写一个简单的 Hello World 程序",
        )
        result = await supervisor.plan_milestones(state)
        milestones = result.get("milestones", [])
        print(f"    Status: {result.get('status')}")
        print(f"    Milestones: {len(milestones)}")
        for i, m in enumerate(milestones):
            print(f"      {i+1}. {m.get('title', 'N/A')}")
        
        if milestones:
            print("    ✅ Supervisor planning works")
            state = {**state, **result}
        else:
            print("    ❌ FAILED: No milestones generated")
            return False
    except Exception as e:
        print(f"    ❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 3: Tester writes tests
    print("\n[3] Testing Tester writing tests...")
    try:
        tester = TesterAgent(settings)
        # Update state with milestone info
        state["current_milestone_index"] = 0
        result = await tester.write_tests(state)
        test_code = result.get("test_code", "")
        print(f"    Test code length: {len(test_code)} chars")
        if test_code:
            print(f"    First 200 chars:\n    {test_code[:200]}")
            print("    ✅ Tester works")
            state = {**state, **result}
        else:
            print("    ❌ FAILED: No test code generated")
            return False
    except Exception as e:
        print(f"    ❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 4: Worker writes code
    print("\n[4] Testing Worker writing code...")
    try:
        worker = WorkerAgent(settings)
        result = await worker.write_code(state)
        current_code = result.get("current_code", {})
        print(f"    Files generated: {list(current_code.keys())}")
        if current_code:
            for filename, content in current_code.items():
                print(f"    {filename}: {len(content)} chars")
            print("    ✅ Worker works")
        else:
            print("    ❌ FAILED: No code generated")
            return False
    except Exception as e:
        print(f"    ❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print("\n" + "=" * 70)
    print("✅ ALL AGENT TESTS PASSED!")
    print("=" * 70)
    return True

if __name__ == "__main__":
    success = asyncio.run(test_direct_agents())
    sys.exit(0 if success else 1)
