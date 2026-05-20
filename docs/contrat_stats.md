# Contract — Stats endpoint (v1)

**Document type**: layer contract
**Status**: consolidated draft, ready for v0.5.0 implementation
**Last revision**: 2026-05-20
**Audience**: maintainers, webapp implementers, operators reading the endpoint
**Companion documents**: `roadmap.md` §3, §8 (v0.5.0); `contrat_webapp.md`; `contrat_moteur_cli.md`; `contrat_machine_export.md`; `contrat_search_grammar.md`; `contrat_filtres.md`

This contract governs the `/stats` endpoint introduced in v0.5.0. It defines what is collected, what is exposed, the opt-in semantics, the invariants that prevent drift into activity tracking, and the JSON schema. It is webapp-only.

---

## 1. Purpose

A long-lived deployment benefits from a minimal visibility into its own operational state: how many requests have been served, how many failed, how long they took. This information is operational, not observational: it tells an operator whether the service is functioning, not what users have searched for.

The `/stats` endpoint exposes a small set of aggregated counters since process start. It is the thermometer of the service, not its journal.

This contract is deliberately strict. It refuses every extension that would turn `/stats` into a query log, an activity tracker, or a per-request audit trail. These refusals are listed explicitly in §3 as invariants and in §10 as non-scope.

---

## 2. Scope and non-scope

**In scope.**

- A single HTTP endpoint, `GET /stats`, returning a JSON snapshot.
- Aggregated counters since process start (resets on restart, no persistence).
- A closed set of dimensions for breakdowns: status, mode, output format.
- Duration aggregates: min, max, avg in milliseconds.
- An opt-in via environment variable, gating both collection and exposure.
- A contract version field in the JSON response.

**Out of scope.**

- Per-request records of any kind. No list of recent queries, even if the query text is omitted.
- Per-request timestamps.
- Query text, file paths, version identifiers, client identifiers (IP, user agent, session).
- Percentile distributions (p50, p95, …). Min/max/avg only in v1.
- Sliding windows or time buckets. Process-start counters only in v1.
- Histograms or full duration series.
- Persistence to disk. The counters live exclusively in process memory.
- Export of historical data through `/stats` or any other endpoint.
- CLI exposure of stats. The CLI has its own footer (`contrat_moteur_cli.md`); no aggregated counters at the CLI surface in v1.
- Authentication or per-caller access control on `/stats`. The endpoint inherits the LAN/VPN-only network boundary of the rest of the webapp (`contrat_webapp.md` *Network exposure*).
- Prometheus, OpenMetrics, or any structured observability format. The endpoint emits plain JSON; integration with observability stacks is out of scope.

---

## 3. Invariants

The following invariants are non-negotiable. They define the line between operational visibility and activity tracking, and they are the reason this contract exists.

> `/stats` exposes the aggregated state of the process. It never exposes identifiable activity.

> No query text appears in the endpoint output. Neither the raw input (`text_raw`) nor the canonical form (`text`) is collected, stored, or exposed.

> No file path is collected, stored, or exposed.

> No version identifier is collected, stored, or exposed.

> No client identifier is collected, stored, or exposed. This includes IP addresses, user agents, session identifiers, headers, and any field that could be used to attribute a request to a caller.

> No per-request timestamp is collected, stored, or exposed. Counters are integers; durations are integers. Timestamps are absent from the data model.

> No historical list of requests is maintained, even with all identifying fields stripped. The data model has no "recent requests" structure.

> No data crosses the process boundary except through the `/stats` endpoint itself. No log file, no disk write, no IPC.

> The set of dimensions is closed. `requests_by_status`, `requests_by_mode`, and `requests_by_output_format` carry exactly the values defined in §5. Adding a new dimension or a new value to an existing dimension is a breaking change requiring a contract version bump.

> Collection and exposure are jointly opt-in. When the opt-in is off, no counter is incremented and the endpoint responds with HTTP 404.

> Counters reset on process restart. No persistence, no checkpointing, no recovery.

> `/stats` itself is not counted. The endpoint does not contribute to any counter. This is required to prevent observer-effect drift in the metrics.

---

## 4. Opt-in

