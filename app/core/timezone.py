"""Timezone utilities for token expiration."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from loguru import logger


def get_seconds_until_midnight(timezone_str: str = "UTC") -> int:
    """
    Calculate seconds remaining until midnight in the specified timezone.

    Args:
        timezone_str: IANA timezone string (e.g., "America/New_York", "Asia/Tokyo")

    Returns:
        Number of seconds until midnight in the specified timezone.
        Minimum of 1 hour to prevent immediate expiration.
    """
    try:
        tz = ZoneInfo(timezone_str)
    except Exception:
        logger.warning(f"Invalid timezone '{timezone_str}', falling back to UTC")
        tz = ZoneInfo("UTC")

    now = datetime.now(tz)
    midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time())
    midnight = midnight.replace(tzinfo=tz)

    seconds_until_midnight = int((midnight - now).total_seconds())

    # Minimum 1 hour to prevent tokens expiring too soon
    min_seconds = 60 * 60  # 1 hour
    return max(seconds_until_midnight, min_seconds)


def get_current_time_in_timezone(timezone_str: str = "UTC") -> datetime:
    """Get current time in the specified timezone."""
    try:
        tz = ZoneInfo(timezone_str)
    except Exception:
        logger.warning(f"Invalid timezone '{timezone_str}', falling back to UTC")
        tz = ZoneInfo("UTC")

    return datetime.now(tz)
