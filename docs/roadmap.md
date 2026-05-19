# Roadmap — ha-archive-search

**Document type**: governance and scope reference
**Status**: living document
**Last revision**: 2026-05-19
**Audience**: maintainers, contributors, downstream integrators

This document is the long-term steering reference for `ha-archive-search`. It is **not** a backlog. It defines the project's identity, its boundaries, the architectural layers it admits, the layers it refuses, and the release sequence that materializes the current direction. Any feature proposal, contribution, or architectural change should be filtered through this document.

---

## 1. Vision

`ha-archive-search` is an infrastructure-side configuration archaeology toolkit for long-lived Home Assistant systems.

A Home Assistant instance evolves over years. Configuration files mutate. Entities appear, get renamed, disappear. Automations drift. Helpers proliferate. Regressions are difficult to retrace, often discovered weeks after their introduction. Real-time tooling cannot answer questions such as:

- when did this entity first appear?
- in which release did this automation stop firing?
- what changed in the heating configuration between v12.2 and v12.3?
- how stable is this part of the system over the last six months?
- which files have changed the most across versions?

The Home Assistant ecosystem provides extensive tooling for the present state of a system: dashboards, automation engines, monitoring, alerting, real-time control. It provides comparatively little for the system's history. `ha-archive-search` addresses this asymmetry.

The project operates on archives produced and retained on external infrastructure (typically a NAS). It is decoupled from Home Assistant runtime concerns: it does not run inside Home Assistant, does not depend on its Python API, and cannot influence its operation. The archive corpus is the source of truth; the project derives information from it without ever mutating it.

---

## 2. Positioning

Home Assistant has a rich ecosystem of real-time tools: dashboards, automations, monitoring, alerting.

`ha-archive-search` addresses an orthogonal problem: long-term memory of the system itself.

This section is not marketing. It is a discipline of scope. Any feature proposal that gravitates toward real-time monitoring, runtime control, live dashboarding, or operational automation is by definition outside the project's purpose, regardless of its technical merit. The project's value comes from its narrow focus on historical understanding.

The market for real-time Home Assistant tooling is saturated. The market for long-term memory of Home Assistant systems is structurally underserved. The project's relevance derives from positioning, not from technical innovation alone.

---

## 3. Non-goals

The following capabilities are explicitly **not** part of this project. This list is doctrinal: it protects the project's identity against feature creep and platform drift. Each non-goal is paired with the reason that justifies its refusal.

**No persistent database.** State lives in the filesystem corpus. This preserves determinism, auditability, and the ability to reproduce results from raw archive files alone. Introducing a database would create a second source of truth, undermine reproducibility, and shift the project toward operational concerns (migrations, backups, schema management) that are orthogonal to its purpose.

**No real-time indexing daemon.** Searches run on demand against the corpus. The corpus is the source of truth, not an index of it. A background indexer would introduce state synchronization concerns, eventual consistency questions, and operational complexity that are disproportionate to the project's scale.

**No authentication, RBAC, or multi-user model.** The tool is designed for LAN/VPN infrastructure-side deployment with a single operator. Multi-user concerns belong to a different category of tooling and are out of scope.

**No SPA frontend.** The Jinja-rendered HTML interface is the intended UI surface. JavaScript is used for accessibility and ergonomics only, never for state management or for re-implementing rendering already handled server-side.

**No cloud dependency.** All operations are local to the infrastructure running the corpus. The project must remain operable in air-gapped environments.

**No edition of the corpus.** The corpus is read-only. Mutating archived versions is a separate concern, owned by the upstream tool that produces the archives (`ha-state-archive`).

**No tagging, no annotations, no comments.** Adding mutable metadata layers over the corpus would compromise determinism and reproducibility. Annotations belong to external tooling that consumes the project's outputs.

**No "smart" semantic enrichment in the search layer.** The search layer is strictly structural. Inferential capabilities are confined to a separate archaeology layer (see §4 and §8), which carries its own doctrine and its own contract.

