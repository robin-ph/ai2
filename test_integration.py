"""
Integration Test for AI² Headless Agent
Simulates a full user workflow: Create -> Read -> Run -> Delete
Mocks Telegram to intercept messages, but uses REAL AIClient (mocked for cost/speed or real if key exists).
For stability, we will mock the AI response to return deterministic operations, 
ensuring the AGENT LOGIC handles those operations correctly.
"""

import sys
import os
import unittest
from unittest.mock import MagicMock, patch
import io
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai2_headless import HeadlessAgent

class MockTelegram:
    def __init__(self, token, chat_id, callback):
        self.callback = callback
        self.sent_messages = []
        
    def start(self):
        pass
        
    def send(self, text):
        self.sent_messages.append(text)
        print(f"[MOCK TG SENT]: {text}")

class TestIntegrationFlow(unittest.TestCase):
    
    def setUp(self):
        # Create a dummy workspace
        self.test_dir = os.path.join(os.getcwd(), 'test_workspace')
        os.makedirs(self.test_dir, exist_ok=True)
        
        # Mock Config
        self.mock_config = {
            'claude_api_key': 'mock_key',
            'telegram_token': 'mock_token',
            'telegram_chat_id': 'mock_chat'
        }

    def tearDown(self):
        # Cleanup
        import shutil
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    @patch('ai2_headless.HeadlessAgent.load_config')
    @patch('ai2_headless.TelegramSync')
    @patch('ai2_headless.AIClient')
    def test_full_workflow(self, MockAIClient, MockTelegramSync, MockLoadConfig):
        MockLoadConfig.return_value = self.mock_config
        
        # Setup Mocks
        mock_ai_instance = MagicMock()
        MockAIClient.return_value = mock_ai_instance
        
        # Intercept Telegram Logic
        mock_tg_instance = MagicMock()
        MockTelegramSync.side_effect = lambda t, c, cb: MockTelegram(t, c, cb)
        
        # Initialize Agent
        agent = HeadlessAgent(self.test_dir)
        # Manually attach our mock TG because HeadlessAgent init might have happened before side_effect took hold if we aren't careful? 
        # Actually side_effect on Class mock works for instantiation.
        # But we need access to the instance created inside.
        # Let's just swap it out to be safe/easy.
        agent.tg = MockTelegram('t', 'c', agent.on_message)
        
        print("\n--- TEST: Create File ---")
        mock_ai_instance.chat.return_value = {
            'text': 'Creating file now.', 
            'operations': [{
                'type': 'createFile',
                'path': 'hello.py',
                'content': 'print("Hello World")'
            }]
        }
        agent.on_message("Create hello.py")
        
        # Verify file exists
        file_path = os.path.join(self.test_dir, 'hello.py')
        self.assertTrue(os.path.exists(file_path))
        with open(file_path) as f:
            self.assertEqual(f.read(), 'print("Hello World")')
        
        # Verify TG response
        self.assertIn('✅ Created file: hello.py', agent.tg.sent_messages)

        
        print("\n--- TEST: Read File ---")
        mock_ai_instance.chat.return_value = {
            'text': 'Reading file.', 
            'operations': [{
                'type': 'readFile',
                'path': 'hello.py'
            }]
        }
        agent.tg.sent_messages = [] # Reset
        agent.on_message("Read hello.py")
        
        # Verify TG receives content
        # We expect one message with "Content of hello.py"
        found_content = any('Content of hello.py' in msg and 'print("Hello World")' in msg for msg in agent.tg.sent_messages)
        self.assertTrue(found_content, "Did not find file content in TG messages")

        print("\n--- TEST: Run Command ---")
        mock_ai_instance.chat.return_value = {
            'text': 'Running script.', 
            'operations': [{
                'type': 'runCommand',
                'command': 'python3 hello.py'
            }]
        }
        agent.tg.sent_messages = [] 
        agent.on_message("Run hello.py")
        
        # Verify Output
        found_output = any('Hello World' in msg for msg in agent.tg.sent_messages)
        self.assertTrue(found_output, "Did not find command output in TG messages")

        print("\n--- TEST: Delete File ---")
        mock_ai_instance.chat.return_value = {
            'text': 'Deleting file.', 
            'operations': [{
                'type': 'deleteFile',
                'path': 'hello.py'
            }]
        }
        agent.on_message("Delete hello.py")
        self.assertFalse(os.path.exists(file_path))

        print("\n✅ Integration Test Passed!")

if __name__ == '__main__':
    unittest.main()
