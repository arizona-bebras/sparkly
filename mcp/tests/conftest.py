import asyncio
import json
import os
import secrets
from contextlib import asynccontextmanager
from time import time
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import asyncpg
import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ORIGIN = "https://sparkly.test"
MCP_URL = f"{ORIGIN}/mcp"
PARK = UUID(int=1)
SUBJECT = UUID(int=2)
OTHER_PARK = UUID(int=3)
OTHER_USER = UUID(int=4)
CURSOR_KEY = "11" * 32
UNUSED_CLICKHOUSE_DSN = "http://unused:unused@127.0.0.1:8123/unused"


@pytest.fixture
def anyio_backend():
    return "asyncio"


class JWTSigner:
    def __init__(self, kid="backend-key"):
        self._private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.kid = kid
        self.jwk = jwt.algorithms.RSAAlgorithm.to_jwk(
            self._private.public_key(), as_dict=True
        ) | {"kid": kid, "alg": "RS256", "use": "sig"}

    def sign(self, user_id=SUBJECT, park_id=PARK, **overrides):
        now = int(time())
        claims = {
            "iss": "sparkly-backend",
            "aud": "sparkly-mcp",
            "sub": str(user_id),
            "park_id": str(park_id),
            "type": "mcp",
            "iat": now,
            "exp": now + 30 * 60,
        } | overrides
        return jwt.encode(claims, self._private, "RS256", headers={"kid": self.kid})


@pytest.fixture(scope="session")
def jwt_signer():
    return JWTSigner()


@pytest.fixture
async def token_fixture(anyio_backend, jwt_signer):
    body = json.dumps({"keys": [jwt_signer.jwk]}).encode()
    status = (
        f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    ).encode()

    async def serve(reader, writer):
        try:
            await reader.readuntil(b"\r\n\r\n")
            writer.write(status + body)
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    async with await asyncio.start_server(serve, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]

        def issue(*overrides):
            return (
                f"http://127.0.0.1:{port}/.well-known/jwks.json",
                tuple(jwt_signer.sign(**fields) for fields in overrides),
            )

        yield issue


def _postgres_url(address, database, netloc):
    return address._replace(netloc=netloc, path=f"/{database}").geturl()


def wrong_password(dsn):
    address = urlsplit(dsn)
    host = address.netloc.rsplit("@", 1)[-1]
    return address._replace(netloc=f"{address.username}:wrong-password@{host}").geturl()


@pytest.fixture
async def postgres(anyio_backend):
    dsn = os.getenv("MCP_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip(
            "Set MCP_TEST_POSTGRES_DSN to run real PostgreSQL integration tests"
        )
    address = urlsplit(dsn)
    name = f"mcp_{uuid4().hex}"
    application_role = f"{name}_app"
    password = secrets.token_hex(16)
    host = address.netloc.rsplit("@", 1)[-1]
    application_dsn = _postgres_url(
        address, name, f"{application_role}:{password}@{host}"
    )
    bootstrap = await asyncpg.connect(dsn)
    try:
        await bootstrap.execute(
            f"CREATE ROLE {application_role} LOGIN PASSWORD '{password}'"
        )
        try:
            await bootstrap.execute(f"CREATE DATABASE {name} OWNER {application_role}")
            database = await asyncpg.connect(application_dsn)
            try:
                await database.execute("""
                    CREATE TABLE public.users (id uuid PRIMARY KEY, password text NOT NULL);
                    CREATE TABLE public.parks (
                        id uuid PRIMARY KEY, name text NOT NULL, description text
                    );
                    CREATE TABLE public.user_parks (
                        user_id uuid REFERENCES public.users(id) ON DELETE CASCADE,
                        park_id uuid REFERENCES public.parks(id) ON DELETE CASCADE,
                        PRIMARY KEY (user_id, park_id)
                    );
                    CREATE TABLE public.releases (
                        id uuid PRIMARY KEY, park_id uuid NOT NULL REFERENCES parks(id),
                        name text NOT NULL, version text NOT NULL, created_at timestamptz
                    );
                    CREATE TABLE public.builds (
                        id uuid PRIMARY KEY, park_id uuid NOT NULL REFERENCES parks(id),
                        release_id uuid REFERENCES releases(id),
                        commit text, elf_object_key text, created_at timestamptz
                    );
                    CREATE TABLE public.devices (
                        id uuid PRIMARY KEY, park_id uuid NOT NULL REFERENCES parks(id),
                        name text NOT NULL, token text NOT NULL, build_id uuid, joined_at timestamptz
                    );
                    CREATE TABLE public.groups (
                        id uuid PRIMARY KEY, park_id uuid NOT NULL REFERENCES parks(id),
                        name text NOT NULL, description text
                    );
                    CREATE TABLE public.group_devices (
                        group_id uuid REFERENCES groups(id), device_id uuid REFERENCES devices(id),
                        PRIMARY KEY(group_id, device_id)
                    );
                    CREATE TYPE public.issue_severity AS ENUM
                        ('info', 'low', 'medium', 'high', 'critical');
                    CREATE TABLE public.issues (
                        id uuid PRIMARY KEY, park_id uuid NOT NULL REFERENCES parks(id),
                        title text NOT NULL, description text, severity issue_severity NOT NULL,
                        is_resolved boolean, first_at timestamptz, last_at timestamptz, resolved_at timestamptz
                    );
                    """)
                await database.executemany(
                    "INSERT INTO public.users VALUES ($1, 'secret')",
                    [(SUBJECT,), (OTHER_USER,)],
                )
                await database.executemany(
                    "INSERT INTO public.parks VALUES ($1, $2, $3)",
                    [
                        (PARK, "Thermometers", "Moscow"),
                        (OTHER_PARK, "Barometers", "😺" * 500),
                    ],
                )
                await database.executemany(
                    "INSERT INTO public.user_parks VALUES ($1, $2)",
                    [(SUBJECT, PARK), (SUBJECT, OTHER_PARK), (OTHER_USER, PARK)],
                )
                yield database, application_dsn
            finally:
                await database.close()
        finally:
            await bootstrap.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
            await bootstrap.execute(f"DROP ROLE {application_role}")
    finally:
        await bootstrap.close()


@asynccontextmanager
async def mcp_session(app, token):
    async with (
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            headers={"Authorization": f"Bearer {token}", "X-Park-Id": str(OTHER_PARK)},
        ) as client,
        streamable_http_client(MCP_URL, http_client=client) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        yield session


def expect_error(result, code):
    assert result.isError and result.structuredContent is None
    assert result.content[0].text.startswith(f"{code} (request_id=")
