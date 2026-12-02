from typing import Annotated, Literal
from uuid import UUID

from mcp.types import CallToolResult
from pydantic import BaseModel, Field

from sparkly_mcp.clickhouse import ClickHouse
from sparkly_mcp.results import ReadError, json_result, result_wire_bytes
from sparkly_mcp.telemetry import NANOSECOND, format_utc_ns, parse_window

_UINT64_MAX = 2**64 - 1
MetricID = (
    Annotated[int, Field(ge=0, le=_UINT64_MAX, strict=True)]
    | Annotated[str, Field(pattern=r"^(0|[1-9][0-9]{0,19})$", max_length=20)]
)
MetricIDs = Annotated[list[MetricID], Field(min_length=1, max_length=3)]
MetricStep = Literal[1, 5, 15, 60]

_METRICS_QUERY = """
SELECT metric_id, arraySort(point -> point.1, groupArray(CAST(
    tuple(bucket, gauge_count, minimum, maximum, average, counter_count, delta_sum),
    'Tuple(Int64, UInt64, Nullable(Float64), Nullable(Float64), Nullable(Float64), UInt64, Nullable(String))'
)))
FROM (
    WITH ifNull(kind = 'gauge' AND isFinite(value), false) AS gauge_sample,
         ifNull(kind = 'counter_delta' AND isNotNull(counter_delta), false) AS counter_sample
    SELECT metric_id, intDiv(toUnixTimestamp64Nano(received_at), {step:Int64}) AS bucket,
           countIf(gauge_sample) AS gauge_count,
           minIf(value, gauge_sample) AS minimum,
           maxIf(value, gauge_sample) AS maximum,
           avgIf(value, gauge_sample) AS average,
           countIf(counter_sample) AS counter_count,
           toString(sumIf(toUInt128(counter_delta), counter_sample)) AS delta_sum
    FROM metrics FINAL
    WHERE park_id = {park:UUID}
      AND device_id = {device:UUID}
      AND metric_id IN {ids:Array(UInt64)}
      AND received_at >= fromUnixTimestamp64Nano({start:Int64}, 'UTC')
      AND received_at < fromUnixTimestamp64Nano({end:Int64}, 'UTC')
      AND (gauge_sample OR counter_sample)
    GROUP BY metric_id, bucket
)
GROUP BY metric_id
ORDER BY metric_id
FORMAT JSONCompact
"""


class MetricSeries(BaseModel):
    metric_id: str
    gauge: Annotated[
        list[tuple[int, float, float, float | None, int]],
        Field(description="[bucket_index, min, max, avg, sample_count]"),
    ]
    counter_delta: Annotated[
        list[tuple[int, str, int]],
        Field(
            description="[bucket_index, exact unsigned sum as decimal text, sample_count]"
        ),
    ]


class MetricResult(BaseModel):
    bucket_origin: str
    step_minutes: int
    series: list[MetricSeries]


async def read_metrics(
    clickhouse: ClickHouse,
    park_id: UUID,
    device_id: UUID,
    metric_ids: MetricIDs,
    from_time: str,
    to_time: str,
    step_minutes: MetricStep,
) -> CallToolResult:
    start, end = parse_window(from_time, to_time, 86_400)
    step = step_minutes * 60 * NANOSECOND
    first_bucket = start // step
    ids = {int(metric) for metric in metric_ids}
    if max(ids) > _UINT64_MAX or (end - 1) // step - first_bucket >= 120:
        raise ReadError("INVALID_ARGUMENT")
    rows = await clickhouse.select(
        _METRICS_QUERY,
        {
            "park": str(park_id),
            "device": str(device_id),
            "ids": "[" + ",".join(map(str, sorted(ids))) + "]",
            "start": str(start),
            "end": str(end),
            "step": str(step),
        },
    )
    series = []
    for metric_id, buckets in rows:
        gauge = []
        counter_delta = []
        for bucket, n_gauge, low, high, avg, n_counter, delta_sum in buckets:
            index = int(bucket) - first_bucket
            if int(n_gauge):
                gauge.append([index, low, high, avg, int(n_gauge)])
            if int(n_counter):
                counter_delta.append([index, delta_sum, int(n_counter)])
        series.append(
            {
                "metric_id": str(metric_id),
                "gauge": gauge,
                "counter_delta": counter_delta,
            }
        )
    result = json_result(
        {
            "bucket_origin": format_utc_ns(first_bucket * step),
            "step_minutes": step_minutes,
            "series": series,
        }
    )
    if result_wire_bytes(result) > 24 * 1024:
        raise ReadError("QUERY_LIMIT_EXCEEDED")
    return result
