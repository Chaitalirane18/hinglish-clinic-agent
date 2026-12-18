from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Iterator

from prometheus_client import Counter, Histogram

log = logging.getLogger("ai-service")

STAGE_SECONDS = Histogram(
    "ai_stage_seconds",
    "Latency of each pipeline stage",
    ["stage"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 3, 5, 8, 13, 21, 34),
)
REQUESTS = Counter("ai_requests_total", "Requests by endpoint and outcome", ["endpoint", "outcome"])


@contextmanager
def timed(stage: str, **fields: object) -> Iterator[dict[str, float]]:
    """Time a stage, observe it in Prometheus and log it as a structured line."""
    box: dict[str, float] = {}
    t0 = time.perf_counter()
    try:
        yield box
    finally:
        dt = time.perf_counter() - t0
        box["seconds"] = dt
        STAGE_SECONDS.labels(stage).observe(dt)
        log.info("stage=%s ms=%d %s", stage, dt * 1000, " ".join(f"{k}={v}" for k, v in fields.items()))
