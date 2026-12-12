from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any


def utc_iso(value: Any) -> str:
    if value is None:
        raise ValueError("Timestamp is missing")

    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        parsed = datetime.fromtimestamp(value, tz=timezone.utc)
    else:
        text = str(value).strip()
        if not text:
            raise ValueError("Timestamp is missing")

        try:
            parsed = parsedate_to_datetime(text)
        except (TypeError, ValueError, OverflowError):
            parsed = None

        if parsed is None:
            normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
            parsed = datetime.fromisoformat(normalized)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def parse_utc(value: Any) -> datetime:
    text = utc_iso(value)
    return datetime.fromisoformat(text.replace("Z", "+00:00"))
