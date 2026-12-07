import json
import os
import secrets
from functools import partial
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from conftest import (
    CURSOR_KEY,
    OTHER_PARK,
    OTHER_USER,
    PARK,
    SUBJECT,
    expect_error,
    mcp_session,
    wrong_password,
)

from sparkly_mcp import clickhouse as clickhouse_driver
from sparkly_mcp.clickhouse import ClickHouse, ClickHouseConfig
from sparkly_mcp.server import create_app

DEVICE = str(UUID(int=5))
BATCH = str(UUID(int=6))
ARGS = {
    "device_id": DEVICE,
    "from_time": "2026-01-02T12:00:00.123456789Z",
    "to_time": "2026-01-02T12:00:01Z",
}
NEEDLE = "quote'\\%\t😺"


async def _query(client, config, sql, *, check=True):
    response = await client.post(
        config.endpoint,
        auth=config.auth,
        params={"database": config.database},
        content=sql,
    )
    if check:
        assert response.is_success, response.text
    return response


@pytest.fixture
async def clickhouse(anyio_backend):
    dsn = os.getenv("MCP_TEST_CLICKHOUSE_DSN")
    if not dsn:
        pytest.skip(
            "Set MCP_TEST_CLICKHOUSE_DSN to run real ClickHouse integration tests"
        )
    admin = ClickHouseConfig.from_dsn(dsn)
    database = f"mcp_{uuid4().hex}"
    scoped_dsn = httpx.URL(dsn).copy_with(path=f"/{database}")
    scoped = ClickHouseConfig.from_dsn(str(scoped_dsn))
    user = f"{database}_reader"
    async with httpx.AsyncClient(trust_env=False) as client:
        bootstrap = partial(_query, client, admin)
        execute = partial(_query, client, scoped)
        await bootstrap(f"CREATE DATABASE {database}")
        try:
            repo = Path(__file__).parents[3]
            migrations = repo / "analytics/internal/db/migrations"
            for path in sorted(migrations.glob("*.sql")):
                up = (
                    path.read_text()
                    .split("-- +goose Up", 1)[1]
                    .split("-- +goose Down", 1)[0]
                )
                for sql in filter(str.strip, up.split(";")):
                    await execute(sql)
            password = secrets.token_hex(16)
            await execute(
                f"CREATE USER {user} IDENTIFIED WITH sha256_password BY '{password}' "
                "SETTINGS readonly = 2"
            )
            for table, columns in (
                (
                    "logs",
                    "park_id, device_id, batch_id, event_index, received_at, "
                    "level, module, message, truncated, defmt_raw_hex, diagnostics",
                ),
                (
                    "metrics",
                    "park_id, device_id, received_at, metric_id, kind, value, counter_delta",
                ),
                (
                    "boots",
                    "park_id, device_id, batch_id, event_index, received_at, "
                    "boot_id, build_id, reset_reason, firmware_version",
                ),
                (
                    "crashes",
                    "park_id, device_id, batch_id, event_index, received_at, "
                    "boot_id, build_id, reason, frames",
                ),
            ):
                await execute(f"GRANT SELECT ({columns}) ON {table} TO {user}")
            yield execute, str(scoped_dsn.copy_with(username=user, password=password))
        finally:
            await bootstrap(f"DROP USER IF EXISTS {user}")
            await bootstrap(f"DROP DATABASE {database}")


def _log(index, message, *, park=PARK, at="12:00:00.123456789", **fields):
    return {
        "park_id": str(park),
        "device_id": DEVICE,
        "batch_id": BATCH,
        "received_at": f"2026-01-02 {at}",
        "event_index": index,
        "message": message,
        "level": "INFO",
        "module": "sensor",
        "trace_status": "OK",
    } | fields


async def _insert(execute, *rows, table="logs"):
    await execute(
        f"INSERT INTO {table} FORMAT JSONEachRow\n"
        + "\n".join(json.dumps(row) for row in rows)
    )


