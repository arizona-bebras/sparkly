from typing import Annotated, Literal
from uuid import UUID

from mcp.types import CallToolResult
from pydantic import BaseModel, Field

from sparkly_mcp.clickhouse import ClickHouse
from sparkly_mcp.cursor import CursorCodec
from sparkly_mcp.pagination import page_result
from sparkly_mcp.results import (
    ReadError,
    compact_json,
    item_wire_bytes,
    json_result,
    result_wire_bytes,
)
from sparkly_mcp.telemetry import clip_utf8, format_utc_ns, parse_window

EventKind = Literal["boot", "crash"]
EventLimit = Annotated[int, Field(ge=1, le=30, strict=True)]

_EVENT_QUERY = """
WITH {kind:String} AS requested_kind,
     fromUnixTimestamp64Nano({start:Int64}, 'UTC') AS window_start,
     fromUnixTimestamp64Nano({end:Int64}, 'UTC') AS window_end
SELECT toUnixTimestamp64Nano(received_at), kind, batch_id, event_index,
       substringUTF8(toValidUTF8(boot_id), 1, 96),
       substringUTF8(toValidUTF8(build_id), 1, 96),
       substringUTF8(toValidUTF8(reason), 1, 128),
       substringUTF8(toValidUTF8(version), 1, 128),
       ifNull(length(boot_id), 0) > 96 OR ifNull(length(build_id), 0) > 96
       OR ifNull(length(reason), 0) > 128 OR ifNull(length(version), 0) > 128
FROM (
    SELECT received_at, 'boot' AS kind, batch_id, event_index, boot_id, build_id,
           reset_reason AS reason, firmware_version AS version
    FROM boots FINAL
    WHERE requested_kind IN ('', 'boot') AND park_id = {park:UUID} AND device_id = {device:UUID}
      AND received_at >= window_start AND received_at < window_end
    UNION ALL
    SELECT received_at, 'crash' AS kind, batch_id, event_index, boot_id, build_id,
           reason, CAST(NULL, 'Nullable(String)') AS version
    FROM crashes FINAL
    WHERE requested_kind IN ('', 'crash') AND park_id = {park:UUID} AND device_id = {device:UUID}
      AND received_at >= window_start AND received_at < window_end
)
WHERE NOT {seek:Bool} OR (received_at, kind, batch_id, event_index) <
      (fromUnixTimestamp64Nano({before_ns:Int64}, 'UTC'), {before_kind:String}, {before_batch:UUID}, {before_index:UInt64})
ORDER BY received_at DESC, kind DESC, batch_id DESC, event_index DESC
LIMIT {probe:UInt8}
FORMAT JSONCompact
"""

_CRASH_QUERY = """
SELECT toUnixTimestamp64Nano(received_at),
       substringUTF8(toValidUTF8(boot_id), 1, 96),
       substringUTF8(toValidUTF8(build_id), 1, 96),
       substringUTF8(toValidUTF8(reason), 1, 256),
       arrayMap(frame -> CAST(tuple(
           toString(frame.1), substringUTF8(toValidUTF8(frame.2), 1, 128),
           substringUTF8(toValidUTF8(frame.3), 1, 128), frame.4,
           ifNull(length(frame.2), 0) > 128 OR ifNull(length(frame.3), 0) > 128
       ), 'Tuple(String, Nullable(String), Nullable(String), Nullable(UInt32), Bool)'), arraySlice(frames, 1, 24)),
       length(frames) > 24 OR ifNull(length(boot_id), 0) > 96
        OR ifNull(length(build_id), 0) > 96 OR ifNull(length(reason), 0) > 256
FROM crashes FINAL
WHERE park_id = {park:UUID} AND device_id = {device:UUID}
  AND batch_id = {batch:UUID} AND event_index = {index:UInt64}
LIMIT 1
FORMAT JSONCompact
"""


class EventContext(BaseModel):
    received_at: str
    boot_id: str | None
    build_id: str | None
    reason: str | None
    truncated: bool


class EventSummary(EventContext):
    kind: EventKind
    firmware_version: str | None
    crash_ref: str | None


class EventPage(BaseModel):
    data: list[EventSummary]
    next_cursor: str | None
    truncated: bool


