from time import time

import httpx
import pytest
from conftest import CURSOR_KEY, MCP_URL, ORIGIN, UNUSED_CLICKHOUSE_DSN
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from sparkly_mcp.server import MAX_REQUEST_BYTES, create_app


@pytest.fixture
def service(token_fixture):
    now = int(time())
    jwks_url, (valid, expired, access, refresh) = token_fixture(
        {}, {"iat": now - 60, "exp": now - 1}, {"type": "access"}, {"type": "refresh"}
    )
    return (
        create_app(
            jwks_url=jwks_url,
            postgres_dsn="postgresql://unused@127.0.0.1/unused",
            clickhouse_dsn=UNUSED_CLICKHOUSE_DSN,
            cursor_key=CURSOR_KEY,
            allowed_hosts=("sparkly.test",),
            allowed_origins=(ORIGIN,),
        ),
        valid,
        (expired, access, refresh),
    )


@pytest.mark.anyio
async def test_sdk_client_negotiates_stateless_streamable_http(service):
    app, valid, _ = service
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            headers={"Authorization": f"Bearer {valid}", "Origin": ORIGIN},
        ) as client,
        streamable_http_client(MCP_URL, http_client=client) as (
            read,
            write,
            session_id,
        ),
        ClientSession(read, write) as session,
    ):
        initialized = await session.initialize()
        assert initialized.serverInfo.name == "Sparkly"
        assert session_id() is None
        tools = {tool.name: tool for tool in (await session.list_tools()).tools}
        tool = tools["get_park_context"]
        assert tool.inputSchema["properties"] == {}
        assert tool.inputSchema["additionalProperties"] is False
        assert tool.annotations.readOnlyHint is True
        invalid = await session.call_tool(tool.name, {"park_id": "untrusted"})
        assert invalid.isError
        assert invalid.content[0].text.startswith("INVALID_ARGUMENT (request_id=")
        logs = tools["search_logs"]
        assert logs.inputSchema["additionalProperties"] is False
        assert "park_id" not in logs.inputSchema["properties"]
        assert logs.annotations.readOnlyHint is True
        for name in (
            "get_device_context",
            "list_issues",
            "get_issue",
            "list_firmware_versions",
            "query_device_metrics",
            "list_device_events",
            "get_crash",
        ):
            assert tools[name].annotations.readOnlyHint is True
            assert tools[name].inputSchema["additionalProperties"] is False
            assert "park_id" not in tools[name].inputSchema["properties"]
        invalid = await session.call_tool("search_logs", {"park_id": "untrusted"})
        assert invalid.isError
        assert invalid.content[0].text.startswith("INVALID_ARGUMENT (request_id=")
        invalid = await session.call_tool(
            "search_logs",
            {
                "device_id": "not-a-uuid",
                "from_time": "2026-01-02T12:00:00Z",
                "to_time": "2026-01-02T13:00:00Z",
            },
        )
        assert invalid.isError
        assert invalid.content[0].text.startswith("INVALID_ARGUMENT (request_id=")


@pytest.mark.anyio
async def test_http_accepts_only_one_unexpired_bearer_token(service):
    app, valid, rejected = service
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN
        ) as client,
    ):
        for headers in (
            {},
            {"X-Park-Id": "spoof", "Cookie": f"access_token={valid}"},
            *({"Authorization": f"Bearer {token}"} for token in rejected),
            {"Authorization": f"Bearer {'Z' * 43}"},
            [
                ("Authorization", f"Bearer {valid}"),
                ("Authorization", f"Bearer {valid}"),
            ],
        ):
            response = await client.post("/mcp", headers=headers)
            assert response.status_code == 401
            assert response.headers["WWW-Authenticate"] == "Bearer"
        assert (
            await client.get("/.well-known/oauth-protected-resource/mcp")
        ).status_code == 404


@pytest.mark.anyio
async def test_transport_enforces_origin_host_and_request_size(service):
    app, valid, _ = service
    headers = {
        "Authorization": f"Bearer {valid}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN
        ) as client,
    ):
        response = await client.post(
            "/mcp", headers=headers | {"Origin": "https://wrong.test"}
        )
        assert response.status_code == 403
        response = await client.post("/mcp", headers=headers | {"Host": "wrong.test"})
        assert response.status_code == 421
        response = await client.post(
            "/mcp", headers=headers, content=b" " * (MAX_REQUEST_BYTES + 1)
        )
        assert response.status_code == 413