**No Elasticsearch, Solr, tantivy, or equivalent heavyweight indexing engine.** The corpus scale targeted by the project (hundreds of versions, gigabytes of text) does not justify the operational cost of these systems. Should performance become a real constraint, the response is to optimize the existing `rg`-based engine, not to adopt a different category of tool.

**No FastAPI, Django, or framework migration as long as Flask suffices.** Framework changes are accepted only when concrete functional requirements demand them, not on aesthetic grounds.

**No MQTT integration inside the project.** MQTT supervision of the corpus is a legitimate use case, but it belongs to consumers of the project's logs and HTTP endpoints, not to the project itself.

**No general-purpose regex search exposed to users.** Regex introduces ReDoS risk, opaque failure modes, and a steep UX curve. A bounded boolean grammar (see §7, v0.5.0) provides equivalent expressive power for realistic audit queries without these costs.

---

## 4. Architectural layers

The project is organized in five conceptual layers, each with a distinct nature and a distinct doctrine. The layers are listed in dependency order: each layer depends on the ones above it and is independent of the ones below.

| Layer | Nature | Doctrine |
|---|---|---|
| Engine (compact stdout) | structural | textual source of truth, owned by `rg` and `engine.py`, no inference |
| Parser (`ParsedResults`) | contractual | opposable grammar, drift in input format is a breaking change |
| Renderers (HTML, Markdown) | presentation | structural reformulation only, no inference, no semantic rewriting |
| Machine-oriented exports | integration | stable, deterministic, third-party consumable |
| Archaeology | inferential | separate contract, distinct doctrine, never exposed as fact |

The separation between layers is not optional. It is the project's primary defense against doctrinal drift. The engine never knows about presentation. The parser never knows about archaeology. The renderers never invent content. The archaeology layer never silently borrows authority from the layers below it.

The four lower layers (Engine, Parser, Renderers, Machine-oriented exports) operate on a strict structural basis: their output is fully derivable from the corpus by deterministic transformation. The archaeology layer (§8) operates on an inferential basis: its output includes interpretations of the corpus that are not directly observable in it. The boundary between these two regimes is rigorously enforced.

---

## 5. Current state (v0.3.1)

This section reflects the actual state of the project as of v0.3.1.

### Delivered

- **Engine**: `rg`-backed search across versioned archive corpora, with compact and context output modes. Three footer formats emitted (nominal, truncated, timeout). Unchanged since v0.3.0.
- **Parser**: `parse_compact_output()` produces a typed immutable `ParsedResults` model with `Hit`, `FileResult`, `VersionResult`, and `Summary` dataclasses. Recognizes all three engine footer formats via a regex cascade (`SUMMARY_RE_NOMINAL`, `SUMMARY_RE_TRUNCATED`, `SUMMARY_RE_TIMEOUT`).
- **HTML renderer**: Jinja-based template rendering grouped results by version and file, with status-discriminated badges for truncated and timeout cases. Nominal output remains visually backward-compatible with v0.3.0.
- **Markdown export**: structured per-version, per-file output via `/export`. Status-discriminated `## Summary` block. Adaptive backtick fence escaping for hit content.
- **Tests**: 12 pytest cases versioned in `tests/`, covering parser cases (5), Markdown rendering (4), and HTML rendering (3). Suite runs in under 200 ms.
- **CI**: GitHub Actions workflow runs pytest on every push and pull request, Python 3.11.
- **Documentation**: doctrinal contracts (`contrat_webapp.md`, `contrat_moteur_cli.md`, `vision_domaine.md`) updated to reflect v0.3.x structured rendering.
- **README**: includes screenshots demonstrating nominal HTML and Markdown rendering.

### Engine invariants preserved

The engine has not changed between v0.3.0 and v0.3.1. The file `engine.py` is byte-identical across the two releases. The webapp layer evolved without forcing engine evolution, validating the layer separation.

### Doctrinal alignment

The three blockers identified in the v0.3.0 consolidated audit (B1: footer signal loss, B2: contradictory documentation, B3: silent content trimming) are corrected. The audit checklist is fully satisfied.

### Open debts

See §6.

---

