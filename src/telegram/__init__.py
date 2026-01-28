"""Telegram Bot interface for AI²"""

from .bot import AI2Bot
from .handlers import (
    setup_handlers,
    create_approval_keyboard,
    create_milestone_keyboard,
    create_standup_keyboard,
)
from .formatters import (
    format_milestone_plan,
    format_status_report,
    format_test_results,
    format_error_message,
    format_milestone_complete,
    format_project_complete,
    format_circuit_breaker,
)

__all__ = [
    "AI2Bot",
    "setup_handlers",
    "create_approval_keyboard",
    "create_milestone_keyboard",
    "create_standup_keyboard",
    "format_milestone_plan",
    "format_status_report",
    "format_test_results",
    "format_error_message",
    "format_milestone_complete",
    "format_project_complete",
    "format_circuit_breaker",
]
