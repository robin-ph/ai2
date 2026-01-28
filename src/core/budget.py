"""Budget control and cost tracking for AI²"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


# Anthropic pricing per 1M tokens (as of 2024)
PRICING = {
    "claude-sonnet-4-20250514": {
        "input": 3.00,   # per 1M input tokens
        "output": 15.00,  # per 1M output tokens
    },
    "claude-opus-4-20250514": {
        "input": 15.00,
        "output": 75.00,
    },
    "claude-3-5-sonnet-20241022": {
        "input": 3.00,
        "output": 15.00,
    },
    "claude-3-opus-20240229": {
        "input": 15.00,
        "output": 75.00,
    },
    # Default fallback
    "default": {
        "input": 3.00,
        "output": 15.00,
    },
}


@dataclass
class TokenUsage:
    """Token usage for a single API call"""
    input_tokens: int
    output_tokens: int
    model: str
    timestamp: datetime = field(default_factory=datetime.now)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def calculate_cost(self) -> float:
        """Calculate cost in USD"""
        pricing = PRICING.get(self.model, PRICING["default"])
        input_cost = (self.input_tokens / 1_000_000) * pricing["input"]
        output_cost = (self.output_tokens / 1_000_000) * pricing["output"]
        return input_cost + output_cost


@dataclass
class BudgetStatus:
    """Current budget status"""
    total_cost: float
    budget_limit: float
    remaining: float
    usage_percentage: float
    is_exceeded: bool
    warning_threshold_reached: bool  # 80% usage


class BudgetTracker:
    """Track API costs and enforce budget limits"""

    def __init__(self, budget_limit: float = 2.00, warning_threshold: float = 0.8):
        self.budget_limit = budget_limit
        self.warning_threshold = warning_threshold
        self._usage_history: list[TokenUsage] = []
        self._total_cost: float = 0.0

    def record_usage(self, usage: TokenUsage) -> BudgetStatus:
        """Record token usage and return current status"""
        cost = usage.calculate_cost()
        self._usage_history.append(usage)
        self._total_cost += cost

        logger.debug(
            f"API call: {usage.input_tokens} in, {usage.output_tokens} out, "
            f"cost: ${cost:.6f}, total: ${self._total_cost:.4f}"
        )

        return self.get_status()

    def record_from_response(self, response: Any, model: str) -> BudgetStatus:
        """Record usage from Anthropic API response"""
        if hasattr(response, 'usage'):
            usage = TokenUsage(
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
                model=model,
            )
            return self.record_usage(usage)
        return self.get_status()

    def get_status(self) -> BudgetStatus:
        """Get current budget status"""
        remaining = max(0, self.budget_limit - self._total_cost)
        usage_percentage = (self._total_cost / self.budget_limit) * 100 if self.budget_limit > 0 else 0

        return BudgetStatus(
            total_cost=self._total_cost,
            budget_limit=self.budget_limit,
            remaining=remaining,
            usage_percentage=usage_percentage,
            is_exceeded=self._total_cost >= self.budget_limit,
            warning_threshold_reached=usage_percentage >= (self.warning_threshold * 100),
        )

    def check_budget(self) -> bool:
        """Check if we're within budget. Returns True if OK to continue."""
        return self._total_cost < self.budget_limit

    def get_usage_summary(self) -> dict:
        """Get detailed usage summary"""
        if not self._usage_history:
            return {
                "total_calls": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "total_cost": 0.0,
                "average_cost_per_call": 0.0,
            }

        total_input = sum(u.input_tokens for u in self._usage_history)
        total_output = sum(u.output_tokens for u in self._usage_history)

        return {
            "total_calls": len(self._usage_history),
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "total_cost": self._total_cost,
            "average_cost_per_call": self._total_cost / len(self._usage_history),
        }

    def reset(self) -> None:
        """Reset usage tracking"""
        self._usage_history = []
        self._total_cost = 0.0

    def set_budget_limit(self, limit: float) -> None:
        """Update budget limit"""
        self.budget_limit = limit

    def format_status_message(self) -> str:
        """Format budget status for display"""
        status = self.get_status()
        summary = self.get_usage_summary()

        emoji = "🟢" if status.usage_percentage < 50 else "🟡" if status.usage_percentage < 80 else "🔴"

        return f"""
{emoji} *预算状态*

已消耗: ${status.total_cost:.4f} / ${status.budget_limit:.2f}
剩余: ${status.remaining:.4f}
使用率: {status.usage_percentage:.1f}%

API 调用: {summary['total_calls']} 次
Token 使用: {summary['total_input_tokens']:,} 输入 / {summary['total_output_tokens']:,} 输出
""".strip()


class CostAwareClient:
    """Wrapper for Anthropic client with automatic cost tracking"""

    def __init__(self, client, budget_tracker: BudgetTracker, model: str):
        self._client = client
        self._budget_tracker = budget_tracker
        self._model = model

    def messages_create(self, **kwargs) -> Any:
        """Create a message with cost tracking"""
        # Check budget before making call
        if not self._budget_tracker.check_budget():
            raise BudgetExceededError(
                f"Budget exceeded: ${self._budget_tracker._total_cost:.4f} / "
                f"${self._budget_tracker.budget_limit:.2f}"
            )

        # Make the API call
        response = self._client.messages.create(**kwargs)

        # Record usage
        status = self._budget_tracker.record_from_response(response, self._model)

        # Check for warnings
        if status.warning_threshold_reached and not status.is_exceeded:
            logger.warning(
                f"Budget warning: {status.usage_percentage:.1f}% used "
                f"(${status.total_cost:.4f} / ${status.budget_limit:.2f})"
            )

        if status.is_exceeded:
            logger.error(f"Budget exceeded after this call!")

        return response

    async def messages_create_async(self, **kwargs) -> Any:
        """Async version of messages_create"""
        import asyncio

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.messages_create(**kwargs)
        )


class BudgetExceededError(Exception):
    """Raised when budget limit is exceeded"""
    pass


def estimate_cost(
    input_tokens: int,
    output_tokens: int,
    model: str = "claude-sonnet-4-20250514"
) -> float:
    """Estimate cost for given token counts"""
    pricing = PRICING.get(model, PRICING["default"])
    input_cost = (input_tokens / 1_000_000) * pricing["input"]
    output_cost = (output_tokens / 1_000_000) * pricing["output"]
    return input_cost + output_cost


def estimate_prompt_tokens(text: str) -> int:
    """Rough estimate of tokens for a text string"""
    # Rough approximation: ~4 characters per token for English
    # Adjust for code which tends to be more token-dense
    return len(text) // 3