The endpoint and the underlying collection are jointly controlled by a single environment variable:

```text
HA_SEARCH_STATS_ENABLED
```

Accepted values: `1`, `true`, `yes` (case-insensitive) enable the feature. Any other value, or the variable being unset, disables the feature. The default is **disabled**.

When disabled:

- No counter is incremented at any point during request processing.
- The `/stats` route responds with **HTTP 404 Not Found**, identical to any unknown route. The response body is the standard HTML 404 of the webapp.
- No log line is emitted on `/stats` access. The endpoint is invisible.

When enabled:

- Counters are incremented per the rules in §5.
- The `/stats` route responds with **HTTP 200** and the JSON document defined in §6.
- The activation state is reflected in the response itself via the `collection_enabled` field (always `true` when the endpoint is reachable; the field exists to make the contract self-describing for consumers).

The opt-in is evaluated once at process startup. Toggling the environment variable at runtime has no effect until restart. This is a deliberate design choice: it makes the activation state stable across the process lifetime and avoids race conditions between the collection and the exposure paths.

---

## 5. Counters

The data model maintained by the webapp consists of the following counters, all initialized to zero at process startup and all incremented per the rules below.

### 5.1 Request totals

| Counter | Increment rule |
|---|---|
| `requests_total` | incremented once per inbound request to `/search` or `/export` that reaches the request handler |

`/stats` requests are excluded by §3. `/health` requests are excluded (they are unrelated to search activity). `/` (GET form) requests are excluded.

### 5.2 Status breakdown

`requests_by_status` is an object with exactly five fields, all integers, all initialized to zero:

| Field | Definition |
|---|---|
| `nominal` | request completed with full results (zero or more matches), no truncation, no timeout, no error |
| `truncated` | request completed with partial results due to a documented contractual limit (per-call `--max-results` ceiling) |
| `timeout` | request interrupted by timeout (`HA_SEARCH_TIMEOUT` or per-call timeout) |
| `validation_error` | request refused before engine invocation: form validation, boolean grammar rejection (`contrat_search_grammar.md` §9), filter rejection (`contrat_filtres.md` §9) |
| `engine_error` | engine exit code non-zero, excluding timeout (timeout is its own category) |

Invariant: `requests_total == sum(requests_by_status.values())` always holds. This is testable in the validation suite.

`nominal` includes the zero-result case (a valid query that found no matches is nominal, not an error).

### 5.3 Mode breakdown

`requests_by_mode` is an object with exactly two fields:

| Field | Definition |
|---|---|
| `compact` | request used a single-term query (`mode=compact` per `contrat_webapp.md` *Mode field*) |
| `boolean` | request used the boolean grammar (`mode=boolean`) |

The mode is determined from the request form, not from the post-parse result. A request that submitted `mode=boolean` but failed boolean grammar validation contributes to `requests_by_mode.boolean` and to `requests_by_status.validation_error`.

Invariant: `requests_total == sum(requests_by_mode.values())`.

### 5.4 Output format breakdown

`requests_by_output_format` is an object with exactly three fields:

| Field | Definition |
|---|---|
| `html` | request served via `/search` (HTML response, the default search interaction) |
| `md` | request served via `/export?format=md` (Markdown download) |
| `jsonl` | request served via `/export?format=jsonl` (JSONL download) |

The output format is determined from the route and form parameter, not from the response actually delivered. A request to `/export?format=jsonl` that failed validation contributes to `requests_by_output_format.jsonl` and to `requests_by_status.validation_error`.

Invariant: `requests_total == sum(requests_by_output_format.values())`.

### 5.5 Engine calls

| Counter | Increment rule |
|---|---|
| `engine_calls_total` | incremented once per `subprocess.run()` invocation of the engine |

In `compact` mode, this counter is incremented once per request. In `boolean` mode, this counter is incremented N times per request, where N is the number of distinct positive and negative leaves in the parsed query (per `contrat_search_grammar.md` §8.1, with leaf memoization within a single query).

Failed engine invocations (timeout, non-zero exit) still count. Validation errors that prevent engine invocation do not count.

`engine_calls_total ≥ requests_by_status.nominal + requests_by_status.truncated + requests_by_status.timeout + requests_by_status.engine_error` always holds. The strict equality holds only if no boolean query was ever served.

