"""Bounded TCP reachability and ranking helpers."""

from __future__ import annotations

import socket
import statistics
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections.abc import Iterable

from .models import Candidate, ProbeResult

logger = logging.getLogger(__name__)


def probe_candidate(
    candidate: Candidate,
    port: int,
    timeout: float,
    attempts: int,
    connector=socket.create_connection,
) -> ProbeResult | None:
    """Measure successful TCP connect calls; no application data is sent."""
    samples: list[float] = []
    for _ in range(attempts):
        started = time.perf_counter()
        try:
            connection = connector((candidate.address, port), timeout=timeout)
            elapsed_ms = (time.perf_counter() - started) * 1000
            connection.close()
            samples.append(elapsed_ms)
        except OSError:
            continue
    if not samples:
        return None
    return ProbeResult(candidate.address, candidate.domain, port, tuple(samples), attempts)


def probe_candidates(
    candidates: Iterable[Candidate],
    port: int = 443,
    timeout: float = 2.0,
    attempts: int = 2,
    workers: int = 20,
    connector=socket.create_connection,
) -> list[ProbeResult]:
    """Probe in a bounded thread pool and return deterministic ranked results."""
    items = list(candidates)
    if not items:
        return []
    results: list[ProbeResult] = []
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="s5ip-probe") as pool:
        futures = {
            pool.submit(probe_candidate, item, port, timeout, attempts, connector): item
            for item in items
        }
        for future in as_completed(futures):
            try:
                result = future.result()
            except Exception:
                logger.exception("unexpected probe failure for %s", futures[future].address)
                continue
            if result is not None:
                results.append(result)
    return sorted(results, key=lambda item: (item.latency_ms, -item.success_count, item.address))


def score(result: ProbeResult) -> float:
    """Simple 0..100 score from median latency and repeatability."""
    latency_score = max(0.0, 70.0 - result.latency_ms / 5.0)
    success_ratio = result.success_count / max(1, result.attempts)
    spread = max(result.samples_ms) - min(result.samples_ms) if len(result.samples_ms) > 1 else 0.0
    stability_score = 30.0 * success_ratio / (1.0 + spread / 100.0)
    return round(min(100.0, latency_score + stability_score), 2)


def mean_latency(result: ProbeResult) -> float:
    return statistics.fmean(result.samples_ms)
