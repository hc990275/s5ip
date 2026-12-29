"""Small immutable models and validated runtime settings."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Candidate:
    """A public IPv4 address returned while resolving a configured domain."""

    address: str
    domain: str


@dataclass(frozen=True, slots=True)
class ProbeResult:
    """TCP connection measurements for one candidate address."""

    address: str
    domain: str
    port: int
    samples_ms: tuple[float, ...]
    attempts: int

    @property
    def latency_ms(self) -> float:
        """Median successful TCP connection time in milliseconds."""
        samples = sorted(self.samples_ms)
        mid = len(samples) // 2
        if len(samples) % 2:
            return samples[mid]
        return (samples[mid - 1] + samples[mid]) / 2

    @property
    def success_count(self) -> int:
        return len(self.samples_ms)


@dataclass(frozen=True, slots=True)
class Settings:
    """Validated bounds for DNS resolution and TCP checks."""

    domains: tuple[str, ...]
    port: int = 443
    timeout_seconds: float = 2.0
    attempts: int = 2
    workers: int = 20
    max_candidates: int = 100

    def __post_init__(self) -> None:
        if not self.domains:
            raise ValueError("At least one domain must be provided")
        if len(self.domains) > 64:
            raise ValueError("domains must contain at most 64 entries")
        if any(not domain for domain in self.domains):
            raise ValueError("domains must not contain empty values")
        if not 1 <= self.port <= 65535:
            raise ValueError("port must be between 1 and 65535")
        if not 0.1 <= self.timeout_seconds <= 15:
            raise ValueError("timeout_seconds must be between 0.1 and 15")
        if not 1 <= self.attempts <= 5:
            raise ValueError("attempts must be between 1 and 5")
        if not 1 <= self.workers <= 64:
            raise ValueError("workers must be between 1 and 64")
        if not 1 <= self.max_candidates <= 5000:
            raise ValueError("max_candidates must be between 1 and 5000")