### 5.6 Result aggregates

| Counter | Increment rule |
|---|---|
| `matches_total` | cumulative count of all match lines emitted across all successful requests |
| `files_total` | cumulative count of distinct (version, file) pairs touched across all successful requests |
| `versions_total` | cumulative count of distinct versions touched across all successful requests |

"Successful" here means `nominal` or `truncated`. Timeouts and errors do not contribute (they have no well-defined match count).

`files_total` and `versions_total` count occurrences per request, not unique values across the whole process. A file touched by three requests contributes three to `files_total`. This is deliberate: maintaining global uniqueness sets would require storing identifiers, violating §3.

### 5.7 Duration aggregates

`duration_ms` is an object with exactly three fields:

| Field | Definition |
|---|---|
| `min` | minimum observed duration in milliseconds across all completed requests |
| `max` | maximum observed duration in milliseconds across all completed requests |
| `avg` | arithmetic mean of duration in milliseconds across all completed requests, rounded to integer |

"Completed" means the request handler ran to completion (a response was emitted, with any status). Requests interrupted by external causes (client disconnect) are not counted.

Implementation note: `avg` is maintained as an incremental running mean, which requires storing only `requests_total` and a running sum (or the previous mean and a count). It does not require keeping the per-request series.

Initial values: when `requests_total == 0`, the `duration_ms` object is emitted as `{"min":0,"max":0,"avg":0}`. The contract explicitly defines this case to remove ambiguity for early consumers.

---

## 6. JSON response shape

The response to `GET /stats` (when enabled) is a JSON object with the following fixed shape:

```json
{
  "stats_contract_version": "v1",
  "scope": "process",
  "collection_enabled": true,
  "requests_total": 142,
  "requests_by_status": {
    "nominal": 130,
    "truncated": 10,
    "timeout": 1,
    "validation_error": 1,
    "engine_error": 0
  },
  "requests_by_mode": {
    "compact": 120,
    "boolean": 22
  },
  "requests_by_output_format": {
    "html": 100,
    "md": 30,
    "jsonl": 12
  },
  "engine_calls_total": 164,
  "matches_total": 8240,
  "files_total": 410,
  "versions_total": 86,
  "duration_ms": {
    "min": 12,
    "max": 1840,
    "avg": 233
  }
}
```

### 6.1 Top-level field ordering

The fields are emitted in the exact order shown above. This is required for byte-deterministic response testing, mirroring the discipline of `contrat_machine_export.md` §5.

### 6.2 Sub-object field ordering

Within each sub-object, fields are emitted in the order shown in §5:

- `requests_by_status`: `nominal`, `truncated`, `timeout`, `validation_error`, `engine_error`
- `requests_by_mode`: `compact`, `boolean`
- `requests_by_output_format`: `html`, `md`, `jsonl`
- `duration_ms`: `min`, `max`, `avg`

### 6.3 Field semantics

| Field | Type | Notes |
|---|---|---|
| `stats_contract_version` | string, literal `"v1"` in this contract | always present, see §8 |
| `scope` | string, literal `"process"` in v1 | reserved for future scope qualifiers; in v1 always `"process"`, indicating counters reset at process start |
| `collection_enabled` | boolean | always `true` when the endpoint is reachable (the disabled case responds 404, not a JSON with `false`) |

The `scope` field is reserved. In v1, its value is fixed. It exists to allow future versions of the contract to expose different aggregation scopes (e.g., `"window_24h"`) without re-shaping the response. A consumer must check `stats_contract_version`, not `scope`, to determine compatibility.

### 6.4 HTTP details

- **Status code**: 200 on success, 404 when the feature is disabled.
- **Content-Type**: `application/json; charset=utf-8`.
- **Cache-Control**: `no-store`. The response is a snapshot and must not be cached by intermediaries.
- **Body**: the JSON object defined above, compact form (no pretty-printing), trailing newline.

No streaming. The response is small (always under 1 KB) and is generated in memory.

---

## 7. Increment semantics

Counters are incremented at well-defined points in the request lifecycle. The validation suite (§11) asserts each increment point.

