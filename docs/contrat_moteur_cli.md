# ha-archive-search — CLI engine contract

**Domain**: External tooling / Archive search
**Status**: Active — implemented and validated
**Nominal backend**: ripgrep (`rg`)
**Parent document**: `vision_domaine.md`
**Sibling document**: `contrat_webapp.md`

---

## Purpose

This contract defines the implementation decisions of the CLI engine (`engine.py`):

- search backend;
- internal structure;
- version resolution;
- perimeter guards;
- result bounds;
- output format;
- CLI interface.

This contract is enforceable: any implementation that deviates from a point here must either be corrected or produce an explicit amendment.

---

## Position in the architecture

```text
ha-archive-search (vision)
  └── Phase 1 — CLI backend engine       ← THIS CONTRACT
        └── engine.py
  └── Phase 2 — Docker webapp
        └── official consumer of the CLI engine
```

Phase 1 is strictly a backend engine. It is not a user interface. It validates filtering logic, query grammar, and result bounds before packaging as a Phase 2 service.

---

## Invariants

Inherited from the parent contract. Restated here because they govern all technical decisions below.

- **Read-only**: no write to `versions/`, to Home Assistant, or to the archive pipeline.
- **Bounded perimeter**: strict confinement to `versions/`. Verified at every execution.
- **No free shell**: the query is never interpreted as a system command.
- **No public exposure**: Phase 1 is a local tool only.
- **Bounded results**: result count, context depth, and duration are server-enforced hard limits.
- **Engine authority**: the CLI engine remains the functional authority. The webapp never reimplements search logic. All search passes through the engine. No grep logic is duplicated on the Flask side.

---

### Mono-term scope

The CLI engine accepts a single search term per invocation. Boolean composition (`AND`, `OR`, `NOT`, parentheses) is **not** part of the CLI surface and never will be in the v1 contract. Boolean queries are orchestrated exclusively by the webapp, which decomposes them into multiple mono-term engine invocations and composes the results client-side. See `contrat_search_grammar.md` §8.1.

The same separation applies to version filters (`version_range`, `last_n`, `date_prefix`). These are pre-search filters orchestrated by the webapp; the CLI engine receives only the version selection it has always accepted (`--latest`, `--version`, `--all-versions`). See `contrat_filtres.md` §10.

The CLI engine remains the single source of truth for substring matching against a single term in a single version scope. Composition lives elsewhere.

---

## Search backend

### Doctrine

The backend is an **internal implementation detail**, not a user-facing feature.

| Backend        | Status                      |
|----------------|-----------------------------|
| `ripgrep` (`rg`) | nominal                   |
| GNU `grep`     | compatibility fallback      |

### Automatic selection

At startup:

- detect `rg` in `PATH`;
- if present → nominal backend;
- if absent → fallback to `grep` with an **explicit warning on stderr**:

```text
[ha-archive-search] warning: ripgrep unavailable, grep fallback activated
```

The warning is not suppressible. It documents the deviation from the nominal backend.

### No user flag

The contract explicitly excludes any flag such as `--backend rg|grep`:

- no unnecessary CLI surface;
- no user/implementation coupling;
- no permanent debug API.

Functional behavior must be **identical** between both backends. Any observable functional difference is a bug in the adapter, not a feature.

---

## Script architecture

### Structure

```python
engine.py
  │
  ├── main()
  │     ├── parse_args()
  │     ├── select_backend()           ← rg or grep
  │     ├── resolve_versions()         ← --latest / --version / --all-versions
  │     ├── build_path_filters()       ← --exclude-docs / --docs-only
  │     ├── enforce_perimeter()        ← invariant: paths ⊂ versions/
  │     ├── run_search()               ← UNIQUE subprocess boundary
  │     ├── format_output()            ← compact / context
  │     └── print_footer()             ← counters + truncation
  │
  └── constants
        ├── VERSIONS_ROOT
        ├── EXTENSIONS
        ├── EXCLUDED_DIRS
        └── LIMITS
```

