"""Server-owned clocks, expiry boundaries and non-mutating lifecycle projections."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")
POLICY_VERSION = 1


def utc_now() -> datetime:
    return datetime.now(UTC)


def parse_time(value: str | datetime | None) -> datetime | None:
    if value is None:
        return None
    result = datetime.fromisoformat(value) if isinstance(value, str) else value
    return result.replace(tzinfo=UTC) if result.tzinfo is None else result


def expiry_from_date(value: date) -> str:
    if isinstance(value, str):
        value = date.fromisoformat(value)
    return datetime.combine(value + timedelta(days=1), time.min, SHANGHAI).isoformat()


def review_deadline(key: str, evidenced_at: str | None, confirmed_at: str | None) -> str | None:
    dates = [parsed for value in (evidenced_at, confirmed_at)
             if (parsed := parse_time(value)) is not None]
    return (max(dates) + timedelta(days=30 if key in {"long_term_goal", "health"} else 90)
            ).isoformat() if dates else None


def lifecycle_metadata(key: str, status: str, metadata, now: datetime | None = None) -> dict:
    """Projection only: reading never renews evidence, approval or revision."""
    now = now or utc_now()
    data = dict(metadata)
    expiry = parse_time(data.get("expires_at"))
    review = parse_time(data.get("review_at"))
    lifecycle = ("expired" if expiry is not None and now >= expiry else
                 "needs_review" if review is None or now >= review else "active")
    return {"approval_status": "accepted" if status == "active" else "pending",
            "lifecycle_status": lifecycle}