### 7.1 Request lifecycle

1. **Inbound request received** by the Flask handler for `/search` or `/export`.
2. **Mode and output format determined** from the form. Increment `requests_by_mode.<mode>` and `requests_by_output_format.<format>` at this point, before validation.
3. **Form validation, filter validation, query validation** per `contrat_webapp.md` §B.3.
   - If any validation fails: increment `requests_by_status.validation_error`. Increment `requests_total`. Record duration. **End of lifecycle.**
4. **Engine invocation(s)** per `contrat_search_grammar.md` §8 (one or more, mono-term each).
   - Each `subprocess.run()` increments `engine_calls_total` regardless of outcome.
5. **Response finalization**.
   - If timeout: increment `requests_by_status.timeout`.
   - Else if non-zero engine exit: increment `requests_by_status.engine_error`.
   - Else if results truncated by per-call ceiling: increment `requests_by_status.truncated`.
   - Else: increment `requests_by_status.nominal`. Increment `matches_total`, `files_total`, `versions_total` with the per-request counts.
6. **`requests_total` incremented** at end of lifecycle, regardless of status.
7. **Duration recorded** at end of lifecycle, updating `duration_ms.min`, `duration_ms.max`, and the running mean.

### 7.2 Atomicity

Counter updates are performed under the same internal lock that protects the single-worker Flask invariant (`contrat_webapp.md` §Engine integration). A migration to a multi-worker server would require revisiting this point.

### 7.3 Overflow

Counters are Python integers (arbitrary precision). No wrap-around. The contract does not specify a maximum value; for practical purposes, a process that overflows native integer types is not expected within the v1 horizon.

---

## 8. Versioning

The stats contract is versioned independently of all other v0.5.0 contracts.

The current version is **v1**. Future versions follow the same discipline as the other contracts.

**Breaking changes** require a version bump (`v2`, `v3`, …):

- adding, removing, or renaming a top-level field;
- adding, removing, or renaming a sub-object field;
- changing the type of any field;
- changing the meaning of any counter (e.g., redefining what counts as `truncated`);
- changing the increment lifecycle in a way that alters reported counts;
- changing the opt-in semantics (e.g., separating collection and exposure into two variables).

**Non-breaking changes** require no version bump but must appear in the changelog:

- documentation clarifications (this file, examples);
- internal implementation changes preserving the observed response byte-for-byte;
- adjustments to error category mapping for `validation_error` as new error categories are added in `contrat_search_grammar.md` or `contrat_filtres.md` (the stats contract aggregates these; the aggregation rule is in §5.2).

The version is declared inline in the response (`stats_contract_version`). A consumer that does not recognize the declared version should refuse the response, not attempt graceful degradation. There is no auto-negotiation.

---

## 9. Security and privacy

The endpoint is governed by the same network boundary as the rest of the webapp: LAN or VPN only, never publicly exposed (`contrat_webapp.md` *Network exposure*).

No authentication is required. The deployment context provides the boundary.

The endpoint cannot be used to infer activity at the per-request level:

- counters are aggregated; no individual request is identifiable from the response;
- no timestamp is exposed; observation rate cannot establish a per-request timeline;
- no dimension carries identifying content (query text, IP, file path, version identifier).

A caller polling `/stats` at high frequency can derive a count-over-time signal (by differencing successive snapshots), but this signal is at the level of aggregated counters, not at the level of identifiable requests. This is acceptable: it is the level of visibility the endpoint is designed to provide.

The endpoint emits `Cache-Control: no-store` (§6.4) to prevent intermediary caching that could expose stale snapshots to unrelated callers.

---

## 10. Boundaries

This contract governs the `/stats` endpoint and its underlying counter collection. It does not govern:

- **The general webapp HTTP surface.** `/stats` is one route among others; the rest is in `contrat_webapp.md`.
- **The CLI surface.** No stats are exposed by the CLI in v1.
- **Log file output.** Webapp logs go to Docker stdout/stderr per `contrat_webapp.md`; the stats endpoint does not write logs, does not read logs, and does not derive any data from logs.
- **External observability stacks.** Prometheus, OpenMetrics, Grafana, and similar are out of scope. The endpoint emits plain JSON. An operator wishing to integrate with such a stack must write a translation adapter outside the webapp; the webapp itself does not produce observability protocol output.
- **The archaeology layer.** v0.6.0 archaeology has no interaction with `/stats`. If archaeology introduces its own metrics, they will be governed by a separate contract.

