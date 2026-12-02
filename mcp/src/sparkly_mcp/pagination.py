from collections.abc import Callable, Sequence

from mcp.types import CallToolResult

from sparkly_mcp.cursor import MAX_CURSOR_LENGTH, CursorCodec
from sparkly_mcp.results import item_wire_bytes, json_result, result_wire_bytes

_EMPTY_PAGE_SIZE = result_wire_bytes(
    json_result(
        {"data": [], "next_cursor": "x" * MAX_CURSOR_LENGTH, "truncated": False}
    )
)


def page_result[Row](
    rows: Sequence[Row],
    render: Callable[[Row], tuple[dict, tuple]],
    *,
    limit: int,
    max_bytes: int,
    codec: CursorCodec,
    binding: bytes,
) -> CallToolResult:
    size = _EMPTY_PAGE_SIZE
    data = []
    truncated = False
    last = None
    for index, raw in enumerate(rows):
        if index == limit:
            break
        item, position = render(raw)
        size += item_wire_bytes(item)
        if size > max_bytes:
            truncated = True
            break
        data.append(item)
        truncated |= item["truncated"]
        last = position
    return json_result(
        {
            "data": data,
            "next_cursor": codec.encode(binding, last)
            if last is not None and len(data) < len(rows)
            else None,
            "truncated": truncated,
        }
    )