### Principles

- **Single-file** in Phase 1.
- **No class**, no framework. Pure functions, data flowing through parameters and return values.
- **No mutable global state**.
- **`run_search()` is the only function that invokes `subprocess`**. It is the unique boundary toward the system and the unique point where the *no free shell* invariant is technically enforced.
- **`enforce_perimeter()` is the guard for the *bounded perimeter* invariant**. Called after `resolve_versions()`, before `run_search()`. No path exits it without having been validated.

---

## Version resolution

### Expected naming format

```text
YYYY-MM-DD_HH-MM_<free suffix>
```

Valid examples:

```text
2026-05-08_08-39_HomeAssistant_v2024.5_abc123
2026-05-08_12-00
2026-05-08_18-45_post_changelog
```

Only the **ISO prefix `YYYY-MM-DD_HH-MM`** is part of the contract. The suffix is free. Lexicographic sorting on this prefix is strictly equivalent to chronological sorting: the engine must not depend on datetime parsing for version ordering.

### Three exclusive flags

| Flag                  | Behavior |
|-----------------------|----------|
| `--latest`            | latest version (descending lexicographic sort, first element) |
| `--version <name>`    | version designated by unambiguous prefix |
| `--all-versions`      | all versions, chronological order |

### Exclusivity rule

| Case          | Behavior |
|---------------|----------|
| No flag       | `--latest` implicit |
| One flag      | OK |
| Multiple flags | immediate error, non-zero exit |

### `--version <name>` resolution

The value passed is treated as a **prefix**. The engine searches `versions/` directories whose name starts with this value.

| Case               | Behavior |
|--------------------|----------|
| 1 directory match  | OK, version selected |
| 0 directory match  | explicit error |
| >1 directory match | explicit error + list of matches |

No fuzzy matching. No heuristic. Deterministic prefix only.

### Error behaviors

- `versions/` absent → clear error, non-zero exit.
- `versions/` empty → clear error, non-zero exit.
- No version matches `--version` → list of first 10 available versions + `and N more` if exceeded.

No user-visible stack trace. No silent fallback.

---

## Perimeter and guards

### `enforce_perimeter()`

Guard function, called systematically before any read.

For each resolved path:

1. apply `os.path.realpath()` (symlink and `..` resolution);
2. verify the real path starts with `realpath(VERSIONS_ROOT)`;
3. if not → immediate exception, **no fallback**.

### Extension filtering

```text
.yaml  .yml  .json  .txt
.j2  .jinja  .jinja2
.md  .py  .js  .ts  .css  .html
```

Implementation:

- `rg` backend → `--type-add` or `--glob`;
- `grep` backend → `--include='*.<ext>'`.

### Directory exclusion (defense in depth)

```text
.storage/
.git/
__pycache__/
deps/
node_modules/
temp/
logs/
```

These directories are not expected to be present in `versions/` (upstream pipeline filtering). Explicit exclusion is a redundant guarantee.

### Documentation scope filtering

| Mode | Behavior |
|------|----------|
| (default) | includes the documentation directory |
| `--exclude-docs` | excludes the documentation directory |
| `--docs-only` | searches **only** in the documentation directory |

`--exclude-docs` and `--docs-only` are **mutually exclusive**. If both are passed → immediate error, no implicit priority.

---

## Bounds

| Parameter       | Default value | Hard ceiling |
|-----------------|---------------|--------------|
| Result count    | 200           | 2000         |
| Context (lines) | 5             | 50           |
| Query timeout   | 10 s          | 30 s         |

- All bounds are enforced **server-side**, never delegated to the client.
- A user value above the ceiling is clamped to the ceiling and reported in the footer.
- Timeout is enforced via `subprocess.run(..., timeout=...)`. On expiry → explicit error; no partial result must be presented as complete.

### Truncation behavior

```text
results truncated: 200 displayed out of 1247  •  duration 0.32 s
```

---

## Output format

