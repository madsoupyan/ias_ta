"""Small shared helpers used across services and routes."""

from datetime import datetime, timezone


def utcnow():
    """Naive UTC timestamp.

    All DateTime columns store naive UTC values so behaviour is identical on
    PostgreSQL and SQLite (used by the test suite).
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso_utc(value):
    """Serialize a datetime as an ISO-8601 UTC string (``...Z``)."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def clean_str(value, max_length=None):
    """Normalize an incoming payload value to a trimmed string or None."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if max_length is not None:
        return text[:max_length]
    return text


def optional_str(value, max_length=None):
    """Like clean_str but maps camera placeholder values ('-') to None."""
    text = clean_str(value, max_length)
    if text in (None, "-", "--"):
        return None
    return text


def to_int(value):
    """Best-effort integer conversion; returns None for junk values."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None
