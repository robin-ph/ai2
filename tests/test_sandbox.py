"""Tests for sandbox executor"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.sandbox.executor import (
    ExecutionResult,
    TestSummary,
    SandboxExecutor,
    LocalSandboxExecutor,
    create_sandbox,
)


class TestExecutionResult:
    """Test ExecutionResult dataclass"""

    def test_basic_result(self):
        """Test basic execution result"""
        result = ExecutionResult(
            success=True,
            stdout="Hello World",
            stderr="",
        )

        assert result.success is True
        assert result.stdout == "Hello World"
        assert result.error is None

    def test_failed_result(self):
        """Test failed execution result"""
        result = ExecutionResult(
            success=False,
            stdout="",
            stderr="Error occurred",
            error="NameError: name 'x' is not defined",
        )

        assert result.success is False
        assert result.error is not None


class TestTestSummary:
    """Test TestSummary dataclass"""

    def test_default_values(self):
        """Test default summary values"""
        summary = TestSummary()

        assert summary.total == 0
        assert summary.passed == 0
        assert summary.failed == 0
        assert summary.failed_tests == []


class TestSandboxExecutor:
    """Test SandboxExecutor class"""

    def test_parse_test_summary_passed(self):
        """Test parsing passed test summary"""
        executor = SandboxExecutor(Mock())

        output = """
test_main.py::test_add PASSED
test_main.py::test_subtract PASSED

========================= 2 passed in 0.01s =========================
"""
        summary = executor.parse_test_summary(output)

        assert summary.passed == 2
        assert summary.failed == 0
        assert summary.total == 2

    def test_parse_test_summary_failed(self):
        """Test parsing failed test summary"""
        executor = SandboxExecutor(Mock())

        output = """
test_main.py::test_add PASSED
test_main.py::test_divide FAILED

FAILED test_main.py::test_divide - ZeroDivisionError

========================= 1 failed, 1 passed in 0.02s =========================
"""
        summary = executor.parse_test_summary(output)

        assert summary.passed == 1
        assert summary.failed == 1
        assert "test_main.py::test_divide" in summary.failed_tests

    def test_parse_test_summary_errors(self):
        """Test parsing test summary with errors"""
        executor = SandboxExecutor(Mock())

        output = """
test_main.py::test_import ERROR

========================= 1 error in 0.01s =========================
"""
        summary = executor.parse_test_summary(output)

        assert summary.errors == 1


class TestLocalSandboxExecutor:
    """Test LocalSandboxExecutor class"""

    @pytest.mark.asyncio
    async def test_start_creates_temp_dir(self):
        """Test that start creates temp directory"""
        executor = LocalSandboxExecutor(Mock())
        await executor.start()

        assert executor._temp_dir is not None
        assert "ai2_sandbox_" in executor._temp_dir

        await executor.stop()

    @pytest.mark.asyncio
    async def test_stop_cleans_up(self):
        """Test that stop cleans up temp directory"""
        import os

        executor = LocalSandboxExecutor(Mock())
        await executor.start()
        temp_dir = executor._temp_dir

        await executor.stop()

        assert executor._temp_dir is None
        assert not os.path.exists(temp_dir)

    @pytest.mark.asyncio
    async def test_write_and_read_file(self):
        """Test writing and reading files"""
        executor = LocalSandboxExecutor(Mock())
        await executor.start()

        await executor.write_file("test.txt", "Hello World")
        content = await executor.read_file("test.txt")

        assert content == "Hello World"

        await executor.stop()

    @pytest.mark.asyncio
    async def test_execute_code(self):
        """Test code execution"""
        executor = LocalSandboxExecutor(Mock())
        await executor.start()

        result = await executor.execute_code("print('Hello')")

        assert result.success is True
        assert "Hello" in result.stdout

        await executor.stop()

    @pytest.mark.asyncio
    async def test_execute_code_error(self):
        """Test code execution with error"""
        executor = LocalSandboxExecutor(Mock())
        await executor.start()

        result = await executor.execute_code("raise ValueError('test')")

        assert result.success is False
        assert "ValueError" in result.error or "ValueError" in result.stderr

        await executor.stop()


class TestCreateSandbox:
    """Test sandbox factory function"""

    def test_create_local_without_api_key(self):
        """Test creating local sandbox when no API key"""
        settings = Mock()
        settings.e2b_api_key = ""

        sandbox = create_sandbox(settings)
        assert isinstance(sandbox, LocalSandboxExecutor)

    def test_create_local_with_flag(self):
        """Test creating local sandbox with explicit flag"""
        settings = Mock()
        settings.e2b_api_key = "some-key"

        sandbox = create_sandbox(settings, use_local=True)
        assert isinstance(sandbox, LocalSandboxExecutor)

    def test_create_e2b_with_api_key(self):
        """Test creating E2B sandbox with API key"""
        settings = Mock()
        settings.e2b_api_key = "some-key"

        sandbox = create_sandbox(settings, use_local=False)
        assert isinstance(sandbox, SandboxExecutor)
        assert not isinstance(sandbox, LocalSandboxExecutor)
