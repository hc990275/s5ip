# Upstream behavior review

Reviewed project: [onlyno999/Senflare-Senflare-IP](https://github.com/onlyno999/Senflare-Senflare-IP)

The review used a temporary shallow checkout at the current upstream snapshot as static reference only. Its files, Git objects, cached addresses, output data, and distinctive node-name text were not copied into this project.

## Behavior worth retaining as general product ideas

- Resolve addresses from a deliberately selected set of domains rather than mixing unrelated discovery sources.
- Filter non-public addresses before probing.
- Bound network timeouts and concurrency.
- Keep generated result formats separate from the collector's implementation.
- Offer manual CI execution and machine-readable output.

## Issues to address in an independent implementation

1. The reviewed Python source embeds an IP geolocation API token in a request URL. Remove credentials from source; this project has no geolocation API dependency.
2. Source configuration includes placeholder-looking hostnames and separately documented domain behavior. Require explicit user-supplied domains and validate them instead.
3. The fallback location lookup uses plain HTTP. Avoid location lookups entirely in the first version; DNS and test targets use HTTPS DoH plus caller-selected TCP checks.
4. Concurrent region collection repeatedly scans the future map for each input item. Associate each future with its candidate once and consume futures directly.
5. Bandwidth measurements fetch public test URLs without binding the request to the candidate address, so those values do not establish candidate-IP throughput. This project reports TCP reachability only and makes no bandwidth claim.
6. The workflow grants repository write permission and commits changing IP/cache outputs to the source branch. New CI is read-only test execution and does not commit runtime results.
7. README and workflow scheduling descriptions disagree. New docs describe the actual workflow and no recurring probe schedule is enabled.

## New design boundaries

- DoH response bytes, CNAME traversal depth, candidate count, worker count, timeout, and retry count are bounded.
- Only public IPv4 answers are probed; no app-level request payload is sent to candidate IPs.
- Result files use atomic replacement and stay out of version control.
- Unit tests replace DNS and sockets with deterministic fixtures.
- Node labels are generated neutral identifiers, not copied from upstream text.
