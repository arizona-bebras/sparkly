import json
from uuid import UUID

import httpx
import pytest
from conftest import CURSOR_KEY, OTHER_PARK, PARK, SUBJECT

from sparkly_mcp import cursor
from sparkly_mcp.clickhouse import MAX_RESPONSE_BYTES, ClickHouse, ClickHouseConfig
from sparkly_mcp.cursor import CursorCodec
from sparkly_mcp.logs import LogSearch, log_page
from sparkly_mcp.results import ReadError
from sparkly_mcp.telemetry import parse_utc_ns


def test_cursor_preserves_exact_position_and_expires(monkeypatch):
    codec = CursorCodec(CURSOR_KEY)
    search = LogSearch.from_input(
        UUID(int=1),
        "2026-01-02T12:00:00.123456789Z",
        "2026-01-02T14:00:00.123456789+00:00",
        None,
        "",
        25,
    )
    binding = search.binding(SUBJECT, PARK)
    position = (search.start, str(UUID(int=2)), 2**64 - 1)
    monkeypatch.setattr(cursor.time, "time", lambda: 1000)
    key = codec.encode(binding, position)
    assert codec.decode(binding, key) == position
    assert position[0] % 10**9 == 123456789
    with pytest.raises(ReadError, match="INVALID_ARGUMENT"):
        codec.decode(search.binding(SUBJECT, OTHER_PARK), key)
    monkeypatch.setattr(cursor.time, "time", lambda: 1600)
    with pytest.raises(ReadError, match="INVALID_ARGUMENT"):
        codec.decode(binding, key)


@pytest.mark.parametrize(
    "stamp",
    [
        "2026-02-31T12:00:00Z",
        "2026-01-02T12:00:00",
        "2026-01-02T12:00:00+03:00",
        "2026-01-02T12:00:00.1111111111Z",
    ],
)
def test_only_valid_utc_instants_are_accepted(stamp):
    with pytest.raises(ReadError, match="INVALID_ARGUMENT"):
        parse_utc_ns(stamp)


@pytest.mark.parametrize(
    "end",
    ["2026-01-02T12:00:00Z", "2026-01-02T11:59:59Z", "2026-01-02T14:00:00.000000001Z"],
)
def test_window_must_be_positive_and_at_most_two_hours(end):
    with pytest.raises(ReadError, match="INVALID_ARGUMENT"):
        LogSearch.from_input(UUID(int=1), "2026-01-02T12:00:00Z", end, None, "", 25)


@pytest.mark.parametrize("text", ["\u0001", '"', "\\", "💬"])
def test_log_budget_includes_legacy_text_and_continues_from_last_emitted_row(text):
    codec = CursorCodec(CURSOR_KEY)
    binding = b"test"
    batch = str(UUID(int=1))
    rows = [
        [
            1730000000123456789,
            batch,
            index,
            "INFO",
            text * 128,
            text * 768,
            "plain",
            False,
        ]
        for index in range(50, -1, -1)
    ]
    result = log_page(rows, 50, codec, binding)
    page = result.structuredContent
    assert json.loads(result.content[0].text) == page
    assert (
        len(result.model_dump_json(by_alias=True, exclude_none=True).encode())
        <= 16 * 1024
    )
    assert page["truncated"] and 0 < len(page["data"]) < 50
    assert len(page["data"][0]["message"].encode()) <= 768
    assert codec.decode(binding, page["next_cursor"]) == tuple(
        rows[len(page["data"]) - 1][:3]
    )


@pytest.mark.anyio
async def test_overlong_clickhouse_body_is_rejected_before_parsing():
    async def reply(request):
        assert not request.url.userinfo
        return httpx.Response(200, content=b" " * (MAX_RESPONSE_BYTES + 1))

    config = ClickHouseConfig.from_dsn("http://reader:password@source.test/db")
    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(ReadError, match="QUERY_LIMIT_EXCEEDED"):
            await ClickHouse(config, client).select("SELECT 1 FORMAT JSONCompact", {})


@pytest.mark.anyio
async def test_clickhouse_timeout_does_not_expose_transport_diagnostics():
    async def reply(_request):
        raise httpx.ReadTimeout("private transport details")

    config = ClickHouseConfig.from_dsn("http://reader:password@source.test/db")
    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(ReadError, match="^TIMEOUT$"):
            await ClickHouse(config, client).select("SELECT 1 FORMAT JSONCompact", {})