## 6. Open debts

These items are known, scoped, and intentionally deferred to subsequent releases. They are not bugs but architectural gaps that should be closed before the project takes on new responsibilities.

**D1 — Formal compact format contract.** The webapp parser depends on the exact textual format emitted by `engine.format_footer()`. No formal grammar contract links the two. A cosmetic change in the engine breaks the webapp parser silently. Target: v0.4.0.

**D2 — In-stream format version marker.** The engine emits no version identifier for its compact format. A parser cannot detect at runtime that it is being fed an unsupported format version. Target: v0.4.0.

**D3 — Engine-side footer fixture tests.** Existing tests validate the parser against synthetic footers. No test validates that the engine actually emits the footers the parser expects. The coupling between the two layers is verified only by manual inspection. Target: v0.4.0.

**D4 — Golden tests for renderers.** Renderer tests are unit-level. No end-to-end snapshot test verifies that a full stdout from the engine produces a byte-stable HTML or Markdown document. Whitespace, structure, and corner cases are not pinned. Target: v0.4.0.

**D5 — Structured logging.** No `logging` import anywhere in the package. Exceptions are swallowed silently in `webapp.run_search_cli()`. Operational diagnostics are unavailable. Target: v0.3.2.

**D6 — Docker healthcheck.** The `/health` endpoint exists but is not wired to a `HEALTHCHECK` directive in the Dockerfile. Container orchestrators cannot detect a degraded state. Target: v0.3.2.

**D7 — Single source of version.** `_version.py` and `pyproject.toml` duplicate the version string. Two files to edit for each release. Target: v0.3.2.

**D8 — Multi-Python CI matrix.** CI fixes Python 3.11 while `pyproject.toml` accepts `>=3.11`. Compatibility with 3.12 and 3.13 is unverified. Target: v0.3.2.

**D9 — Pre-commit doctrinal drift check.** No automated mechanism prevents the reintroduction of v0.2.x doctrinal phrases in `docs/`. The risk of contradiction recurring in future amendments is uncontrolled. Target: v0.3.2.

---

## 7. Consolidated roadmap

Four releases are planned. The sequence is intentional: each release closes a specific category of debt or opens a specific capability, and each one assumes the previous one is delivered.

The roadmap is **dense**, not exhaustive. Items listed here are committed. Items absent from this section are either rejected (§9) or not yet decided (§10).

### v0.3.2 — Operational hardening

**Objective.** Close the operational debt accumulated during the v0.3.x feature work. No new functional capabilities.

**Scope.**

- D5 — Structured logging via stdlib `logging`. Events: `search_completed`, `search_timeout`, `search_internal_error`, `parser_unrecognized_footer`, `parser_unparsable_line`. Each event carries structured fields (query slug, duration, counts).
- D6 — `HEALTHCHECK` directive in Dockerfile wired to `/health`.
- D7 — Dynamic version resolution via `[tool.setuptools.dynamic]`. `_version.py` becomes the single source.
- D8 — CI matrix expanded to Python 3.11, 3.12, 3.13.
- D9 — Pre-commit hook scanning `docs/` for banned v0.2.x phrases.
- Enriched `/health` payload: engine availability, corpus accessibility, version, build identifier.

**Invariants preserved.**

- Engine unchanged.
- HTTP contracts unchanged.
- Data model unchanged.

**Risks.**

- Logging volume regression on busy NAS deployments. Mitigation: events emitted at `INFO` level, debug-level diagnostics opt-in via environment variable.

**Non-objectives.**

- No new functional surface.
- No format contract changes.
- No new endpoints beyond enriched `/health`.

**Value.**

- Operational visibility on NAS deployments.
- Reduced risk of silent failure modes.
- Production readiness improved without scope expansion.

**Estimated effort.** One developer-day.

---

### v0.4.0 — Formal compact contract

**Objective.** Promote the engine's compact output format from an implicit convention to a versioned, opposable contract. Close the coupling debt between engine and parser.

**Scope.**

