"""LangGraph workflow definition for AI²"""

import logging
from datetime import datetime
from typing import Literal
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from .state import AgentStateDict, SessionStatus, create_initial_state
from .budget import BudgetTracker, BudgetExceededError
from .delivery import DeliveryManager, PackageBuilder
from ..config import Settings

logger = logging.getLogger(__name__)


def create_agent_graph(settings: Settings, checkpointer: MemorySaver | None = None):
    """Create the main LangGraph workflow for AI²"""

    # Import agent functions here to avoid circular imports
    from ..agents.supervisor import SupervisorAgent
    from ..agents.worker import WorkerAgent
    from ..agents.tester import TesterAgent
    from ..sandbox.executor import SandboxExecutor

    # Create agent instances
    supervisor = SupervisorAgent(settings)
    worker = WorkerAgent(settings)
    tester = TesterAgent(settings)

    # Define node functions
    async def supervisor_plan_node(state: AgentStateDict) -> AgentStateDict:
        """Supervisor plans milestones"""
        logger.info("Supervisor: Planning milestones")
        result = await supervisor.plan_milestones(state)
        return {**state, **result}

    async def supervisor_check_node(state: AgentStateDict) -> AgentStateDict:
        """Supervisor checks milestone completion"""
        logger.info("Supervisor: Checking milestone status")
        result = await supervisor.check_milestone_completion(state)
        return {**state, **result}

    async def tester_node(state: AgentStateDict) -> AgentStateDict:
        """Tester writes test cases"""
        logger.info("Tester: Writing test cases")
        result = await tester.write_tests(state)
        return {**state, **result}

    async def worker_node(state: AgentStateDict) -> AgentStateDict:
        """Worker writes or fixes code"""
        logger.info("Worker: Writing/fixing code")
        test_results = state.get("test_results", [])

        if test_results and not test_results[-1].get("passed", True):
            result = await worker.fix_code(state)
        else:
            result = await worker.write_code(state)

        return {**state, **result}

    async def run_tests_node(state: AgentStateDict) -> AgentStateDict:
        """Execute tests in sandbox"""
        logger.info("Running tests in sandbox")

        current_code = state.get("current_code", {})
        test_code = state.get("test_code", "")

        if not current_code or not test_code:
            return {
                **state,
                "test_results": state.get("test_results", []) + [{
                    "passed": False,
                    "output": "No code or tests to run",
                }],
            }

        try:
            async with SandboxExecutor(settings) as sandbox:
                # Write all code files
                await sandbox.setup_project_files(current_code)
                await sandbox.write_file("test_suite.py", test_code)

                # Run pytest
                result = await sandbox.run_pytest("test_suite.py")

                test_result = {
                    "passed": result.test_passed or False,
                    "output": result.test_output or result.stdout,
                    "error": result.error,
                    "timestamp": datetime.now().isoformat(),
                    "execution_time": result.execution_time,
                }

                return {
                    **state,
                    "test_results": state.get("test_results", []) + [test_result],
                }

        except Exception as e:
            logger.error(f"Test execution failed: {e}")
            return {
                **state,
                "test_results": state.get("test_results", []) + [{
                    "passed": False,
                    "output": str(e),
                    "error": str(e),
                }],
            }

    async def standup_check_node(state: AgentStateDict) -> AgentStateDict:
        """Check if standup is needed"""
        if await supervisor.check_standup_needed(state):
            logger.info("Standup check: Time for standup meeting")
            return {
                **state,
                "status": SessionStatus.STANDUP.value,
                "pending_user_action": "standup",
            }
        return state

    async def milestone_complete_node(state: AgentStateDict) -> AgentStateDict:
        """Handle milestone completion"""
        logger.info("Milestone complete - waiting for user")
        return {
            **state,
            "status": SessionStatus.MILESTONE_COMPLETE.value,
            "pending_user_action": "milestone_complete",
        }

    async def next_milestone_node(state: AgentStateDict) -> AgentStateDict:
        """Move to next milestone"""
        current_idx = state.get("current_milestone_index", 0)
        milestones = state.get("milestones", [])

        next_idx = current_idx + 1

        if next_idx >= len(milestones):
            logger.info("All milestones completed!")
            return {
                **state,
                "status": SessionStatus.COMPLETED.value,
            }

        logger.info(f"Moving to milestone {next_idx + 1}")
        return {
            **state,
            "current_milestone_index": next_idx,
            "status": SessionStatus.DEVELOPING.value,
            "test_code": "",
            "test_results": [],
            "retry_count": 0,
            "last_standup_time": datetime.now().isoformat(),
        }

    # Define routing functions
    def route_after_planning(state: AgentStateDict) -> Literal["await_approval", "error"]:
        """Route after planning phase"""
        status = state.get("status")
        if status == SessionStatus.AWAITING_APPROVAL.value:
            return "await_approval"
        return "error"

    def route_after_tests(state: AgentStateDict) -> Literal["check_standup", "fix_code", "milestone_complete", "circuit_breaker"]:
        """Route after test execution"""
        test_results = state.get("test_results", [])
        retry_count = state.get("retry_count", 0)

        if not test_results:
            return "fix_code"

        latest = test_results[-1]

        if latest.get("passed", False):
            return "milestone_complete"

        if retry_count >= settings.max_retry_attempts:
            return "circuit_breaker"

        return "check_standup"

    def route_after_standup_check(state: AgentStateDict) -> Literal["standup", "fix_code"]:
        """Route after standup check"""
        if state.get("status") == SessionStatus.STANDUP.value:
            return "standup"
        return "fix_code"

    def route_user_response(state: AgentStateDict) -> Literal["develop", "next_milestone", "end"]:
        """Route based on user response"""
        response = state.get("user_response")
        status = state.get("status")

        if response == "approve" or response == "continue":
            return "develop"
        if response == "next_milestone":
            return "next_milestone"
        return "end"

    # Build the graph
    workflow = StateGraph(AgentStateDict)

    # Add nodes
    workflow.add_node("plan", supervisor_plan_node)
    workflow.add_node("await_approval", lambda s: {**s, "pending_user_action": "approve_plan"})
    workflow.add_node("tester", tester_node)
    workflow.add_node("worker", worker_node)
    workflow.add_node("run_tests", run_tests_node)
    workflow.add_node("check_standup", standup_check_node)
    workflow.add_node("supervisor_check", supervisor_check_node)
    workflow.add_node("milestone_complete", milestone_complete_node)
    workflow.add_node("next_milestone", next_milestone_node)
    workflow.add_node("standup", lambda s: {**s, "pending_user_action": "standup"})
    workflow.add_node("circuit_breaker", lambda s: {
        **s,
        "status": SessionStatus.PAUSED.value,
        "pending_user_action": "circuit_breaker",
    })
    workflow.add_node("error", lambda s: {**s, "status": SessionStatus.FAILED.value})

    # Set entry point
    workflow.set_entry_point("plan")

    # Add edges
    workflow.add_conditional_edges(
        "plan",
        route_after_planning,
        {
            "await_approval": "await_approval",
            "error": "error",
        }
    )

    # Await approval is an interrupt point - user must approve
    workflow.add_edge("await_approval", END)  # Will resume after user approval

    # Development flow: tester -> worker -> run_tests
    workflow.add_edge("tester", "worker")
    workflow.add_edge("worker", "run_tests")

    # After tests
    workflow.add_conditional_edges(
        "run_tests",
        route_after_tests,
        {
            "check_standup": "check_standup",
            "fix_code": "worker",
            "milestone_complete": "milestone_complete",
            "circuit_breaker": "circuit_breaker",
        }
    )

    # After standup check
    workflow.add_conditional_edges(
        "check_standup",
        route_after_standup_check,
        {
            "standup": "standup",
            "fix_code": "worker",
        }
    )

    # Interrupt points
    workflow.add_edge("milestone_complete", END)
    workflow.add_edge("standup", END)
    workflow.add_edge("circuit_breaker", END)
    workflow.add_edge("error", END)

    # Next milestone continues development
    workflow.add_edge("next_milestone", "tester")

    # Compile the graph
    if checkpointer:
        return workflow.compile(checkpointer=checkpointer)
    return workflow.compile()


