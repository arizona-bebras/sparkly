from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from conftest import (
    CURSOR_KEY,
    OTHER_PARK,
    OTHER_USER,
    PARK,
    SUBJECT,
    UNUSED_CLICKHOUSE_DSN,
    expect_error,
    mcp_session,
)

from sparkly_mcp.results import result_wire_bytes
from sparkly_mcp.server import create_app

_AT = datetime(2026, 1, 2, tzinfo=UTC)
_WINDOW = {"from_time": "2026-01-02T00:00:00Z", "to_time": "2026-01-03T00:00:00Z"}
_DEVICE, _FOREIGN_DEVICE, _DANGLING_DEVICE = (UUID(int=n) for n in range(10, 13))
_RELEASE, _FOREIGN_RELEASE = (UUID(int=n) for n in range(20, 22))
_BUILD, _OTHER_BUILD, _FOREIGN_BUILD = (UUID(int=n) for n in range(30, 33))
_ISSUE, _NEWER_ID, _RESOLVED, _FOREIGN_ISSUE, _END_ISSUE = (
    UUID(int=n) for n in range(40, 45)
)
_MISSING = str(UUID(int=999))


@pytest.fixture
async def metadata_service(postgres, token_fixture):
    owner, dsn = postgres
    jwks_url, bearers = token_fixture(
        {}, {"park_id": OTHER_PARK}, {"user_id": OTHER_USER}
    )
    app = create_app(
        jwks_url=jwks_url,
        postgres_dsn=dsn,
        clickhouse_dsn=UNUSED_CLICKHOUSE_DSN,
        allowed_hosts=("sparkly.test",),
        cursor_key=CURSOR_KEY,
    )
    async with app.router.lifespan_context(app):
        yield app, bearers, owner


async def _firmware(owner):
    await owner.executemany(
        "INSERT INTO releases VALUES ($1, $2, $3, $4, $5)",
        [
            (_RELEASE, PARK, "Stable", "1.2.3", _AT),
            (_FOREIGN_RELEASE, OTHER_PARK, "Private", "9.9.9", _AT),
        ],
    )
    await owner.executemany(
        "INSERT INTO builds VALUES ($1, $2, $3, $4, 'secret-elf-key', $5)",
        [
            (_BUILD, PARK, _RELEASE, "abc123", _AT),
            (_OTHER_BUILD, PARK, _FOREIGN_RELEASE, "def456", _AT),
            (_FOREIGN_BUILD, OTHER_PARK, _FOREIGN_RELEASE, "foreign", _AT),
        ],
    )


@pytest.mark.anyio
async def test_device_joins_stay_in_park_and_bound_groups(metadata_service):
    app, (bearer, _, _), owner = metadata_service
    await _firmware(owner)
    await owner.executemany(
        "INSERT INTO devices VALUES ($1, $2, $3, 'secret-token', $4, $5)",
        [
            (_DEVICE, PARK, "Sensor", _BUILD, _AT),
            (_FOREIGN_DEVICE, OTHER_PARK, "Private device", _FOREIGN_BUILD, _AT),
            (_DANGLING_DEVICE, PARK, "Device", _FOREIGN_BUILD, _AT),
        ],
    )
    groups = [UUID(int=n) for n in range(200, 221)]
    foreign_group = UUID(int=199)
    await owner.executemany(
        "INSERT INTO groups (id, park_id, name) VALUES ($1, $2, $3)",
        [(foreign_group, OTHER_PARK, "Private group")]
        + [(id_, PARK, "Zone") for id_ in groups],
    )
    await owner.executemany(
        "INSERT INTO group_devices VALUES ($1, $2)",
        [(id_, _DEVICE) for id_ in [foreign_group, *groups]],
    )
    async with mcp_session(app, bearer) as session:
        result = await session.call_tool(
            "get_device_context", {"device_id": str(_DEVICE)}
        )
        data = result.structuredContent
        assert data["id"] == str(_DEVICE)
        assert data["name"] == "Sensor"
        assert data["build"] == {
            "id": str(_BUILD),
            "commit": "abc123",
            "created_at": _WINDOW["from_time"],
            "release": {"id": str(_RELEASE), "name": "Stable", "version": "1.2.3"},
            "truncated": False,
        }
        assert data["groups"] == [
            {"id": str(id_), "name": "Zone"} for id_ in groups[:20]
        ]
        assert data["truncated"] and result_wire_bytes(result) <= 4096
        assert "secret-token" not in result.content[0].text
        assert "secret-elf-key" not in result.content[0].text
        for id_ in (str(_FOREIGN_DEVICE), _MISSING):
            expect_error(
                await session.call_tool("get_device_context", {"device_id": id_}),
                "NOT_FOUND",
            )
        result = await session.call_tool(
            "get_device_context", {"device_id": str(_DANGLING_DEVICE)}
        )
        assert result.structuredContent["build"] is None


