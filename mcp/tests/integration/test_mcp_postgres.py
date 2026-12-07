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
    wrong_password,
)

from sparkly_mcp.server import create_app


@pytest.mark.anyio
async def test_real_postgres_enforces_scope_revocation_and_budgets(
    postgres, token_fixture
):
    owner, runtime_dsn = postgres
    jwks_url, (a, b, unauthorized) = token_fixture(
        {"park_id": PARK},
        {"park_id": OTHER_PARK},
        {"user_id": OTHER_USER, "park_id": OTHER_PARK},
    )
    app = create_app(
        jwks_url=jwks_url,
        postgres_dsn=runtime_dsn,
        allowed_hosts=("sparkly.test",),
        clickhouse_dsn=UNUSED_CLICKHOUSE_DSN,
        cursor_key=CURSOR_KEY,
    )
    async with (
        app.router.lifespan_context(app),
        mcp_session(app, a) as session_a,
        mcp_session(app, b) as session_b,
        mcp_session(app, unauthorized) as session_unauthorized,
    ):
        tool = "get_park_context"
        result = await session_a.call_tool(tool)
        assert not result.isError
        assert result.structuredContent == {
            "id": str(PARK),
            "name": "Thermometers",
            "description": "Moscow",
            "truncated": False,
        }
        result = await session_b.call_tool(tool)
        assert result.structuredContent == {
            "id": str(OTHER_PARK),
            "name": "Barometers",
            "description": "😺" * 96,
            "truncated": True,
        }
        expect_error(await session_unauthorized.call_tool(tool), "FORBIDDEN")
        expect_error(
            await session_a.call_tool(tool, {"park_id": str(OTHER_PARK)}),
            "INVALID_ARGUMENT",
        )
        await owner.execute(
            "DELETE FROM public.user_parks WHERE user_id = $1 AND park_id = $2",
            SUBJECT,
            PARK,
        )
        expect_error(await session_a.call_tool(tool), "FORBIDDEN")
        assert (await session_b.call_tool(tool)).structuredContent["id"] == str(
            OTHER_PARK
        )
        async with owner.transaction():
            await owner.execute("LOCK TABLE public.parks IN ACCESS EXCLUSIVE MODE")
            expect_error(await session_b.call_tool(tool), "TIMEOUT")
        assert (await session_b.call_tool(tool)).structuredContent[
            "name"
        ] == "Barometers"

        await owner.execute("""
            ALTER TABLE public.parks RENAME TO park_data;
            CREATE VIEW public.parks AS
            SELECT id, name, current_setting('transaction_read_only') AS description
            FROM public.park_data
            """)
        result = await session_b.call_tool(tool)
        assert result.structuredContent["description"] == "on"


@pytest.mark.anyio
async def test_failed_postgres_login_is_a_tool_error(postgres, token_fixture):
    _, runtime_dsn = postgres
    jwks_url, (token,) = token_fixture({})
    app = create_app(
        jwks_url=jwks_url,
        postgres_dsn=wrong_password(runtime_dsn),
        clickhouse_dsn=UNUSED_CLICKHOUSE_DSN,
        cursor_key=CURSOR_KEY,
        allowed_hosts=("sparkly.test",),
    )
    async with app.router.lifespan_context(app), mcp_session(app, token) as session:
        expect_error(await session.call_tool("get_park_context"), "SOURCE_UNAVAILABLE")
