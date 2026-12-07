from mcp.types import CallToolResult
from pydantic import BaseModel, ConfigDict, Field

from sparkly_mcp.results import clip_json_text, json_result


class ParkContext(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    id: str
    name: str = Field(max_length=128)
    description: str = Field(max_length=384)
    truncated: bool


def park_result(park: ParkContext) -> CallToolResult:
    name = clip_json_text(park.name, 128)
    description = clip_json_text(park.description, 384)
    data = {
        "id": park.id,
        "name": name,
        "description": description,
        "truncated": park.truncated
        or name != park.name
        or description != park.description,
    }
    return json_result(data)