### Compact mode

Compact mode is the primary machine- and webapp-consumable output. Its format is governed by a stability contract (see *Format stability and versioning* below) and is opposable: any change to the wording, separator, token order, or pluralization rules of this section is a breaking change versioned in `CHANGELOG.md`.

#### Stream layout

A compact-mode output stream consists of, in order:

1. A format version marker line (single line, see *Format version marker* below).
2. Zero or more hit lines (one per match).
3. A mandatory footer block (separator line + status line).

The version marker is always emitted. The footer is always emitted, even when zero hits are produced. Between these, hit lines are emitted in the order returned by the search backend; no sorting is applied at the engine level.

#### Hit line grammar

Each hit line follows this structure (informal grammar — see *Examples* for canonical forms):

```text
"[" <version> "]" SP <file> ":" <line_number> ":" SP <content>
```

Where:

- `<version>` is the version directory name (no surrounding whitespace, no escaping of brackets).
- `<file>` is the path **relative** to the version root, never absolute. Path separators are `/` regardless of host operating system.
- `<line_number>` is a decimal integer (no leading zero except for `0` itself, no sign).
- `<content>` is the matched line **verbatim** from the source file, **including any leading or trailing whitespace**. No trimming, no escaping, no normalization is applied by the engine.
- `SP` is a single ASCII space (0x20).

Cardinality rules:

- One hit per line. Hit lines do not span multiple output lines.
- If the source file contains a line with embedded `\n`, the engine treats each physical line of the file as a separate candidate hit. Multi-line matching is not in scope.

Parsing rules for consumers:

- A consumer parsing the structure `[<version>] <file>:<line_number>: <content>` should match the **first** `:<line_number>:` pattern after the `]` boundary, not subsequent ones. The `<content>` field may itself contain `:<digits>:` substrings (e.g. YAML values containing time literals); these belong to `<content>`, not to the structural separator.
- A consumer should not assume any character class restriction on `<file>` beyond what filesystem rules allow. In particular, `<file>` may contain spaces.

#### Examples (canonical)

```text
[2026-05-08_08-39_HomeAssistant_v2024.5_abc123] automations/heating/control.yaml:42: condition: state sensor.temperature_outdoor
[2026-05-08_08-39_HomeAssistant_v2024.5_abc123] automations/heating/control.yaml:78:   - sensor.temperature_outdoor
[2026-04-15_18-12_HomeAssistant_v2024.4] automations/heating/control.yaml:42: condition: state sensor.temperature_outdoor
```

Note: the apparent alignment of brackets visible in earlier versions of this contract was a TTY-rendering artifact and is **not** part of the format. The engine does not pad version names.

#### Format version marker

The first line of every compact-mode output stream is the format version marker:

```text
# ha-archive-search compact v1
```

This line is a structural element, not a comment in the source-file sense. Consumers must read it before any hit line and treat it as authoritative:

- A consumer recognizing `v1` proceeds with the v1 contract defined in this section.
- A consumer recognizing a newer version (e.g. `v2`) should **log a warning and attempt best-effort parsing under the v1 contract**, then continue. It must not refuse the output outright.
- A consumer recognizing an older or malformed marker should log a warning and treat the stream as v1.

Rationale: a hard refusal on unknown markers couples consumer upgrade cadence to engine upgrade cadence. The chosen policy preserves operational continuity at the cost of a warning trail. The compact stream remains human-readable in all cases.

The marker is emitted unconditionally. There is no opt-in flag. Stdout redirection, TTY detection, and color control do not affect its presence.

### Context mode

```text
═══════════════════════════════════════════════════════════
[2026-05-08_08-39_HomeAssistant_v2024.5_abc123] automations/heating/control.yaml:42
───────────────────────────────────────────────────────────
  37  - alias: Heating regulation
  38    trigger:
  39      - platform: state
  40        entity_id: sensor.temperature_outdoor
  41    condition:
> 42      - condition: state
  43        entity: sensor.temperature_outdoor
  44        state: 'on'
  45    action:
  46      - service: climate.set_temperature
  47        target:
═══════════════════════════════════════════════════════════
```

