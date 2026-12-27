# Changelog

All notable changes to this project will be documented in this file.

---

## Unreleased

### Fixed

- A corpus located below a directory named `logs`, `temp` or `deps` gave no result, without any message. Directory exclusions now apply inside versions only.
- A single file that is not UTF-8 made the whole search fail.
- A line containing a form feed or a Unicode line separator was cut in results and exports.
- A version removed by retention during a search made it fail. It is skipped, with a warning.
- An unreadable file gave an empty error message.
- The searched text was written to the container logs. A search for a leaked password left it there. Only its length is logged.
- `HA_SEARCH_TIMEOUT` above 10 seconds had no effect. An engine timeout is reported as such (HTTP 504 instead of 502).
- `docker/docker-compose.yml` could not build the image.

### Added

- `docker/docker-compose.auth.yml`: password in front of the application, tested in CI.
- `HA_SEARCH_ALLOWED_HOSTS`: host names accepted by the application, against DNS rebinding.
- `docs/network_access.md`.

### Changed

- `docker/docker-compose.yml` uses the published image, listens on the local machine unless `HSA_BIND` is set, and requires `HSA_VERSIONS`. its filesystem is read-only.
- `docker/docker-compose.synology.yml` listens on the NAS only, and no longer on the whole network. Use the HTTPS reverse proxy of DSM, or set `HSA_BIND=0.0.0.0` to keep the former access. Its root user can only read.
- Images are published by hand, from a qualified candidate (`docs/image_release.md`). A tag no longer publishes anything.
- README: complete quick start, access warning, troubleshooting.
- CI builds the image for amd64 and arm64 and runs a search in it. Releases are published for both.

---

## [0.5.2] - 2026-05-21

### Fixed

- Return structured HTTP 502 responses when JSONL export is refused due to invalid engine output.
- Add end-to-end Flask coverage for JSONL export refusal handling.
- Align README JSONL examples with compact parser semantics after separator cleanup.

---

## [0.5.1] - 2026-05-21

### Fixed

- Reject JSONL export when compact engine output has no recognized footer.
- Reject JSONL export when the engine reports a timeout footer.
- Preserve compact hit content without leaking the structural separator space.
- Close the main webapp search form correctly.

### Changed

- Clarify that JSONL `version_index` is scoped to the emitted result stream.
- Align CLI case-sensitivity documentation with runtime behavior.
- Document `HA_SEARCH_DOCS_DIR` and CLI `--timeout`.
- Clarify Markdown and JSONL export headers.
- Align deferred contract statuses with v0.5.0 implementation scope.

### Added

- Add negative JSONL renderer tests for footer drift and timeout.
- Add CLI deprecation warning tests for `--regex`.
- Add repository line-ending normalization rules.

---

## [0.5.0] — 2026-05-20

Machine-oriented export foundation release.

This release introduces the first implemented machine-oriented export surface
for `ha-archive-search`.

The project now provides:
- deterministic JSONL export;
- structured machine-readable streaming;
- renderer-level JSONL golden validation;
- RFC3339 UTC timestamp normalization;
- explicit machine export contracts;
- webapp JSONL download integration.

The implementation remains intentionally constrained:
- compact single-term export only;
- no boolean orchestration;
- no version filters;
- no `/stats` endpoint yet.

The project continues to reject:
- semantic interpretation;
- ranking;
- historical inference;
- generalized REST APIs.

### Machine-oriented JSONL export

#### Webapp JSONL renderer

- `webapp.py`:
  added deterministic JSONL export through `/export`
  using `format=jsonl`.

The renderer:
- consumes the immutable `ParsedResults` model;
- emits line-oriented JSONL (`application/x-ndjson`);
- preserves engine authority;
- performs no semantic enrichment;
- emits stable object ordering.

The stream structure is governed by:

- `docs/contrat_machine_export.md`

Implemented stream objects:
- `header`
- `match`
- `footer`

#### JSONL UI integration

- `templates/index.html`:
  added dedicated `Download JSONL` export button.

The JSONL export remains:
- explicit opt-in;
- download-oriented;
- isolated from `/search`;
- non-REST by doctrine.

### Timestamp normalization