- D1 — `contrat_moteur_cli.md` extended with a normative section defining the compact format as a versioned contract. Includes BNF grammar for the three footer variants, structural rules for hit lines, separator conventions, and a drift policy.
- D2 — Engine emits an in-stream format version marker (`# ha-archive-search compact v1`) as the first line of its compact output. The parser reads it, logs the format version at startup, and emits a warning on unsupported versions.
- D3 — Test module `tests/test_engine_footer_contract.py` invokes `engine.format_footer()` directly for each of the three footer variants and asserts that the resulting line matches the corresponding webapp regex. This locks the cross-layer coupling.
- D4 — Golden test module `tests/test_renderer_snapshots.py` with fixture stdout files in `tests/fixtures/` and expected output snapshots. Covers nominal, truncated, timeout, zero-result, and context-mode cases.

**Invariants preserved.**

- The compact format remains the canonical engine output for human and webapp consumption.
- The parser remains structural: no inference is introduced.
- HTTP contracts unchanged.

**Risks.**

- A future engine modification to the format would now require a coordinated breaking change (version bump + parser update + contract amendment). This is the intended cost. Mitigation: the BNF grammar and the in-stream version marker make the coordination explicit.

**Non-objectives.**

- No NDJSON output yet. The compact format remains the only engine output. Machine-oriented exports are a v0.5.0 concern.
- No archaeology features.

**Value.**

- The engine ↔ webapp coupling becomes verified, not asserted. Future contributors cannot inadvertently break it.
- The compact format becomes consumable by third-party tools (RAG, agents, external renderers) with documented stability guarantees.
- Renderer behavior becomes byte-pinned by golden tests, eliminating the class of whitespace and structural regressions.

**Estimated effort.** Three to four developer-days.

---

### v0.5.0 — Machine-oriented exploration

**Objective.** Open the project to programmatic consumption and structured querying, without expanding the runtime model.

**Scope.**

- Machine-oriented export mode for `/export`: alongside the existing human-readable Markdown, a new output format consumable by RAG pipelines and LLM agents. Format choice: JSONL or a structured Markdown variant with predictable chunk boundaries (decision deferred to v0.5.0 design phase).
- Bounded boolean search grammar: `AND`, `OR`, parentheses. Implementation: pre-processing in the webapp, translation to `rg` invocations. No regex exposed to users.
- Version-range filtering: search restricted to a contiguous range of versions, or to the last N versions, or to versions matching a date prefix.
- Local search statistics: per-query duration, result counts, timeout occurrences. Stored in a transient in-memory structure, exposed via `/stats`. Opt-in via environment variable.

**Invariants preserved.**

- Engine remains the source of truth.
- The parser model remains structural.
- The corpus remains read-only.

**Risks.**

- The boolean grammar can be misused to construct queries that the engine cannot satisfy efficiently. Mitigation: query timeout already enforced server-side.
- The machine-oriented export format becomes a contract once consumed by external tools. Mitigation: explicit versioning of the format from day one.

**Non-objectives.**

- No regex.
- No SQL-like query language.
- No persistent statistics.
- No archaeology inference.

**Value.**

- The project becomes consumable by LLM-based audit tools, external diff tools, and integration pipelines.
- Audit-grade queries (`automation AND temperature AND NOT template`) become expressible without leaving the structural search layer.
- Temporal scoping enables targeted regression investigation.

**Estimated effort.** Three to five developer-days.

---

### v0.6.0 — Configuration archaeology

**Objective.** Introduce the inferential layer that gives the project its distinctive identity: understanding the evolution of a Home Assistant system over time.

**Scope.**

- Entity lifecycle queries: when did an entity first appear, when was it last present, has it been continuously present.
- Configuration drift detection: which files change frequently, which files remain stable, which versions introduce significant structural changes.
- Rename inference: detection of likely entity renames (e.g., `sensor.heating_temp` → `sensor.boiler_temp`) based on deterministic, documented rules. Always presented as inference with explicit confidence and alternatives. Never as fact.
- Timeline view: a minimal temporal visualization of the corpus, anchored on archive timestamps. Read-only, no interactivity beyond navigation.

