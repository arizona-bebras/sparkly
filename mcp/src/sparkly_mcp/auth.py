import asyncio
import json
from dataclasses import dataclass
from time import monotonic
from uuid import UUID

import httpx
import jwt

ISSUER = "sparkly-backend"
AUDIENCE = "sparkly-mcp"
_MAX_TOKEN_BYTES = 4096
_MAX_TOKEN_LIFETIME_SECONDS = 30 * 60
_MAX_JWKS_BYTES = 64 * 1024
_CACHE_SECONDS = 300
_RETRY_SECONDS = 5
_REQUIRED = ("iss", "aud", "sub", "park_id", "iat", "exp", "type")


@dataclass(frozen=True, slots=True)
class ParkIdentity:
    user_id: UUID
    park_id: UUID


class SigningKeysUnavailable(Exception):
    pass


def parse_jwks_url(value: str) -> httpx.URL:
    try:
        url = httpx.URL(value)
    except httpx.InvalidURL:
        raise ValueError("Invalid MCP_JWKS_URL") from None
    if (
        url.scheme not in {"http", "https"}
        or not url.host
        or url.userinfo
        or url.fragment
    ):
        raise ValueError(
            "MCP_JWKS_URL must be an HTTP(S) URL without credentials or a fragment"
        )
    return url


class JWTVerifier:
    def __init__(self, client: httpx.AsyncClient, jwks_url: httpx.URL) -> None:
        self._client = client
        self._url = jwks_url
        self._keys: dict[str, jwt.PyJWK] = {}
        self._until = float("-inf")
        self._retry_after = float("-inf")
        self._refresh_lock = asyncio.Lock()

    async def verify(self, token: str) -> ParkIdentity | None:
        if len(token) > _MAX_TOKEN_BYTES:
            return None
        try:
            header = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError:
            return None
        kid = header.get("kid")
        if (
            header.get("alg") != "RS256"
            or not isinstance(kid, str)
            or not 1 <= len(kid) <= 128
        ):
            return None
        key = await self._key(kid)
        if key is None:
            return None
        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=ISSUER,
                audience=AUDIENCE,
                options={"require": _REQUIRED, "strict_aud": True},
            )
            if claims["type"] != "mcp" or not isinstance(claims["park_id"], str):
                return None
            issued, expires = claims["iat"], claims["exp"]
            if (
                type(issued) is not int
                or type(expires) is not int
                or not 0 < expires - issued <= _MAX_TOKEN_LIFETIME_SECONDS
            ):
                return None
            user_id, park_id = UUID(claims["sub"]), UUID(claims["park_id"])
            if not user_id.int or not park_id.int:
                return None
        except jwt.InvalidTokenError, ValueError, TypeError, OverflowError:
            return None
        return ParkIdentity(user_id, park_id)

    async def _key(self, kid: str) -> jwt.PyJWK | None:
        if monotonic() < self._until and (key := self._keys.get(kid)) is not None:
            return key
        async with self._refresh_lock:
            now = monotonic()
            if now < self._until and (key := self._keys.get(kid)) is not None:
                return key
            if now >= self._retry_after:
                try:
                    self._keys = await self._fetch()
                except (
                    TimeoutError,
                    httpx.HTTPError,
                    ValueError,
                    TypeError,
                    jwt.PyJWTError,
                ):
                    self._retry_after = monotonic() + _RETRY_SECONDS
                else:
                    now = monotonic()
                    self._until = now + _CACHE_SECONDS
                    key = self._keys.get(kid)
                    if key is None:
                        self._retry_after = now + _RETRY_SECONDS
                    return key
            if monotonic() >= self._until:
                raise SigningKeysUnavailable
            return None

    async def _fetch(self) -> dict[str, jwt.PyJWK]:
        async with (
            asyncio.timeout(2),
            self._client.stream("GET", self._url) as response,
        ):
            response.raise_for_status()
            body = bytearray()
            async for chunk in response.aiter_bytes():
                if len(body) + len(chunk) > _MAX_JWKS_BYTES:
                    raise ValueError("JWKS response too large")
                body.extend(chunk)
        payload = json.loads(body)
        if not isinstance(payload, dict) or not isinstance(
            items := payload.get("keys"), list
        ):
            raise ValueError("invalid JWKS response")
        keys = {}
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("invalid JWK")
            if (item.get("kty"), item.get("use"), item.get("alg")) != (
                "RSA",
                "sig",
                "RS256",
            ):
                continue
            kid = item.get("kid")
            if not isinstance(kid, str) or not 1 <= len(kid) <= 128 or kid in keys:
                raise ValueError("invalid JWK key ID")
            keys[kid] = jwt.PyJWK.from_dict(item, algorithm="RS256")
        return keys
