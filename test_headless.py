"""
Test Script for AI² Headless Agent
Verifies core components without relying on external Telegram/Claude APIs.
"""

import sys
import unittest
from unittest.mock import MagicMock, patch
import os
import io

# Add local path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_client import AIClient
from ai2_headless import HeadlessAgent

class TestHeadlessAgent(unittest.TestCase):
    
    def setUp(self):
        # Mock Config
        self.mock_config = {
            'claude_api_key': 'test_key',
            'telegram_token': 'test_token',
            'telegram_chat_id': '123456'
        }
        
    @patch('ai2_headless.HeadlessAgent.load_config')
    @patch('ai2_headless.AIClient')
    @patch('ai2_headless.TelegramSync')
    def test_startup(self, MockTelegram, MockAIClient, mock_load):
        mock_load.return_value = self.mock_config
        
        # Test startup
        agent = HeadlessAgent()
        
        # Verify initialization
        MockAIClient.assert_called_with('test_key', os.path.abspath(os.getcwd()))
        MockTelegram.assert_called()
        self.assertIsNotNone(agent.ai)
        self.assertIsNotNone(agent.tg)
        
    @patch('ai2_headless.HeadlessAgent.load_config')
    def test_message_handling(self, mock_load):
        mock_load.return_value = self.mock_config
        
        # Mock dependencies manually to control behavior
        mock_ai = MagicMock()
        mock_tg = MagicMock()
        
        agent = HeadlessAgent()
        agent.ai = mock_ai
        agent.tg = mock_tg
        
        # 1. Test Simple Message
        mock_ai.chat.return_value = {'text': 'Hello Agent', 'operations': []}
        
        agent.on_message("Hi")
        
        mock_ai.chat.assert_called()
        mock_tg.send.assert_any_call("🤖 Hello Agent")
        
        # 2. Test Operation execution
        mock_ai.chat.return_value = {
            'text': 'I will create a file',
            'operations': [{
                'type': 'createFile', 
                'path': 'test_output.txt', 
                'content': 'Success'
            }]
        }
        
        agent.on_message("Create file")
        
        # Verify file creation
        self.assertTrue(os.path.exists('test_output.txt'))
        with open('test_output.txt', 'r') as f:
            self.assertEqual(f.read(), 'Success')
            
        # Cleanup
        os.remove('test_output.txt')
        
    def test_read_file_parsing(self):
        # Test AIClient parsing logic directly
        client = AIClient("key")
        
        text = """OK, I will read the file.
[[READ_FILE: main.py]]
And then I will create one.
[[CREATE_FILE: log.txt]]
Log content
[[/CREATE_FILE]]
"""
        ops = client._parse_operations(text)
        
        self.assertEqual(len(ops), 2)
        self.assertEqual(ops[0]['type'], 'readFile')
        self.assertEqual(ops[0]['path'], 'main.py')
        self.assertEqual(ops[1]['type'], 'createFile')
        self.assertEqual(ops[1]['path'], 'log.txt')
        self.assertEqual(ops[1]['content'], 'Log content')

if __name__ == '__main__':
    unittest.main()
