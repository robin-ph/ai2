"""E2B Sandbox executor for running AI-generated code safely"""

import asyncio
import logging
import zipfile
import io
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from e2b_code_interpreter import Sandbox

from ..config import Settings

logger = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    """Result from code execution in sandbox"""
    success: bool
    stdout: str
    stderr: str
    error: str | None = None
    test_passed: bool | None = None
    test_output: str | None = None
    execution_time: float = 0.0
    files_created: list[str] = field(default_factory=list)


@dataclass
class TestSummary:
    """Parsed test results summary"""
    total: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    failed_tests: list[str] = field(default_factory=list)
    error_messages: list[str] = field(default_factory=list)


class SandboxExecutor:
    """Execute code safely in E2B sandbox with timeout and file management"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._sandbox: Sandbox | None = None
        self._execution_timeout = 60  # seconds
        self._test_timeout = 120  # seconds for test execution

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()

    async def start(self) -> None:
        """Start a new sandbox instance"""
        try:
            # E2B Sandbox is sync, wrap in executor
            loop = asyncio.get_event_loop()
            self._sandbox = await loop.run_in_executor(
                None,
                lambda: Sandbox(api_key=self.settings.e2b_api_key, timeout=300)
            )
            logger.info("E2B Sandbox started successfully")
        except Exception as e:
            logger.error(f"Failed to start sandbox: {e}")
            raise

    async def stop(self) -> None:
        """Stop and cleanup the sandbox"""
        if self._sandbox:
            try:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, self._sandbox.kill)
                logger.info("E2B Sandbox stopped")
            except Exception as e:
                logger.warning(f"Error stopping sandbox: {e}")
            finally:
                self._sandbox = None

    async def write_file(self, path: str, content: str) -> None:
        """Write a file to the sandbox filesystem"""
        if not self._sandbox:
            raise RuntimeError("Sandbox not started")

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: self._sandbox.files.write(path, content)
        )
        logger.debug(f"Wrote file to sandbox: {path}")

    async def read_file(self, path: str) -> str:
        """Read a file from the sandbox filesystem"""
        if not self._sandbox:
            raise RuntimeError("Sandbox not started")

        loop = asyncio.get_event_loop()
        content = await loop.run_in_executor(
            None,
            lambda: self._sandbox.files.read(path)
        )
        return content

    async def list_files(self, path: str = ".") -> list[str]:
        """List files in sandbox directory"""
        if not self._sandbox:
            raise RuntimeError("Sandbox not started")

        loop = asyncio.get_event_loop()
        files = await loop.run_in_executor(
            None,
            lambda: self._sandbox.files.list(path)
        )
        return [f.name for f in files]

    async def execute_code(
        self,
        code: str,
        timeout: int | None = None
    ) -> ExecutionResult:
        """Execute Python code in the sandbox with timeout"""
        if not self._sandbox:
            raise RuntimeError("Sandbox not started")

        timeout = timeout or self._execution_timeout
        start_time = datetime.now()

        try:
            loop = asyncio.get_event_loop()

            # Run with timeout
            execution = await asyncio.wait_for(
                loop.run_in_executor(
                    None,
                    lambda: self._sandbox.run_code(code)
                ),
                timeout=timeout
            )

            stdout = ""
            stderr = ""

            for log in execution.logs.stdout:
                stdout += log + "\n"
            for log in execution.logs.stderr:
                stderr += log + "\n"

            execution_time = (datetime.now() - start_time).total_seconds()

            return ExecutionResult(
                success=execution.error is None,
                stdout=stdout.strip(),
                stderr=stderr.strip(),
                error=str(execution.error) if execution.error else None,
                execution_time=execution_time,
            )

        except asyncio.TimeoutError:
            logger.error(f"Code execution timed out after {timeout}s")
            return ExecutionResult(
                success=False,
                stdout="",
                stderr="",
                error=f"Execution timed out after {timeout} seconds",
                execution_time=timeout,
            )
        except Exception as e:
            logger.error(f"Code execution failed: {e}")
            return ExecutionResult(
                success=False,
                stdout="",
                stderr="",
                error=str(e),
                execution_time=(datetime.now() - start_time).total_seconds(),
            )

    async def run_pytest(
        self,
        test_file: str = "test_suite.py",
        timeout: int | None = None
    ) -> ExecutionResult:
        """Run pytest on a test file in the sandbox"""
        if not self._sandbox:
            raise RuntimeError("Sandbox not started")

        timeout = timeout or self._test_timeout

        # Install pytest if needed and run tests with detailed output
        code = f'''
import subprocess
import sys
import json

# Ensure pytest is installed
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pytest"],
               capture_output=True, timeout=60)

# Run pytest with JSON output for parsing
result = subprocess.run(
    [sys.executable, "-m", "pytest", "{test_file}", "-v", "--tb=short", "-q"],
    capture_output=True,
    text=True,
    timeout={timeout - 10}
)

print("=== PYTEST OUTPUT ===")
print(result.stdout)
if result.stderr:
    print("=== STDERR ===")
    print(result.stderr)
print("=== RETURN CODE ===")
print(result.returncode)
'''

        start_time = datetime.now()

        try:
            loop = asyncio.get_event_loop()

            execution = await asyncio.wait_for(
                loop.run_in_executor(
                    None,
                    lambda: self._sandbox.run_code(code)
                ),
                timeout=timeout
            )

            stdout = ""
            for log in execution.logs.stdout:
                stdout += log + "\n"

            stderr = ""
            for log in execution.logs.stderr:
                stderr += log + "\n"

            # Parse test results
            test_passed = False
            if "=== RETURN CODE ===" in stdout:
                return_code_section = stdout.split("=== RETURN CODE ===")[-1].strip()
                try:
                    return_code = int(return_code_section.split()[0])
                    test_passed = return_code == 0
                except (ValueError, IndexError):
                    pass

            # Extract just the pytest output for cleaner display
            test_output = stdout
            if "=== PYTEST OUTPUT ===" in stdout:
                test_output = stdout.split("=== PYTEST OUTPUT ===")[-1]
                if "=== RETURN CODE ===" in test_output:
                    test_output = test_output.split("=== RETURN CODE ===")[0]
                test_output = test_output.strip()

            execution_time = (datetime.now() - start_time).total_seconds()

            return ExecutionResult(
                success=execution.error is None,
                stdout=stdout.strip(),
                stderr=stderr.strip(),
                error=str(execution.error) if execution.error else None,
                test_passed=test_passed,
                test_output=test_output,
                execution_time=execution_time,
            )

        except asyncio.TimeoutError:
            logger.error(f"Pytest execution timed out after {timeout}s")
            return ExecutionResult(
                success=False,
                stdout="",
                stderr="",
                error=f"Test execution timed out after {timeout} seconds",
                test_passed=False,
                test_output="Tests timed out",
                execution_time=timeout,
            )
        except Exception as e:
            logger.error(f"Pytest execution failed: {e}")
            return ExecutionResult(
                success=False,
                stdout="",
                stderr="",
                error=str(e),
                test_passed=False,
                test_output=str(e),
                execution_time=(datetime.now() - start_time).total_seconds(),
            )

    async def setup_project_files(self, files: dict[str, str]) -> None:
        """Write multiple files to the sandbox"""
        for filename, content in files.items():
            # Handle subdirectories
            if "/" in filename:
                dir_path = "/".join(filename.split("/")[:-1])
                await self.execute_code(f"import os; os.makedirs('{dir_path}', exist_ok=True)")
            await self.write_file(filename, content)
        logger.info(f"Setup {len(files)} files in sandbox")

    async def get_project_zip(self, files: dict[str, str]) -> bytes:
        """Create a zip file of the project files"""
        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for filename, content in files.items():
                zip_file.writestr(filename, content)

        zip_buffer.seek(0)
        return zip_buffer.read()

    async def install_package(self, package: str) -> ExecutionResult:
        """Install a Python package in the sandbox"""
        code = f'''
import subprocess
import sys
result = subprocess.run(
    [sys.executable, "-m", "pip", "install", "-q", "{package}"],
    capture_output=True,
    text=True,
    timeout=120
)
print(result.stdout)
if result.stderr:
    print("STDERR:", result.stderr)
print("SUCCESS" if result.returncode == 0 else "FAILED")
'''
        return await self.execute_code(code, timeout=180)

    def parse_test_summary(self, test_output: str) -> TestSummary:
        """Parse pytest output to extract test summary"""
        summary = TestSummary()

        lines = test_output.split("\n")

        for line in lines:
            # Parse summary line like "5 passed, 2 failed, 1 error in 0.5s"
            if " passed" in line or " failed" in line or " error" in line:
                import re
                passed = re.search(r"(\d+) passed", line)
                failed = re.search(r"(\d+) failed", line)
                errors = re.search(r"(\d+) error", line)
                skipped = re.search(r"(\d+) skipped", line)

                if passed:
                    summary.passed = int(passed.group(1))
                if failed:
                    summary.failed = int(failed.group(1))
                if errors:
                    summary.errors = int(errors.group(1))
                if skipped:
                    summary.skipped = int(skipped.group(1))

            # Capture failed test names (without error details)
            if line.startswith("FAILED "):
                failed_info = line.replace("FAILED ", "").strip()
                # e.g. "test_main.py::test_divide - ZeroDivisionError" -> "test_main.py::test_divide"
                test_name = failed_info.split(" - ")[0].strip()
                summary.failed_tests.append(test_name)
                # Also keep the full line as an error message for context
                summary.error_messages.append(line.strip())
                continue

            # Capture other error messages
            if "Error" in line or "Exception" in line:
                summary.error_messages.append(line.strip())

        summary.total = summary.passed + summary.failed + summary.errors + summary.skipped

        return summary


class LocalSandboxExecutor(SandboxExecutor):
    """Fallback executor using local Docker (for development/testing)"""

    def __init__(self, settings: Settings, cwd: str | None = None):
        super().__init__(settings)
        self._temp_dir: str | None = cwd
        self._is_persistent = cwd is not None

    async def start(self) -> None:
        """Create a temporary directory for local execution"""
        if self._is_persistent:
            import os
            os.makedirs(self._temp_dir, exist_ok=True)
            logger.info(f"Local sandbox using persistent directory: {self._temp_dir}")
        else:
            import tempfile
            self._temp_dir = tempfile.mkdtemp(prefix="ai2_sandbox_")
            logger.info(f"Local sandbox started at {self._temp_dir}")

    async def stop(self) -> None:
        """Cleanup temporary directory"""
        if self._temp_dir and not self._is_persistent:
            import shutil
            try:
                shutil.rmtree(self._temp_dir)
                logger.info("Local sandbox cleaned up")
            except Exception as e:
                logger.warning(f"Error cleaning up sandbox: {e}")
            finally:
                self._temp_dir = None

    async def write_file(self, path: str, content: str) -> None:
        """Write file to temp directory"""
        if not self._temp_dir:
            raise RuntimeError("Sandbox not started")

        import os
        full_path = os.path.join(self._temp_dir, path)
        os.makedirs(os.path.dirname(full_path) or self._temp_dir, exist_ok=True)

        with open(full_path, 'w') as f:
            f.write(content)

    async def read_file(self, path: str) -> str:
        """Read file from temp directory"""
        if not self._temp_dir:
            raise RuntimeError("Sandbox not started")

        import os
        full_path = os.path.join(self._temp_dir, path)

        with open(full_path, 'r') as f:
            return f.read()

    async def execute_code(
        self,
        code: str,
        timeout: int | None = None
    ) -> ExecutionResult:
        """Execute code locally (WARNING: not sandboxed!)"""
        import subprocess
        import tempfile
        import os

        if not self._temp_dir:
            raise RuntimeError("Sandbox not started")

        timeout = timeout or self._execution_timeout
        start_time = datetime.now()

        # Write code to temp file
        code_file = os.path.join(self._temp_dir, "_temp_code.py")
        with open(code_file, 'w') as f:
            f.write(code)

        # Prepare environment for headless execution
        env = os.environ.copy()
        env["SDL_VIDEODRIVER"] = "dummy"

        try:
            loop = asyncio.get_event_loop()
            
            # Execute subprocess in executor to avoid blocking
            result = await loop.run_in_executor(
                None,
                lambda: subprocess.run(
                    ["python", code_file],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=self._temp_dir,
                    env=env
                )
            )

            execution_time = (datetime.now() - start_time).total_seconds()

            return ExecutionResult(
                success=result.returncode == 0,
                stdout=result.stdout,
                stderr=result.stderr,
                error=result.stderr if result.returncode != 0 else None,
                execution_time=execution_time,
            )

        except (subprocess.TimeoutExpired, asyncio.TimeoutError):
            return ExecutionResult(
                success=False,
                stdout="",
                stderr="",
                error=f"Execution timed out after {timeout} seconds",
                execution_time=timeout,
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                stdout="",
                stderr="",
                error=str(e),
                execution_time=(datetime.now() - start_time).total_seconds(),
            )

    async def run_pytest(
        self,
        test_file: str = "test_suite.py",
        timeout: int | None = None
    ) -> ExecutionResult:
        """Run pytest locally"""
        import subprocess
        import os

        if not self._temp_dir:
            raise RuntimeError("Sandbox not started")

        timeout = timeout or self._test_timeout
        start_time = datetime.now()

        # Prepare environment for headless execution
        env = os.environ.copy()
        env["SDL_VIDEODRIVER"] = "dummy"

        try:
            loop = asyncio.get_event_loop()

            # Execute subprocess in executor to avoid blocking
            result = await loop.run_in_executor(
                None,
                lambda: subprocess.run(
                    ["python", "-m", "pytest", test_file, "-v", "--tb=short"],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=self._temp_dir,
                    env=env
                )
            )

            execution_time = (datetime.now() - start_time).total_seconds()
            test_passed = result.returncode == 0

            return ExecutionResult(
                success=True,
                stdout=result.stdout,
                stderr=result.stderr,
                test_passed=test_passed,
                test_output=result.stdout,
                execution_time=execution_time,
            )

        except (subprocess.TimeoutExpired, asyncio.TimeoutError):
            return ExecutionResult(
                success=False,
                stdout="",
                stderr="",
                error=f"Tests timed out after {timeout} seconds",
                test_passed=False,
                test_output="Tests timed out",
                execution_time=timeout,
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                stdout="",
                stderr="",
                error=str(e),
                test_passed=False,
                test_output=str(e),
                execution_time=(datetime.now() - start_time).total_seconds(),
            )


def create_sandbox(settings: Settings, use_local: bool = False, cwd: str | None = None) -> SandboxExecutor:
    """Factory function to create appropriate sandbox executor"""
    if use_local or not settings.e2b_api_key:
        logger.warning("Using local sandbox executor (not recommended for production)")
        return LocalSandboxExecutor(settings, cwd=cwd)
    return SandboxExecutor(settings)
