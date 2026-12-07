import json
from uuid import UUID

import pytest

from sparkly_mcp import park

PARK = str(UUID(int=1))


@pytest.mark.parametrize("char", ["a", "😺", "\u0001", '"', "\\"])
def test_park_result_preserves_prefix_and_budget(char):
    value = park.ParkContext(
        id=PARK, name=char * 128, description=char * 384, truncated=False
    )
    result = park.park_result(value)
    data = result.structuredContent
    assert data == json.loads(result.content[0].text)
    assert (
        len(result.model_dump_json(by_alias=True, exclude_none=True).encode()) <= 2048
    )
    size = len(json.dumps(char, ensure_ascii=False).encode()) - 2
    assert data["name"] == char * (128 // size)
    assert data["description"] == char * (384 // size)
    assert data["truncated"] is (size > 1)


def test_park_result_preserves_source_truncation():
    result = park.park_result(
        park.ParkContext(id=PARK, name="Park", description="", truncated=True)
    )
    assert result.structuredContent["truncated"] is True