**Doctrine.** This release introduces the archaeology layer. The layer is governed by a separate contract (`contrat_archaeology.md`) and operates under a distinct doctrine from the search layer. The fundamental invariant is the **fact/inference distinction** (§8). All inferential output must expose its confidence, the rules that produced it, and competing interpretations when applicable.

**Invariants preserved.**

- The search layer doctrine (no inference, no enrichment) is unchanged.
- The corpus remains read-only.
- All inference is deterministic and reproducible from the corpus alone.

**Risks.**

- The boundary between fact and inference can erode under feature pressure ("just one heuristic"). Mitigation: §8 invariants are enforced from day one, no exception.
- Rename inference is the most exposed surface to false positives. Mitigation: explicit confidence, alternative interpretations, refusal to infer in low-confidence cases.
- The archaeology layer can be confused with an "AI" feature, attracting irrelevant expectations. Mitigation: positioning explicitly emphasizes determinism, traceability, contestability.

**Non-objectives.**

- No machine learning.
- No probabilistic models with opaque parameters.
- No natural language interface.
- No automated remediation or suggestions.
- No coupling with the live Home Assistant instance.

**Value.**

- The project realizes its distinctive positioning: configuration archaeology of long-lived Home Assistant systems.
- A category of questions previously requiring manual cross-referencing across archive versions becomes answerable in the tool.
- The fact/inference discipline produces output that can be safely cited in audit contexts, because its epistemic status is explicit.

**Estimated effort.** Five to seven developer-days, distributed over a design phase (contract drafting), an implementation phase (initial heuristics), and a hardening phase (test coverage on contested cases).

---

## 8. Archaeology doctrine (forward-looking)

This section defines the doctrine that will govern the archaeology layer introduced in v0.6.0. It is published in advance of the implementation because the discipline must precede the code. The detailed contract will live in `contrat_archaeology.md` and will refine, not contradict, what follows.

### 8.1 The fact / inference distinction

The archaeology layer operates on two categories of statements about the corpus.

**Facts** are statements directly observable in the corpus by deterministic transformation. Examples:

- `sensor.heating_temp` appears in the file `configuration.yaml` in version `2025-11-04_03-15_x`.
- The file `automations/heating.yaml` differs between versions `2026-01-11_x` and `2026-01-12_x`.
- 47 consecutive versions contain a definition for `sensor.heating_temp`.

**Inferences** are interpretive statements derived from facts via documented rules. Examples:

- `sensor.heating_temp` was renamed to `sensor.boiler_temp` on `2026-01-12`.
- The file `automations/heating.yaml` represents an unstable area of the configuration.
- A regression in the dehumidifier behavior was introduced in version `2026-03-08_x`.

Facts are reproducible without judgment. Inferences require interpretive rules, which can produce different outputs depending on parameter choices.

### 8.2 Fundamental invariants

The following invariants are non-negotiable. They define the archaeology layer's contract with its users.

> The archaeology layer never asserts inferred relationships as facts.

> Every inference must expose:
>   - confidence score
>   - deterministic rules applied
>   - competing interpretations when applicable

> No inference is produced from opaque heuristics. Every inferential rule is documented, reproducible, and contestable.

> The archaeology layer never depends on machine learning, probabilistic models with opaque parameters, or external services. All inference is deterministic.

### 8.3 Output structure

Inferential output is structured to make its epistemic status explicit. Indicative example for an entity lifecycle query:

```
Entity lifecycle for sensor.heating_temp:

[FACT]      Present in versions: 2025-11-04 → 2026-01-11 (47 consecutive versions)
[FACT]      Absent in versions:  2026-01-12 → present (38 consecutive versions)

[INFERENCE] Possible rename to sensor.boiler_temp
            Confidence: 0.85
            Rules applied:
              - path_similarity(heating_temp, boiler_temp) = 0.71
              - shared_device_class = True
              - shared_unit_of_measurement = True
              - co-occurrence_window = 1 version
            Alternative interpretations:
              - independent removal + creation (confidence: 0.15)
```