class Frame(BaseModel):
    pc: str
    function: str | None
    file: str | None
    line: int | None


class CrashDetail(EventContext):
    frames: list[Frame]


def _crash_binding(user_id: UUID, park_id: UUID) -> bytes:
    return compact_json(["get_crash:v1", str(user_id), str(park_id)]).encode()


async def read_events(
    clickhouse: ClickHouse,
    codec: CursorCodec,
    user_id: UUID,
    park_id: UUID,
    device_id: UUID,
    from_time: str,
    to_time: str,
    kind: EventKind | None,
    limit: int,
    cursor: str | None,
) -> CallToolResult:
    start, end = parse_window(from_time, to_time, 7 * 86_400)
    device = str(device_id)
    binding = compact_json(
        [
            "list_device_events:v1",
            str(user_id),
            str(park_id),
            device,
            start,
            end,
            kind,
            limit,
        ]
    ).encode()
    before_ns, before_kind, before_batch, before_index = (
        codec.decode(binding, cursor)
        if cursor is not None
        else (0, "", str(UUID(int=0)), 0)
    )
    rows = await clickhouse.select(
        _EVENT_QUERY,
        {
            "park": str(park_id),
            "device": device,
            "start": str(start),
            "end": str(end),
            "kind": kind or "",
            "seek": "true" if cursor is not None else "false",
            "before_ns": str(before_ns),
            "before_kind": before_kind,
            "before_batch": before_batch,
            "before_index": str(before_index),
            "probe": str(limit + 1),
        },
    )
    crash_binding = _crash_binding(user_id, park_id)

    def render(row: list) -> tuple[dict, tuple]:
        ns, event_kind, batch, index, boot_id, build_id, reason, version, clipped = row
        position = int(ns), event_kind, batch, int(index)
        event = _context(ns, boot_id, build_id, reason, clipped, reason_limit=128)
        firmware_version = clip_utf8(version, 128)
        event.update(
            kind=event_kind,
            firmware_version=firmware_version,
            crash_ref=codec.encode(crash_binding, (device, batch, int(index)))
            if event_kind == "crash"
            else None,
        )
        event["truncated"] |= version != firmware_version
        return event, position

    return page_result(
        rows, render, limit=limit, max_bytes=12 * 1024, codec=codec, binding=binding
    )


async def read_crash(
    clickhouse: ClickHouse,
    codec: CursorCodec,
    user_id: UUID,
    park_id: UUID,
    crash_ref: str,
) -> CallToolResult:
    try:
        device, batch, index = codec.decode(_crash_binding(user_id, park_id), crash_ref)
    except ReadError:
        raise ReadError("NOT_FOUND") from None
    rows = await clickhouse.select(
        _CRASH_QUERY,
        {"park": str(park_id), "device": device, "batch": batch, "index": str(index)},
    )
    if not rows:
        raise ReadError("NOT_FOUND")
    ns, boot_id, build_id, reason, frames, clipped = rows[0]
    crash = _context(ns, boot_id, build_id, reason, clipped, reason_limit=256)
    data = []
    crash["frames"] = data
    size = result_wire_bytes(json_result(crash))
    for pc, function, file, line, clipped_frame in frames:
        frame = {
            "pc": f"0x{int(pc):x}",
            "function": clip_utf8(function, 128),
            "file": clip_utf8(file, 128),
            "line": line,
        }
        size += item_wire_bytes(frame)
        if size > 8 * 1024:
            crash["truncated"] = True
            break
        crash["truncated"] |= (
            bool(clipped_frame)
            or frame["function"] != function
            or frame["file"] != file
        )
        data.append(frame)
    return json_result(crash)


def _context(ns, boot_id, build_id, reason, clipped, *, reason_limit):
    boot = clip_utf8(boot_id, 96)
    build = clip_utf8(build_id, 96)
    summary = clip_utf8(reason, reason_limit)
    return {
        "received_at": format_utc_ns(int(ns)),
        "boot_id": boot,
        "build_id": build,
        "reason": summary,
        "truncated": bool(clipped)
        or (boot, build, summary) != (boot_id, build_id, reason),
    }