def _app(jwks_url, pg_dsn, ch_dsn):
    return create_app(
        jwks_url=jwks_url,
        postgres_dsn=pg_dsn,
        clickhouse_dsn=ch_dsn,
        cursor_key=CURSOR_KEY,
        allowed_hosts=("sparkly.test",),
    )


async def _search(session, **overrides):
    return await session.call_tool("search_logs", ARGS | overrides)


def _page(result, budget=16 * 1024):
    assert not result.isError, result.content
    assert json.loads(result.content[0].text) == result.structuredContent
    assert (
        len(result.model_dump_json(by_alias=True, exclude_none=True).encode()) <= budget
    )
    return result.structuredContent


@pytest.mark.anyio
async def test_real_log_queries_are_scoped_literal_and_paginated(
    postgres, clickhouse, token_fixture
):
    owner, pg_dsn = postgres
    execute, ch_dsn = clickhouse
    await _insert(
        execute,
        _log(0, NEEDLE, level="WARN"),
        _log(0, NEEDLE, level="WARN"),  # Retry with identical deduplication key.
        _log(1, "decoded", defmt_raw_hex="cafe"),
        _log(2, None, level=None, defmt_raw_hex="dead"),
        _log(
            3,
            None,
            level=None,
            defmt_raw_hex="beef",
            diagnostics=["defmt frame: malformed data"],
        ),
        _log(4, "😺" * 400, at="12:00:00.123456790"),
        _log(5, "outside", at="12:00:01"),
        _log(6, "too early", at="12:00:00.123456788"),
        _log(7, "other device", device_id=str(UUID(int=7))),
        _log(0, "other park", park=OTHER_PARK),
    )
    jwks_url, (a, b, same_park_other_user) = token_fixture(
        {}, {"park_id": OTHER_PARK}, {"user_id": OTHER_USER}
    )
    app = _app(jwks_url, pg_dsn, ch_dsn)
    async with (
        app.router.lifespan_context(app),
        mcp_session(app, a) as session_a,
        mcp_session(app, b) as session_b,
        mcp_session(app, same_park_other_user) as session_other_user,
    ):
        first = _page(await _search(session_a, limit=2))
        assert first["truncated"] and first["data"][0]["message"] == "😺" * 192
        assert first["data"][0]["received_at"] == "2026-01-02T12:00:00.123456790Z"
        cursor = first["next_cursor"]
        assert cursor
        for session in (session_b, session_other_user):
            expect_error(
                await _search(session, limit=2, cursor=cursor), "INVALID_ARGUMENT"
            )
        expect_error(
            await _search(session_a, limit=2, cursor=cursor, query="changed"),
            "INVALID_ARGUMENT",
        )
        expect_error(
            await _search(session_a, limit=2, cursor=cursor + "x"), "INVALID_ARGUMENT"
        )
        second = _page(await _search(session_a, limit=2, cursor=cursor))
        third = _page(await _search(session_a, limit=2, cursor=second["next_cursor"]))
        rows = first["data"] + second["data"] + third["data"]
        assert third["next_cursor"] is None
        assert [row["message"] for row in rows] == [
            "😺" * 192,
            None,
            None,
            "decoded",
            NEEDLE,
        ]
        assert [row["decode_status"] for row in rows] == [
            "plain",
            "defmt_invalid",
            "defmt_unavailable",
            "defmt_decoded",
            "plain",
        ]
        assert not any(raw in json.dumps(rows) for raw in ("cafe", "dead", "beef"))
        literal = _page(await _search(session_a, levels=["WARN"], query=NEEDLE))
        assert [row["message"] for row in literal["data"]] == [NEEDLE]
        assert (
            _page(await _search(session_a, levels=["INFO"], query=NEEDLE))["data"] == []
        )
        assert _page(await _search(session_a, query=NEEDLE.upper()))["data"] == []
        assert [row["message"] for row in _page(await _search(session_b))["data"]] == [
            "other park"
        ]
        await owner.execute(
            "DELETE FROM public.user_parks WHERE user_id = $1 AND park_id = $2",
            SUBJECT,
            PARK,
        )
        expect_error(await _search(session_a, limit=2, cursor=cursor), "FORBIDDEN")

    runtime = ClickHouseConfig.from_dsn(ch_dsn)
    async with httpx.AsyncClient(trust_env=False) as client:
        for sql in (
            "SELECT payload_raw FROM raw_batches",
            "SELECT * FROM metrics",
            "SELECT registers FROM crashes",
            "SELECT stack_hex FROM crashes",
            "SELECT agent_version FROM boots",
            "INSERT INTO logs (message) VALUES ('must not write')",
            "SELECT 1 SETTINGS readonly = 0",
        ):
            assert not (await _query(client, runtime, sql, check=False)).is_success, sql