The `[FACT]` and `[INFERENCE]` markers are not cosmetic. They are part of the contract: any consumer of the archaeology layer can rely on them to discriminate epistemic categories programmatically.

### 8.4 Why this matters

A configuration archaeology toolkit that conflates facts and inferences produces what amounts to a fabricated history. A user reading "sensor.foo was renamed to sensor.bar on 2026-01-12" without further qualification has no way to know whether this is an observation or an interpretation. If the interpretation is wrong, the user has been misled by their own tooling.

The fact/inference discipline is the project's response to this risk. It is also what distinguishes the project from generic search tools and from machine-learning-based audit tools. The project commits to never being a source of false history.

---

## 9. Deferred and rejected ideas

This section preserves the rationale behind decisions not to pursue specific directions. Its purpose is to prevent these ideas from re-emerging as if novel.

**Rejected: MQTT supervision as a project feature.** Originally considered as a way to surface corpus health on the user's MQTT bus. Rejected because MQTT integration is a consumer-side concern: any external tool can subscribe to the project's logs or poll `/health` and republish on MQTT. Embedding an MQTT client in the project would introduce a dependency and a configuration surface for a use case that is fully addressable from the outside.

**Rejected: general-purpose regex search.** Originally considered as a power-user feature. Rejected in favor of a bounded boolean grammar (v0.5.0) for three reasons: regex creates ReDoS exposure even when the underlying engine is regex-safe (input validation is non-trivial); regex has an opaque failure mode (a wrong regex produces empty results, not an error); regex significantly raises the UX bar without proportionate gain for realistic audit queries.

**Rejected: FastAPI migration.** Originally considered as a modernization step. Rejected because Flask covers the project's needs in full, no functional requirement points to FastAPI's strengths (async I/O, automatic OpenAPI generation, Pydantic validation are not load-bearing here), and the migration cost is non-trivial without compensating user value.

**Rejected: persistent search index (tantivy, Whoosh, Elasticsearch).** Originally considered for performance on large corpora. Rejected because the operational cost of maintaining an index (state synchronization, reconstruction on corruption, schema migration) is disproportionate to the performance gain on the project's target scale. The default response to performance issues is to optimize the existing `rg`-based pipeline, not to add an index.

**Rejected: SPA frontend.** Originally considered for a richer user experience. Rejected because the project's value comes from determinism and simplicity. The server-side rendered HTML interface meets ergonomic needs without introducing client-side state management, build pipelines, or JavaScript framework dependencies. Should a richer client be needed, it belongs in a separate project consuming the machine-oriented exports (v0.5.0).

**Rejected: tagging, annotations, comments over the corpus.** Originally considered as a way to attach interpretive metadata to versions or files. Rejected because mutable metadata over an immutable corpus compromises reproducibility (two users could see different annotations) and creates a database concern in a filesystem-first project. Annotations belong to external tooling that consumes the project's outputs.

**Rejected: cloud or SaaS variant.** Outside the project's positioning. The project is infrastructure-side by design. Hosted variants would target a different audience and introduce concerns (authentication, multi-tenancy, billing, data privacy) that conflict with the non-goals in §3.

**Deferred: multi-corpus support.** A single instance currently serves one corpus. Multi-corpus deployment is achievable today by running multiple containers. Until a concrete operational need for built-in multi-corpus support emerges, this remains a deferred concern.

**Deferred: GUI archaeology browser (entity graph, timeline visualization beyond minimal).** The v0.6.0 timeline view is intentionally minimal. Richer visualization (interactive graphs, drill-down, faceted exploration) is deferred until the underlying archaeology data model is proven in usage. Premature investment in visualization can lock in an immature data model.

---

## 10. Open questions

The following architectural questions remain open and will be resolved in the course of the corresponding release.

- **Machine-oriented export format choice (v0.5.0).** JSONL versus structured Markdown variant. Decision criteria: parser simplicity, LLM context window efficiency, human readability when needed. To be settled during v0.5.0 design.

