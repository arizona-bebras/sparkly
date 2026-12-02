import base64
import hmac
import json
import re
import time
from typing import Annotated

from pydantic import Field

from sparkly_mcp.results import ReadError, compact_json

MAX_CURSOR_LENGTH = 512
SignedCursor = Annotated[str, Field(max_length=MAX_CURSOR_LENGTH)]
_TTL_SECONDS = 600
_CURSOR = re.compile(r"([A-Za-z0-9_=-]+)\.([0-9a-f]{64})")


class CursorCodec:
    def __init__(self, secret: str) -> None:
        if not re.fullmatch(r"[0-9a-fA-F]{64}", secret):
            raise ValueError("MCP_CURSOR_KEY must be 32 bytes encoded as hex")
        self._key = bytes.fromhex(secret)

    def _signature(self, binding: bytes, payload: str) -> str:
        return hmac.digest(
            self._key, binding + b"\0" + payload.encode(), "sha256"
        ).hex()

    def encode(self, binding: bytes, position: tuple) -> str:
        body = compact_json([int(time.time()) + _TTL_SECONDS, position])
        payload = base64.urlsafe_b64encode(body.encode()).decode()
        return f"{payload}.{self._signature(binding, payload)}"

    def decode(self, binding: bytes, cursor: str) -> tuple:
        match = _CURSOR.fullmatch(cursor) if len(cursor) <= MAX_CURSOR_LENGTH else None
        if match is None:
            raise ReadError("INVALID_ARGUMENT")
        payload, signature = match.groups()
        if not hmac.compare_digest(self._signature(binding, payload), signature):
            raise ReadError("INVALID_ARGUMENT")
        expires, position = json.loads(base64.urlsafe_b64decode(payload))
        if expires <= time.time():
            raise ReadError("INVALID_ARGUMENT")
        return tuple(position)
