import asyncio
import json
from dataclasses import dataclass, field

import httpx

from sparkly_mcp.results import ReadError

MAX_RESPONSE_BYTES = 384 * 1024
CONCURRENCY = 4
_LIMIT_CODES = {158, 191, 202, 241, 307, 396}
_UNAVAILABLE_CODES = {60, 81, 192, 497, 516}
_QUERY_SETTINGS = {
    "wait_end_of_query": "1",
    "max_execution_time": "2",
    "timeout_before_checking_execution_speed": "0",
    "max_rows_to_read": "1000000",
    "max_bytes_to_read": "67108864",
    "max_memory_usage": "134217728",
    "max_result_rows": "51",
    "max_result_bytes": "1048576",
    "max_threads": "2",
    "max_concurrent_queries_for_user": "4",
    "read_overflow_mode": "throw",
    "result_overflow_mode": "throw",
    "timeout_overflow_mode": "throw",
}


@dataclass(frozen=True, slots=True)
class ClickHouseConfig:
    endpoint: httpx.URL
    database: str
    auth: httpx.BasicAuth = field(repr=False)

    @classmethod
    def from_dsn(cls, value: str) -> ClickHouseConfig:
        try:
            url = httpx.URL(value)
        except httpx.InvalidURL:
            raise ValueError("Invalid MCP_CLICKHOUSE_DSN") from None
        database = url.path.removeprefix("/")
        if (
            url.scheme not in {"http", "https"}
            or not url.host
            or not url.username
            or not url.password
            or not database
            or "/" in database
            or url.query
            or url.fragment
        ):
            raise ValueError(
                "MCP_CLICKHOUSE_DSN must be an HTTP(S) URI with credentials and a database"
            )
        return cls(
            url.copy_with(username=None, password=None, path="/"),
            database,
            httpx.BasicAuth(url.username, url.password),
        )


class ClickHouse:
    def __init__(self, config: ClickHouseConfig, client: httpx.AsyncClient) -> None:
        self._config = config
        self._client = client
        self._slots = asyncio.Semaphore(CONCURRENCY)

    async def select(self, sql: str, parameters: dict[str, str]) -> list[list]:
        fields = {f"param_{key}": (None, value) for key, value in parameters.items()}
        fields["query"] = (None, sql)
        config = self._config
        try:
            async with (
                asyncio.timeout(3),
                self._slots,
                self._client.stream(
                    "POST",
                    config.endpoint,
                    params={"database": config.database, **_QUERY_SETTINGS},
                    auth=config.auth,
                    files=fields,
                ) as response,
            ):
                _check_response(response)
                data = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=16_384):
                    if len(data) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise ReadError("QUERY_LIMIT_EXCEEDED")
                    data.extend(chunk)
                return json.loads(data)["data"]
        except TimeoutError, httpx.TimeoutException:
            raise ReadError("TIMEOUT") from None
        except httpx.RequestError:
            raise ReadError("SOURCE_UNAVAILABLE") from None


def _check_response(response: httpx.Response) -> None:
    code = response.headers.get("X-ClickHouse-Exception-Code", "")
    error = int(code) if code.isascii() and code.isdecimal() and len(code) < 6 else 0
    if not error and response.is_success:
        return
    if error in {159, 160} or response.status_code in {408, 504}:
        raise ReadError("TIMEOUT")
    if error in _LIMIT_CODES or response.status_code in {413, 429}:
        raise ReadError("QUERY_LIMIT_EXCEEDED")
    if error in _UNAVAILABLE_CODES or not error:
        raise ReadError("SOURCE_UNAVAILABLE")
    raise ReadError("INTERNAL")