- **Rename inference rule set (v0.6.0).** The deterministic rules used to detect probable renames must be enumerated and weighted before implementation. The current example (path similarity, device class, unit of measurement) is illustrative; the production rule set requires empirical calibration on real corpora.

- **Confidence threshold for displaying inferences (v0.6.0).** Below what confidence level should an inference be suppressed entirely rather than shown with a low score. To be settled during v0.6.0 design.

- **API surface for `/api/search` (post-v0.5.0).** A JSON endpoint exposing `ParsedResults` is plausible and aligned with the layered architecture. Open question: should this be introduced in v0.5.0 alongside machine-oriented exports, or deferred to v0.7.0 to avoid premature commitment to a data contract.

- **Promotion of `ParsedResults` to public API (long-term).** Currently flagged as internal with no backward compatibility guarantee before v1.0. The roadmap implies its eventual promotion. The conditions under which this promotion occurs (v1.0 release? specific consumer requirements?) are not yet defined.

---

## 11. Risk register

This section enumerates the principal risks to the project's long-term coherence. Each risk is paired with the structural defense already in place or planned.

**Feature creep.** External or internal pressure to add features that drift from the project's positioning. Defense: §3 non-goals, §9 rejected ideas, this document's role as a decision filter.

**Platform drift.** Gradual evolution toward a multi-tenant, authenticated, hosted product. Defense: §3 non-goals explicit on this point. Any contribution moving in this direction is filtered out by reference to §3.

**Fact / inference conflation.** Risk that the archaeology layer's outputs are consumed or rendered as if they were factual statements. Defense: §8 invariants enforced at the layer boundary, `[FACT]` / `[INFERENCE]` markers in all archaeology output, contract refusal of opaque heuristics.

**Opaque heuristics.** Risk that the archaeology layer accumulates undocumented rules over time, making its output non-reproducible. Defense: §8.2 invariant requiring every rule to be documented, reproducible, contestable. New rules cannot ship without contract amendment.

**Loss of determinism.** Risk that performance optimizations or convenience features introduce non-determinism (caching, indexing, ML, external services). Defense: §3 non-goals exclude the structural enablers of non-determinism. Every layer is required to produce identical outputs from identical corpus inputs.

**UI drift.** Risk that the HTML interface accumulates JavaScript-driven state management, drifting toward a SPA. Defense: §3 non-goals explicit on this point. JavaScript is permitted for accessibility and ergonomics only, never for state or rendering.

**Doctrinal drift in documentation.** Risk that contract documents accumulate contradictions across releases, as observed in the v0.3.0 → v0.3.1 cycle. Defense: D9 pre-commit hook scanning `docs/` for banned phrases. Audit checklist appended to every release procedure.

**Engine ↔ webapp coupling drift.** Risk that a future engine cosmetic change silently breaks the webapp parser. Defense: v0.4.0 formal contract (D1), in-stream version marker (D2), cross-layer fixture tests (D3), golden snapshot tests (D4).

**Premature architectural commitment.** Risk that early implementation choices (data model shape, export format, API surface) become load-bearing before they are validated by real usage. Defense: open questions in §10 are explicitly held open; `ParsedResults` carries an explicit pre-v1.0 stability disclaimer.

---

## 12. Governance

This document is the project's governance reference. Three rules apply.

**Amendment.** Changes to this document follow the same discipline as changes to source contracts (`contrat_webapp.md`, `contrat_moteur_cli.md`). An amendment is a deliberate act, traced in the commit history, justified in the commit message.

**Precedence.** When a feature proposal conflicts with this document, the document takes precedence. Resolving the conflict requires either amending the document (with justification) or rejecting the proposal.

**Visibility.** Every release candidate must be reviewed against §3 (non-goals), §6 (open debts), §7 (committed scope), and §11 (risks). A release that introduces a non-goal, ignores a committed debt, or materially alters a documented invariant is not releasable without prior amendment of this document.

---

## Appendix A — Document history

| Date | Version | Change |
|---|---|---|
| 2026-05-19 | 0.1 | Initial consolidation. Synthesis of v0.3.0 audit, v0.3.1 audit, and roadmap deliberation cycle. |
