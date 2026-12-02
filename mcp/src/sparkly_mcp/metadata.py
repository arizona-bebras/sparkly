from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from asyncpg import Record
from mcp.types import CallToolResult
from pydantic import BaseModel, Field

from sparkly_mcp.cursor import CursorCodec
from sparkly_mcp.results import (
    clip_json_text,
    compact_json,
    item_wire_bytes,
    json_result,
    result_wire_bytes,
)
from sparkly_mcp.telemetry import clip_utf8, parse_window

IssueSeverity = Literal["info", "low", "medium", "high", "critical"]
MetadataLimit = Annotated[int, Field(ge=1, le=30, strict=True)]
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_MAX_AGE_SECONDS = 30 * 86_400


@dataclass(frozen=True, slots=True)
class MetadataSearch:
    start: datetime
    end: datetime
    limit: int
    before_time: datetime | None
    before_id: UUID | None
    binding: bytes

    @classmethod
    def from_input(
        cls,
        codec: CursorCodec,
        tool: str,
        user_id: UUID,
        park_id: UUID,
        from_time: str,
        to_time: str,
        limit: int,
        cursor: str | None,
        *filters: IssueSeverity | bool | None,
    ) -> MetadataSearch:
        start, end = parse_window(from_time, to_time, _MAX_AGE_SECONDS)
        # Ceiling both bounds preserves [from, to) on PostgreSQL's microsecond grid.
        start_us, end_us = (start + 999) // 1000, (end + 999) // 1000
        binding = compact_json(
            [tool, str(user_id), str(park_id), start, end, limit, *filters]
        ).encode()
        before_time, before_id = None, None
        if cursor is not None:
            time, id_ = codec.decode(binding, cursor)
            before_time, before_id = datetime.fromisoformat(time), UUID(id_)
        return cls(
            _EPOCH + timedelta(microseconds=start_us),
            _EPOCH + timedelta(microseconds=end_us),
            limit,
            before_time,
            before_id,
            binding,
        )


class GroupSummary(BaseModel):
    id: str
    name: str


class ReleaseSummary(BaseModel):
    id: str
    name: str
    version: str


class BuildSummary(BaseModel):
    id: str
    commit: str | None
    created_at: str | None
    release: ReleaseSummary | None
    truncated: bool


class DeviceContext(BaseModel):
    id: str
    name: str
    joined_at: str | None
    build: BuildSummary | None
    groups: list[GroupSummary]
    truncated: bool


class IssueSummary(BaseModel):
    id: str
    title: str
    severity: IssueSeverity
    is_resolved: bool | None
    first_at: str | None
    last_at: str | None
    resolved_at: str | None
    truncated: bool


class IssueDetail(IssueSummary):
    description: str


class IssuePage(BaseModel):
    data: list[IssueSummary]
    next_cursor: str | None
    truncated: bool


class FirmwarePage(BaseModel):
    data: list[BuildSummary]
    next_cursor: str | None
    truncated: bool


def _utc(value: datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value is not None else None


def _build(row: Record, id_: UUID) -> dict:
    commit = clip_utf8(row["commit"], 96)
    release = None
    truncated = commit != row["commit"]
    if row["release_id"] is not None:
        name = clip_utf8(row["release_name"], 128)
        version = clip_utf8(row["version"], 96)
        release = {"id": str(row["release_id"]), "name": name, "version": version}
        truncated |= name != row["release_name"] or version != row["version"]
    return {
        "id": str(id_),
        "commit": commit,
        "created_at": _utc(row["created_at"]),
        "release": release,
        "truncated": truncated,
    }


def device_result(row: Record) -> CallToolResult:
    name = clip_utf8(row["name"], 128)
    build = _build(row, row["build_id"]) if row["build_id"] is not None else None
    groups = []
    data = {
        "id": str(row["id"]),
        "name": name,
        "joined_at": _utc(row["joined_at"]),
        "build": build,
        "groups": groups,
        "truncated": name != row["name"] or bool(build and build["truncated"]),
    }
    size = result_wire_bytes(json_result(data))
    for index, (id_, raw_name) in enumerate(row["groups"]):
        group_name = clip_utf8(raw_name, 96)
        group = {"id": id_, "name": group_name}
        size += item_wire_bytes(group)
        if index == 20 or size > 4 * 1024:
            data["truncated"] = True
            break
        groups.append(group)
        data["truncated"] |= raw_name != group_name
    return json_result(data)


def _issue(row: Record) -> dict:
    title = clip_utf8(row["title"], 256)
    return {
        "id": str(row["id"]),
        "title": title,
        "severity": row["severity"],
        "is_resolved": row["is_resolved"],
        "first_at": _utc(row["first_at"]),
        "last_at": _utc(row["last_at"]),
        "resolved_at": _utc(row["resolved_at"]) if row["is_resolved"] else None,
        "truncated": title != row["title"],
    }


def issue_result(row: Record) -> CallToolResult:
    data = _issue(row)
    raw = row["description"]
    description = clip_utf8(raw, 2048)
    data["description"] = description
    data["truncated"] |= raw != description
    result = json_result(data)
    if result_wire_bytes(result) <= 4 * 1024:
        return result
    data["description"] = ""
    data["truncated"] = True
    remaining = 4 * 1024 - result_wire_bytes(json_result(data))
    # The structured and escaped text copies take at most three times the JSON bytes.
    data["description"] = clip_json_text(description, remaining // 3)
    return json_result(data)


def issue_item(row: Record) -> tuple[dict, tuple[str, str]]:
    return _issue(row), (row["last_at"].isoformat(), str(row["id"]))


def firmware_item(row: Record) -> tuple[dict, tuple[str, str]]:
    return _build(row, row["id"]), (row["created_at"].isoformat(), str(row["id"]))