@pytest.mark.anyio
async def test_clickhouse_error_and_query_limit_are_not_partial_results(
    postgres, clickhouse, token_fixture, monkeypatch
):
    _, pg_dsn = postgres
    execute, ch_dsn = clickhouse
    await _insert(execute, _log(0, "one"), _log(1, "two"), _log(2, "three"))
    jwks_url, (token,) = token_fixture({})
    app = _app(jwks_url, pg_dsn, wrong_password(ch_dsn))
    async with app.router.lifespan_context(app), mcp_session(app, token) as session:
        expect_error(await _search(session), "SOURCE_UNAVAILABLE")

    monkeypatch.setitem(clickhouse_driver._QUERY_SETTINGS, "max_rows_to_read", "1")
    app = _app(jwks_url, pg_dsn, ch_dsn)
    async with app.router.lifespan_context(app), mcp_session(app, token) as session:
        expect_error(await _search(session), "QUERY_LIMIT_EXCEEDED")


@pytest.mark.anyio
async def test_postgres_failure_prevents_any_clickhouse_query(
    postgres, monkeypatch, token_fixture
):
    _, pg_dsn = postgres
    jwks_url, (token,) = token_fixture({})

    async def unexpected_query(*_args, **_kwargs):
        pytest.fail("ClickHouse was queried before PostgreSQL authorized access")

    monkeypatch.setattr(ClickHouse, "select", unexpected_query)
    app = _app(
        jwks_url, wrong_password(pg_dsn), "http://unused:unused@127.0.0.1:8123/unused"
    )
    async with app.router.lifespan_context(app), mcp_session(app, token) as session:
        expect_error(await _search(session), "SOURCE_UNAVAILABLE")
        expect_error(await _metrics(session, [1]), "SOURCE_UNAVAILABLE")
        expect_error(await _events(session), "SOURCE_UNAVAILABLE")
        expect_error(await _crash(session, "invalid"), "SOURCE_UNAVAILABLE")


_MAX_ID = 2**64 - 1


def _telemetry_row(index, *, park=PARK, at="12:00:00.123456789", **fields):
    return {
        "park_id": str(park),
        "device_id": DEVICE,
        "batch_id": BATCH,
        "received_at": f"2026-01-02 {at}",
        "event_index": index,
    } | fields


async def _metrics(session, ids, **overrides):
    return await session.call_tool(
        "query_device_metrics",
        ARGS | {"metric_ids": ids, "step_minutes": 1} | overrides,
    )


async def _events(session, **overrides):
    return await session.call_tool("list_device_events", ARGS | overrides)


async def _crash(session, ref):
    return await session.call_tool("get_crash", {"crash_ref": ref})


