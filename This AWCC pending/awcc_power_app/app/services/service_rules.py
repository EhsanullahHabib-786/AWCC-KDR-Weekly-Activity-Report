"""DG service / checkup due rules (shown in the UI only - never listed in exported reports)."""
from datetime import date

from app.services.week_calendar import to_date

SERVICE_INTERVAL_DAYS = 14
CHECKUP_AFTER_DAYS = 15
HOURS_MIN, HOURS_MAX = 200, 300


def evaluate(last_service, last_checkup, hours, today=None):
    """Returns (level, text). level: 0 OK, 1 due soon, 2 checkup due, 3 no record."""
    today = to_date(today) if today else date.today()
    events = [to_date(x) for x in (last_service, last_checkup) if x]
    if not events:
        return 3, "No record"
    days = (today - max(events)).days
    if days >= CHECKUP_AFTER_DAYS:
        return 2, f"Checkup due ({days} days)"
    if hours is not None and not (HOURS_MIN <= hours <= HOURS_MAX):
        return 2, f"Checkup due (hours {hours:g})"
    if days >= SERVICE_INTERVAL_DAYS:
        return 1, f"A Service due ({days} days)"
    return 0, f"OK ({days} days)"
