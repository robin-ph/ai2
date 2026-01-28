"""Tests for Telegram message formatters"""

import pytest
from src.telegram.formatters import (
    escape_markdown,
    format_milestone_plan,
    format_status_report,
    format_test_results,
    format_error_message,
    format_milestone_complete,
    format_project_complete,
    format_circuit_breaker,
    truncate_code,
)


class TestEscapeMarkdown:
    """Test markdown escaping"""

    def test_escape_special_chars(self):
        """Test escaping special characters"""
        text = "Hello *world* [link](url)"
        escaped = escape_markdown(text)
        assert "\\*" in escaped
        assert "\\[" in escaped
        assert "\\(" in escaped


class TestFormatMilestonePlan:
    """Test milestone plan formatting"""

    def test_empty_milestones(self):
        """Test formatting empty milestone list"""
        result = format_milestone_plan([])
        assert "无里程碑" in result

    def test_single_milestone(self):
        """Test formatting single milestone"""
        milestones = [{
            "id": "M1",
            "title": "Core Logic",
            "description": "Implement core functionality",
            "test_requirements": ["Test A", "Test B"],
            "completed": False,
        }]

        result = format_milestone_plan(milestones)
        assert "M1" in result
        assert "Core Logic" in result
        assert "Test A" in result

    def test_completed_milestone(self):
        """Test formatting completed milestone"""
        milestones = [{
            "id": "M1",
            "title": "Done",
            "description": "Completed",
            "completed": True,
        }]

        result = format_milestone_plan(milestones)
        assert "✅" in result


class TestFormatStatusReport:
    """Test status report formatting"""

    def test_basic_report(self):
        """Test basic status report"""
        result = format_status_report(
            milestones=[
                {"id": "M1", "title": "First", "completed": True},
                {"id": "M2", "title": "Second", "completed": False},
            ],
            current_milestone_index=1,
            retry_count=3,
            max_retries=15,
            total_cost=0.5,
            budget_limit=2.0,
            test_results=[{"passed": True, "output": "OK"}],
        )

        assert "1/2" in result
        assert "M2" in result
        assert "$0.5" in result or "0.50" in result

    def test_report_with_failed_tests(self):
        """Test report with failed tests"""
        result = format_status_report(
            milestones=[{"id": "M1", "title": "Test", "completed": False}],
            current_milestone_index=0,
            retry_count=5,
            max_retries=15,
            total_cost=0.1,
            budget_limit=2.0,
            test_results=[{"passed": False, "output": "AssertionError"}],
        )

        assert "❌" in result


class TestFormatTestResults:
    """Test test results formatting"""

    def test_passed_tests(self):
        """Test formatting passed tests"""
        result = format_test_results("5 passed in 0.1s", passed=True)
        assert "✅" in result
        assert "通过" in result

    def test_failed_tests(self):
        """Test formatting failed tests"""
        result = format_test_results("2 failed, 3 passed", passed=False)
        assert "❌" in result
        assert "失败" in result


class TestFormatErrorMessage:
    """Test error message formatting"""

    def test_basic_error(self):
        """Test basic error formatting"""
        result = format_error_message("Something went wrong")
        assert "❌" in result
        assert "Something went wrong" in result

    def test_error_with_context(self):
        """Test error with context"""
        result = format_error_message("Error details", context="During testing")
        assert "During testing" in result


class TestFormatMilestoneComplete:
    """Test milestone completion formatting"""

    def test_with_next_milestone(self):
        """Test with next milestone"""
        result = format_milestone_complete(
            milestone={"id": "M1", "title": "First", "description": "Done"},
            test_summary="All tests passed",
            next_milestone={"id": "M2", "title": "Second", "description": "Next"},
        )

        assert "M1" in result
        assert "M2" in result
        assert "下一里程碑" in result

    def test_without_next_milestone(self):
        """Test without next milestone (last one)"""
        result = format_milestone_complete(
            milestone={"id": "M3", "title": "Last"},
            test_summary="Done",
            next_milestone=None,
        )

        assert "M3" in result
        assert "下一里程碑" not in result


class TestFormatProjectComplete:
    """Test project completion formatting"""

    def test_basic_completion(self):
        """Test basic project completion"""
        result = format_project_complete(
            project_name="MyProject",
            milestones=[
                {"id": "M1", "title": "First"},
                {"id": "M2", "title": "Second"},
            ],
            total_cost=1.23,
        )

        assert "🎉" in result
        assert "MyProject" in result
        assert "M1" in result
        assert "$1.23" in result

    def test_with_time(self):
        """Test with total time"""
        result = format_project_complete(
            project_name="Test",
            milestones=[],
            total_cost=0.5,
            total_time=3720,  # 1h 2m
        )

        assert "1小时" in result or "62分钟" in result


class TestFormatCircuitBreaker:
    """Test circuit breaker formatting"""

    def test_basic_circuit_breaker(self):
        """Test basic circuit breaker message"""
        result = format_circuit_breaker(
            retry_count=15,
            max_retries=15,
            last_error="Test failed",
        )

        assert "🔴" in result
        assert "熔断" in result
        assert "15/15" in result

    def test_with_suggestions(self):
        """Test with suggestions"""
        result = format_circuit_breaker(
            retry_count=15,
            max_retries=15,
            last_error="Error",
            suggestions=["Try this", "Or that"],
        )

        assert "建议" in result
        assert "Try this" in result


class TestTruncateCode:
    """Test code truncation"""

    def test_short_code(self):
        """Test short code is not truncated"""
        code = "line1\nline2\nline3"
        result = truncate_code(code, max_lines=10)
        assert result == code

    def test_long_code(self):
        """Test long code is truncated"""
        code = "\n".join(f"line{i}" for i in range(100))
        result = truncate_code(code, max_lines=30)

        assert "line0" in result
        assert "line29" in result
        assert "line99" not in result
        assert "more lines" in result