---

## 11. Validation

The v0.5.0 validation surface for this contract includes:

- **Opt-in tests**: with `HA_SEARCH_STATS_ENABLED` unset or set to any disabling value, `/stats` returns HTTP 404 and no counter is incremented even after `/search` and `/export` invocations.
- **Counter increment tests**: for each request lifecycle path in §7.1, the expected counter increments are observed and no others. This includes a separate test for each status (`nominal`, `truncated`, `timeout`, `validation_error`, `engine_error`).
- **Invariant tests**: after a batch of mixed requests, `requests_total == sum(requests_by_status.values()) == sum(requests_by_mode.values()) == sum(requests_by_output_format.values())`.
- **JSON schema tests**: the response validates against a JSON Schema (`schemas/stats_v1.schema.json`) checked into the repository.
- **Field ordering tests**: the response is byte-identical to a golden fixture for a known counter state, modulo numeric values.
- **No-leak tests**: the response is inspected for forbidden content. The validation suite asserts that the response body never contains any of: a substring resembling a file path (`/`, `\\`, file extensions from `contrat_moteur_cli.md`); a version identifier matching the ISO prefix `YYYY-MM-DD_HH-MM`; an HTTP header value passed in test; a known query string injected into a prior request.
- **Reset test**: after a process restart (or its in-test equivalent), all counters are zero.
- **`/stats` self-exclusion test**: hitting `/stats` does not increment any counter.
- **Duration aggregation test**: for a series of requests with known durations, `min`, `max`, and `avg` are exact.
- **Concurrency test**: under the single-worker assumption, concurrent requests produce the same total as a sequential run (since the lock serializes them).

---

## 12. Amendment

Amendments to this contract follow the discipline defined in `roadmap.md` §13. Any change to §3 (invariants), §5 (counters), §6 (response shape), §7 (increment semantics), or §8 (versioning) requires:

- a documented justification in the commit message;
- a version bump if the change is breaking per §8;
- an update to the validation suite (§11);
- a corresponding entry in the changelog.

Non-doctrinal clarifications (typography, examples, cross-references) may be amended without version bump.

---

## Appendix A — Disabled response (for illustration)

When `HA_SEARCH_STATS_ENABLED` is unset or disabled, the response is the standard webapp 404. It is not a JSON document and not customized for the stats endpoint:

```http
HTTP/1.1 404 Not Found
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="en">
<title>404 Not Found</title>
<h1>Not Found</h1>
<p>The requested URL was not found on the server.</p>
</html>
```

The intent is that a caller probing `/stats` on a deployment with stats disabled cannot distinguish the endpoint from any other unknown route. This is a deliberate property: a disabled `/stats` is invisible.

---

## Appendix B — Empty response (for illustration)

Immediately after process startup, with stats enabled and before any request has been served, `/stats` returns:

```json
{
  "stats_contract_version": "v1",
  "scope": "process",
  "collection_enabled": true,
  "requests_total": 0,
  "requests_by_status": {
    "nominal": 0,
    "truncated": 0,
    "timeout": 0,
    "validation_error": 0,
    "engine_error": 0
  },
  "requests_by_mode": {
    "compact": 0,
    "boolean": 0
  },
  "requests_by_output_format": {
    "html": 0,
    "md": 0,
    "jsonl": 0
  },
  "engine_calls_total": 0,
  "matches_total": 0,
  "files_total": 0,
  "versions_total": 0,
  "duration_ms": {
    "min": 0,
    "max": 0,
    "avg": 0
  }
}
```

This is the canonical zero-state response. The validation suite asserts byte-identity with this fixture on a fresh process.

---

## Appendix C — Document history

| Date | Version | Change |
|---|---|---|
| 2026-05-20 | 0.1 | Initial draft. Companion to `roadmap.md` §8 v0.5.0 scope. Last v0.5.0 contract produced. |
