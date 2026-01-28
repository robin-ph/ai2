#!/usr/bin/env python3
"""Self-test for simplified flow: Worker only, no Tester/tests"""

import asyncio
import sys
import os
sys.path.insert(0, ".")

from src.config import get_settings
from src.agents.supervisor import SupervisorAgent
from src.agents.worker import WorkerAgent
from src.core.state import create_initial_state

async def test_simplified_flow():
    print("=" * 60)
    print("Self-Test: Simplified Flow (No Tester)")
    print("=" * 60)
    
    settings = get_settings()
    
    # Test 1: Supervisor planning
    print("\n[1] Supervisor planning milestones...")
    supervisor = SupervisorAgent(settings)
    state = create_initial_state(
        session_id="selftest-123",
        chat_id=99999,
        user_id=88888,
        requirements="写一个简单的 Hello World 程序",
    )
    
    try:
        result = await supervisor.plan_milestones(state)
        milestones = result.get("milestones", [])
        print(f"    ✅ Got {len(milestones)} milestones")
        if not milestones:
            print("    ❌ FAILED: No milestones")
            return False
        state = {**state, **result}
    except Exception as e:
        print(f"    ❌ FAILED: {e}")
        return False
    
    # Test 2: Worker writes code (NO tester)
    print("\n[2] Worker writing code (NO Tester)...")
    worker = WorkerAgent(settings)
    state["current_milestone_index"] = 0
    
    try:
        result = await worker.write_code(state)
        current_code = result.get("current_code", {})
        print(f"    ✅ Generated {len(current_code)} files: {list(current_code.keys())}")
        if not current_code:
            print("    ❌ FAILED: No code generated")
            return False
    except Exception as e:
        print(f"    ❌ FAILED: {e}")
        return False
    
    # Test 3: Verify code runs
    print("\n[3] Verifying generated code runs...")
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        # Write code to temp dir
        for filename, content in current_code.items():
            filepath = os.path.join(tmpdir, filename)
            with open(filepath, "w") as f:
                f.write(content)
        
        # Find main file
        main_file = None
        for f in ["main.py", "hello.py", "hello_world.py", "app.py"]:
            if f in current_code:
                main_file = f
                break
        
        if not main_file:
            main_file = list(current_code.keys())[0]
        
        # Run it
        import subprocess
        result = subprocess.run(
            [sys.executable, os.path.join(tmpdir, main_file)],
            capture_output=True, text=True, timeout=5
        )
        
        if result.returncode == 0 and "Hello" in result.stdout:
            print(f"    ✅ Code runs successfully!")
            print(f"       Output: {result.stdout.strip()}")
        else:
            print(f"    ❌ FAILED: Code didn't output Hello")
            print(f"       stdout: {result.stdout}")
            print(f"       stderr: {result.stderr}")
            return False
    
    print("\n" + "=" * 60)
    print("✅ ALL SELF-TESTS PASSED!")
    print("=" * 60)
    return True

if __name__ == "__main__":
    success = asyncio.run(test_simplified_flow())
    sys.exit(0 if success else 1)