#### RFC3339 UTC emission

- `webapp.py`:
  JSONL `emitted_at` timestamps now use
  RFC3339 UTC normalization:

`2026-05-20T13:42:41Z`

This replaces the earlier human-oriented local timestamp format.

### Contract alignment

#### Machine export contract stabilization

- `docs/contrat_machine_export.md`:
  aligned with the implemented renderer semantics.

The contract now reflects:
- no `corpus_root` leakage;
- compact-only implemented scope;
- transport-layer error signaling;
- no partial JSONL streams;
- deterministic header semantics.

#### Webapp scope clarification

- `docs/contrat_webapp.md`:
  corrected to distinguish:
  - implemented v0.5.0 behavior;
  - separately contractualized future capabilities.

Boolean grammar, filters, validator orchestration,
and `/stats` remain future work at this stage.

#### CLI contract correction

- `docs/contrat_moteur_cli.md`:
  removed references to unimplemented CLI-native JSONL export.

The implemented JSONL surface in v0.5.0 is webapp-only.

### Validation

#### JSONL golden tests

- `tests/test_renderer_golden.py`:
  extended with deterministic JSONL snapshot validation.

Validated behaviors include:
- exact JSONL stream stability;
- per-line JSON validity;
- deterministic timestamp injection;
- compact-only enforcement;
- footer consistency.

### Architecture

The renderer architecture now formally consists of:

- HTML renderer;
- Markdown renderer;
- JSONL renderer;

all consuming the same immutable `ParsedResults` model.

No engine search semantics were modified.

---

## [0.4.0] — 2026-05-19

Compact protocol formalization release.

This release transforms the compact engine stdout format from an implicit
implementation detail into a formally versioned and validated protocol.

The project now defines:
- an explicit compact stream contract;
- in-stream protocol versioning;
- compatibility expectations for consumers;
- drift detection and validation tooling;
- renderer-level golden validation.

The compact format remains:
- human-readable;
- grepable;
- shell-friendly;
- dependency-light;
- infrastructure-oriented.

No search semantics were modified.

### Compact protocol contract

#### Formal compact stream specification

- `docs/contrat_moteur_cli.md`:
  compact output formally specified as protocol `v1`.

The contract now defines:
- compact hit line grammar;
- footer grammar;
- timeout and truncation variants;
- stream structure;
- stability guarantees;
- consumer obligations;
- breaking-change policy.

The compact stream marker is specified as:

`# ha-archive-search compact v1`

#### Correctness fixes in the specification

The contract now correctly documents:
- truncated footer wording:
  `out of at least N`
- timeout footer semantics;
- parser best-effort compatibility expectations.

### In-stream format versioning

#### Engine marker emission

- `engine.py`:
  compact mode now emits an explicit protocol marker as the first line
  of every compact stream:

`# ha-archive-search compact v1`

The marker is emitted:
- only in compact mode;
- before all result lines;
- before footer emission.

Context mode intentionally remains outside the compact protocol contract.

#### Webapp protocol consumption

- `webapp.py`:
  `parse_compact_output()` now explicitly consumes and validates
  the compact protocol marker.

Parser behaviors:
- `v1`:
  accepted silently.
- future versions (`v2+`):
  warning logged, best-effort parsing retained.
- missing marker:
  warning logged, legacy compatibility retained.
- malformed marker:
  warning logged, best-effort parsing retained.

The webapp remains intentionally non-authoritative:
- no semantic interpretation;
- no ranking;
- no inference;
- no historical correlation.

### Validation

#### Engine contract tests

- `tests/test_engine_compact_contract.py`:
  extended with protocol marker validation.

Validated behaviors include:
- compact marker emission;
- marker ordering;
- context-mode exclusion;
- compact line grammar stability;
- footer compatibility.

#### Renderer golden tests

- `tests/test_renderer_golden.py`:
  added stable renderer-level validation for:
  - structured Markdown export;
  - nominal HTML rendering.

The renderer validation intentionally avoids full-page HTML snapshot locking.
Only stable semantic rendering fragments are validated.

#### Doctrine drift detection

- `scripts/check_doctrine.py`:
  doctrinal drift detection introduced.

