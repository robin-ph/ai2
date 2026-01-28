"""Tests for budget tracking"""

import pytest
from src.core.budget import (
    BudgetTracker,
    TokenUsage,
    BudgetStatus,
    BudgetExceededError,
    estimate_cost,
    estimate_prompt_tokens,
)


class TestTokenUsage:
    """Test TokenUsage dataclass"""

    def test_total_tokens(self):
        """Test total token calculation"""
        usage = TokenUsage(
            input_tokens=1000,
            output_tokens=500,
            model="claude-sonnet-4-20250514",
        )
        assert usage.total_tokens == 1500

    def test_calculate_cost_sonnet(self):
        """Test cost calculation for Sonnet model"""
        usage = TokenUsage(
            input_tokens=1_000_000,  # 1M tokens
            output_tokens=1_000_000,
            model="claude-sonnet-4-20250514",
        )
        # Input: $3/1M, Output: $15/1M = $18 total
        cost = usage.calculate_cost()
        assert cost == 18.0

    def test_calculate_cost_small(self):
        """Test cost calculation for small usage"""
        usage = TokenUsage(
            input_tokens=1000,
            output_tokens=500,
            model="claude-sonnet-4-20250514",
        )
        # Input: $3/1M * 1000 = $0.003
        # Output: $15/1M * 500 = $0.0075
        cost = usage.calculate_cost()
        assert abs(cost - 0.0105) < 0.0001


class TestBudgetTracker:
    """Test BudgetTracker class"""

    def test_initial_state(self):
        """Test initial budget tracker state"""
        tracker = BudgetTracker(budget_limit=2.00)
        status = tracker.get_status()

        assert status.total_cost == 0.0
        assert status.budget_limit == 2.00
        assert status.remaining == 2.00
        assert status.is_exceeded is False

    def test_record_usage(self):
        """Test recording token usage"""
        tracker = BudgetTracker(budget_limit=2.00)

        usage = TokenUsage(
            input_tokens=10000,
            output_tokens=5000,
            model="claude-sonnet-4-20250514",
        )

        status = tracker.record_usage(usage)
        assert status.total_cost > 0
        assert status.remaining < 2.00

    def test_budget_exceeded(self):
        """Test budget exceeded detection"""
        tracker = BudgetTracker(budget_limit=0.01)  # Very low budget

        usage = TokenUsage(
            input_tokens=100000,
            output_tokens=50000,
            model="claude-sonnet-4-20250514",
        )

        status = tracker.record_usage(usage)
        assert status.is_exceeded is True
        assert tracker.check_budget() is False

    def test_warning_threshold(self):
        """Test warning threshold detection"""
        tracker = BudgetTracker(budget_limit=1.00, warning_threshold=0.8)

        # Add usage that brings us to ~85%
        usage = TokenUsage(
            input_tokens=200000,
            output_tokens=50000,
            model="claude-sonnet-4-20250514",
        )

        status = tracker.record_usage(usage)
        assert status.warning_threshold_reached is True

    def test_reset(self):
        """Test tracker reset"""
        tracker = BudgetTracker(budget_limit=2.00)

        usage = TokenUsage(
            input_tokens=10000,
            output_tokens=5000,
            model="claude-sonnet-4-20250514",
        )
        tracker.record_usage(usage)

        tracker.reset()
        status = tracker.get_status()
        assert status.total_cost == 0.0

    def test_usage_summary(self):
        """Test usage summary"""
        tracker = BudgetTracker(budget_limit=2.00)

        for _ in range(3):
            usage = TokenUsage(
                input_tokens=1000,
                output_tokens=500,
                model="claude-sonnet-4-20250514",
            )
            tracker.record_usage(usage)

        summary = tracker.get_usage_summary()
        assert summary["total_calls"] == 3
        assert summary["total_input_tokens"] == 3000
        assert summary["total_output_tokens"] == 1500

    def test_format_status_message(self):
        """Test status message formatting"""
        tracker = BudgetTracker(budget_limit=2.00)

        usage = TokenUsage(
            input_tokens=10000,
            output_tokens=5000,
            model="claude-sonnet-4-20250514",
        )
        tracker.record_usage(usage)

        message = tracker.format_status_message()
        assert "预算状态" in message
        assert "$" in message


class TestEstimateFunctions:
    """Test cost estimation functions"""

    def test_estimate_cost(self):
        """Test cost estimation"""
        cost = estimate_cost(
            input_tokens=1_000_000,
            output_tokens=1_000_000,
            model="claude-sonnet-4-20250514",
        )
        assert cost == 18.0

    def test_estimate_prompt_tokens(self):
        """Test prompt token estimation"""
        text = "Hello world! This is a test."
        tokens = estimate_prompt_tokens(text)
        # Roughly 30 chars / 3 = 10 tokens
        assert 5 < tokens < 20