- Thick `═` separator between matches.
- Thin `─` separator between header and content.
- Match line prefixed with `> ` (one character + space, clean copy/paste).
- Line numbers right-aligned on 4 digits.

Context mode is intended for human reading and ad-hoc inspection. It is **not** covered by the format stability contract and is not opposable in the same way as compact mode. Consumers requiring stable structured output must use compact mode.

### JSONL output format

JSONL output is selected by `--output-format jsonl` and is valid only in combination with `--mode compact` (see *Fixed options* above). It produces a machine-oriented stream conforming to `contrat_machine_export.md` v0.3 (format identifier `ha-archive-search-machine`, version `v1`).

**Doctrinal note.** JSONL is an output format, not a search mode. The two are orthogonal: `--mode` selects how the engine renders matches (`compact` for one-line-per-match, `context` for surrounding-lines display), while `--output-format` selects the serialization envelope. The CLI exposes JSONL serialization only for compact-mode output because the multi-line representation required for context mode is deferred per `contrat_machine_export.md` §5 (single-line scope in v1).

**Mono-term scope.** The CLI remains mono-term even when emitting JSONL. A consumer invoking `engine.py --query foo --output-format jsonl` receives a JSONL stream representing the results of the mono-term search for `foo`. Boolean composition is unavailable at the CLI surface; it is governed by `contrat_search_grammar.md` and orchestrated by the webapp.

Concretely, when the CLI emits JSONL:

- the header carries `query.mode = "compact"` (never `"boolean"`);
- the header carries `query.grammar_version = null`;
- the header carries `query.text == query.text_raw` (per `contrat_machine_export.md` §6, compact mode invariant);
- the header `query.filters` exposes the existing version-selection state (`--latest`, `--version`, `--all-versions`) translated into the canonical filter form of `contrat_filtres.md` §6, with at most one filter non-null.

Stream shape:


### Mandatory footer

Always present, even on 0 results. Emitted in all three modes (compact and context). The footer consists of a separator line (`─` × 59) followed by a single status line.

Three exclusive status line variants are defined:

**Nominal** (search completed normally, counts are exact):

```text
───────────────────────────────────────────────────────────
3 results across 2 versions  •  duration 0.18 s
```

**Truncated** (search hit `--max-results`, counts are partial, total is minored):

```text
───────────────────────────────────────────────────────────
results truncated: 200 displayed out of at least 1247  •  duration 0.32 s
```

**Timeout** (search hit `--timeout`, counts are partial and not guaranteed):

```text
───────────────────────────────────────────────────────────
query timeout: 50 partial results (not guaranteed) across 2 versions  •  duration 30.00 s
```

#### Status line grammar

Informal grammar for each variant:

```text
nominal   ::= <count> SP ("result"|"results") SP "across" SP <count> SP ("version"|"versions") "  •  duration " <duration> " s"
truncated ::= "results truncated: " <count> " displayed out of at least " <count> "  •  duration " <duration> " s"
timeout   ::= "query timeout: " <count> " partial " ("result"|"results") " (not guaranteed) across " <count> SP ("version"|"versions") "  •  duration " <duration> " s"
```

Where:

- `<count>` is a decimal integer (zero permitted in the nominal form: `0 results across 1 version  •  duration 0.04 s`).
- `<duration>` is a decimal number formatted with two fractional digits (`{:.2f}` in Python notation). Locale-dependent decimal separator is not produced by the engine; consumers tolerating `,` instead of `.` do so as a defensive measure, not as a contractual obligation.
- `•` is the U+2022 BULLET character. The separator surrounding it is two ASCII spaces on each side: `SP SP "•" SP SP`.
- Pluralization is conditional on numeric value: `1 result` / `2 results`, `1 version` / `2 versions`. The `truncated` variant does not include a versions field by design and does not vary on pluralization there.

