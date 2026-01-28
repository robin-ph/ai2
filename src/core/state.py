"""State definitions for LangGraph"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Annotated, Any
from operator import add


class SessionStatus(str, Enum):
    """Session lifecycle states"""
    PLANNING = "planning"           # Initial milestone planning
    AWAITING_APPROVAL = "awaiting_approval"  # Waiting for user to approve plan
    DEVELOPING = "developing"       # In the code-test loop
    MILESTONE_COMPLETE = "milestone_complete"  # Milestone done, awaiting user
    STANDUP = "standup"            # Forced standup meeting
    PAUSED = "paused"              # User paused or circuit breaker triggered
    COMPLETED = "completed"        # All milestones done
    FAILED = "failed"              # Unrecoverable error


@dataclass
class Milestone:
    """Represents a development milestone"""
    id: str
    title: str
    description: str
    test_requirements: list[str] = field(default_factory=list)
    completed: bool = False

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "test_requirements": self.test_requirements,
            "completed": self.completed,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Milestone":
        return cls(**data)


@dataclass
class TestResult:
    """Result from running tests"""
    passed: bool
    output: str
    failed_tests: list[str] = field(default_factory=list)
    error_message: str | None = None


class AgentState:
    """
    State schema for the LangGraph agent graph.
    Uses TypedDict-style annotations for LangGraph compatibility.
    """
    pass


# LangGraph state using TypedDict style for proper reducer support
from typing import TypedDict


class AgentStateDict(TypedDict, total=False):
    """State dictionary for LangGraph"""
    # Session info
    session_id: str
    chat_id: int
    user_id: int
    status: str

    # Project info
    project_name: str
    requirements: str
    specs_md: str
    project_dir: str  # Added: Custom project directory

    # Milestones
    milestones: list[dict]
    current_milestone_index: int

    # Development loop
    current_code: dict[str, str]  # filename -> content
    test_code: str
    test_results: list[dict]
    retry_count: int

    # Messages for agents (using Annotated for append behavior)
    messages: Annotated[list[dict], add]

    # Control
    last_standup_time: str
    total_cost: float
    error_message: str | None

    # User interaction
    pending_user_action: str | None
    user_response: str | None


def create_initial_state(
    session_id: str,
    chat_id: int,
    user_id: int,
    requirements: str,
    project_dir: str = None,  # Added: Optional custom directory
) -> AgentStateDict:
    """Create initial state for a new session"""
    return AgentStateDict(
        session_id=session_id,
        chat_id=chat_id,
        user_id=user_id,
        status=SessionStatus.PLANNING.value,
        project_name="",
        requirements=requirements,
        specs_md="",
        project_dir=project_dir,  # Store project dir
        milestones=[],
        current_milestone_index=0,
        current_code={},
        test_code="",
        test_results=[],
        retry_count=0,
        messages=[],
        last_standup_time=datetime.now().isoformat(),
        total_cost=0.0,
        error_message=None,
        pending_user_action=None,
        user_response=None,
    )
