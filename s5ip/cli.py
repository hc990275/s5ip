"""Command-line entry point."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .dns import normalize_domain, resolve_domain
from .models import Candidate, Settings
from .output import write_outputs
from .probe import probe_candidates


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="s5ip",
        description="Resolve explicitly supplied domains and check public IPv4 TCP reachability.",
    )
    parser.add_argument("--domain", action="append", required=True, help="domain to resolve; repeat for multiple domains")
    parser.add_argument("--port", type=int, default=443, help="TCP port to check (default: 443)")
    parser.add_argument("--timeout", type=float, default=2.0, help="per-connect timeout in seconds")
    parser.add_argument("--attempts", type=int, default=2, help="connect attempts per address")
    parser.add_argument("--workers", type=int, default=20, help="maximum concurrent connection checks")
    parser.add_argument("--max-candidates", type=int, default=100, help="maximum unique addresses to test")
    parser.add_argument("--output", type=Path, default=Path("out"), help="output directory (default: ./out)")
    parser.add_argument("--quiet", action="store_true", help="only print final summary")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.WARNING if args.quiet else logging.INFO, format="%(levelname)s %(message)s")
    try:
        domains = tuple(dict.fromkeys(normalize_domain(item) for item in args.domain))
        settings = Settings(
            domains=domains,
            port=args.port,
            timeout_seconds=args.timeout,
            attempts=args.attempts,
            workers=args.workers,
            max_candidates=args.max_candidates,
        )
    except ValueError as exc:
        raise SystemExit(f"configuration error: {exc}") from exc

    candidates_by_address: dict[str, Candidate] = {}
    for domain in settings.domains:
        logging.info("resolving %s", domain)
        for candidate in resolve_domain(domain, timeout=settings.timeout_seconds + 3):
            candidates_by_address.setdefault(candidate.address, candidate)

    candidates = [candidates_by_address[address] for address in sorted(candidates_by_address)][: settings.max_candidates]
    if not candidates:
        logging.error("no globally routable IPv4 addresses were resolved")
        return 2
    logging.info("checking %d unique public IPv4 addresses", len(candidates))
    results = probe_candidates(
        candidates,
        port=settings.port,
        timeout=settings.timeout_seconds,
        attempts=settings.attempts,
        workers=settings.workers,
    )
    paths = write_outputs(settings_output_dir(args.output), results)
    print(f"resolved={len(candidates)} reachable={len(results)}")
    for path in paths:
        print(path)
    return 0 if results else 1


def settings_output_dir(path: Path) -> Path:
    return path.expanduser().resolve()