#### Rationale

The footer distinguishes *no match* (nominal with `0 results`) from *silently failing engine* (no footer at all). The three status line variants distinguish *complete and exact results* from *partial results due to a known bound*. A consumer is expected to surface the status to its users when it is non-nominal: presenting truncated or timeout counts as if they were nominal counts misrepresents engine output and is contractually wrong.

### Color

- `stdout` is a TTY → colored output.
- `stdout` is redirected (file, pipe) → monochrome output.
- Automatic detection via `sys.stdout.isatty()`. No user flag.

Color is applied only to hit lines and version brackets. The format version marker, separators, and footer status lines are emitted without color codes in all cases.

---

## Format stability and versioning

The compact output format (version marker, hit line grammar, footer grammar) defined in *Output format → Compact mode* and *Output format → Mandatory footer* constitutes a **stability contract**.

### Stability guarantees

- The compact stream is versioned. The current version is `v1`.
- Any change to the wording, token order, separator, or pluralization rules of the compact format is a breaking change. Breaking changes require:
  - a version bump (`v1` → `v2`);
  - a `CHANGELOG.md` entry describing the change and its migration path;
  - coordinated updates to all in-tree consumers (notably the webapp parser).
- Cosmetic changes that preserve the grammar (e.g. internal refactoring of `format_compact()` that produces byte-identical output) do not require a version bump and are not breaking.

### Non-breaking extensions

The following changes are non-breaking and may occur within `v1`:

- Adding new pluralization edge cases that do not affect existing canonical examples.
- Extending the documentation of the contract (this file) for clarity.
- Adjusting non-contractual output (context mode, error messages on stderr).

### Breaking changes — exit policy

If the compact format must evolve in a breaking way:

1. The version marker is bumped (`v2`, `v3`, ...).
2. The old version's grammar is preserved in `CHANGELOG.md` under the release that introduced the bump, marked as "legacy".
3. The webapp parser is updated to recognize both old and new markers for one release cycle, then drops the old.

### Out-of-scope changes

The following are **not** governed by this contract:

- Context mode output. Context mode is intentionally not opposable; consumers requiring stability must use compact mode.
- Stderr output (errors, warnings, usage messages). Stderr is operational, not contractual.
- Exit codes (governed by *Exit codes* section below, with its own stability rules).
- Behavior under invalid CLI invocation (governed by *Error behaviors*).

### Consumer obligations

A consumer of the compact format commits to:

- Reading the version marker before any hit line.
- Treating unknown markers as a warning condition, not a fatal error (see *Format version marker* above).
- Not silently re-interpreting truncated or timeout status lines as nominal.

The webapp is the canonical reference consumer. Its parser (`webapp.py`) and its golden tests (`tests/`) define the operational interpretation of this contract.

---

## CLI interface

### Synopsis

```text
engine.py --query <text> [version options] [filter options] [output options]
```

### Fixed options

```text
--query <text>           query (required)

# Version selection (mutually exclusive, default: --latest)
--latest
--version <prefix>
--all-versions

# Documentation scope (mutually exclusive)
--exclude-docs
--docs-only

# Search
--case-sensitive
--regex                  DEPRECATED in v0.5.0, scheduled for removal in v0.6.0 (see A.3)

# Output
--mode compact|context           default: compact
--output-format text|jsonl       default: text
--context N                      default: 5, ceiling: 50 (context mode only)

# Bounds
--max-results N          default: 200, ceiling: 2000
```

### Default behaviors

| Without flag          | Behavior |
|-----------------------|----------|
| No version flag       | `--latest` |
| No docs flag          | documentation included |
| `--mode` not specified | `compact` |
| `--context` not specified | 5 lines (context mode only) |
| `--case-sensitive` not specified | **case-sensitive search** (changed in v0.5.0, see *Default behavior changes* below) |
| `--regex` not specified | literal text search |

---

### Deprecated flags

**`--regex` — deprecated in v0.5.0, scheduled for removal in v0.6.0.**

