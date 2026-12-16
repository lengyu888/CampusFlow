import httpx
import pytest
from openai import APIConnectionError, APIStatusError, APITimeoutError, PermissionDeniedError

from campusflow_agent.model_errors import classify_model_error, log_model_failure

REQUEST = httpx.Request("POST", "https://model.invalid/chat/completions")


def status_error(code: int, cls=APIStatusError) -> APIStatusError:
    response = httpx.Response(code, request=REQUEST, json={"error": {"message": "sk-leak"}})
    return cls("provider text sk-leak", response=response, body=None)


@pytest.mark.parametrize(
    ("error", "code", "http_status", "fragment"),
    [
        (status_error(402), "MODEL_RATE_LIMITED", 429, "余额"),
        (status_error(404), "MODEL_REQUEST_REJECTED", 400, "已下线"),
        (status_error(403, PermissionDeniedError), "MODEL_AUTH_INVALID", 401, "权限"),
        (status_error(503), "MODEL_UNAVAILABLE", 502, "503"),
        (APITimeoutError(request=REQUEST), "MODEL_UNAVAILABLE", 503, "超时"),
        (APIConnectionError(request=REQUEST), "MODEL_UNAVAILABLE", 503, "无法连接"),
    ],
)
def test_provider_failures_get_specific_codes_without_provider_text(
    error, code, http_status, fragment
) -> None:
    failure = classify_model_error(error)
    assert failure is not None
    assert (failure.code, failure.http_status) == (code, http_status)
    assert fragment in failure.message
    assert "sk-leak" not in failure.message


def test_non_provider_errors_are_not_classified() -> None:
    assert classify_model_error(RuntimeError("boom")) is None


def test_model_failure_log_has_class_and_status_only(caplog) -> None:
    caplog.set_level("WARNING", logger="campusflow_agent.model")
    log_model_failure("run", status_error(402))
    assert "context=run error=APIStatusError status=402" in caplog.text
    assert "sk-leak" not in caplog.text
