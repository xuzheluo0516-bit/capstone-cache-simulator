"""Read-only CSV serialization of engine events and metric snapshots."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Sequence
from decimal import Decimal

from .engine import RequestResult
from .metrics import MetricsSnapshot, MetricsSummary
from .models import ResourceKey

OUTPUT_FIELDS = (
    "step",
    "resource_id",
    "client_id",
    "result",
    "evicted",
    "cache_contents_oldest_first",
    "cache_used_KiB",
    "response_ms",
    "cumulative_origin_bytes",
    "cumulative_hits",
)


def _excel_label(index: int) -> str:
    """Convert a zero-based index to A..Z, AA..AZ, BA..."""
    if index < 0:
        raise ValueError("label index must be non-negative")
    result = ""
    number = index + 1
    while number:
        number, remainder = divmod(number - 1, 26)
        result = chr(ord("A") + remainder) + result
    return result


def _number(value: int | float | Decimal) -> str:
    """Format numeric CSV fields without needless trailing zeroes."""
    decimal_value = value if isinstance(value, Decimal) else Decimal(str(value))
    text = format(decimal_value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


class ResourceLabels:
    """Assign stable resource IDs by first appearance in the request trace."""

    def __init__(self) -> None:
        self._labels: dict[ResourceKey, str] = {}

    def label(self, key: ResourceKey) -> str:
        if key not in self._labels:
            self._labels[key] = _excel_label(len(self._labels))
        return self._labels[key]


def render_events(
    events: Sequence[RequestResult],
    snapshots: Sequence[MetricsSnapshot],
) -> str:
    """Serialize events to the exact ten-column reference CSV schema.

    This function is intentionally read-only: cumulative counters are supplied
    by MetricsAccumulator snapshots and are never recalculated here.
    """
    if len(events) != len(snapshots):
        raise ValueError("each event must have exactly one metrics snapshot")

    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(OUTPUT_FIELDS)
    labels = ResourceLabels()

    for event, snapshot in zip(events, snapshots):
        if event.step != snapshot.step:
            raise ValueError(
                f"snapshot step {snapshot.step} does not match event step {event.step}"
            )
        resource_id = labels.label(event.resource_key)
        evicted = ",".join(labels.label(key) for key in event.evicted) or "-"
        contents = (
            ",".join(labels.label(key) for key in event.cache_contents_oldest_first)
            or "-"
        )
        cache_used_kib = Decimal(event.cache_used_bytes) / Decimal(1024)
        writer.writerow(
            (
                event.step,
                resource_id,
                event.client_id,
                event.result,
                evicted,
                contents,
                _number(cache_used_kib),
                _number(event.response_ms),
                snapshot.cumulative_origin_bytes,
                snapshot.cumulative_hits,
            )
        )
    return output.getvalue()


def summary_dict(
    summary: MetricsSummary,
    *,
    policy: str,
    capacity_bytes: int,
    hit_latency_ms: float,
) -> dict:
    """Return the course's performance metrics as a plain, JSON-ready dict.

    Ratios are fractions in [0, 1] (multiply by 100 for percentages); an
    undefined ratio (no requests, or no capacity) is None.
    """
    return {
        "policy": policy,
        "capacity_bytes": capacity_bytes,
        "hit_latency_ms": hit_latency_ms,
        "requests": summary.requests,
        "hits": summary.hits,
        "misses": summary.misses,
        "request_hit_rate": summary.request_hit_rate,
        "byte_hit_rate": summary.byte_hit_rate,
        "average_response_ms": summary.average_response_ms,
        "origin_bytes": summary.origin_bytes,
        "evictions": summary.evictions,
        "oversized_requests": summary.oversized_requests,
        "average_cache_utilization": summary.average_cache_utilization,
        "per_client": [
            {
                "client_id": client.client_id,
                "requests": client.requests,
                "hits": client.hits,
                "request_hit_rate": client.request_hit_rate,
                "average_response_ms": client.average_response_ms,
            }
            for client in sorted(summary.per_client, key=lambda c: c.client_id)
        ],
    }


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.2f}%"


def render_summary(
    summary: MetricsSummary,
    *,
    policy: str,
    capacity_bytes: int,
    hit_latency_ms: float,
    fmt: str = "text",
) -> str:
    """Render the performance summary as human-readable text or JSON."""
    data = summary_dict(
        summary, policy=policy, capacity_bytes=capacity_bytes, hit_latency_ms=hit_latency_ms
    )
    if fmt == "json":
        return json.dumps(data, indent=2) + "\n"
    if fmt != "text":
        raise ValueError(f"unknown summary format: {fmt!r}")
    ms = data["average_response_ms"]
    lines = [
        f"Policy: {policy}    Capacity: {capacity_bytes} bytes    Hit latency: {hit_latency_ms:g} ms",
        f"Requests: {data['requests']}    Hits: {data['hits']}    Misses: {data['misses']}",
        f"Cache-hit ratio:        {_pct(data['request_hit_rate'])}",
        f"Byte-hit ratio:         {_pct(data['byte_hit_rate'])}",
        f"Average response time:  {'n/a' if ms is None else f'{ms:.2f} ms'}",
        f"Origin-server traffic:  {data['origin_bytes']} bytes",
        f"Cache evictions:        {data['evictions']}",
        f"Oversized requests:     {data['oversized_requests']}",
        f"Avg cache utilization:  {_pct(data['average_cache_utilization'])}",
        "Per-client performance:",
        f"  {'client':<14}{'requests':>9}{'hits':>7}{'hit ratio':>11}{'avg response':>14}",
    ]
    for client in data["per_client"]:
        avg = client["average_response_ms"]
        lines.append(
            f"  {client['client_id']:<14}{client['requests']:>9}{client['hits']:>7}"
            f"{_pct(client['request_hit_rate']):>11}"
            f"{('n/a' if avg is None else f'{avg:.2f} ms'):>14}"
        )
    return "\n".join(lines) + "\n"