- `.pre-commit-config.yaml`:
  doctrine validation integrated into local workflows.

- `.github/workflows/doctrine.yml`:
  doctrine validation integrated into CI.

The doctrine guard validates prohibited doctrinal regressions in:
- contracts;
- roadmap;
- domain vision documents.

### Validation status

Validated through:
- local test suite;
- renderer golden tests;
- parser compatibility tests;
- doctrine CI validation;
- compact legacy compatibility parsing.

### Invariants preserved

- Search semantics unchanged.
- Engine authority preserved.
- No indexing introduced.
- No database introduced.
- No JSON protocol introduced.
- Context mode unchanged.
- No additional runtime dependency introduced.

The system intentionally remains:
- filesystem-based;
- infrastructure-side;
- protocol-light;
- audit-oriented;
- non-realtime.

---

## [0.3.2] — 2026-05-19

Infrastructure hardening release.

This release focuses on operational maturity and doctrinal consolidation.
No engine behavior or compact output contract was modified.

### Runtime maturity

#### Docker health monitoring

- `docker/Dockerfile`:
  native Docker `HEALTHCHECK` added against `/health`.
  - 30 s interval
  - Python stdlib only (`urllib.request`)
  - no additional runtime dependency (`curl`, `wget`, etc.)

Container runtime now exposes native Docker health state:
- `healthy`
- `unhealthy`

Validated on Synology DSM deployment.

#### Structured runtime logging

- `webapp.py`:
  introduced structured runtime logging using Python stdlib `logging`.

Runtime events now logged:
- `search_completed`
- `search_timeout`
- `search_internal_error`
- `parser_unrecognized_footer`

The parser now explicitly logs compact footer drift while preserving
non-failing parsing semantics (`summary=None`).

#### CI hardening

- GitHub Actions workflow upgraded from single-runtime validation
  to matrix validation:
  - Python 3.11
  - Python 3.12
  - Python 3.13

### Governance & doctrine

#### Version sourcing

- package version sourcing now centralized through
  `ha_archive_search._version`.

#### Roadmap consolidation

- added `docs/roadmap.md`:
  consolidated roadmap for releases `v0.3.2` → `v0.6.0`.

Roadmap formalizes:
- compact format contracts;
- machine-oriented exports;
- configuration archaeology direction;
- doctrinal non-goals.

#### Domain vision alignment

- `docs/vision_domaine.md` aligned with the roadmap doctrine:
  - positioning clarified;
  - layered architecture formalized;
  - distinction between operational search and future inferential archaeology layers documented.

### Validation

Validated on:
- local editable installs;
- GitHub Actions CI;
- Docker runtime;
- Synology DSM deployment;
- real Home Assistant archived corpora.

Validated runtime behaviors include:
- nominal compact parsing;
- truncated footer rendering;
- Markdown export generation;
- parser drift logging;
- Docker health probing.

### Invariants preserved

- `engine.py`: unchanged.
- Compact output format: unchanged.
- Search semantics: unchanged.
- No additional runtime dependency introduced.

The project intentionally remains:
- infrastructure-side;
- filesystem-based;
- dependency-light;
- non-indexed;
- non-cloud;
- non-realtime.

---

## [0.3.1] - 2026-05-18

### Fixed

- `webapp.py`: preserve trailing whitespace in parsed hit content. The compact parser no longer strips meaningful trailing spaces from the engine payload.
- `webapp.py`: preserve engine integrity footer signals for truncated and timeout searches.
  - `results truncated: ...` is now parsed as `Summary(status="truncated", ...)`.
  - `query timeout: ...` is now parsed as `Summary(status="timeout", ...)`.
  - `Summary parsing: failed` is now reserved for genuinely unrecognized footer drift.
- `templates/index.html`: render dedicated status badges for truncated and timeout summaries.

### Changed

- `webapp.py`: `Summary` now carries explicit footer status metadata:
  - `status`
  - `count`
  - `total`
  - `versions`
  - `duration`
  - `raw_footer`
- `docs/contrat_webapp.md`: aligned the webapp doctrine with the v0.3 structured rendering model.
- `docs/vision_domaine.md`: removed outdated statements describing Markdown export as a raw minimal envelope.

