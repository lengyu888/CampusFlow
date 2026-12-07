"""Experience projection is separate from profiles and obeys memory authority."""

import sqlite3
from threading import RLock
from uuid import uuid4

from campusflow_agent.config import Settings
from campusflow_agent.experience_service import ExperienceError
from campusflow_agent.memory_service import MemoryService
from campusflow_agent.memory_store import MemoryStore
from campusflow_agent.memory_tools import memory_turn_context
from campusflow_agent.memory_types import MemoryOperation


class Experiences:
    def context(self, owner, message):
        if owner == "alice" and message == "复习当前计划":
            return "\n当前计划的已确认执行经验"
        return ""


def coordinator():
    store = MemoryStore(sqlite3.connect(":memory:"), RLock())
    service = MemoryService(store, Settings(_env_file=None), None)
    service.experiences = Experiences()
    store.operate("alice", MemoryOperation(operation_id=uuid4(), base_revision=0,
                                         action="settings", enabled=True))
    return service


def test_confirmed_experience_can_project_without_any_profile_records():
    service = coordinator()
    assert "已确认执行经验" in service.prompt_context("alice", "复习当前计划")
    assert service.store.snapshot("alice").items == []
    assert service.prompt_context("bob", "复习当前计划") == ""
    assert service.prompt_context("alice", "天气") == ""


def test_experience_projection_obeys_personal_and_server_memory_switches():
    service = coordinator()
    assert "已确认执行经验" in service.prompt_context("alice", "复习当前计划")
    service.settings.agent_memory_enabled = False
    assert service.prompt_context("alice", "复习当前计划") == ""
    service.settings.agent_memory_enabled = True
    service.store.operate("alice", MemoryOperation(operation_id=uuid4(), base_revision=1,
                                                 action="settings", enabled=False))
    assert service.prompt_context("alice", "复习当前计划") == ""


def test_projection_uses_only_current_owner_bound_turn_for_implicit_message():
    service = coordinator()
    with memory_turn_context("alice", "session", "复习当前计划", "turn"):
        assert "已确认执行经验" in service.prompt_context("alice")
    with memory_turn_context("bob", "session", "复习当前计划", "turn"):
        assert service.prompt_context("alice") == ""


def test_unavailable_advisory_experiences_preserve_profile_context_and_planning_availability():
    service = coordinator()
    service.store.operate("alice", MemoryOperation(operation_id=uuid4(), base_revision=1,
        action="save", key="response_style", value="concise"))

    class Unavailable:
        def context(self, owner, message):
            raise ExperienceError(500, "EXPERIENCE_FAILED", "规划经验暂时无法核对。")

    service.experiences = Unavailable()
    assert "concise" in service.prompt_context("alice", "复习当前计划")
