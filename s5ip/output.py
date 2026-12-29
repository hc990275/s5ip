"""Stable machine-readable and subscription-style output generation."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path

from .models import ProbeResult
from .probe import mean_latency, score


def render_csv(results: list[ProbeResult]) -> str:
    from io import StringIO

    buffer = StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("ip", "domain", "port", "median_ms", "mean_ms", "successful_samples", "score"))
    for result in results:
        writer.writerow((
            result.address,
            result.domain,
            result.port,
            f"{result.latency_ms:.2f}",
            f"{mean_latency(result):.2f}",
            result.success_count,
            f"{score(result):.2f}",
        ))
    return buffer.getvalue()


def render_subscription(results: list[ProbeResult]) -> str:
    """Render generic node labels; no upstream slogan or fixed name list."""
    lines = [
        f"{item.address}:{item.port}# s5ip-{index:03d}"
        for index, item in enumerate(results, 1)
    ]
    return "\n".join(lines) + ("\n" if lines else "")


def render_ip_list(results: list[ProbeResult]) -> str:
    """Render unique reachable IPv4 addresses, one per line."""
    addresses = sorted({item.address for item in results})
    return "".join(f"{address}\n" for address in addresses)


def render_json(results: list[ProbeResult]) -> str:
    payload = [
        {
            "ip": item.address,
            "domain": item.domain,
            "port": item.port,
            "median_ms": round(item.latency_ms, 2),
            "mean_ms": round(mean_latency(item), 2),
            "successful_samples": item.success_count,
            "attempts": item.attempts,
            "score": score(item),
        }
        for item in results
    ]
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def write_outputs(directory: Path, results: list[ProbeResult]) -> tuple[Path, ...]:
    directory.mkdir(parents=True, exist_ok=True)
    contents = {
        "results.csv": render_csv(results),
        "results.json": render_json(results),
        "subscription.txt": render_subscription(results),
        "ip.txt": render_ip_list(results),
    }
    paths: list[Path] = []
    for name, content in contents.items():
        path = directory / name
        _atomic_write(path, content)
        paths.append(path)
    return tuple(paths)


def _atomic_write(path: Path, content: str) -> None:
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
