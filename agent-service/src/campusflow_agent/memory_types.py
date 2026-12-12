"""Closed, bounded contracts for user-controlled long-term memory."""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MemoryKey = Literal[
    "session_minutes",
    "daily_minutes",
    "preferred_period",
    "response_style",
    "long_term_goal",
    "health",
]

_CREDENTIAL = re.compile(
    r"api[\s_-]?key|access[\s_-]?key|(?<![a-z])(?:bearer|password|token|secret)(?![a-z])|"
    r"密码|密钥|令牌|私钥|sk[-_][a-z0-9_-]{8,}|gh[pousr]_[a-z0-9_]{12,}|"
    r"github_pat_[a-z0-9_]{12,}|glpat-[a-z0-9_-]{12,}|"
    r"-----begin[ -].{0,30}private[ -]key|\bAKIA[A-Z0-9]{16}\b|"
    r"\beyJ[a-z0-9_-]{10,}\.[a-z0-9_-]{10,}\.[a-z0-9_-]{10,}",
    re.IGNORECASE,
)


def contains_memory_credentials(value: str) -> bool:
    return bool(_CREDENTIAL.search(unicodedata.normalize("NFKC", value)))


def _reject_credentials(value: str) -> None:
    if contains_memory_credentials(value):
        raise ValueError("长期记忆不能保存密码、密钥或令牌等凭据")


def validate_memory_value(key: str, value: str) -> str:
    """Keep preference values bounded independently of model/provider behavior."""
    value = value.strip()
    _reject_credentials(value)
    if key in {"session_minutes", "daily_minutes"}:
        if not re.fullmatch(r"[1-9][0-9]{0,3}", value) or not 1 <= int(value) <= 1440:
            raise ValueError("时长须为1至1440的整数字符串")
    elif key == "preferred_period":
        if value not in {"morning", "afternoon", "evening"}:
            raise ValueError("学习时段不在允许范围内")
    elif key == "response_style":
        if value not in {"concise", "detailed", "examples_first"}:
            raise ValueError("回答风格不在允许范围内")
    elif key in {"long_term_goal", "health"}:
        if not value or len(value) > 240:
            raise ValueError("记忆内容须为1至240个字符")
    else:
        raise ValueError("不支持的记忆类型")
    if any(ord(char) < 32 for char in value):
        raise ValueError("记忆内容不能包含控制字符")
    return value


class MemoryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    memory_id: str
    key: MemoryKey
    value: str
    status: Literal["active", "pending"]
    source_excerpt: str
    source_session_id: str | None
    origin: Literal["auto", "manual"]
    updated_at: str
    schema_version: int = 2
    approval_status: Literal["accepted", "pending"] = "accepted"
    lifecycle_status: Literal["active", "needs_review", "expired"] = "active"
    created_at: str | None = None
    last_evidenced_at: str | None = None
    last_confirmed_at: str | None = None
    review_at: str | None = None
    expires_at: str | None = None
    policy_version: int = 1
    timestamp_source: str = "server"

    @model_validator(mode="after")
    def map_approval(self) -> Self:
        self.approval_status = "pending" if self.status == "pending" else "accepted"
        return self


class MemoryProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str
    action: Literal["create", "update", "delete", "clear"]
    memory_id: str | None
    key: MemoryKey | None
    before: str | None
    after: str | None
    reason: str
    source_session_id: str
    base_revision: int


class MemorySnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    revision: int
    items: list[MemoryItem]
    proposals: list[MemoryProposal] = Field(default_factory=list)


class MemoryProposalResolution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: UUID
    base_revision: int = Field(ge=0, strict=True)
    decision: Literal["accept", "reject"]


