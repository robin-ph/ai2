"""Supervisor agent node for LangGraph"""

import json
import logging
from datetime import datetime
from ..core.llm import LLMClient

from .prompts import SUPERVISOR_PROMPT
from ..core.state import AgentStateDict, SessionStatus, Milestone
from ..config import Settings

logger = logging.getLogger(__name__)


class SupervisorAgent:
    """Supervisor agent - the brain of AI²"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = LLMClient(settings)

    def _format_prompt(self) -> str:
        """Format the supervisor prompt with settings"""
        return SUPERVISOR_PROMPT.format(
            max_retries=self.settings.max_retry_attempts,
            interval=self.settings.standup_interval_minutes,
        )

    async def plan_milestones(self, state: AgentStateDict) -> dict:
        """Analyze requirements and create milestone plan"""
        requirements = state.get("requirements", "")
        specs = state.get("specs_md", "")

        user_message = f"""
请分析以下需求并制定里程碑计划:

## 用户需求
{requirements}

## 补充说明 (SPECS.md)
{specs if specs else "无"}

请输出 JSON 格式的里程碑计划。每个里程碑应该是一个可独立测试的功能单元。
"""

        logger.info(f"Preparing to call LLM for planning. Model: {self.settings.model_name}")
        try:
            response = self.client.messages.create(
                model=self.settings.model_name,
                max_tokens=4096,
                system=self._format_prompt(),
                messages=[{"role": "user", "content": user_message}],
            )
            logger.info("LLM response received successfully")
        except Exception as e:
            logger.error(f"LLM Call Failed: {e}", exc_info=True)
            return {
                "error_message": f"LLM Call Failed: {str(e)}",
                "status": SessionStatus.FAILED.value
            }

        content = response.content[0].text

        # Parse JSON from response
        try:
            # Try to extract JSON from the response
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                json_str = content.split("```")[1].split("```")[0]
            else:
                json_str = content

            result = json.loads(json_str.strip())

            milestones = []
            if "milestones" in result:
                for i, m in enumerate(result["milestones"]):
                    milestone = Milestone(
                        id=m.get("id", f"M{i+1}"),
                        title=m.get("title", f"Milestone {i+1}"),
                        description=m.get("description", ""),
                        test_requirements=m.get("test_requirements", []),
                    )
                    milestones.append(milestone.to_dict())

            return {
                "milestones": milestones,
                "status": SessionStatus.AWAITING_APPROVAL.value,
                "message": result.get("message", "里程碑计划已生成，请审核"),
            }

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse supervisor response: {e}")
            return {
                "error_message": f"Failed to parse milestone plan: {e}",
                "status": SessionStatus.FAILED.value,
            }

    async def check_milestone_completion(self, state: AgentStateDict) -> dict:
        """Check if current milestone tests are passing"""
        test_results = state.get("test_results", [])
        retry_count = state.get("retry_count", 0)

        if not test_results:
            return {"action": "need_tests"}

        latest_result = test_results[-1] if test_results else {}

        if latest_result.get("passed", False):
            # Tests passed - milestone complete
            milestones = state.get("milestones", [])
            current_idx = state.get("current_milestone_index", 0)

            if current_idx < len(milestones):
                milestones[current_idx]["completed"] = True

            return {
                "milestones": milestones,
                "status": SessionStatus.MILESTONE_COMPLETE.value,
                "retry_count": 0,
            }

        # Tests failed
        if retry_count >= self.settings.max_retry_attempts:
            # Circuit breaker triggered
            return {
                "status": SessionStatus.PAUSED.value,
                "error_message": f"Circuit breaker: {retry_count} retries exceeded",
            }

        return {
            "retry_count": retry_count + 1,
            "action": "request_fix",
        }

    async def check_standup_needed(self, state: AgentStateDict) -> bool:
        """Check if forced standup is needed based on time"""
        last_standup = state.get("last_standup_time")
        if not last_standup:
            return False

        last_time = datetime.fromisoformat(last_standup)
        elapsed = (datetime.now() - last_time).total_seconds() / 60

        return elapsed >= self.settings.standup_interval_minutes

    async def generate_status_report(self, state: AgentStateDict) -> str:
        """Generate a status report for standup or user request"""
        milestones = state.get("milestones", [])
        current_idx = state.get("current_milestone_index", 0)
        retry_count = state.get("retry_count", 0)
        total_cost = state.get("total_cost", 0.0)
        test_results = state.get("test_results", [])

        completed = sum(1 for m in milestones if m.get("completed", False))
        total = len(milestones)

        current_milestone = milestones[current_idx] if current_idx < len(milestones) else None

        # Test status
        if test_results:
            latest = test_results[-1]
            test_status = "✅ 通过" if latest.get("passed") else "❌ 失败"
        else:
            test_status = "⏳ 待运行"

        report = f"""
📊 *AI² 状态报告*

*进度:* {completed}/{total} 里程碑完成

*当前里程碑:*
{f"• {current_milestone['title']}" if current_milestone else "无"}

*测试状态:* {test_status}
*重试次数:* {retry_count}/{self.settings.max_retry_attempts}

*预算消耗:* ${total_cost:.4f} / ${self.settings.session_budget_limit}
"""
        return report.strip()


def supervisor_node(state: AgentStateDict, settings: Settings) -> AgentStateDict:
    """LangGraph node for supervisor agent"""
    import asyncio

    agent = SupervisorAgent(settings)

    status = state.get("status", SessionStatus.PLANNING.value)

    if status == SessionStatus.PLANNING.value:
        result = asyncio.get_event_loop().run_until_complete(
            agent.plan_milestones(state)
        )
    elif status == SessionStatus.DEVELOPING.value:
        result = asyncio.get_event_loop().run_until_complete(
            agent.check_milestone_completion(state)
        )
    else:
        result = {}

    return {**state, **result}