### Unchanged

- `engine.py`: no change.
- No new CLI flag, output mode, or dependency.
- Search semantics remain engine-owned.
- Webapp parsing remains structural only: no ranking, filtering, inference, or historical correlation.

---
## [0.3.0] — 2026-05-18

### Changed

#### Webapp — Markdown export (breaking format change)

- `webapp.py`: `/export` now produces a **structured Markdown** document.
  - `## Query` block: term, mode, latest, all-versions, documentation scope, export date.
  - `## Summary` block: result count, version count, duration. If the engine footer is not parsable, the block is still emitted with a diagnostic line `- Summary parsing: failed` (observability over silence).
  - `## Results` block: per-version `###` headings, per-file `####` headings with occurrence count, per-hit bullet list (`- **L<line>** — <content>`).
  - Empty result set rendered as `_No results._` under `## Results`.
  - Context mode preserves a raw fenced fallback under `## Results`.
- `webapp.py`: `build_markdown_export()` rewritten to consume `ParsedResults`.
- `webapp.py`: new helpers `render_markdown_query()`, `render_markdown_summary()`, `render_markdown_results()`.
- `webapp.py`: `markdown_inline_code()` generalized to handle arbitrary-length backtick runs in payloads.
- `webapp.py`: footer line `Export generated by ha-archive-search v<version>` now includes the package version.
- Query block field renamed: `Context: yes/no` → `Mode: compact/context`.

#### Webapp — typed internal model

- `webapp.py`: introduction of frozen dataclasses as the contract between `parse_compact_output()` and renderers.
  - `Hit(line: int, content: str)`.
  - `FileResult(path: str, hits: tuple[Hit, ...])`.
  - `VersionResult(version: str, files: tuple[FileResult, ...])`.
  - `Summary(count: int, versions: int, duration: str)`.
  - `ParsedResults(versions: tuple[VersionResult, ...], summary: Summary | None)`.
- `webapp.py`: `parse_compact_output()` now returns `ParsedResults` instead of `tuple[dict | None, dict | None]`. Empty result set returns `ParsedResults(versions=(), summary=...)`, no `None` sentinel.
- `templates/index.html`: adapted to consume `ParsedResults`. HTML output strictly identical to v0.2.0 on equivalent inputs (non-regression test).
- `__init__.py`: dataclasses re-exported for testability under an explicit *internal model, no backward compatibility guarantee before v1.0* marker.

### Added

- Shared use of `parse_compact_output()` and the typed model across `/search` and `/export`. Both routes consume the same parser output; any engine-side wording drift affects both consistently and visibly.
- Diagnostic observability for footer parse failure: `Summary parsing: failed` rendered in Markdown export (HTML badge row remains silent for now; deferred).

### Unchanged

- `engine.py`: no change. No new CLI flag, no new output format, no JSON mode.
- `/export` HTTP contract: route, validation rules, file naming, headers, error codes — all preserved.
- `/search` HTTP and visual contract: DOM output strictly identical to v0.2.0.
- Engine authority: webapp adds no grep logic, no filtering, no ranking, no historical correlation.

### Contract

- `docs/contrat_webapp.md`: amended. Markdown export section rewritten. v1 non-goal "structured export" removed. Renderer doctrine reformulated: structural aggregation (grouping, counting per file) is admitted; semantic or historical inference remains forbidden.
- Historical intelligence (first-seen / last-seen / multi-version diff) remains explicitly out of scope.

---

## [0.2.1] — 2026-05-17

### Added

#### Docker / Deployment

- `docker/docker-compose.synology.yml`
  - Dedicated Synology DSM deployment example.
  - Documents DSM ACL traversal limitations on mounted shared folders.
  - Explicit `user: "0:0"` compatibility override for restrictive DSM ACL environments.

### Changed

#### Documentation

- `README.md`
  - Added Synology DSM deployment section.
  - Documented typical `/versions` permission failure on DSM systems.
  - Clarified rationale for root container execution on DSM deployments.

---

## [0.2.0] — 2026-05-17

### Added

#### Webapp