@pytest.mark.anyio
async def test_real_metrics_separate_gauges_and_exact_counter_deltas(
    postgres, clickhouse, token_fixture
):
    _, pg_dsn = postgres
    execute, ch_dsn = clickhouse
    gauge = {"metric_id": _MAX_ID, "kind": "gauge", "decode_status": "unresolved"}
    counter = {
        "metric_id": _MAX_ID,
        "kind": "counter_delta",
        "decode_status": "decoded",
    }
    first = _telemetry_row(0, value=2.0, **gauge)
    await _insert(
        execute,
        first,
        first,
        _telemetry_row(1, value=8.0, **gauge),
        _telemetry_row(2, value=None, **gauge),
        _telemetry_row(3, counter_delta=_MAX_ID, **counter),
        _telemetry_row(4, counter_delta=2, **counter),
        _telemetry_row(5, at="12:00:00.123456788", value=-50.0, **gauge),
        _telemetry_row(6, at="12:01:00", value=100.0, **gauge),
        _telemetry_row(7, at="12:02:00", value=500.0, **gauge),
        _telemetry_row(8, value=500.0, device_id=str(UUID(int=9)), **gauge),
        _telemetry_row(0, park=OTHER_PARK, value=999.0, **gauge),
        table="metrics",
    )
    jwks_url, (a, b) = token_fixture({}, {"park_id": OTHER_PARK})
    app = _app(jwks_url, pg_dsn, ch_dsn)
    async with (
        app.router.lifespan_context(app),
        mcp_session(app, a) as session_a,
        mcp_session(app, b) as session_b,
    ):
        for request_id in (str(_MAX_ID), _MAX_ID):
            page = _page(
                await _metrics(
                    session_a, [request_id, 0], to_time="2026-01-02T12:02:00Z"
                ),
                24 * 1024,
            )
            assert page == {
                "bucket_origin": "2026-01-02T12:00:00.000000000Z",
                "step_minutes": 1,
                "series": [
                    {
                        "metric_id": str(_MAX_ID),
                        "gauge": [[0, 2.0, 8.0, 5.0, 2], [1, 100.0, 100.0, 100.0, 1]],
                        "counter_delta": [[0, str(_MAX_ID + 2), 2]],
                    }
                ],
            }
        assert _page(await _metrics(session_b, [str(_MAX_ID)]))["series"][0][
            "gauge"
        ] == [[0, 999.0, 999.0, 999.0, 1]]
        assert _page(await _metrics(session_a, [0]))["series"] == []
        for ids, filters in (
            ([str(_MAX_ID + 1)], {}),
            ([1, 2, 3, 4], {}),
            ([1], {"step_minutes": 2}),
            ([1], {"to_time": "2026-01-02T14:00:00.000000001Z"}),
            ([1], {"to_time": "2026-01-03T12:00:00.123456790Z", "step_minutes": 60}),
        ):
            expect_error(await _metrics(session_a, ids, **filters), "INVALID_ARGUMENT")


@pytest.mark.anyio
async def test_real_metrics_do_not_relax_server_row_or_tool_byte_limits(
    postgres, clickhouse, token_fixture
):
    _, pg_dsn = postgres
    execute, ch_dsn = clickhouse
    await execute("""
        INSERT INTO metrics (
            park_id, device_id, batch_id, event_index, received_at,
            metric_id, kind, value, decode_status
        )
        SELECT toUUID('00000000-0000-0000-0000-000000000001'),
               toUUID('00000000-0000-0000-0000-000000000005'),
               toUUID('00000000-0000-0000-0000-000000000006'),
               number, addMinutes(toDateTime64('2026-01-03 00:00:00', 9, 'UTC'), number % 120),
               intDiv(number, 120), 'gauge',
               if(number < 360, 1., 1.234567890123456e100), 'decoded'
        FROM numbers(720)
    """)
    jwks_url, (a,) = token_fixture({})
    app = _app(jwks_url, pg_dsn, ch_dsn)
    window = {"from_time": "2026-01-03T00:00:00Z", "to_time": "2026-01-03T02:00:00Z"}
    async with app.router.lifespan_context(app), mcp_session(app, a) as session:
        page = _page(await _metrics(session, [0, 1, 2], **window), 24 * 1024)
        assert [len(series["gauge"]) for series in page["series"]] == [120] * 3
        assert page["series"][2]["gauge"][-1] == [119, 1.0, 1.0, 1.0, 1]
        expect_error(
            await _metrics(session, [3, 4, 5], **window), "QUERY_LIMIT_EXCEEDED"
        )


