"""Pytest configuration and fixtures"""

import pytest
from unittest.mock import Mock, AsyncMock


@pytest.fixture
def mock_settings():
    """Create mock settings object"""
    settings = Mock()
    settings.telegram_bot_token = "test-token"
    settings.anthropic_api_key = "test-anthropic-key"
    settings.e2b_api_key = "test-e2b-key"
    settings.session_budget_limit = 2.00
    settings.standup_interval_minutes = 60
    settings.max_retry_attempts = 15
    settings.database_path = ":memory:"
    settings.model_name = "claude-sonnet-4-20250514"
    return settings


@pytest.fixture
def sample_milestones():
    """Create sample milestones for testing"""
    return [
        {
            "id": "M1",
            "title": "Core Logic",
            "description": "Implement the core calculator logic",
            "test_requirements": ["Addition works", "Subtraction works"],
            "completed": False,
        },
        {
            "id": "M2",
            "title": "Error Handling",
            "description": "Add proper error handling",
            "test_requirements": ["Division by zero handled"],
            "completed": False,
        },
        {
            "id": "M3",
            "title": "CLI Interface",
            "description": "Create command line interface",
            "test_requirements": ["User input works"],
            "completed": False,
        },
    ]


@pytest.fixture
def sample_code():
    """Create sample code files"""
    return {
        "calculator.py": '''
def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b
''',
        "main.py": '''
from calculator import add, subtract, multiply, divide

def main():
    print("Calculator")
    print(f"2 + 3 = {add(2, 3)}")
    print(f"5 - 2 = {subtract(5, 2)}")

if __name__ == "__main__":
    main()
''',
    }


@pytest.fixture
def sample_test_code():
    """Create sample test code"""
    return '''
import pytest
from calculator import add, subtract, multiply, divide

class TestCalculator:
    def test_add(self):
        assert add(2, 3) == 5
        assert add(-1, 1) == 0

    def test_subtract(self):
        assert subtract(5, 3) == 2
        assert subtract(0, 5) == -5

    def test_multiply(self):
        assert multiply(2, 3) == 6
        assert multiply(-2, 3) == -6

    def test_divide(self):
        assert divide(6, 2) == 3
        assert divide(5, 2) == 2.5

    def test_divide_by_zero(self):
        with pytest.raises(ValueError):
            divide(1, 0)
'''


@pytest.fixture
def sample_state(sample_milestones, sample_code, sample_test_code):
    """Create sample agent state"""
    return {
        "session_id": "test-session-123",
        "chat_id": 12345,
        "user_id": 67890,
        "status": "developing",
        "project_name": "TestCalculator",
        "requirements": "Create a simple calculator",
        "specs_md": "",
        "milestones": sample_milestones,
        "current_milestone_index": 0,
        "current_code": sample_code,
        "test_code": sample_test_code,
        "test_results": [],
        "retry_count": 0,
        "messages": [],
        "last_standup_time": "2024-01-01T00:00:00",
        "total_cost": 0.0,
        "error_message": None,
        "pending_user_action": None,
        "user_response": None,
    }


@pytest.fixture
def mock_bot():
    """Create mock Telegram bot"""
    bot = AsyncMock()
    bot.send_message = AsyncMock()
    bot.send_document = AsyncMock()
    return bot


@pytest.fixture
def mock_anthropic_response():
    """Create mock Anthropic API response"""
    response = Mock()
    response.content = [Mock(text='{"action": "test", "message": "OK"}')]
    response.usage = Mock(input_tokens=100, output_tokens=50)
    return response
