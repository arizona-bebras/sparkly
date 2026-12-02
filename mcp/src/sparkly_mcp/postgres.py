import asyncio
from collections.abc import Awaitable, Callable
from uuid import UUID

import asyncpg

from sparkly_mcp.metadata import IssueSeverity, MetadataSearch
from sparkly_mcp.park import ParkContext
from sparkly_mcp.results import ReadError

_PARK_QUERY = """
SELECT p.id, left(p.name, 128) AS name,
       left(coalesce(p.description, ''), 384) AS description,
       char_length(p.name) > 128 OR coalesce(char_length(p.description), 0) > 384
           AS truncated
FROM public.parks AS p
WHERE p.id = $2 AND EXISTS (
    SELECT 1 FROM public.user_parks AS membership
    WHERE membership.user_id = $1 AND membership.park_id = p.id
)
"""

_MEMBERSHIP_QUERY = """
SELECT 1 FROM public.user_parks WHERE user_id = $1 AND park_id = $2
"""

_RELEASE_JOIN = """
LEFT JOIN public.releases AS r ON r.id = b.release_id AND r.park_id = b.park_id
"""
_BUILD_COLUMNS = """
b.created_at, left(b.commit, 97) AS commit,
r.id AS release_id, left(r.name, 129) AS release_name, left(r.version, 97) AS version
"""
_ISSUE_COLUMNS = """
i.id, left(i.title, 257) AS title, i.severity::text AS severity,
i.is_resolved, i.first_at, i.last_at, i.resolved_at
"""

_DEVICE_QUERY = f"""
SELECT d.id, left(d.name, 129) AS name, d.joined_at, b.id AS build_id, {_BUILD_COLUMNS},
       ARRAY(
           SELECT ARRAY[g.id::text, left(g.name, 97)]
           FROM public.group_devices AS gd
           JOIN public.groups AS g ON g.id = gd.group_id AND g.park_id = d.park_id
           WHERE gd.device_id = d.id
           ORDER BY g.id
           LIMIT 21
       ) AS groups
FROM public.devices AS d
LEFT JOIN public.builds AS b ON b.id = d.build_id AND b.park_id = d.park_id
{_RELEASE_JOIN}
WHERE d.park_id = membership.park_id AND d.id = $3
"""

_ISSUE_QUERY = f"""
SELECT {_ISSUE_COLUMNS}, left(coalesce(i.description, ''), 2049) AS description
FROM public.issues AS i
WHERE i.park_id = membership.park_id AND i.id = $3
"""

_ISSUE_LIST_QUERY = f"""
SELECT {_ISSUE_COLUMNS}
FROM public.issues AS i
WHERE i.park_id = membership.park_id AND i.last_at >= $3 AND i.last_at < $4
    AND ($5::timestamptz IS NULL OR (i.last_at, i.id) < ($5, $6::uuid))
    AND ($8::public.issue_severity IS NULL OR i.severity = $8)
    AND ($9::boolean IS NULL OR i.is_resolved = $9)
ORDER BY i.last_at DESC, i.id DESC
LIMIT $7
"""

_FIRMWARE_LIST_QUERY = f"""
SELECT b.id, {_BUILD_COLUMNS}
FROM public.builds AS b
{_RELEASE_JOIN}
WHERE b.park_id = membership.park_id AND b.created_at >= $3 AND b.created_at < $4
    AND ($5::timestamptz IS NULL OR (b.created_at, b.id) < ($5, $6::uuid))
ORDER BY b.created_at DESC, b.id DESC
LIMIT $7
"""


def _park_query(query: str, order: str = "") -> str:
    return f"""
    SELECT item.*
    FROM public.user_parks AS membership
    LEFT JOIN LATERAL ({query}) AS item ON true
    WHERE membership.user_id = $1 AND membership.park_id = $2
    {order}
    """


_SCOPED_DEVICE = _park_query(_DEVICE_QUERY)
_SCOPED_ISSUE = _park_query(_ISSUE_QUERY)
_SCOPED_ISSUES = _park_query(
    _ISSUE_LIST_QUERY, "ORDER BY item.last_at DESC, item.id DESC"
)
_SCOPED_FIRMWARE = _park_query(
    _FIRMWARE_LIST_QUERY, "ORDER BY item.created_at DESC, item.id DESC"
)


class Postgres:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def read_park(self, user_id: UUID, park_id: UUID) -> ParkContext:
        row = await self._read(self._pool.fetchrow, _PARK_QUERY, user_id, park_id)
        if row is None:
            raise ReadError("FORBIDDEN")
        return ParkContext(
            id=str(row["id"]),
            name=row["name"],
            description=row["description"],
            truncated=row["truncated"],
        )

    async def read_device(
        self, user_id: UUID, park_id: UUID, device_id: UUID
    ) -> asyncpg.Record:
        return await self._read_item(_SCOPED_DEVICE, user_id, park_id, device_id)

    async def read_issue(
        self, user_id: UUID, park_id: UUID, issue_id: UUID
    ) -> asyncpg.Record:
        return await self._read_item(_SCOPED_ISSUE, user_id, park_id, issue_id)

    async def list_issues(
        self,
        user_id: UUID,
        park_id: UUID,
        search: MetadataSearch,
        severity: IssueSeverity | None,
        is_resolved: bool | None,
    ) -> list[asyncpg.Record]:
        return await self._read_page(
            _SCOPED_ISSUES, user_id, park_id, search, severity, is_resolved
        )

    async def list_firmware_versions(
        self, user_id: UUID, park_id: UUID, search: MetadataSearch
    ) -> list[asyncpg.Record]:
        return await self._read_page(_SCOPED_FIRMWARE, user_id, park_id, search)

    async def require_membership(self, user_id: UUID, park_id: UUID) -> None:
        if (
            await self._read(self._pool.fetchrow, _MEMBERSHIP_QUERY, user_id, park_id)
            is None
        ):
            raise ReadError("FORBIDDEN")

    async def _read_item(
        self, sql: str, user_id: UUID, park_id: UUID, id_: UUID
    ) -> asyncpg.Record:
        row = await self._read(self._pool.fetchrow, sql, user_id, park_id, id_)
        if row is None:
            raise ReadError("FORBIDDEN")
        if row["id"] is None:
            raise ReadError("NOT_FOUND")
        return row

    async def _read_page(
        self,
        sql: str,
        user_id: UUID,
        park_id: UUID,
        search: MetadataSearch,
        *filters: IssueSeverity | bool | None,
    ) -> list[asyncpg.Record]:
        rows = await self._read(
            self._pool.fetch,
            sql,
            user_id,
            park_id,
            search.start,
            search.end,
            search.before_time,
            search.before_id,
            search.limit + 1,
            *filters,
        )
        if not rows:
            raise ReadError("FORBIDDEN")
        return rows if rows[0]["id"] is not None else []

    async def _read[T](self, fetch: Callable[..., Awaitable[T]], sql: str, *args) -> T:
        try:
            async with asyncio.timeout(0.75):
                return await fetch(sql, *args)
        except TimeoutError, asyncpg.QueryCanceledError:
            raise ReadError("TIMEOUT") from None
        except (
            OSError,
            asyncpg.PostgresConnectionError,
            asyncpg.InvalidAuthorizationSpecificationError,
            asyncpg.CannotConnectNowError,
            asyncpg.TooManyConnectionsError,
        ):
            raise ReadError("SOURCE_UNAVAILABLE") from None
