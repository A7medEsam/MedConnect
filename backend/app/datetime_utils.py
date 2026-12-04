from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return the current UTC time in the naive form used by SQLite DateTime columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
