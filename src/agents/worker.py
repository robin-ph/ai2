"""Worker agent node for LangGraph"""

import json
import logging
from ..core.llm import LLMClient
from .prompts import WORKER_PROMPT
from ..core.state import AgentStateDict
from ..config import Settings

logger = logging.getLogger(__name__)


class WorkerAgent:
    """Worker agent - the hands of AI²"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = LLMClient(settings)

    async def write_code(self, state: AgentStateDict) -> dict:
        """Write code to pass the tests for current milestone"""
        milestones = state.get("milestones", [])
        current_idx = state.get("current_milestone_index", 0)
        test_code = state.get("test_code", "")
        current_code = state.get("current_code", {})

        if current_idx >= len(milestones):
            return {"error_message": "No milestone to work on"}

        milestone = milestones[current_idx]

        # Build context
        existing_code = ""
        if current_code:
            existing_code = "\n\n".join(
                f"# {filename}\n{content}"
                for filename, content in current_code.items()
            )

        user_message = f"""
## 当前里程碑
**{milestone['title']}**
{milestone['description']}

## 测试要求
{chr(10).join('- ' + req for req in milestone.get('test_requirements', []))}

## 测试代码 (你的代码必须通过这些测试)
```python
{test_code}
```

## 现有代码
{existing_code if existing_code else "无 (从零开始编写)"}

请编写能通过所有测试的代码。输出 JSON 格式。
"""

        response = self.client.messages.create(
            model=self.settings.model_name,
            max_tokens=8192,
            system=WORKER_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )

        content = response.content[0].text

        try:
            # Parse JSON response
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                json_str = content.split("```")[1].split("```")[0]
            else:
                json_str = content

            result = json.loads(json_str.strip())

            files = result.get("files", {})

            return {
                "current_code": {**current_code, **files},
                "messages": [{"role": "worker", "content": result.get("explanation", "")}],
            }

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse worker response: {e}")
            # Try to extract code blocks directly
            return self._extract_code_fallback(content, current_code)

    async def fix_code(self, state: AgentStateDict) -> dict:
        """Fix code based on test failure"""
        milestones = state.get("milestones", [])
        current_idx = state.get("current_milestone_index", 0)
        test_code = state.get("test_code", "")
        current_code = state.get("current_code", {})
        test_results = state.get("test_results", [])

        if current_idx >= len(milestones):
            return {"error_message": "No milestone to work on"}

        milestone = milestones[current_idx]

        # Get latest test failure
        latest_result = test_results[-1] if test_results else {}
        error_output = latest_result.get("output", "No error output available")

        existing_code = "\n\n".join(
            f"# {filename}\n{content}"
            for filename, content in current_code.items()
        )

        user_message = f"""
## 当前里程碑
**{milestone['title']}**

## 测试失败了！请分析错误并修复代码

### 错误输出
```
{error_output}
```

### 测试代码
```python
{test_code}
```

### 当前代码
{existing_code}

请分析错误原因，修复代码使测试通过。输出 JSON 格式。
"""

        response = self.client.messages.create(
            model=self.settings.model_name,
            max_tokens=8192,
            system=WORKER_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )

        content = response.content[0].text

        try:
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                json_str = content.split("```")[1].split("```")[0]
            else:
                json_str = content

            result = json.loads(json_str.strip())
            files = result.get("files", {})

            return {
                "current_code": {**current_code, **files},
                "messages": [{"role": "worker", "content": f"Fix: {result.get('explanation', '')}"}],
            }

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse worker fix response: {e}")
            return self._extract_code_fallback(content, current_code)

    def _extract_code_fallback(self, content: str, current_code: dict) -> dict:
        """Fallback: extract Python code blocks directly"""
        import re

        files = {}
        # Pattern to match ```python blocks with optional filename
        pattern = r'```python\s*(?:#\s*(\S+\.py))?\n(.*?)```'
        matches = re.findall(pattern, content, re.DOTALL)

        for i, (filename, code) in enumerate(matches):
            if not filename:
                filename = f"main.py" if i == 0 else f"module_{i}.py"
            files[filename] = code.strip()

        if files:
            return {
                "current_code": {**current_code, **files},
                "messages": [{"role": "worker", "content": "Code extracted from response"}],
            }

        return {"error_message": "Failed to extract code from response"}


def worker_node(state: AgentStateDict, settings: Settings) -> AgentStateDict:
    """LangGraph node for worker agent"""
    import asyncio

    agent = WorkerAgent(settings)

    test_results = state.get("test_results", [])

    # If we have test failures, fix code; otherwise write new code
    if test_results and not test_results[-1].get("passed", True):
        result = asyncio.get_event_loop().run_until_complete(agent.fix_code(state))
    else:
        result = asyncio.get_event_loop().run_until_complete(agent.write_code(state))

    return {**state, **result}
