import re
from datetime import UTC, datetime
from typing import Annotated

from pydantic import Field

from sparkly_mcp.results import ReadError

NANOSECOND = 1_000_000_000
UTC_PATTERN = r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]{1,9}))?(?:Z|\+00:00)"
UTCText = Annotated[str, Field(pattern=f"^{UTC_PATTERN}$", max_length=35)]


def parse_utc_ns(value: str) -> int:
    match = re.fullmatch(UTC_PATTERN, value)
    if match is None:
        raise ReadError("INVALID_ARGUMENT")
    seconds, fraction = match.groups()
    try:
        whole = int(datetime.fromisoformat(seconds + "+00:00").timestamp())
    except ValueError, OverflowError:
        raise ReadError("INVALID_ARGUMENT") from None
    ns = whole * NANOSECOND + int((fraction or "").ljust(9, "0"))
    if not 0 <= ns < 2**63:
        raise ReadError("INVALID_ARGUMENT")
    return ns


def parse_window(start: str, end: str, max_seconds: int) -> tuple[int, int]:
    start_ns, end_ns = parse_utc_ns(start), parse_utc_ns(end)
    if not 0 < end_ns - start_ns <= max_seconds * NANOSECOND:
        raise ReadError("INVALID_ARGUMENT")
    return start_ns, end_ns


def format_utc_ns(ns: int) -> str:
    seconds, fraction = divmod(ns, NANOSECOND)
    whole = datetime.fromtimestamp(seconds, UTC).isoformat(timespec="seconds")[:-6]
    return f"{whole}.{fraction:09d}Z"


def clip_utf8(text: str | None, limit: int) -> str | None:
    if text is None:
        return None
    encoded = text.encode()
    return text if len(encoded) <= limit else encoded[:limit].decode(errors="ignore")
