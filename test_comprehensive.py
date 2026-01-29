#!/usr/bin/env python3
"""Comprehensive self-tests for AI² bot - must all pass before user testing"""

import asyncio
import sys
import os
import subprocess
import tempfile
import json
sys.path.insert(0, ".")

# Test results tracking
TESTS_RUN = 0
TESTS_PASSED = 0
TESTS_FAILED = 0

def test_result(name: str, passed: bool, details: str = ""):
    global TESTS_RUN, TESTS_PASSED, TESTS_FAILED
    TESTS_RUN += 1
    if passed:
        TESTS_PASSED += 1
        print(f"  ✅ {name}")
    else:
        TESTS_FAILED += 1
        print(f"  ❌ {name}: {details}")

async def test_llm_client():
    """Test 1: LLM Client works"""
    print("\n[Test 1] LLM Client")
    from src.config import get_settings
    from src.core.llm import LLMClient
    
    settings = get_settings()
    try:
        client = LLMClient(settings)
        response = client.create_message(
            system="Be brief.",
            messages=[{"role": "user", "content": "Say hello in one word"}],
            max_tokens=20,
        )
        test_result("LLM Client creates message", len(response) > 0, f"Empty response")
        test_result("LLM Client uses Anthropic", client.provider == "anthropic", f"Provider: {client.provider}")
    except Exception as e:
        test_result("LLM Client works", False, str(e))

async def test_supervisor():
    """Test 2: Supervisor creates milestones"""
    print("\n[Test 2] Supervisor Agent")
    from src.config import get_settings
    from src.agents.supervisor import SupervisorAgent
    from src.core.state import create_initial_state
    
    settings = get_settings()
    supervisor = SupervisorAgent(settings)
    state = create_initial_state(
        session_id="test-supervisor",
        chat_id=12345,
        user_id=67890,
        requirements="写一个简单的 Hello World 程序",
    )
    
    try:
        result = await supervisor.plan_milestones(state)
        milestones = result.get("milestones", [])
        test_result("Supervisor returns milestones", len(milestones) > 0, "No milestones")
        test_result("Milestones have titles", all("title" in m for m in milestones), "Missing titles")
    except Exception as e:
        test_result("Supervisor works", False, str(e))

async def test_worker():
    """Test 3: Worker generates code"""
    print("\n[Test 3] Worker Agent")
    from src.config import get_settings
    from src.agents.worker import WorkerAgent
    from src.core.state import create_initial_state
    
    settings = get_settings()
    worker = WorkerAgent(settings)
    state = create_initial_state(
        session_id="test-worker",
        chat_id=12345,
        user_id=67890,
        requirements="写一个简单的 Hello World 程序",
    )
    state["milestones"] = [{"title": "Hello World", "description": "Print Hello World"}]
    state["current_milestone_index"] = 0
    
    try:
        result = await worker.write_code(state)
        current_code = result.get("current_code", {})
        test_result("Worker returns code", len(current_code) > 0, "No code")
        
        # Check code runs
        with tempfile.TemporaryDirectory() as tmpdir:
            for filename, content in current_code.items():
                filepath = os.path.join(tmpdir, filename)
                with open(filepath, "w") as f:
                    f.write(content)
            
            main_file = next((f for f in ["main.py", "hello.py"] if f in current_code), list(current_code.keys())[0])
            result = subprocess.run(
                [sys.executable, os.path.join(tmpdir, main_file)],
                capture_output=True, text=True, timeout=5
            )
            test_result("Generated code runs", result.returncode == 0, f"Exit code: {result.returncode}")
            test_result("Output contains Hello", "Hello" in result.stdout, f"Output: {result.stdout[:100]}")
    except Exception as e:
        test_result("Worker works", False, str(e))

async def test_telegram_messages():
    """Test 4: Telegram messages with special characters"""
    print("\n[Test 4] Telegram Message Sending")
    import httpx

    BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    CHAT_ID = int(os.environ.get("TEST_CHAT_ID", "0"))

    if not BOT_TOKEN or not CHAT_ID:
        print("  ⏭️ Skipped: TELEGRAM_BOT_TOKEN or TEST_CHAT_ID not set")
        return
    
    test_messages = [
        ("Plain text", "Test message 1"),
        ("Underscores", "Path: ./projects/test_123_456"),
        ("Special chars", "File: main.py, hello_world.py"),
        ("Emoji + path", "✅ 代码已生成\n📁 项目目录: ./projects/abc-123-def_456"),
        ("Chinese", "你好世界！这是一个测试。"),
    ]
    
    async with httpx.AsyncClient() as client:
        for test_name, message in test_messages:
            try:
                response = await client.post(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                    json={"chat_id": CHAT_ID, "text": f"[Self-Test] {test_name}: {message}"}
                )
                data = response.json()
                test_result(f"Send: {test_name}", data.get("ok", False), str(data.get("description", "")))
            except Exception as e:
                test_result(f"Send: {test_name}", False, str(e))

async def test_full_flow():
    """Test 5: Full simulated flow"""
    print("\n[Test 5] Full Simulated Flow")
    from src.config import get_settings
    from src.agents.supervisor import SupervisorAgent
    from src.agents.worker import WorkerAgent
    from src.core.state import create_initial_state
    
    settings = get_settings()
    state = create_initial_state(
        session_id="test-flow",
        chat_id=99999,
        user_id=88888,
        requirements="写一个简单的 Hello World 程序",
    )
    
    # Step 1: Supervisor plans
    supervisor = SupervisorAgent(settings)
    try:
        result = await supervisor.plan_milestones(state)
        state = {**state, **result}
        test_result("Flow: Supervisor plans", len(state.get("milestones", [])) > 0)
    except Exception as e:
        test_result("Flow: Supervisor plans", False, str(e))
        return
    
    # Step 2: Worker writes code
    worker = WorkerAgent(settings)
    state["current_milestone_index"] = 0
    try:
        result = await worker.write_code(state)
        state = {**state, **result}
        current_code = state.get("current_code", {})
        test_result("Flow: Worker writes code", len(current_code) > 0)
    except Exception as e:
        test_result("Flow: Worker writes code", False, str(e))
        return
    
    # Step 3: Verify code works
    with tempfile.TemporaryDirectory() as tmpdir:
        for filename, content in current_code.items():
            filepath = os.path.join(tmpdir, filename)
            with open(filepath, "w") as f:
                f.write(content)
        
        main_file = next((f for f in ["main.py", "hello.py"] if f in current_code), list(current_code.keys())[0])
        result = subprocess.run(
            [sys.executable, os.path.join(tmpdir, main_file)],
            capture_output=True, text=True, timeout=5
        )
        test_result("Flow: Code executes", result.returncode == 0)
        test_result("Flow: Correct output", "Hello" in result.stdout, f"Got: {result.stdout[:50]}")

async def main():
    print("=" * 60)
    print("AI² Comprehensive Self-Tests")
    print("=" * 60)
    
    await test_llm_client()
    await test_supervisor()
    await test_worker()
    await test_telegram_messages()
    await test_full_flow()
    
    print("\n" + "=" * 60)
    print(f"Results: {TESTS_PASSED}/{TESTS_RUN} passed, {TESTS_FAILED} failed")
    print("=" * 60)
    
    if TESTS_FAILED == 0:
        print("✅ ALL TESTS PASSED - Ready for user testing!")
        return True
    else:
        print("❌ SOME TESTS FAILED - Fix before user testing!")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