class SessionManager:
    """Manages agent sessions and graph execution"""

    def __init__(self, settings: Settings, bot=None):
        self.settings = settings
        self.bot = bot
        self._sessions: dict[int, dict] = {}  # chat_id -> session info
        self._checkpointer: MemorySaver | None = None
        self._graph = None
        self._budget_trackers: dict[int, BudgetTracker] = {}
        self._delivery_manager: DeliveryManager | None = None

    async def initialize(self) -> None:
        """Initialize the session manager"""
        import os

        # Ensure data directory exists
        db_path = self.settings.database_path
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)

        # Create checkpointer (using in-memory for now)
        self._checkpointer = MemorySaver()

        # Create the graph
        self._graph = create_agent_graph(self.settings, self._checkpointer)

        # Initialize delivery manager
        self._delivery_manager = DeliveryManager(self.bot)

        logger.info("Session manager initialized")

    async def create_session(
        self,
        chat_id: int,
        user_id: int,
        requirements: str,
        project_dir: str = None,
    ) -> str:
        """Create a new development session"""
        import uuid

        session_id = str(uuid.uuid4())

        initial_state = create_initial_state(
            session_id=session_id,
            chat_id=chat_id,
            user_id=user_id,
            requirements=requirements,
        )
        
        # Store project_dir if provided
        if project_dir:
            initial_state["project_dir"] = project_dir

        # Create budget tracker for this session
        self._budget_trackers[chat_id] = BudgetTracker(
            budget_limit=self.settings.session_budget_limit
        )

        self._sessions[chat_id] = {
            "session_id": session_id,
            "state": initial_state,
            "thread_id": session_id,
            "start_time": datetime.now(),
        }

        # Start the graph execution
        await self._run_graph(chat_id)

        return session_id

    async def _run_graph(self, chat_id: int) -> None:
        """Run the graph until an interrupt point"""
        session = self._sessions.get(chat_id)
        if not session or not self._graph:
            return

        config = {"configurable": {"thread_id": session["thread_id"]}}

        try:
            # Run graph
            async for event in self._graph.astream(
                session["state"],
                config,
                stream_mode="values",
            ):
                session["state"] = event

                # Check for pending user action
                pending = event.get("pending_user_action")
                if pending:
                    await self._notify_user(chat_id, pending, event)
                    break

        except BudgetExceededError as e:
            logger.error(f"Budget exceeded: {e}")
            await self._send_error(chat_id, f"预算超限: {str(e)}")
            session["state"]["status"] = SessionStatus.PAUSED.value

        except Exception as e:
            logger.error(f"Graph execution error: {e}")
            await self._send_error(chat_id, str(e))

    async def _notify_user(self, chat_id: int, action: str, state: AgentStateDict) -> None:
        """Send notification to user based on pending action"""
        if not self.bot:
            return

        from ..telegram.handlers import (
            create_approval_keyboard,
            create_milestone_keyboard,
            create_standup_keyboard,
        )
        from ..telegram.formatters import (
            format_milestone_plan,
            format_status_report,
            format_milestone_complete,
            format_circuit_breaker,
        )
        from ..agents.supervisor import SupervisorAgent

        supervisor = SupervisorAgent(self.settings)

        if action == "approve_plan":
            milestones = state.get("milestones", [])
            plan_text = format_milestone_plan(milestones)

            await self.bot.send_message(
                chat_id=chat_id,
                text=plan_text + "\n\n请确认是否按此计划开发？",
                reply_markup=create_approval_keyboard(),
            )

        elif action == "milestone_complete":
            milestones = state.get("milestones", [])
            current_idx = state.get("current_milestone_index", 0)
            milestone = milestones[current_idx] if current_idx < len(milestones) else None

            if milestone:
                # Get test summary
                test_results = state.get("test_results", [])
                test_summary = "所有测试通过" if test_results and test_results[-1].get("passed") else "测试未完成"

                # Get next milestone
                next_milestone = milestones[current_idx + 1] if current_idx + 1 < len(milestones) else None

                msg = format_milestone_complete(milestone, test_summary, next_milestone)

                await self.bot.send_message(
                    chat_id=chat_id,
                    text=msg,
                    reply_markup=create_milestone_keyboard(),
                )

                # Deliver code package
                if self._delivery_manager:
                    await self._delivery_manager.deliver_milestone(
                        chat_id=chat_id,
                        project_name=state.get("project_name", "AI2_Project"),
                        milestone_id=milestone.get("id", "M1"),
                        milestone_title=milestone.get("title", ""),
                        milestone_description=milestone.get("description", ""),
                        code_files=state.get("current_code", {}),
                        test_code=state.get("test_code", ""),
                    )

        elif action == "standup":
            milestones = state.get("milestones", [])
            budget_tracker = self._budget_trackers.get(chat_id)
            budget_msg = budget_tracker.format_status_message() if budget_tracker else ""

            report = format_status_report(
                milestones=milestones,
                current_milestone_index=state.get("current_milestone_index", 0),
                retry_count=state.get("retry_count", 0),
                max_retries=self.settings.max_retry_attempts,
                total_cost=state.get("total_cost", 0.0),
                budget_limit=self.settings.session_budget_limit,
                test_results=state.get("test_results", []),
                last_standup=state.get("last_standup_time"),
            )

            await self.bot.send_message(
                chat_id=chat_id,
                text=f"⏰ *强制例会*\n\n{report}\n\n{budget_msg}",
                reply_markup=create_standup_keyboard(),
            )

        elif action == "circuit_breaker":
            test_results = state.get("test_results", [])
            last_error = test_results[-1].get("output", "Unknown error") if test_results else "Unknown error"

            msg = format_circuit_breaker(
                retry_count=state.get("retry_count", 0),
                max_retries=self.settings.max_retry_attempts,
                last_error=last_error,
                suggestions=[
                    "检查需求描述是否足够清晰",
                    "尝试简化当前里程碑的范围",
                    "手动提供一些代码提示",
                ],
            )

            await self.bot.send_message(
                chat_id=chat_id,
                text=msg,
                reply_markup=create_standup_keyboard(),
            )

    async def _send_error(self, chat_id: int, error: str) -> None:
        """Send error message to user"""
        from ..telegram.formatters import format_error_message

        if self.bot:
            msg = format_error_message(error)
            await self.bot.send_message(
                chat_id=chat_id,
                text=msg,
            )

    async def handle_user_response(self, chat_id: int, response: str) -> None:
        """Handle user response and resume graph"""
        session = self._sessions.get(chat_id)
        if not session:
            return

        # Update state with user response
        session["state"]["user_response"] = response
        session["state"]["pending_user_action"] = None

        # Handle different responses
        if response == "approve":
            session["state"]["status"] = SessionStatus.DEVELOPING.value
            session["state"]["last_standup_time"] = datetime.now().isoformat()
            # Resume by going to tester
            await self._resume_development(chat_id)

        elif response == "continue":
            session["state"]["status"] = SessionStatus.DEVELOPING.value
            session["state"]["last_standup_time"] = datetime.now().isoformat()
            await self._resume_development(chat_id)

        elif response.startswith("modify:"):
            # Handle modification request
            modification = response.split("modify:", 1)[1]
            logger.info(f"User requested modification: {modification}")
            
            # Send modification to Supervisor to update plan
            from ..agents.supervisor import SupervisorAgent
            supervisor = SupervisorAgent(self.settings)
            
            # Update requirements by appending modification
            current_reqs = session["state"].get("requirements", "")
            new_reqs = f"{current_reqs}\n\n[Modification Request]: {modification}"
            session["state"]["requirements"] = new_reqs
            
            # Re-run planning
            # Reset status to planning
            session["state"]["status"] = SessionStatus.PLANNING.value
            session["state"]["current_milestone_index"] = 0
            session["state"]["milestones"] = [] # Clear old milestones
            
            # Trigger plan update
            new_plan = await supervisor.plan_milestones(session["state"])
            session["state"] = {**session["state"], **new_plan}
            
            # Notify user with new plan
            await self._notify_user(chat_id, "approve_plan", session["state"])

        elif response == "next_milestone":
            # Move to next milestone
            current_idx = session["state"].get("current_milestone_index", 0)
            milestones = session["state"].get("milestones", [])

            if current_idx + 1 >= len(milestones):
                # Project complete!
                await self._complete_project(chat_id)
            else:
                session["state"]["current_milestone_index"] = current_idx + 1
                session["state"]["status"] = SessionStatus.DEVELOPING.value
                session["state"]["test_code"] = ""
                session["state"]["test_results"] = []
                session["state"]["retry_count"] = 0
                await self._resume_development(chat_id)

    async def _complete_project(self, chat_id: int) -> None:
        """Handle project completion"""
        session = self._sessions.get(chat_id)
        if not session:
            return

        state = session["state"]
        from ..telegram.formatters import format_project_complete

        # Calculate total time
        start_time = session.get("start_time")
        total_time = None
        if start_time:
            total_time = (datetime.now() - start_time).total_seconds()

        msg = format_project_complete(
            project_name=state.get("project_name", "AI2_Project"),
            milestones=state.get("milestones", []),
            total_cost=state.get("total_cost", 0.0),
            total_time=total_time,
        )

        await self.bot.send_message(chat_id=chat_id, text=msg)

        # Deliver final package
        if self._delivery_manager:
            await self._delivery_manager.deliver_final(
                chat_id=chat_id,
                project_name=state.get("project_name", "AI2_Project"),
                all_code=state.get("current_code", {}),
                all_tests=state.get("test_code", ""),
                milestones=state.get("milestones", []),
            )

        state["status"] = SessionStatus.COMPLETED.value

    async def _resume_development(self, chat_id: int, project_dir: str = None) -> None:
        """Auto-complete ALL milestones with progress updates, no user pauses"""
        session = self._sessions.get(chat_id)
        if not session:
            return

        from ..agents.worker import WorkerAgent
        import os
        
        worker = WorkerAgent(self.settings)
        state = session["state"]
        milestones = state.get("milestones", [])
        total_milestones = len(milestones)
        
        # Use project_dir from session if not provided
        if not project_dir:
            project_dir = state.get("project_dir") or os.path.join(
                self.settings.projects_dir, session["session_id"]
            )
        
        # Ensure project directory exists
        os.makedirs(project_dir, exist_ok=True)
        
        # Loop through ALL milestones automatically
        while state.get("current_milestone_index", 0) < total_milestones:
            current_idx = state.get("current_milestone_index", 0)
            milestone = milestones[current_idx] if current_idx < total_milestones else {}
            milestone_title = milestone.get("title", f"里程碑 {current_idx + 1}")
            
            # Send progress update
            if self.bot:
                await self.bot.send_message(
                    chat_id,
                    f"🔨 [{current_idx + 1}/{total_milestones}] 正在开发: {milestone_title}"
                )
            
            # Worker writes code
            try:
                result = await worker.write_code(state)
                state = {**state, **result}
                
                # Save code to project directory
                current_code = state.get("current_code", {})
                for filename, content in current_code.items():
                    file_path = os.path.join(project_dir, filename)
                    # Create subdirectories if needed
                    os.makedirs(os.path.dirname(file_path) if os.path.dirname(file_path) else project_dir, exist_ok=True)
                    with open(file_path, "w", encoding="utf-8") as f:
                        f.write(content)
                
                # Send milestone complete notification
                files_list = ", ".join(current_code.keys()) if current_code else "无新文件"
                if self.bot:
                    await self.bot.send_message(
                        chat_id,
                        f"✅ [{current_idx + 1}/{total_milestones}] {milestone_title} - 完成\n"
                        f"📄 文件: {files_list}"
                    )
                
                # Move to next milestone
                state["current_milestone_index"] = current_idx + 1
                session["state"] = state
                
                # Auto-save after each milestone
                self.save_session_to_disk(chat_id)
                
            except Exception as e:
                logger.error(f"Worker error at milestone {current_idx + 1}: {e}")
                if self.bot:
                    await self.bot.send_message(
                        chat_id,
                        f"❌ [{current_idx + 1}/{total_milestones}] {milestone_title} - 失败\n"
                        f"错误: {str(e)}"
                    )
                # Stop on error, let user decide
                state["status"] = SessionStatus.PAUSED.value
                session["state"] = state
                self.save_session_to_disk(chat_id)
                return
        
        # ALL milestones completed!
        state["status"] = SessionStatus.COMPLETED.value
        session["state"] = state
        self.save_session_to_disk(chat_id)
        
        if self.bot:
            await self.bot.send_message(
                chat_id,
                f"🎉 项目开发完成!\n\n"
                f"📁 代码位置: {project_dir}\n"
                f"📋 完成里程碑: {total_milestones}/{total_milestones}"
            )

    async def get_session_status(self, chat_id: int) -> str | None:
        """Get status report for a session"""
        session = self._sessions.get(chat_id)
        if not session:
            return None

        from ..telegram.formatters import format_status_report

        state = session["state"]
        budget_tracker = self._budget_trackers.get(chat_id)

        report = format_status_report(
            milestones=state.get("milestones", []),
            current_milestone_index=state.get("current_milestone_index", 0),
            retry_count=state.get("retry_count", 0),
            max_retries=self.settings.max_retry_attempts,
            total_cost=state.get("total_cost", 0.0),
            budget_limit=self.settings.session_budget_limit,
            test_results=state.get("test_results", []),
            last_standup=state.get("last_standup_time"),
        )

        if budget_tracker:
            report += "\n\n" + budget_tracker.format_status_message()

        return report

    async def stop_session(self, chat_id: int) -> None:
        """Stop a session"""
        session = self._sessions.get(chat_id)
        if session:
            session["state"]["status"] = SessionStatus.PAUSED.value
            logger.info(f"Session {session['session_id']} stopped")

    async def set_interval(self, chat_id: int, minutes: int) -> None:
        """Set standup interval for a session"""
        session = self._sessions.get(chat_id)
        if session:
            session["interval_minutes"] = minutes
            logger.info(f"Session {chat_id} interval set to {minutes} minutes")

    async def add_context_file(self, chat_id: int, filename: str, content: str) -> None:
        """Add a context file to the session"""
        session = self._sessions.get(chat_id)
        if session:
            if filename.endswith(".md"):
                session["state"]["specs_md"] = content
            else:
                current_code = session["state"].get("current_code", {})
                current_code[filename] = content
                session["state"]["current_code"] = current_code
            logger.info(f"Added context file {filename} to session {chat_id}")

    def save_session_to_disk(self, chat_id: int) -> str | None:
        """Save current session state to disk"""
        session = self._sessions.get(chat_id)
        if not session:
            return None
            
        state = session["state"]
        project_dir = state.get("project_dir")
        
        # If no project dir in state, try default
        if not project_dir:
            import os
            project_dir = os.path.join(self.settings.projects_dir, session["session_id"])
            
        import os
        import json
        
        try:
            os.makedirs(project_dir, exist_ok=True)
            file_path = os.path.join(project_dir, ".ai2_context.json")
            
            # Serialize state (handle datetime)
            def serializer(obj):
                if hasattr(obj, 'isoformat'):
                    return obj.isoformat()
                return str(obj)

            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(state, f, default=serializer, indent=2, ensure_ascii=False)
                
            logger.info(f"Session saved to {file_path}")
            return file_path
        except Exception as e:
            logger.error(f"Failed to save session: {e}")
            return None

    def load_session_from_disk(self, chat_id: int, project_dir: str) -> bool:
        """Load session state from disk"""
        import os
        import json
        
        file_path = os.path.join(project_dir, ".ai2_context.json")
        if not os.path.exists(file_path):
            return False
            
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                state = json.load(f)
            
            # Restore state
            session_id = state.get("session_id")
            
            # Create session entry
            self._sessions[chat_id] = {
                "session_id": session_id,
                "state": state,
                "thread_id": session_id,
                "start_time": datetime.now(),
            }
            
            # Create budget tracker
            self._budget_trackers[chat_id] = BudgetTracker(
                budget_limit=self.settings.session_budget_limit
            )
            
            logger.info(f"Session loaded from {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load session: {e}")
            return False