Rationale: the project doctrine (`roadmap.md` §3) excludes regex from the user-facing surface. The `--regex` flag was retained from an earlier design and is incompatible with the bounded-grammar direction taken in v0.5.0 (`contrat_search_grammar.md` §2).

Behavior in v0.5.0:

- `--regex` continues to work as before; no immediate functional change.
- A warning is emitted on stderr when the flag is used:
  ```text
  [ha-archive-search] warning: --regex is deprecated and will be removed in v0.6.0. Use literal substring queries (the default) instead.
  ```
- The warning is not suppressible.

Behavior in v0.6.0 (planned):

- `--regex` is removed.
- Invocation with `--regex` produces a usage error (exit code 1) with a message pointing to this contract entry.

No regex-equivalent replacement is planned. The bounded boolean grammar (`contrat_search_grammar.md`) covers the operationally relevant cases that `--regex` was previously used for.

---

### Default behavior changes

**v0.5.0 — case sensitivity default reversed.**

Prior to v0.5.0, the CLI defaulted to case-insensitive search; `--case-sensitive` was required to opt into case-sensitive matching.

From v0.5.0, the CLI defaults to case-sensitive search. To restore the previous behavior, pass an explicit case-insensitive flag.

Rationale: alignment with the boolean grammar surface (`contrat_search_grammar.md` §3), where case-sensitive is the default for audit precision. Case-insensitive matching obscures legitimate distinctions in YAML entity names, Python identifiers, and configuration keys, which are the typical search targets in this project.

Note: in v0.5.0, no `--case-insensitive` flag is introduced. A consumer requiring case-insensitive search must wait for that flag to be added in a subsequent release, or use a search term variant. This is intentional: the project lacks evidence of operational need for case-insensitive search; the flag will be added when that need is documented.

---

### Exit codes

| Code | Meaning |
|------|---------|
| 0    | OK (with or without results) |
| 1    | usage error (incompatible flags, invalid value) |
| 2    | environment error (`versions/` absent, critical backend unavailable) |
| 3    | query timeout |

---

## Required qualities

- **readable** — a reviewer must be able to read it entirely in one session;
- **auditable** — every guard and every bound must be quickly locatable;
- **single-file** in Phase 1;
- **no framework**;
- **explicit responsibilities** — one function, one responsibility;
- **no mutable global state**;
- **no third-party Python dependency** (stdlib only).

---

## Non-goals of the CLI engine

Out of scope for the CLI engine itself:

- JSON output;
- graphical or web interface;
- Docker service;
- remote access (HTTP, automated SSH, etc.);
- result cache;
- inverted index;
- usage statistics;
- cross-version comparison (integrated diff);
- structured Markdown export.

These belong to Phase 2 or future evolutions and must not pre-contaminate the engine architecture.

---

## Phase 2 compatibility

Design constraints validated for Phase 2 integration without breaking changes:

- pure and importable functions — the webapp invokes the engine without coupling;
- simple data structures (dict, list, tuple) — no proprietary serialization;
- business logic decoupled from text formatting — the webapp consumes stdout without parsing terminal rendering;
- CLI API preserved integrally — `subprocess` on the Flask side calls exactly the same flags.

Evolutions delivered in v0.5.0 (compatible, non-breaking on the API surface):

- `--output-format jsonl` for machine-oriented output, valid only with `--mode compact` (see *Output format → JSONL output format* and `contrat_machine_export.md`).

Evolutions remaining compatible without breaking the API:

- adding path filters (`--include-path`, `--exclude-path`);
- pagination (`--offset N`).

---

## Backend implementation notes

- **Null-separated parsing**: output normalized by `\0` separator for unambiguous parsing on paths containing `:` or `-`.
  - rg: `--null`
  - grep: `-Z`
- **Command discipline**: all flags and filters before the pattern, pattern via `--regexp` (rg) or `-e` (grep), root in last position. Canonical GNU form.
