"""Bounded DNS-over-HTTPS resolution of user-selected domain names."""

from __future__ import annotations

import ipaddress
import http.client
import json
import urllib.parse
import urllib.request
from collections import deque
from typing import Any

from .models import Candidate

DOH_ENDPOINTS = (
    "https://cloudflare-dns.com/dns-query",
    "https://dns.google/resolve",
)
MAX_DNS_RESPONSE_BYTES = 256 * 1024
MAX_CNAME_DEPTH = 8
USER_AGENT = "s5ip/1.0 (+https://github.com/hc990275/s5ip)"


def normalize_domain(value: str) -> str:
    """Return a canonical ASCII DNS name or raise ValueError."""
    name = value.strip().rstrip(".")
    if not name or len(name) > 253 or "://" in name or "/" in name:
        raise ValueError(f"invalid domain: {value!r}")
    try:
        ascii_name = name.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError(f"invalid domain: {value!r}") from exc
    labels = ascii_name.split(".")
    if any(not label or len(label) > 63 or label.startswith("-") or label.endswith("-") for label in labels):
        raise ValueError(f"invalid domain: {value!r}")
    if any(not all(ch.isalnum() or ch == "-" for ch in label) for label in labels):
        raise ValueError(f"invalid domain: {value!r}")
    return ascii_name


def is_public_ipv4(value: str) -> bool:
    """Accept globally routable IPv4 only; reject IPv6 and special-use space."""
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return address.version == 4 and address.is_global and not address.is_multicast


def _request_answers(endpoint: str, name: str, timeout: float) -> list[dict[str, Any]]:
    query = urllib.parse.urlencode({"name": name, "type": "A"})
    request = urllib.request.Request(
        f"{endpoint}?{query}",
        headers={"Accept": "application/dns-json", "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read(MAX_DNS_RESPONSE_BYTES + 1)
    if len(body) > MAX_DNS_RESPONSE_BYTES:
        raise ValueError("DNS response exceeded size limit")
    data = json.loads(body)
    answers = data.get("Answer", []) if isinstance(data, dict) else []
    return answers if isinstance(answers, list) else []


def resolve_domain(domain: str, timeout: float = 5.0) -> list[Candidate]:
    """Resolve A records and CNAME chains using bounded public DoH endpoints.

    Endpoint failures are isolated: a failed resolver does not suppress valid
    answers from the other configured resolver.
    """
    root = normalize_domain(domain)
    queue: deque[tuple[str, int]] = deque([(root, 0)])
    visited: set[str] = set()
    addresses: set[str] = set()

    while queue:
        name, depth = queue.popleft()
        if name in visited:
            continue
        visited.add(name)
        for endpoint in DOH_ENDPOINTS:
            try:
                answers = _request_answers(endpoint, name, timeout)
            except (OSError, ValueError, json.JSONDecodeError, TimeoutError, http.client.HTTPException):
                continue
            for answer in answers:
                if not isinstance(answer, dict):
                    continue
                record_type = answer.get("type")
                data = str(answer.get("data", "")).strip().rstrip(".")
                if record_type == 1 and is_public_ipv4(data):
                    addresses.add(data)
                elif record_type == 5 and depth < MAX_CNAME_DEPTH:
                    try:
                        target = normalize_domain(data)
                    except ValueError:
                        continue
                    if target not in visited:
                        queue.append((target, depth + 1))

    return [Candidate(address=ip, domain=root) for ip in sorted(addresses, key=_ipv4_sort_key)]


def _ipv4_sort_key(value: str) -> tuple[int, int, int, int]:
    return tuple(int(part) for part in value.split("."))  # type: ignore[return-value]
