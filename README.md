# s5ip

An independent, small-footprint tool for resolving public IPv4 addresses from domains you explicitly provide and measuring TCP reachability to a selected port.

This project was designed after studying the behavior and operational issues in [onlyno999/Senflare-Senflare-IP](https://github.com/onlyno999/Senflare-Senflare-IP). It has a new codebase, new Git history, and independently written documentation. It is not a fork or mirror.

## What it does

- Resolves A records and follows bounded CNAME chains using Cloudflare and Google DNS-over-HTTPS.
- Keeps only globally routable IPv4 addresses; rejects private, loopback, reserved, multicast, malformed, and IPv6 answers.
- Checks TCP connection reachability with configurable timeouts, attempts, and a bounded thread pool. It sends no application payload.
- Ranks reachable candidates by median connect time and successful-attempt ratio.
- Writes a repository-friendly `ip.txt` (one reachable IP per line), plus CSV, JSON, and generic subscription-style output with atomic file replacement.
- Runs deterministically in unit tests without live DNS or IP probes.

It does not perform bandwidth downloads, identify user location, ship cached IP inventories, or run scheduled probes by default. A TCP connect time is a reachability/latency observation, not a complete application-health or throughput measurement.

## Requirements

- Python 3.11 or newer
- No runtime third-party dependencies

## Run

From the repository root:

```sh
python -m s5ip --domain example.com --domain example.net --port 443 --output out
```

Options:

| Option | Default | Meaning |
|---|---:|---|
| `--domain` | required | Domain to resolve; repeat for additional domains |
| `--port` | `443` | TCP port checked on each resolved public IPv4 |
| `--timeout` | `2.0` | Per-connection timeout in seconds (bounded to 0.1–15) |
| `--attempts` | `2` | Connection attempts per address (bounded to 1–5) |
| `--workers` | `20` | Maximum concurrent TCP checks (bounded to 1–64) |
| `--max-candidates` | `100` | Maximum unique addresses probed (bounded to 1–5000) |
| `--output` | `out` | Output directory |

For installation in a virtual environment, `python -m pip install .` provides the `s5ip` command. The collector contacts the configured public DoH resolvers, then attempts TCP connections only to addresses returned for the domains you supplied and on the selected port. Run it only for domains and targets you are authorized to test.

## Outputs

- `results.csv`: one row per reachable address, with median/mean TCP connect time and score.
- `results.json`: same result fields in JSON.
- `subscription.txt`: `<ip>:<port># s5ip-NNN` lines with generic labels.
- `ip.txt`: unique reachable IPv4 addresses, one per line; this is the only generated file committed by the manually triggered GitHub Actions probe.

The GitHub Actions workflow runs deterministic tests on pushes and pull requests. A manually dispatched run also resolves and probes these domains on TCP port 443: `cf.090227.xyz`, `saas.sin.fan`, and `cloudflare-ip.mofashi.ltd`. It commits only `ip.txt` when its contents change. Detailed CSV/JSON/subscription outputs are uploaded as a seven-day artifact. The probe job has write permission only for this scoped list update and a 15-minute job timeout.

## Development checks

```sh
python -m unittest discover -s tests -v
python -m compileall -q s5ip tests
```

The tests stub DNS and socket access, so these commands do not contact external services.

## Structure

```text
s5ip/                 resolver, models, probing, output and CLI
tests/                deterministic unit tests
docs/                 upstream behavior review and design notes
.github/workflows/    test-only CI
```

## Version and license

The project version is defined once in `pyproject.toml`. License: MIT; see `LICENSE`.