class MemoryCandidate(BaseModel):
    """The extractor has no ownership, record identity, update, or delete channel."""

    model_config = ConfigDict(extra="forbid")

    key: MemoryKey
    value: str = Field(strict=True, min_length=1, max_length=240)
    evidence: str = Field(strict=True, min_length=1, max_length=500)
    requires_confirmation: bool = Field(default=False, strict=True)
    explicit_valid_until: date | None = None

    @field_validator("evidence")
    @classmethod
    def nonempty_evidence(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("候选记忆必须有原文证据")
        _reject_credentials(value)
        return value.strip()

    @model_validator(mode="after")
    def bounded_value(self) -> Self:
        self.value = validate_memory_value(self.key, self.value)
        return self


def encode_memory_value(key: str, value: str | int) -> str:
    """The sole v2-to-v1 value conversion boundary."""
    if key in {"session_minutes", "daily_minutes"} and type(value) is int:
        value = str(value)
    if not isinstance(value, str):
        raise ValueError("记忆值类型不正确")
    return validate_memory_value(key, value)


def decode_memory_value(key: str, value: str) -> str | int:
    """Decode stored legacy values for typed internal contexts."""
    if not isinstance(value, str):
        raise ValueError("存储记忆值须为字符串")
    checked = validate_memory_value(key, value)
    return int(checked) if key in {"session_minutes", "daily_minutes"} else checked


memory_value_to_v2 = decode_memory_value
memory_value_to_legacy = encode_memory_value


class _CandidateV2(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence: str = Field(strict=True, min_length=1, max_length=300)
    explicit_valid_until: date | None = None

    @field_validator("evidence")
    @classmethod
    def checked_evidence(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("候选记忆必须有原文证据")
        _reject_credentials(value)
        return value

    @field_validator("explicit_valid_until", mode="before")
    @classmethod
    def checked_date(cls, value):
        if value is not None and not isinstance(value, date):
            if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError("截止日期须为 YYYY-MM-DD")
        return value


class MinuteMemoryCandidateV2(_CandidateV2):
    key: Literal["session_minutes", "daily_minutes"]
    value: int = Field(strict=True, ge=1, le=1440)


class PeriodMemoryCandidateV2(_CandidateV2):
    key: Literal["preferred_period"]
    value: Literal["morning", "afternoon", "evening"]


class StyleMemoryCandidateV2(_CandidateV2):
    key: Literal["response_style"]
    value: Literal["concise", "detailed", "examples_first"]


class TextMemoryCandidateV2(_CandidateV2):
    key: Literal["long_term_goal", "health"]
    value: str = Field(strict=True, min_length=1, max_length=240)

    @model_validator(mode="after")
    def checked_value(self) -> Self:
        self.value = validate_memory_value(self.key, self.value)
        return self


MemoryCandidateV2 = Annotated[
    MinuteMemoryCandidateV2 | PeriodMemoryCandidateV2
    | StyleMemoryCandidateV2 | TextMemoryCandidateV2,
    Field(discriminator="key"),
]


class MemoryExtractionResultV2(BaseModel):
    """All-or-nothing model output. Lifecycle and authority are server-owned."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[2]
    items: list[MemoryCandidateV2] = Field(max_length=8)

    @field_validator("schema_version", mode="before")
    @classmethod
    def checked_version(cls, value):
        if type(value) is not int or value != 2:
            raise ValueError("不支持的记忆协议版本")
        return value

    def to_candidates(self) -> list[MemoryCandidate]:
        return [MemoryCandidate(key=item.key, value=encode_memory_value(item.key, item.value),
                                evidence=item.evidence,
                                requires_confirmation=item.key == "health",
                                explicit_valid_until=item.explicit_valid_until)
                for item in self.items]


class MemoryOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: UUID
    base_revision: int = Field(ge=0, strict=True)
    action: Literal["settings", "save", "confirm", "review", "delete", "clear"]
    enabled: bool | None = Field(default=None, strict=True)
    memory_id: str | None = Field(default=None, min_length=1, max_length=100)
    key: MemoryKey | None = None
    value: str | None = Field(default=None, strict=True, min_length=1, max_length=240)
    explicit_valid_until: date | None = None
    clear_expiry: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def action_fields(self) -> Self:
        allowed = {
            "settings": {"enabled"},
            "save": {"memory_id", "key", "value", "explicit_valid_until", "clear_expiry"},
            "confirm": {"memory_id"},
            "review": {"memory_id", "explicit_valid_until", "clear_expiry"},
            "delete": {"memory_id"},
            "clear": set(),
        }[self.action]
        supplied = self.model_fields_set - {"operation_id", "base_revision", "action"}
        if supplied - allowed:
            raise ValueError("当前操作包含不适用的字段")
        if self.action == "settings" and self.enabled is None:
            raise ValueError("设置操作需要enabled")
        if self.action in {"confirm", "review", "delete"} and not self.memory_id:
            raise ValueError("当前操作需要memory_id")
        if self.clear_expiry and self.explicit_valid_until is not None:
            raise ValueError("不能同时清除和设置有效期")
        if self.action == "save":
            if self.key is None or self.value is None:
                raise ValueError("保存操作需要key与value")
            self.value = validate_memory_value(self.key, self.value)
        return self


class MemoryJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: str
    user_id: str
    source_id: str
    session_id: str
    message: str
    model: str
    generation: int
    context_json: str | None = None