@pytest.mark.anyio
async def test_real_boot_crash_chronology_and_references_respect_scope(
    postgres, clickhouse, token_fixture
):
    owner, pg_dsn = postgres
    execute, ch_dsn = clickhouse
    boot = _telemetry_row(
        0, boot_id="boot-a", reset_reason="watchdog", firmware_version="1.2"
    )
    frame = {"pc": _MAX_ID, "function": "handler", "file": "src/main.rs", "line": 42}
    crash = _telemetry_row(
        0,
        boot_id="boot-b",
        build_id="build-b",
        reason="panic",
        frames=[frame] * 26,
        stack_hex="c0ffee",
        registers={"pc": 123},
    )
    large = _telemetry_row(
        1,
        at="12:00:00.123456790",
        reason="😺" * 100,
        frames=[frame | {"function": '"' * 128, "file": "\\u0001" * 128}] * 20,
    )
    await _insert(
        execute,
        boot,
        boot,
        _telemetry_row(1, at="12:00:01", reset_reason="outside"),
        table="boots",
    )
    await _insert(
        execute,
        crash,
        crash,
        large,
        crash | {"park_id": str(OTHER_PARK), "reason": "other park"},
        table="crashes",
    )
    jwks_url, (a, b, same_park_other_user) = token_fixture(
        {}, {"park_id": OTHER_PARK}, {"user_id": OTHER_USER}
    )
    app = _app(jwks_url, pg_dsn, ch_dsn)
    async with (
        app.router.lifespan_context(app),
        mcp_session(app, a) as session_a,
        mcp_session(app, b) as session_b,
        mcp_session(app, same_park_other_user) as session_other_user,
    ):
        first = _page(await _events(session_a, limit=1), 12 * 1024)
        large_ref = first["data"][0]["crash_ref"]
        second = _page(
            await _events(session_a, limit=1, cursor=first["next_cursor"]), 12 * 1024
        )
        ref = second["data"][0]["crash_ref"]
        third = _page(
            await _events(session_a, limit=1, cursor=second["next_cursor"]), 12 * 1024
        )
        assert third["data"] == [
            {
                "received_at": "2026-01-02T12:00:00.123456789Z",
                "boot_id": "boot-a",
                "build_id": None,
                "reason": "watchdog",
                "kind": "boot",
                "firmware_version": "1.2",
                "crash_ref": None,
                "truncated": False,
            }
        ]
        assert third["next_cursor"] is None
        assert _page(await _events(session_a, kind="boot"))["data"] == third["data"]
        assert [row["reason"] for row in _page(await _events(session_b))["data"]] == [
            "other park"
        ]
        expect_error(
            await _events(session_b, limit=1, cursor=first["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        expect_error(
            await _events(
                session_a, limit=1, cursor=first["next_cursor"], kind="crash"
            ),
            "INVALID_ARGUMENT",
        )
        expect_error(
            await _events(session_a, to_time="2026-01-09T12:00:00.123456790Z"),
            "INVALID_ARGUMENT",
        )
        details = _page(await _crash(session_a, ref), 8 * 1024)
        assert details["build_id"] == "build-b" and details["reason"] == "panic"
        assert details["truncated"] and len(details["frames"]) == 24
        assert details["frames"][0] == frame | {"pc": "0xffffffffffffffff"}
        assert not {"stack_hex", "registers", "sp"} & details.keys()
        large_details = _page(await _crash(session_a, large_ref), 8 * 1024)
        assert large_details["reason"] == "😺" * 64
        assert large_details["truncated"] and 0 < len(large_details["frames"]) < 20
        for session, value in (
            (session_b, ref),
            (session_other_user, ref),
            (session_a, ref + "x"),
        ):
            expect_error(await _crash(session, value), "NOT_FOUND")
        await execute("TRUNCATE TABLE crashes")
        expect_error(await _crash(session_a, ref), "NOT_FOUND")
        await owner.execute(
            "DELETE FROM public.user_parks WHERE user_id = $1 AND park_id = $2",
            SUBJECT,
            PARK,
        )
        expect_error(
            await _events(session_a, limit=1, cursor=first["next_cursor"]), "FORBIDDEN"
        )
        expect_error(await _crash(session_a, ref), "FORBIDDEN")
        expect_error(await _metrics(session_a, [1]), "FORBIDDEN")
