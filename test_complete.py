#!/usr/bin/env python3
"""Complete E2E test - simulates full bot flow including approval and code generation"""

import asyncio
import sys
import os
import time
sys.path.insert(0, ".")

from src.config import get_settings
from src.core.graph import SessionManager
from src.core.state import SessionStatus

async def test_complete_flow():
    print("=" * 70)
    print("AI² Complete E2E Test")
    print("=" * 70)
    
    settings = get_settings()
    sm = SessionManager(settings)
    
    fake_chat_id = 99999
    fake_user_id = 11111
    requirement = "写一个简单的 Hello World 程序，输出 Hello World"
    
    # Step 1: Create session
    print("\n[Step 1] Creating session...")
    try:
        await sm.create_session(
            chat_id=fake_chat_id,
            user_id=fake_user_id,
            requirements=requirement,
        )
        print("  ✅ Session created")
    except Exception as e:
        print(f"  ❌ FAILED: {e}")
        return False
    
    # Step 2: Wait for milestones to be generated
    print("\n[Step 2] Waiting for milestones...")
    session = sm._sessions.get(fake_chat_id)
    if not session:
        print("  ❌ FAILED: No session found")
        return False
    
    state = session.get("state", {})
    milestones = state.get("milestones", [])
    status = state.get("status", "")
    
    # Wait up to 60 seconds for milestones
    for i in range(60):
        session = sm._sessions.get(fake_chat_id)
        state = session.get("state", {})
        milestones = state.get("milestones", [])
        status = state.get("status", "")
        
        if milestones:
            print(f"  ✅ Got {len(milestones)} milestones")
            for j, m in enumerate(milestones):
                print(f"     {j+1}. {m.get('title', 'N/A')}")
            break
        
        if i % 10 == 0:
            print(f"  ... waiting ({i}s), status={status}")
        await asyncio.sleep(1)
    else:
        print(f"  ❌ FAILED: No milestones after 60s (status={status})")
        return False
    
    # Step 3: Approve the plan
    print("\n[Step 3] Simulating approval...")
    try:
        await sm.handle_user_response(
            chat_id=fake_chat_id,
            response="approve",
        )
        print("  ✅ Approval sent")
    except Exception as e:
        print(f"  ❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Step 4: Wait for code generation and testing
    print("\n[Step 4] Waiting for code generation...")
    
    # Wait up to 120 seconds for code to be generated
    for i in range(120):
        session = sm._sessions.get(fake_chat_id)
        state = session.get("state", {})
        current_code = state.get("current_code", {})
        status = state.get("status", "")
        test_results = state.get("test_results", [])
        
        if current_code:
            print(f"  ✅ Code generated: {list(current_code.keys())}")
            break
        
        if i % 10 == 0:
            print(f"  ... waiting ({i}s), status={status}, tests={len(test_results)}")
        await asyncio.sleep(1)
    else:
        print(f"  ❌ FAILED: No code after 120s")
        return False
    
    # Step 5: Check if files were written to projects directory
    print("\n[Step 5] Checking projects directory...")
    session_id = session.get("session_id", "")
    project_dir = os.path.join(settings.projects_dir, session_id)
    
    if os.path.exists(project_dir):
        files = os.listdir(project_dir)
        print(f"  ✅ Project dir exists: {project_dir}")
        print(f"     Files: {files}")
    else:
        print(f"  ⚠️  Project dir not found (may be using temp dir): {project_dir}")
    
    # Final status
    print("\n" + "=" * 70)
    print("✅ ALL TESTS PASSED!")
    print("=" * 70)
    
    return True

if __name__ == "__main__":
    success = asyncio.run(test_complete_flow())
    sys.exit(0 if success else 1)
