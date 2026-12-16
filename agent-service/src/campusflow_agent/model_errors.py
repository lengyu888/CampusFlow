"""Stable, user-facing classification of model-provider failures.

Provider error text can echo request fragments or partial credentials, so neither the
user message nor the server log ever includes it: only the exception class and the
HTTP status are recorded, which is enough to tell an outage from an exhausted balance,
a retired model or a rejected key when matching a client report with server logs.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    PermissionDeniedError,
    RateLimitError,
)

logger = logging.getLogger("campusflow_agent.model")


@dataclass(frozen=True)
class ModelFailure:
    code: str
    message: str
    http_status: int


def classify_model_error(exc: BaseException) -> ModelFailure | None:
    """Map an OpenAI-compatible SDK error to a feedback code; None for other errors."""
    if isinstance(exc, AuthenticationError):
        return ModelFailure(
            "MODEL_AUTH_INVALID", "模型凭据无效或已失效，请在个人设置中核对 API Key。", 401
        )
    if isinstance(exc, PermissionDeniedError):
        return ModelFailure(
            "MODEL_AUTH_INVALID",
            "当前 API Key 没有访问所选模型的权限，请核对密钥或更换模型。",
            401,
        )
    if isinstance(exc, RateLimitError):
        return ModelFailure(
            "MODEL_RATE_LIMITED", "模型请求过于频繁或供应商额度不足，请稍后再试。", 429
        )
    if isinstance(exc, BadRequestError):
        return ModelFailure(
            "MODEL_REQUEST_REJECTED", "模型服务未接受这次请求，请检查模型配置或调整输入。", 400
        )
    if isinstance(exc, APITimeoutError):
        return ModelFailure(
            "MODEL_UNAVAILABLE", "模型服务响应超时，请稍后再试；已收到的内容会保留。", 503
        )
    if isinstance(exc, APIConnectionError):
        return ModelFailure(
            "MODEL_UNAVAILABLE", "暂时无法连接模型服务，请检查服务器网络后再试。", 503
        )
    if isinstance(exc, APIStatusError):
        status = exc.status_code
        if status == 402:
            return ModelFailure(
                "MODEL_RATE_LIMITED",
                "模型供应商账户余额或额度不足，请充值或更换 API Key 后再试。",
                429,
            )
        if status == 404:
            return ModelFailure(
                "MODEL_REQUEST_REJECTED", "所选模型不存在或已下线，请在个人设置中更换模型。", 400
            )
        if status == 422:
            return ModelFailure(
                "MODEL_REQUEST_REJECTED", "模型服务未接受这次请求的参数，请检查模型配置。", 400
            )
        return ModelFailure(
            "MODEL_UNAVAILABLE", f"模型服务暂时不可用（供应商状态 {status}），请稍后再试。", 502
        )
    return None


def log_model_failure(context: str, exc: BaseException) -> None:
    """Record only the error class and provider status, never provider text or credentials."""
    status = exc.status_code if isinstance(exc, APIStatusError) else None
    logger.warning(
        "model call failed: context=%s error=%s status=%s",
        context,
        type(exc).__name__,
        status if status is not None else "-",
    )
