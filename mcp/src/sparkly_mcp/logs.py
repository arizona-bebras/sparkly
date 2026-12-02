from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import UUID

from mcp.types import CallToolResult
from pydantic import BaseModel, Field

from sparkly_mcp.clickhouse import ClickHouse
from sparkly_mcp.cursor import CursorCodec
from sparkly_mcp.pagination import page_result
from sparkly_mcp.results import ReadError, compact_json
from sparkly_mcp.telemetry import clip_utf8, format_utc_ns, parse_window

LogLevel = Literal["TRACE", "DEBUG", "INFO", "WARN", "ERROR", "FATAL"]
LogLevels = Annotated[list[LogLevel], Field(max_length=6)]
LogQuery = Annotated[str, Field(max_length=128)]
LogLimit = Annotated[int, Field(ge=1, le=50, strict=True)]

_MAX_TOOL_BYTES = 16 * 1024

_LOG_QUERY = """
SELECT toUnixTimestamp64Nano(received_at), batch_id, event_index,
       substringUTF8(toValidUTF8(level), 1, 16),
       substringUTF8(toValidUTF8(module), 1, 128),
       substringUTF8(toValidUTF8(message), 1, 768),
       multiIf(isNull(defmt_raw_hex), 'plain',
               isNotNull(message), 'defmt_decoded',
               has(diagnostics, 'defmt frame: malformed data'), 'defmt_invalid',
               'defmt_unavailable') AS decode_status,
       truncated OR ifNull(length(message), 0) > 768
                 OR ifNull(length(module), 0) > 128
                 OR ifNull(length(level), 0) > 16
FROM logs FINAL
WHERE park_id = {park:UUID}
  AND device_id = {device:UUID}
  AND received_at >= fromUnixTimestamp64Nano({start:Int64}, 'UTC')
  AND received_at < fromUnixTimestamp64Nano({end:Int64}, 'UTC')
  AND (empty({levels:Array(String)}) OR has({levels:Array(String)}, upper(level)))
  AND ({needle:String} = '' OR position(ifNull(message, ''), unhex({needle:String})) > 0)
  AND (NOT {seek:Bool} OR (received_at, batch_id, event_index) <
      (fromUnixTimestamp64Nano({before_ns:Int64}, 'UTC'), {before_batch:UUID}, {before_index:UInt64}))
ORDER BY received_at DESC, batch_id DESC, event_index DESC
LIMIT {probe:UInt8}
FORMAT JSONCompact
"""


class LogEntry(BaseModel):
    received_at: str
    level: str | None
    module: str | None
    message: str | None
    decode_status: Literal[
        "plain", "defmt_decoded", "defmt_unavailable", "defmt_invalid"
    ]
    truncated: bool


class LogPage(BaseModel):
    data: list[LogEntry]
    next_cursor: str | None
    truncated: bool


@dataclass(frozen=True, slots=True)
class LogSearch:
    device: UUID
    start: int
    end: int
    levels: tuple[LogLevel, ...]
    needle: str
    limit: int

    @classmethod
    def from_input(
        cls,
        device: UUID,
        start: str,
        end: str,
        levels: LogLevels | None,
        query: str,
        limit: int,
    ) -> LogSearch:
        start_ns, end_ns = parse_window(start, end, 7200)
        try:
            needle = query.encode().hex()
        except UnicodeEncodeError:
            raise ReadError("INVALID_ARGUMENT") from None
        return cls(
            device, start_ns, end_ns, tuple(sorted(set(levels or ()))), needle, limit
        )

    def binding(self, user_id: UUID, park_id: UUID) -> bytes:
        return compact_json(
            [
                "search_logs:v1",
                str(user_id),
                str(park_id),
                str(self.device),
                self.start,
                self.end,
                self.levels,
                self.needle,
                self.limit,
            ]
        ).encode()

    def parameters(self, park_id: UUID, position: tuple | None) -> dict[str, str]:
        ns, batch, index = position if position else (0, str(UUID(int=0)), 0)
        return {
            "park": str(park_id),
            "device": str(self.device),
            "start": str(self.start),
            "end": str(self.end),
            "levels": "[" + ",".join(f"'{level}'" for level in self.levels) + "]",
            "needle": self.needle,
            "seek": "true" if position else "false",
            "before_ns": str(ns),
            "before_batch": batch,
            "before_index": str(index),
            "probe": str(self.limit + 1),
        }


async def read_logs(
    clickhouse: ClickHouse,
    search: LogSearch,
    park_id: UUID,
    codec: CursorCodec,
    binding: bytes,
    position: tuple | None,
) -> CallToolResult:
    rows = await clickhouse.select(_LOG_QUERY, search.parameters(park_id, position))
    return log_page(rows, search.limit, codec, binding)


def _render_log(raw: list) -> tuple[dict, tuple]:
    ns, batch, index, level, module, message, decode_status, source_truncated = raw
    clipped_level = clip_utf8(level, 16)
    clipped_module = clip_utf8(module, 128)
    clipped_message = clip_utf8(message, 768)
    position = int(ns), batch, int(index)
    return {
        "received_at": format_utc_ns(position[0]),
        "level": clipped_level,
        "module": clipped_module,
        "message": clipped_message,
        "decode_status": decode_status,
        "truncated": bool(source_truncated)
        or (clipped_level, clipped_module, clipped_message) != (level, module, message),
    }, position


def log_page(
    rows: list[list], limit: int, codec: CursorCodec, binding: bytes
) -> CallToolResult:
    return page_result(
        rows,
        _render_log,
        limit=limit,
        max_bytes=_MAX_TOOL_BYTES,
        codec=codec,
        binding=binding,
    )
