#!/usr/bin/env python3
"""E2E test script for AI² - simulates full create_session flow"""

import asyncio
import sys
sys.path.insert(0, ".")

from src.config import get_settings
from src.core.graph import SessionManager

async def test_full_flow():
    print("=" * 60)
    print("AI² E2E Test - Simulating /new command")
    print("=" * 60)
    
    print("\n[1] Loading settings...")
    settings = get_settings()
    print(f"    Gemini key: {settings.gemini_api_key[:20]}...")
    print(f"    Anthropic key: {settings.anthropic_api_key[:30]}...")
    
    print("\n[2] Creating SessionManager...")
    sm = SessionManager(settings)
    
    print("\n[3] Creating session with simple requirement...")
    try:
        # Simulate a Telegram chat
        fake_chat_id = 12345
        fake_user_id = 67890
        requirement = "写一个 Hello World 程序"
        
        await sm.create_session(
            chat_id=fake_chat_id,
            user_id=fake_user_id,
            requirements=requirement,
        )
        
        print("\n✅ Session created successfully!")
        
        # Check session state
        session = sm._sessions.get(fake_chat_id)
        if session:
            state = session.get("state", {})
            milestones = state.get("milestones", [])
            print(f"\n[4] Session state:")
            print(f"    Status: {state.get('status')}")
            print(f"    Milestones: {len(milestones)}")
            for i, m in enumerate(milestones):
                print(f"      {i+1}. {m.get('title', 'N/A')}")
        
        return True
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(test_full_flow())
    sys.exit(0 if success else 1)
