"""Tester agent node for LangGraph"""

import json
import logging
from ..core.llm import LLMClient
from .prompts import TESTER_PROMPT
from ..core.state import AgentStateDict
from ..config import Settings

logger = logging.getLogger(__name__)


class TesterAgent:
    """Tester agent - the quality guardian of AI²"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = LLMClient(settings)

    async def write_tests(self, state: AgentStateDict) -> dict:
        """Write aggressive test cases for current milestone"""
        milestones = state.get("milestones", [])
        current_idx = state.get("current_milestone_index", 0)
        specs = state.get("specs_md", "")
        requirements = state.get("requirements", "")

        if current_idx >= len(milestones):
            return {"error_message": "No milestone to test"}

        milestone = milestones[current_idx]

        user_message = f"""
## 项目需求
{requirements}

## 补充说明 (SPECS.md)
{specs if specs else "无"}

## 当前里程碑
**{milestone['id']}: {milestone['title']}**
{milestone['description']}

## 测试要求
{chr(10).join('- ' + req for req in milestone.get('test_requirements', []))}

请编写极具攻击性的测试用例。你的目标是找出所有可能的 bug。
输出 JSON 格式，包含完整的 pytest 测试代码。
"""

        response = self.client.messages.create(
            model=self.settings.model_name,
            max_tokens=8192,
            system=TESTER_PROMPT,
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

            test_code = result.get("test_code", "")

            # Clean up test code if it's wrapped in code blocks
            if test_code.startswith("```python"):
                test_code = test_code[9:]
            if test_code.startswith("```"):
                test_code = test_code[3:]
            if test_code.endswith("```"):
                test_code = test_code[:-3]

            return {
                "test_code": test_code.strip(),
                "messages": [{"role": "tester", "content": f"Generated {len(result.get('test_cases', []))} test cases"}],
            }

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse tester response: {e}")
            return self._extract_test_fallback(content)

    def _extract_test_fallback(self, content: str) -> dict:
        """Fallback: extract pytest code directly from response"""
        import re

        # Try to find pytest code block
        pattern = r'```python\n(.*?)```'
        matches = re.findall(pattern, content, re.DOTALL)

        for match in matches:
            if "pytest" in match or "def test_" in match or "class Test" in match:
                return {
                    "test_code": match.strip(),
                    "messages": [{"role": "tester", "content": "Test code extracted from response"}],
                }

        return {"error_message": "Failed to extract test code from response"}


def tester_node(state: AgentStateDict, settings: Settings) -> AgentStateDict:
    """LangGraph node for tester agent"""
    import asyncio

    agent = TesterAgent(settings)
    result = asyncio.get_event_loop().run_until_complete(agent.write_tests(state))

    return {**state, **result}
