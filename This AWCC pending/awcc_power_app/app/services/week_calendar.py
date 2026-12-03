"""Thursday-to-Wednesday reporting weeks, day types and shifts."""
from datetime import date, timedelta

from app.config import SHIFTS_NORMAL, SHIFTS_RAMADAN
from app.db.connection import get_setting

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def to_date(value) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def week_start(value) -> date:
    d = to_date(value)
    return d - timedelta(days=(d.weekday() - 3) % 7)      # Thursday


def week_end(value) -> date:
    return week_start(value) + timedelta(days=6)           # Wednesday


def day_name(value) -> str:
    return WEEKDAYS[to_date(value).weekday()]


def day_type(conn, value) -> str:
    d = to_date(value)
    if conn.execute("SELECT 1 FROM calendar_days WHERE day=?", (d.isoformat(),)).fetchone():
        return "Official Holiday"
    start, end = get_setting(conn, "ramadan_start"), get_setting(conn, "ramadan_end")
    if start and end and start <= d.isoformat() <= end:
        return "Ramadan"
    if d.weekday() in (4, 5):                              # Friday, Saturday
        return "Weekend Holiday"
    return "Working Day"


def shifts_for(kind: str) -> list:
    return list(SHIFTS_RAMADAN if kind == "Ramadan" else SHIFTS_NORMAL)
