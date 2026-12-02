import json
from uuid import uuid4

from mcp.types import CallToolResult, TextContent


class ReadError(Exception):
    pass


def compact_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def clip_json_text(text: str, budget: int) -> str:
    if len(compact_json(text).encode()) - 2 <= budget:
        return text
    for index, char in enumerate(text):
        budget -= len(compact_json(char).encode()) - 2
        if budget < 0:
            return text[:index]
    return text


def json_result(data: dict) -> CallToolResult:
    return CallToolResult(
        structuredContent=data,
        content=[TextContent(type="text", text=compact_json(data))],
    )


def result_wire_bytes(result: CallToolResult) -> int:
    return len(result.model_dump_json(by_alias=True, exclude_none=True).encode())


def item_wire_bytes(item: dict) -> int:
    encoded = compact_json(item)
    # One structured object and one escaped copy inside the text block.
    # The quotes counted on the escaped copy cover both comma separators.
    return len(encoded.encode()) + len(compact_json(encoded).encode())


def tool_error(code: str) -> CallToolResult:
    return CallToolResult(
        isError=True,
        content=[TextContent(type="text", text=f"{code} (request_id={uuid4()})")],
    )
