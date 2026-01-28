"""Tests for state management"""

import pytest
from src.core.state import (
    AgentStateDict,
    Milestone,
    SessionStatus,
    create_initial_state,
)


class TestMilestone:
    """Test Milestone dataclass"""

    def test_create_milestone(self):
        """Test basic milestone creation"""
        milestone = Milestone(
            id="M1",
            title="Core Logic",
            description="Implement core functionality",
            test_requirements=["Should handle basic input"],
        )

        assert milestone.id == "M1"
        assert milestone.title == "Core Logic"
        assert milestone.completed is False

    def test_milestone_to_dict(self):
        """Test milestone serialization"""
        milestone = Milestone(
            id="M1",
            title="Test",
            description="Test description",
        )

        data = milestone.to_dict()
        assert data["id"] == "M1"
        assert data["completed"] is False

    def test_milestone_from_dict(self):
        """Test milestone deserialization"""
        data = {
            "id": "M2",
            "title": "Second",
            "description": "Second milestone",
            "test_requirements": ["Test A", "Test B"],
            "completed": True,
        }

        milestone = Milestone.from_dict(data)
        assert milestone.id == "M2"
        assert milestone.completed is True
        assert len(milestone.test_requirements) == 2


class TestSessionStatus:
    """Test session status enum"""

    def test_status_values(self):
        """Test status enum has expected values"""
        assert SessionStatus.PLANNING.value == "planning"
        assert SessionStatus.DEVELOPING.value == "developing"
        assert SessionStatus.COMPLETED.value == "completed"


class TestCreateInitialState:
    """Test initial state creation"""

    def test_create_initial_state(self):
        """Test creating initial state"""
        state = create_initial_state(
            session_id="test-123",
            chat_id=12345,
            user_id=67890,
            requirements="Build a calculator",
        )

        assert state["session_id"] == "test-123"
        assert state["chat_id"] == 12345
        assert state["status"] == SessionStatus.PLANNING.value
        assert state["requirements"] == "Build a calculator"
        assert state["milestones"] == []
        assert state["retry_count"] == 0

    def test_initial_state_has_timestamp(self):
        """Test initial state has standup timestamp"""
        state = create_initial_state(
            session_id="test",
            chat_id=1,
            user_id=1,
            requirements="test",
        )

        assert state["last_standup_time"] is not None
