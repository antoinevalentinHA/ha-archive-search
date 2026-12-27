# ha-archive-search

[![GHCR](https://img.shields.io/badge/GHCR-container-blue)](https://github.com/antoinevalentinHA/ha-archive-search/pkgs/container/ha-archive-search)
[![Tests](https://github.com/antoinevalentinHA/ha-archive-search/actions/workflows/tests.yml/badge.svg)](https://github.com/antoinevalentinHA/ha-archive-search/actions/workflows/tests.yml)
[![Publish GHCR](https://github.com/antoinevalentinHA/ha-archive-search/actions/workflows/publish-ghcr.yml/badge.svg)](https://github.com/antoinevalentinHA/ha-archive-search/actions/workflows/publish-ghcr.yml)

Infrastructure-side search, export and audit tooling for Home Assistant configuration snapshots.

`ha-archive-search` is a search, inspection and export toolkit operating on extracted Home Assistant configuration corpora stored outside Home Assistant itself.

The project provides:

- a corpus search engine;
- a CLI search interface;
- a lightweight web application;
- Markdown export capabilities (compact and context modes);
- Docker deployment support.

The system operates on immutable extracted snapshots produced and retained on external infrastructure such as NAS systems. It does not access the Home Assistant runtime directly.

---

## Quick start

### 1. Get a corpus

This tool reads **extracted** snapshots. It cannot open Home Assistant backups
(`.tar` files): extract them with
[`ha-state-archive`](https://github.com/antoinevalentinHA/ha-state-archive),
which decrypts, versions and purges them. Any other way of producing the layout
below works too:

```text
versions/
├── 2026-12-01_04-45_first/
│   ├── configuration.yaml
│   └── automations.yaml
└── 2026-12-02_04-45_second/
    └── ...
```

To try it at once, copy your configuration into a directory named that way,
**without** `secrets.yaml`.

### 2. Start the web application

```bash
docker run --rm -p 127.0.0.1:8099:8099 \
  --user "$(id -u):$(id -g)" \
  -v /path/to/versions:/versions:ro \
  ghcr.io/antoinevalentinha/ha-archive-search:latest
```

Open <http://localhost:8099>. With Docker Compose, see
[`docker/docker-compose.yml`](docker/docker-compose.yml).

`--user` must be the user that owns the archive: files extracted from a backup
are often readable by their owner only.

### 3. Open it to your network, if needed

**The application has no authentication.** Whoever reaches the port reads the
whole archive, including credentials written in YAML files. The examples only
listen on the local machine. To use it from another device, replace `127.0.0.1`
by the LAN address of the server and restrict the port with a firewall, or use
an authenticating reverse proxy or a VPN. Never expose it to the Internet.

### Troubleshooting

| Message | Cause |
|---|---|
| `Versions directory not accessible` | The volume is not mounted on `/versions` |
| `no version available` | No directory is named `YYYY-MM-DD_HH-MM...` directly in the mounted directory |
| `cannot be read`, `Permission denied` | `--user` is not the owner of the archive. On Synology, see [below](#synology-dsm-deployment) |
| `Search too long` | Search the latest version only, or raise `HA_SEARCH_TIMEOUT` |

A search without the *All versions* option covers the latest version only.

---

## Screenshots

### Structured search UI

Grouped rendering by version, file, and match occurrence.

![Structured search UI](docs/screenshots/search-ui.png)

### Compact Markdown export

Deterministic Markdown export suitable for audits, sharing, and AI-assisted review.

![Compact Markdown export](docs/screenshots/markdown-export.png)

### Context Markdown export

Extended export with surrounding configuration context, optimised for AI-assisted workflows and deep inspection.

![Context Markdown export](docs/screenshots/markdown-context-export.png)

---

### Example JSONL export

```json
{"type":"header","format":"ha-archive-search-machine","version":"v1","emitted_at":"2026-05-20T14:45:40Z","query":{"text":"ha_shutdown_ups","text_raw":"ha_shutdown_ups","mode":"compact","grammar_version":null,"filters":{"version_range":null,"last_n":null,"date_prefix":null}}}
{"type":"match","version":"2026-05-20_12-12_Arsenal_v15.5_7ea5ab74","version_index":0,"file":"00_documentation_arsenal/changelog/changelogs/v12/v12_3.md","line_number":50,"content":"Le nouvel automatisme `ha_shutdown_ups` ferme la boucle qui manquait : quand","match_span":null}
{"type":"footer","match_count":1,"version_count":1,"file_count":1,"truncated":false,"elapsed_ms":1270}
```

---

## Philosophy

Home Assistant excels at real-time automation and operational dashboards.

`ha-archive-search` addresses a different problem space:

- infrastructure-side inspection;
- offline configuration analysis;
- large-scale textual search across extracted snapshots;
- audit-oriented workflows;
- AI-assisted configuration review;
- portable Markdown export.

The search system intentionally operates outside Home Assistant infrastructure. Historical exploration remains possible, but is no longer the primary positioning.

---

## Operational model

`ha-archive-search` sits at the end of a pipeline that begins inside Home Assistant:

```text
Home Assistant
    ↓ encrypted backups
ha-state-archive
    ↓ immutable extracted snapshots
ha-archive-search
```

`ha-archive-search` does not access the Home Assistant runtime directly. It operates exclusively on extracted snapshot corpora. This boundary is intentional and non-negotiable.

---

## Typical use cases

- locate entity references across snapshot versions;
- inspect dashboard and automation usage patterns;
- export configuration context for audits or incident review;
- investigate post-upgrade regressions against prior snapshots;
- feed AI-assisted configuration review workflows;
- analyze immutable extracted HA corpora offline.

---

## Governance and roadmap

The long-term project direction is documented in [`docs/roadmap.md`](docs/roadmap.md).

This roadmap is not a backlog. It defines:

- the project's positioning;
- architectural layers;
- explicit non-goals;
- accepted release sequence;
- known risks;
- future directions including configuration archaeology.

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
      ├── Compact Markdown renderer
      ├── Context Markdown renderer
      └── Machine-oriented JSONL export
```

The architecture is intentionally layered.

- The engine owns search semantics.
- The parser owns the compact protocol contract.
- Renderers perform structural presentation only.
- No renderer performs semantic inference.

---

## Markdown export

`POST /export` produces a structured Markdown document derived from the engine output.

### Compact export

Default export mode. Layout:

- `## Query` — search parameters and export timestamp.
- `## Summary` — result count, version count, duration (engine footer). Always present: if the engine footer is not parsable, the block is emitted with a `Summary parsing: failed` diagnostic line.
- `## Results` — per-version sections, per-file subsections with occurrence counts, per-hit bullets.

### Context export

Extended export mode. Produces surrounding configuration context for each match, optimised for AI-assisted review and deep inspection workflows.

Context mode falls back to a raw fenced block under `## Results`. The `## Summary` block follows the same diagnostic rule.

---

### JSONL export

Machine-oriented exports are available through the `/export` route using `format=jsonl`.

Example:

```bash
curl -X POST http://localhost:8099/export \
  -d "query=ha_shutdown_ups" \
  -d "format=jsonl"
```

The export format is line-oriented JSONL (`application/x-ndjson`) and is governed by `docs/contrat_machine_export.md`.

Current v0.5.0 implementation scope:

- compact single-term export;
- deterministic renderer from `ParsedResults`;
- RFC3339 UTC timestamps;
- golden snapshot coverage.

Boolean grammar, filters and `/stats` remain contractualized for future implementation.

---

File naming: `ha_archive_search_<slug>_<YYYY-MM-DD_HH-MM>.md`.

Markdown exports are streamed as `text/markdown; charset=utf-8`.

JSONL exports are streamed as `application/x-ndjson`. 

No file is written on the host.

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
- compact Markdown export;
- context Markdown export;
- machine-oriented JSONL export;
- Docker deployment;
- doctrine validation;
- renderer golden validation.

### Planned

The planned evolution is governed by [`docs/roadmap.md`](docs/roadmap.md).

Current roadmap directions include:

- bounded boolean search;
- version filters;
- `/stats` opt-in observability;
- version-range filtering;
- configurable audit workflows;
- configuration archaeology.

The roadmap also documents rejected directions such as persistent indexing, MQTT integration inside the project, and platform-style API expansion.

---

## Deployment

The web application runs as a Docker container on the same infrastructure as the archive corpus (typically a NAS system). It is accessible over LAN and VPN. No public exposure is supported or intended.

---

## Official container image

Official images are published through GitHub Container Registry (GHCR):

```text
ghcr.io/antoinevalentinha/ha-archive-search
```

GHCR images are the official deployment method for production usage.

Local Docker builds are intended primarily for development,
debugging and contribution workflows.

Available tags include:

- `latest`
- versioned releases (`v0.6.2`, etc.)

Images are published by hand after qualification: see [image releases](docs/image_release.md).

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

The Synology compose example runs the container as root by default, which avoids
traversal failures on DSM-mounted shared folders. That root can only read: its
privileges are dropped and its filesystem is read-only. Set `HSA_UID` and
`HSA_GID` to use an account that can read the archive instead.

### Access

The port only listens on the NAS itself. `http://NAS:8099` no longer answers from
another machine: use the HTTPS reverse proxy of DSM, with or without a password.
See [network access](docs/network_access.md).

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
