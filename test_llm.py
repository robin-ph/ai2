#!/usr/bin/env python3
"""Quick test script to verify Gemini API integration"""

import sys
sys.path.insert(0, ".")

from src.config import get_settings
from src.core.llm import LLMClient

def test_gemini():
    print("Loading settings...")
    settings = get_settings()
    
    print(f"Gemini API Key: {settings.gemini_api_key[:20]}...")
    print(f"Model name in settings: {settings.model_name}")
    
    print("\nCreating LLM client...")
    client = LLMClient(settings)
    print(f"Provider: {client.provider}")
    print(f"Model: {client.model}")
    
    print("\nSending test message...")
    try:
        response = client.create_message(
            system="You are a helpful assistant. Be very brief.",
            messages=[{"role": "user", "content": "Say 'Hello World' in Python code."}],
            max_tokens=100,
        )
        print(f"Response:\n{response}")
        print("\n✅ SUCCESS! Gemini API is working.")
        return True
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        return False

if __name__ == "__main__":
    success = test_gemini()
    sys.exit(0 if success else 1)