- `webapp.py`: `parse_compact_output()` — structured parser for compact engine stdout.
  - Parses each match line via `COMPACT_LINE_RE` into a `{version → {path → [hits]}}` hierarchy.
  - Parses footer line via `SUMMARY_RE` into `{count, versions, duration}` summary dict.
  - Returns `(None, summary)` on empty result set; webapp falls back to raw `&lt;pre&gt;` block.
  - Context mode (`--mode context`) bypasses parser; raw fallback applies.
- `webapp.py`: `COMPACT_LINE_RE`, `SUMMARY_RE` — compiled regex constants for stdout parsing.
- `webapp.py`: `parsed` and `summary` passed to template on every search response.
- `templates/index.html`: structured result renderer.
  - KPI badge row: result count, version count, duration.
  - Per-version block with monospace header.
  - Per-file collapsible `&lt;details&gt;` block with occurrence count.
  - Per-match hit row: line number + content, no horizontal scroll.
  - Mobile-first layout: adaptive grid, block summary on narrow viewport.
  - Raw `&lt;pre&gt;` fallback preserved for context mode and unparsable output.

### Changed

- Result rendering: compact mode now produces structured HTML instead of raw stdout dump.
- No engine changes. No new dependencies.

---

## [0.1.0] — 2026-05-16

Initial release.

### Added

#### Engine

- `src/ha_archive_search/engine.py`: bounded CLI search engine for archived Home Assistant versions.
  - Nominal backend: ripgrep (`rg`), automatic fallback to GNU grep with explicit warning.
  - Version resolution: `--latest` (default), `--version <prefix>`, `--all-versions`.
  - Documentation scope control: `--exclude-docs`, `--docs-only`.
  - Output modes: `compact` (default), `context`.
  - Perimeter guard: all paths verified against `VERSIONS_ROOT` via `os.path.realpath()` before any read.
  - Result bounds: configurable with server-enforced hard ceilings (results: 2000, context: 50 lines, timeout: 30 s).
  - Color output: automatic TTY detection via `sys.stdout.isatty()`. No user flag.
  - Exit codes: `0` (ok), `1` (usage error), `2` (environment error), `3` (timeout).
  - stdlib only. No third-party dependency.

#### Webapp

- `src/ha_archive_search/webapp.py`: Flask presentation layer consuming the CLI engine via `subprocess`.
  - Routes: `GET /` (form), `POST /search` (search), `POST /export` (Markdown download), `GET /health` (status JSON).
  - Server-side validation: query length, mutual exclusion of `--exclude-docs` / `--docs-only`, mutual exclusion of `--latest` / `--all-versions`.
  - Markdown export: minimal envelope around exact engine stdout. No parsing, no reformatting.
  - Mono-process threading lock with explicit multi-worker warning.
  - No client-side JavaScript. No application authentication. HTTP only (LAN/VPN perimeter).
- `src/ha_archive_search/templates/index.html`: server-rendered search form.
  - Fields: query, context mode, latest only, all versions, exclude documentation, documentation only.
  - Results rendered as raw `<pre>` block — engine stdout displayed as-is, no parsing.
  - Error block for validation and engine errors.
  - Responsive layout. No JavaScript.

#### Package

- `src/ha_archive_search/__init__.py`: minimal public surface — `Match`, `SearchResult`, `main`, `__version__`.
- `pyproject.toml`: installable package with entry point `ha-archive-search = ha_archive_search.engine:main`.

#### Docker

- `docker/Dockerfile`: Python 3.11-slim image with ripgrep installed. Built via `pip install .`, served via `python3 -m ha_archive_search.webapp`.
- `docker/docker-compose.yml`: single-service stack, `versions/` mounted read-only. `HA_SEARCH_CLI` points to the installed entry point `/usr/local/bin/ha-archive-search`.

#### Documentation

- `README.md`: project overview, philosophy, integration contract, architecture, features, deployment.
- `docs/vision_domaine.md`: domain vision — invariants, architecture by phase, security surface, non-goals.
- `docs/contrat_moteur_cli.md`: CLI engine contract — backend, version resolution, perimeter guards, output format, exit codes.
- `docs/contrat_webapp.md`: webapp contract — routes, form validation, Markdown export, UI invariants, Docker boundary. Includes Synology DSM/ACL deployment note.
