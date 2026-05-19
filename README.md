# ha-archive-search

Infrastructure-side search engine for archived Home Assistant versions.

`ha-archive-search` is a search and exploration toolkit designed for long-lived Home Assistant archives stored outside Home Assistant itself.

The project provides:

- a corpus search engine;
- a CLI search interface;
- a lightweight web application;
- Markdown export capabilities;
- Docker deployment support.

The system is designed to operate on historical Home Assistant snapshots produced and retained on external infrastructure such as NAS systems.

---

## Screenshots

### Structured search UI

Grouped rendering by version, file, and match occurrence.

![Structured search UI](docs/screenshots/search-ui.png)

### Structured Markdown export

Deterministic Markdown export suitable for audits, sharing, and LLM-assisted investigation.

![Structured Markdown export](docs/screenshots/markdown-export.png)

---

## Philosophy

Home Assistant is optimized for real-time automation and operational dashboards.

`ha-archive-search` addresses a different problem:

- historical exploration;
- forensic investigation;
- configuration archaeology;
- long-term auditability;
- large-scale textual search across archived versions.

The search system intentionally operates outside Home Assistant infrastructure.

---

## Governance and roadmap

The long-term project direction is documented in [`docs/roadmap.md`](docs/roadmap.md).

This roadmap is not a feature backlog. It defines:

- the project's positioning;
- architectural layers;
- explicit non-goals;
- accepted release sequence;
- known risks;
- the future archaeology doctrine.

Feature proposals and architectural changes should be evaluated against this document before implementation.

---

## Compact protocol

The compact engine output is formally versioned and validated.

Current protocol marker:

```text
# ha-archive-search compact v1
```

The compact protocol defines:

- stream grammar;
- compatibility guarantees;
- parser obligations;
- drift policy;
- breaking-change expectations.

The protocol remains:

- human-readable;
- grepable;
- shell-friendly;
- dependency-light;
- infrastructure-oriented.

Legacy compatibility remains intentionally supported through best-effort parser behavior.

---

## Integration contract

`ha-archive-search` operates on archives produced by [`ha-state-archive`](https://github.com/antoinevalentinHA/ha-state-archive).

The integration contract is the archive corpus layout, not a Python API.

The engine expects:

- a `versions/` directory containing extracted Home Assistant snapshots;
- one directory per snapshot;
- snapshot directories named `YYYY-MM-DD_HH-MM_<suffix>`.

Supported file types:

```text
.yaml  .yml  .json  .txt
.j2  .jinja  .jinja2
.md  .py  .js  .ts  .css  .html
```

No direct dependency on `ha-state-archive` Python code exists.

---

## Architecture

```text
Archive corpus
      │
      ▼
Engine (compact protocol v1)
      │
      ▼
Parser (ParsedResults)
      │
      ├── HTML renderer
      ├── Markdown renderer
      └── Future machine-oriented exports
```

The architecture is intentionally layered.

- The engine owns search semantics.
- The parser owns the compact protocol contract.
- Renderers perform structural presentation only.
- No renderer performs semantic inference.

---

## Markdown export

`POST /export` produces a structured Markdown document derived from the engine output. Layout:

- `## Query` — search parameters and export timestamp.
- `## Summary` — result count, version count, duration (engine footer). Always present: if the engine footer is not parsable, the block is emitted with a `Summary parsing: failed` diagnostic line.
- `## Results` — per-version sections, per-file subsections with occurrence counts, per-hit bullets.

File naming: `ha_archive_search_<slug>_<YYYY-MM-DD_HH-MM>.md`.

The export is generated in memory and streamed as `text/markdown; charset=utf-8`. No file is written on the host.

Context mode falls back to a raw fenced block under `## Results`. The `## Summary` block follows the same diagnostic rule.

Empty results: a single `_No results._` line under `## Results`. `## Summary` is still emitted, either nominally if the engine produced a zero-result footer, or with the diagnostic line otherwise.

---

## Validation

The project includes:

- parser compatibility tests;
- engine contract tests;
- renderer golden tests;
- doctrine drift validation;
- multi-version CI validation.

The compact protocol contract is intentionally validated across:

- engine emission;
- parser consumption;
- HTML rendering;
- Markdown rendering.

---

## Features

### Current

- recursive filesystem search;
- version-aware archive traversal;
- compact protocol v1;
- text-based filtering with documentation scope control;
- structured Markdown export;
- Docker deployment;
- doctrine validation;
- renderer golden validation.

### Planned

The planned evolution is governed by [`docs/roadmap.md`](docs/roadmap.md).

Current roadmap directions include:

- machine-oriented exports;
- bounded boolean search;
- version-range filtering;
- configuration archaeology.

The roadmap also documents rejected directions such as persistent indexing, MQTT integration inside the project, and platform-style API expansion.

---

## Deployment

The web application runs as a Docker container on the same infrastructure as the archive corpus (typically a NAS system). It is accessible over LAN and VPN. No public exposure is supported or intended.

---

## Synology DSM deployment

A dedicated Synology compose example is provided:

```text
docker/docker-compose.synology.yml
```

### Why a Synology-specific compose file exists

Many Synology DSM shared folders use restrictive ACLs which prevent
non-root container users from traversing mounted paths.

Typical error:

```text
[ha-archive-search] perimeter error:
[Errno 13] Permission denied: '/versions'
```

The Synology compose example explicitly runs the container as root:

```yaml
user: "0:0"
```

This avoids traversal failures on DSM-mounted shared folders.

Advanced users may replace this with a custom UID:GID mapping.

---

## Repository structure

```text
src/        source code
docker/     Dockerfile and Docker Compose configuration
docs/       domain vision, roadmap, and implementation contracts
tests/      protocol, parser, renderer, and doctrine validation
```

Documentation contracts and governance documents are located in `docs/`.

---

## License

GPL-3.0-only
