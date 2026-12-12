"""Strict, owner-free wire contracts for explicitly enabled planning experiences."""

from __future__ import annotations

from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Feedback = Literal["suitable", "too_long", "too_short", "unknown"]


class ExperienceOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: UUID
    base_revision: int = Field(strict=True, ge=0, le=9_007_199_254_740_991)
    action: Literal["settings", "feedback", "delete_feedback", "confirm", "delete", "clear"]
    enabled: bool | None = Field(default=None, strict=True)
    record_id: str | None = Field(default=None, strict=True, min_length=1, max_length=128)
    expected_record_revision: int | None = Field(default=None, strict=True, ge=1)
    expected_task_version: int | None = Field(default=None, strict=True, ge=1)
    feedback: Feedback | None = None
    session_id: str | None = Field(default=None, strict=True, min_length=1, max_length=128)
    observation_id: str | None = Field(default=None, strict=True, min_length=1, max_length=128)
    experience_id: str | None = Field(default=None, strict=True, min_length=1, max_length=128)

    @model_validator(mode="after")
    def action_fields(self) -> Self:
        required = {
            "settings": {"enabled"},
            "feedback": {
                "record_id",
                "expected_record_revision",
                "expected_task_version",
                "feedback",
            },
            "delete_feedback": {"observation_id"},
            "confirm": {"experience_id"},
            "delete": {"experience_id"},
            "clear": set(),
        }[self.action]
        supplied = self.model_fields_set - {"operation_id", "base_revision", "action"}
        allowed = required | ({"session_id"} if self.action == "feedback" else set())
        if not required <= supplied or not supplied <= allowed:
            raise ValueError("操作字段不匹配")
        if any(getattr(self, field) is None for field in required):
            raise ValueError("操作缺少必填字段")
        return self


class ExperienceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    experience_id: str
    scope_id: str
    scope_label: str
    target_minutes: int
    sample_count: int
    suitable_count: int
    too_long_count: int
    too_short_count: int
    unknown_count: int
    day_count: int
    status: Literal["observing", "candidate", "confirmed", "needs_review"]
    summary: str
    updated_at: str
    expires_at: str


class ExperienceSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_id: str
    task_id: str
    task_title: str
    record_revision: int
    task_version: int
    target_minutes: int
    ended_at: str


class ExperienceObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_id: str
    experience_id: str
    record_id: str
    task_id: str
    task_title: str
    target_minutes: int
    feedback: Feedback
    observed_at: str


class ExperienceSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    memory_enabled: bool
    revision: int
    items: list[ExperienceItem] = Field(default_factory=list)
    observations: list[ExperienceObservation] = Field(default_factory=list)
    sources: list[ExperienceSource] = Field(default_factory=list)
