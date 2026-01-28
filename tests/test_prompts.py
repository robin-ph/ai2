"""Tests for agent prompts"""

import pytest
from src.agents.prompts import SUPERVISOR_PROMPT, WORKER_PROMPT, TESTER_PROMPT


class TestSupervisorPrompt:
    """Test supervisor prompt"""

    def test_prompt_has_placeholders(self):
        """Test prompt contains required placeholders"""
        assert "{max_retries}" in SUPERVISOR_PROMPT
        assert "{interval}" in SUPERVISOR_PROMPT

    def test_prompt_format(self):
        """Test prompt can be formatted"""
        formatted = SUPERVISOR_PROMPT.format(max_retries=15, interval=60)
        assert "15" in formatted
        assert "60" in formatted

    def test_prompt_contains_role(self):
        """Test prompt defines the supervisor role"""
        assert "项目经理" in SUPERVISOR_PROMPT
        assert "Supervisor" in SUPERVISOR_PROMPT


class TestWorkerPrompt:
    """Test worker prompt"""

    def test_prompt_no_network(self):
        """Test prompt emphasizes no network access"""
        assert "没有联网权限" in WORKER_PROMPT

    def test_prompt_self_correction(self):
        """Test prompt mentions self-correction"""
        assert "自我修正" in WORKER_PROMPT
        assert "不要问人类" in WORKER_PROMPT


class TestTesterPrompt:
    """Test tester prompt"""

    def test_prompt_aggressive(self):
        """Test prompt emphasizes aggressive testing"""
        assert "攻击性" in TESTER_PROMPT

    def test_prompt_no_code_access(self):
        """Test prompt says tester doesn't see code"""
        assert "不看业务代码" in TESTER_PROMPT

    def test_prompt_pytest(self):
        """Test prompt mentions pytest"""
        assert "pytest" in TESTER_PROMPT
