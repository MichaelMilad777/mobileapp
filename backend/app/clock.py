"""All timestamps are UTC; calendar days ("today") follow Cairo time."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo("Africa/Cairo")


def now() -> datetime:
    return datetime.now(timezone.utc)


def cairo_date(moment: datetime) -> date:
    return moment.astimezone(CAIRO).date()


def today() -> date:
    return cairo_date(now())