@pytest.mark.anyio
async def test_issues_filter_and_seek_by_timestamp_then_id(metadata_service):
    app, (bearer, other_park, other_user), owner = metadata_service
    description = '😺"\n' * 900
    await owner.executemany(
        "INSERT INTO issues VALUES ($1, $2, 'Sensor offline', $3, $4, $5, $6, $7, $8)",
        [
            (_ISSUE, PARK, description, "high", False, _AT, _AT, None),
            (_NEWER_ID, PARK, "", "high", False, _AT, _AT, None),
            (_RESOLVED, PARK, "", "low", True, _AT, _AT, _AT),
            (_FOREIGN_ISSUE, OTHER_PARK, "Private", "high", False, _AT, _AT, None),
            (_END_ISSUE, PARK, "", "high", False, _AT, _AT + timedelta(days=1), None),
        ],
    )
    tool = "list_issues"
    args = _WINDOW | {"severity": "high", "is_resolved": False, "limit": 1}
    async with (
        mcp_session(app, bearer) as session,
        mcp_session(app, other_park) as other_park_session,
        mcp_session(app, other_user) as other_user_session,
    ):
        first = (await session.call_tool(tool, args)).structuredContent
        assert [row["id"] for row in first["data"]] == [str(_NEWER_ID)]
        next_args = args | {"cursor": first["next_cursor"]}
        second = (await session.call_tool(tool, next_args)).structuredContent
        assert [row["id"] for row in second["data"]] == [str(_ISSUE)]
        assert second["next_cursor"] is None
        for client, options in (
            (other_park_session, next_args),
            (other_user_session, next_args),
            (session, next_args | {"severity": "low"}),
            (session, next_args | {"is_resolved": True}),
            (session, next_args | {"limit": 2}),
            (session, args | {"is_resolved": "false"}),
            (session, args | {"severity": "unknown"}),
            (session, args | {"limit": 31}),
            (session, args | {"from_time": args["to_time"]}),
            (session, args | {"to_time": "2026-02-02T00:00:00Z"}),
        ):
            expect_error(await client.call_tool(tool, options), "INVALID_ARGUMENT")
        resolved = await session.call_tool(tool, _WINDOW | {"is_resolved": True})
        assert [row["id"] for row in resolved.structuredContent["data"]] == [
            str(_RESOLVED)
        ]
        empty = await session.call_tool(
            tool, args | {"from_time": "2026-01-02T00:00:00.000000001Z"}
        )
        assert empty.structuredContent == {
            "data": [],
            "next_cursor": None,
            "truncated": False,
        }
        result = await session.call_tool("get_issue", {"issue_id": str(_ISSUE)})
        detail = result.structuredContent
        assert detail["id"] == str(_ISSUE) and detail["severity"] == "high"
        assert detail["resolved_at"] is None and detail["truncated"]
        assert detail["description"] and description.startswith(detail["description"])
        assert result_wire_bytes(result) <= 4096
        for id_ in (str(_FOREIGN_ISSUE), _MISSING):
            expect_error(
                await session.call_tool("get_issue", {"issue_id": id_}), "NOT_FOUND"
            )
        await owner.execute(
            "DELETE FROM user_parks WHERE user_id = $1 AND park_id = $2", SUBJECT, PARK
        )
        expect_error(await session.call_tool(tool, next_args), "FORBIDDEN")
        expect_error(
            await session.call_tool("get_issue", {"issue_id": str(_ISSUE)}), "FORBIDDEN"
        )


@pytest.mark.anyio
async def test_firmware_versions_obey_scope_and_cursor_budget(metadata_service):
    app, (bearer, _, _), owner = metadata_service
    await _firmware(owner)
    extra = [UUID(int=n) for n in range(100, 130)]
    await owner.executemany(
        "INSERT INTO builds (id, park_id, commit, created_at) VALUES ($1, $2, $3, $4)",
        [(id_, PARK, '"' * 96, _AT) for id_ in extra],
    )
    tool = "list_firmware_versions"
    args = _WINDOW | {"limit": 30}
    async with mcp_session(app, bearer) as session:
        first = await session.call_tool(tool, args)
        page = first.structuredContent
        assert page["truncated"] and page["next_cursor"]
        builds = page["data"]
        assert result_wire_bytes(first) <= 8192
        expect_error(
            await session.call_tool(
                "list_issues", args | {"cursor": page["next_cursor"]}
            ),
            "INVALID_ARGUMENT",
        )
        while page["next_cursor"]:
            result = await session.call_tool(
                tool, args | {"cursor": page["next_cursor"]}
            )
            assert result_wire_bytes(result) <= 8192
            page = result.structuredContent
            builds.extend(page["data"])
        assert [row["id"] for row in builds] == [
            str(id_) for id_ in [*reversed(extra), _OTHER_BUILD, _BUILD]
        ]
        assert builds[-2]["release"] is None
        assert builds[-1]["release"]["id"] == str(_RELEASE)
