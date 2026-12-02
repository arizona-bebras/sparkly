import ssl
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Annotated, Any
from uuid import UUID

import asyncpg
import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult, Tool, ToolAnnotations
from pydantic import StrictBool, ValidationError
from starlette.applications import Starlette
from starlette.requests import HTTPConnection
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from sparkly_mcp.auth import (
    JWTVerifier,
    ParkIdentity,
    SigningKeysUnavailable,
    parse_jwks_url,
)
from sparkly_mcp.clickhouse import CONCURRENCY, ClickHouse, ClickHouseConfig
from sparkly_mcp.cursor import CursorCodec, SignedCursor
from sparkly_mcp.events import (
    CrashDetail,
    EventKind,
    EventLimit,
    EventPage,
    read_crash,
    read_events,
)
from sparkly_mcp.logs import (
    LogLevels,
    LogLimit,
    LogPage,
    LogQuery,
    LogSearch,
    read_logs,
)
from sparkly_mcp.metadata import (
    DeviceContext,
    FirmwarePage,
    IssueDetail,
    IssuePage,
    IssueSeverity,
    MetadataLimit,
    MetadataSearch,
    device_result,
    firmware_item,
    issue_item,
    issue_result,
)
from sparkly_mcp.metrics import MetricIDs, MetricResult, MetricStep, read_metrics
from sparkly_mcp.pagination import page_result
from sparkly_mcp.park import ParkContext, park_result
from sparkly_mcp.postgres import Postgres
from sparkly_mcp.results import ReadError, tool_error
from sparkly_mcp.telemetry import UTCText

MAX_REQUEST_BYTES = 16 * 1024
_identity: ContextVar[ParkIdentity] = ContextVar("mcp_identity")
_READ_ONLY = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)


class RequestGuard:
    def __init__(self, app: ASGIApp, allowed_origins: tuple[str, ...]) -> None:
        self._app = app
        self._allowed_origins = frozenset(allowed_origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != "/mcp":
            await self._app(scope, receive, send)
            return
        connection = HTTPConnection(scope)
        headers = connection.headers
        origins = headers.getlist("origin")
        if origins and (len(origins) != 1 or origins[0] not in self._allowed_origins):
            await Response("Forbidden Origin", status_code=403)(scope, receive, send)
            return
        identity = None
        authorization = headers.getlist("authorization")
        if len(authorization) == 1:
            scheme, _, value = authorization[0].partition(" ")
            if scheme.lower() == "bearer":
                try:
                    identity = await connection.app.state.jwt_verifier.verify(value)
                except SigningKeysUnavailable:
                    await Response(status_code=503)(scope, receive, send)
                    return
        if identity is None:
            await Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})(
                scope, receive, send
            )
            return
        context = _identity.set(identity)
        try:
            await self._app(scope, receive, send)
        finally:
            _identity.reset(context)


class SparklyMCP(FastMCP):
    async def list_tools(self) -> list[Tool]:
        tools = await super().list_tools()
        for tool in tools:
            tool.inputSchema["additionalProperties"] = False
        return tools

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        tool = self._tool_manager.get_tool(name)
        if tool is None:
            return await super().call_tool(name, arguments)
        # SDK 1.x ignores fields that are not in the tool's signature.
        if any(key not in tool.parameters["properties"] for key in arguments):
            return tool_error("INVALID_ARGUMENT")
        try:
            return await super().call_tool(name, arguments)
        except ToolError as exc:
            if isinstance(exc.__cause__, ValidationError):
                return tool_error("INVALID_ARGUMENT")
            if isinstance(exc.__cause__, ReadError):
                return tool_error(str(exc.__cause__))
            return tool_error("INTERNAL")


