from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    database_path: str = "data/campusflow.db"
    app_secret_key: str | None = None
    knowledge_local_catalog: str | None = None

    # Additional providers are opt-in; key_env is read only from the server process environment.
    model_catalog_json: str = Field(default="[]", max_length=32000, repr=False)
    model_default_id: str = Field(default="deepseek-v4-pro", min_length=1, max_length=128)

    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_reasoning_effort: Literal["low", "high", "max"] = "high"
    deepseek_thinking_enabled: bool = True
    agent_timeout_seconds: float = Field(default=180.0, gt=0, le=600, allow_inf_nan=False)
    agent_final_response_reserve_seconds: float = Field(
        default=45, ge=0, le=120, allow_inf_nan=False)
    agent_max_model_calls: int = Field(default=6, ge=1, le=20)
    agent_max_tool_calls: int = Field(default=10, ge=1, le=50)
    agent_max_context_chars: int = Field(default=24000, ge=4000, le=200000)
    agent_max_output_chars: int = Field(default=16000, ge=256, le=64000)
    agent_max_tokens: int = Field(default=4096, ge=256, le=16384)
    # Instant operational rollback: false preserves the original conversational runtime.
    agent_staged_planning_enabled: bool = True
    agent_memory_enabled: bool = True
    agent_memory_context_pairs: int = Field(default=3, ge=1, le=3)
    agent_memory_context_max_chars: int = Field(default=8000, ge=1000, le=8000)
    agent_memory_timeout_seconds: float = Field(
        default=30, gt=0, le=60, allow_inf_nan=False)
    agent_memory_poll_seconds: float = Field(default=1, ge=0.05, le=30, allow_inf_nan=False)
    agent_hduhelp_auto_refresh_enabled: bool = True
    hduhelp_refresh_concurrency: int = Field(default=3, ge=1, le=8)
    hduhelp_refresh_request_seconds: float = Field(default=20, gt=0, le=60, allow_inf_nan=False)
    hduhelp_refresh_queue_seconds: float = Field(default=30, gt=0, le=180, allow_inf_nan=False)
    hduhelp_refresh_total_seconds: float = Field(default=60, gt=0, le=180, allow_inf_nan=False)
    # Thinking and the final answer share the provider token limit. Keep a bounded
    # reserve for DeepSeek thinking requests; ordinary/legacy requests remain 4K.
    deepseek_thinking_max_tokens: int = Field(default=16384, ge=256, le=16384)

    hduhelp_base_url: str = "https://api.hduhelp.com"
    hduhelp_app_id: str | None = None
    hduhelp_app_secret: str | None = None
    hduhelp_redirect_uri: str | None = None
    hduhelp_scopes: str = (
        "contact:user.id:read,academic:student:read,academic:grade:read,"
        "academic:exam:read,campuslife:campuscard:read,librarybooking:seat:read,"
        "academic:libraryattendance:read,academic:libraryborrow:read,"
        "academic:libraryseat:read,subscription:sunrun:read,"
        "subscription:subscription:read"
    )
    hduhelp_timeout_seconds: float = 20.0

    # Optional explicit campus-to-forecast-point mapping. No device location is collected.
    weather_school: str | None = Field(default=None, min_length=1, max_length=120)
    weather_campus: str | None = Field(default=None, min_length=1, max_length=120)
    weather_location_label: str | None = Field(default=None, min_length=1, max_length=120)
    weather_latitude: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    weather_longitude: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)

    # Browser AK is public by design; server AK never leaves the route provider.
    baidu_map_browser_ak: str | None = Field(default=None, repr=False)
    baidu_map_server_ak: str | None = Field(default=None, repr=False)
    baidu_map_place_overrides_json: str = Field(default="{}", max_length=32000, repr=False)
    baidu_map_request_timeout_seconds: float = Field(
        default=5, gt=0, le=30, allow_inf_nan=False)
    baidu_map_total_timeout_seconds: float = Field(
        default=15, gt=0, le=60, allow_inf_nan=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
