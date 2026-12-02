from time import time
from uuid import UUID

import httpx
import pytest
from conftest import OTHER_PARK, PARK, SUBJECT, JWTSigner

from sparkly_mcp import auth
from sparkly_mcp.auth import JWTVerifier, ParkIdentity, SigningKeysUnavailable

_URL = httpx.URL("https://keys.example.test/.well-known/jwks.json")


@pytest.mark.anyio
async def test_only_valid_park_tokens_are_accepted(jwt_signer):
    now = int(time())
    wrong_key = JWTSigner(jwt_signer.kid)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json={"keys": [jwt_signer.jwk]})
        )
    ) as client:
        verifier = JWTVerifier(client, _URL)
        assert await verifier.verify(jwt_signer.sign()) == ParkIdentity(SUBJECT, PARK)
        assert await verifier.verify(
            jwt_signer.sign(park_id=OTHER_PARK, iat=now, exp=now + 5 * 60)
        ) == ParkIdentity(SUBJECT, OTHER_PARK)
        for token in (
            wrong_key.sign(),
            jwt_signer.sign(aud="sparkly-ui"),
            jwt_signer.sign(iss="other-backend"),
            jwt_signer.sign(type="access"),
            jwt_signer.sign(type="refresh"),
            jwt_signer.sign(park_id=UUID(int=0)),
            jwt_signer.sign(sub="invalid"),
            jwt_signer.sign(iat=now - 1801, exp=now - 1),
            jwt_signer.sign(iat=now + 60, exp=now + 120),
            jwt_signer.sign(iat=now, exp=now + 1801),
            jwt_signer.sign(exp=str(now + 60)),
            "opaque-legacy-token",
        ):
            assert await verifier.verify(token) is None


@pytest.mark.anyio
async def test_key_rotation_and_outage_respect_cache_lifetime(jwt_signer, monkeypatch):
    rotation = JWTSigner("next-backend-key")
    keys = [jwt_signer.jwk]
    current_time = 0
    available = True
    monkeypatch.setattr(auth, "monotonic", lambda: current_time)

    def jwks(request):
        assert request.url == _URL
        if not available:
            return httpx.Response(503)
        return httpx.Response(200, json={"keys": keys})

    async with httpx.AsyncClient(transport=httpx.MockTransport(jwks)) as client:
        verifier = JWTVerifier(client, _URL)
        assert await verifier.verify(jwt_signer.sign()) == ParkIdentity(SUBJECT, PARK)
        keys.append(rotation.jwk)
        assert await verifier.verify(rotation.sign()) == ParkIdentity(SUBJECT, PARK)
        available = False
        assert await verifier.verify(jwt_signer.sign()) == ParkIdentity(SUBJECT, PARK)
        current_time = 300
        with pytest.raises(SigningKeysUnavailable):
            await verifier.verify(rotation.sign())
        available = True
        keys.remove(jwt_signer.jwk)
        current_time += 5
        assert await verifier.verify(rotation.sign()) == ParkIdentity(SUBJECT, PARK)
        assert await verifier.verify(jwt_signer.sign()) is None