def create_app(
    *,
    jwks_url: str,
    postgres_dsn: str,
    clickhouse_dsn: str,
    cursor_key: str,
    allowed_hosts: tuple[str, ...],
    allowed_origins: tuple[str, ...] = (),
) -> Starlette:
    if not allowed_hosts or any("*" in host or not host for host in allowed_hosts):
        raise ValueError("Configure explicit allowed hosts")

    if not postgres_dsn.startswith(("postgresql://", "postgres://")):
        raise ValueError("MCP_POSTGRES_DSN must be a PostgreSQL connection URI")
    signing_keys_url = parse_jwks_url(jwks_url)
    clickhouse_config = ClickHouseConfig.from_dsn(clickhouse_dsn)
    cursors = CursorCodec(cursor_key)

    mcp = SparklyMCP(
        "Sparkly",
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        max_request_body_size=MAX_REQUEST_BYTES,
        transport_security=TransportSecuritySettings(
            allowed_hosts=list(allowed_hosts),
            allowed_origins=list(allowed_origins),
        ),
    )

    @mcp.tool(annotations=_READ_ONLY)
    async def get_park_context() -> Annotated[CallToolResult, ParkContext]:
        """Read the ID, name and description of the park authorized by the token."""
        scope = _identity.get()
        park = await app.state.postgres.read_park(scope.user_id, scope.park_id)
        return park_result(park)

    @mcp.tool(annotations=_READ_ONLY)
    async def get_device_context(
        device_id: UUID,
    ) -> Annotated[CallToolResult, DeviceContext]:
        """Read a device, its recorded build and up to 20 groups in the authorized park."""
        scope = _identity.get()
        row = await app.state.postgres.read_device(
            scope.user_id, scope.park_id, device_id
        )
        return device_result(row)

    @mcp.tool(annotations=_READ_ONLY)
    async def list_issues(
        from_time: UTCText,
        to_time: UTCText,
        severity: IssueSeverity | None = None,
        is_resolved: StrictBool | None = None,
        limit: MetadataLimit = 20,
        cursor: SignedCursor | None = None,
    ) -> Annotated[CallToolResult, IssuePage]:
        """List issues newest first by last_at in a half-open UTC window of up to 30 days.

        Keep the filters and limit when passing next_cursor to continue.
        """
        scope = _identity.get()
        search = MetadataSearch.from_input(
            cursors,
            "list_issues:v1",
            scope.user_id,
            scope.park_id,
            from_time,
            to_time,
            limit,
            cursor,
            severity,
            is_resolved,
        )
        rows = await app.state.postgres.list_issues(
            scope.user_id, scope.park_id, search, severity, is_resolved
        )
        return page_result(
            rows,
            issue_item,
            limit=limit,
            max_bytes=12 * 1024,
            codec=cursors,
            binding=search.binding,
        )

    @mcp.tool(annotations=_READ_ONLY)
    async def get_issue(issue_id: UUID) -> Annotated[CallToolResult, IssueDetail]:
        """Read an issue and its bounded description in the authorized park."""
        scope = _identity.get()
        row = await app.state.postgres.read_issue(
            scope.user_id, scope.park_id, issue_id
        )
        return issue_result(row)

    @mcp.tool(annotations=_READ_ONLY)
    async def list_firmware_versions(
        from_time: UTCText,
        to_time: UTCText,
        limit: MetadataLimit = 20,
        cursor: SignedCursor | None = None,
    ) -> Annotated[CallToolResult, FirmwarePage]:
        """List builds with their releases by created_at in a UTC window of up to 30 days.

        This is a build catalog, not rollout history. Keep the window and limit
        when passing next_cursor to continue.
        """
        scope = _identity.get()
        search = MetadataSearch.from_input(
            cursors,
            "list_firmware_versions:v1",
            scope.user_id,
            scope.park_id,
            from_time,
            to_time,
            limit,
            cursor,
        )
        rows = await app.state.postgres.list_firmware_versions(
            scope.user_id, scope.park_id, search
        )
        return page_result(
            rows,
            firmware_item,
            limit=limit,
            max_bytes=8 * 1024,
            codec=cursors,
            binding=search.binding,
        )

    @mcp.tool(annotations=_READ_ONLY)
    async def search_logs(
        device_id: UUID,
        from_time: UTCText,
        to_time: UTCText,
        levels: LogLevels | None = None,
        query: LogQuery = "",
        limit: LogLimit = 25,
        cursor: SignedCursor | None = None,
    ) -> Annotated[CallToolResult, LogPage]:
        """Search a device's logs in [from_time, to_time) (UTC, at most 2h), newest first.

        query is a literal, case-sensitive substring. Keep all filters and limit
        unchanged when passing next_cursor to continue.
        """
        scope = _identity.get()
        search = LogSearch.from_input(
            device_id, from_time, to_time, levels, query, limit
        )
        binding = search.binding(scope.user_id, scope.park_id)
        position = cursors.decode(binding, cursor) if cursor is not None else None
        await app.state.postgres.require_membership(scope.user_id, scope.park_id)
        return await read_logs(
            app.state.clickhouse, search, scope.park_id, cursors, binding, position
        )

    @mcp.tool(annotations=_READ_ONLY)
    async def query_device_metrics(
        device_id: UUID,
        metric_ids: MetricIDs,
        from_time: UTCText,
        to_time: UTCText,
        step_minutes: MetricStep,
    ) -> Annotated[CallToolResult, MetricResult]:
        """Aggregate 1–3 device metrics in a UTC window of at most 24 hours.

        Buckets are aligned to UTC; at most 120 buckets per series. Each row uses
        a zero-based offset from bucket_origin in steps of step_minutes.
        Counter totals and metric IDs are decimal strings to preserve precision.
        """
        scope = _identity.get()
        await app.state.postgres.require_membership(scope.user_id, scope.park_id)
        return await read_metrics(
            app.state.clickhouse,
            scope.park_id,
            device_id,
            metric_ids,
            from_time,
            to_time,
            step_minutes,
        )

    @mcp.tool(annotations=_READ_ONLY)
    async def list_device_events(
        device_id: UUID,
        from_time: UTCText,
        to_time: UTCText,
        kind: EventKind | None = None,
        limit: EventLimit = 20,
        cursor: SignedCursor | None = None,
    ) -> Annotated[CallToolResult, EventPage]:
        """List a device's boots and crashes newest first in a UTC window of up to 7 days.

        Keep the filters and limit when passing next_cursor to continue.
        Pass a crash event's crash_ref to get_crash to read its frames.
        """
        scope = _identity.get()
        await app.state.postgres.require_membership(scope.user_id, scope.park_id)
        return await read_events(
            app.state.clickhouse,
            cursors,
            scope.user_id,
            scope.park_id,
            device_id,
            from_time,
            to_time,
            kind,
            limit,
            cursor,
        )

    @mcp.tool(annotations=_READ_ONLY)
    async def get_crash(
        crash_ref: SignedCursor,
    ) -> Annotated[CallToolResult, CrashDetail]:
        """Read a crash's reason, build and bounded frames from a recent crash_ref."""
        scope = _identity.get()
        await app.state.postgres.require_membership(scope.user_id, scope.park_id)
        return await read_crash(
            app.state.clickhouse, cursors, scope.user_id, scope.park_id, crash_ref
        )

    # The SDK also validates Origin on the inner transport. This guard rejects
    # forbidden origins even before authentication and rejects duplicates.
    app = mcp.streamable_http_app()
    sdk_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(app: Starlette):
        tls = ssl.create_default_context()
        async with (
            asyncpg.create_pool(
                postgres_dsn,
                min_size=0,
                max_size=4,
                server_settings={
                    "application_name": "sparkly-mcp",
                    "default_transaction_read_only": "on",
                    "statement_timeout": "650ms",
                },
            ) as pool,
            httpx.AsyncClient(
                verify=tls,
                trust_env=False,
                timeout=None,
                headers={"Accept-Encoding": "identity"},
                limits=httpx.Limits(max_connections=CONCURRENCY),
            ) as http_client,
            httpx.AsyncClient(
                verify=tls,
                trust_env=False,
                headers={"Accept-Encoding": "identity"},
                limits=httpx.Limits(max_connections=1),
            ) as jwks_client,
            sdk_lifespan(app),
        ):
            app.state.postgres = Postgres(pool)
            app.state.clickhouse = ClickHouse(clickhouse_config, http_client)
            app.state.jwt_verifier = JWTVerifier(jwks_client, signing_keys_url)
            yield

    app.router.lifespan_context = lifespan
    app.add_middleware(RequestGuard, allowed_origins=allowed_origins)
    return app
