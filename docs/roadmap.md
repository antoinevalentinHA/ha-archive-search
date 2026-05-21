# Roadmap — ha-archive-search

**Document type**: governance and scope reference
**Status**: living document
**Last revision**: 2026-05-19
**Audience**: maintainers, contributors, downstream integrators

This document is the long-term steering reference for `ha-archive-search`. It is **not** a backlog. It defines the project's identity, its boundaries, the architectural layers it admits, the layers it refuses, and the release sequence that materializes the current direction. Any feature proposal, contribution, or architectural change should be filtered through this document.

---

## 1. Vision

`ha-archive-search` is an infrastructure-side search, inspection and export toolkit for extracted Home Assistant configuration corpora.

A Home Assistant instance evolves over years. Configuration files mutate. Entities appear, get renamed, disappear. Automations drift. Helpers proliferate. Regressions are difficult to retrace, often discovered weeks after their introduction. Real-time tooling cannot answer questions such as:

- when did this entity first appear?
- in which release did this automation stop firing?
- what changed in the heating configuration between v12.2 and v12.3?
- how stable is this part of the system over the last six months?
- which files have changed the most across versions?

The Home Assistant ecosystem provides extensive tooling for the present state of a system: dashboards, automation engines, monitoring, alerting, real-time control. It provides comparatively little for infrastructure-side inspection of the system's configuration history. `ha-archive-search` addresses this asymmetry.

The project operates on archives produced and retained on external infrastructure (typically a NAS). It is decoupled from Home Assistant runtime concerns: it does not run inside Home Assistant, does not depend on its Python API, and cannot influence its operation. The archive corpus is the source of truth; the project derives information from it without ever mutating it.

Configuration archaeology — understanding the longitudinal evolution of a system across versions — is a planned capability (v0.6.0) that builds on this foundation. It is not the current identity of the project.

---

## 2. Positioning

Home Assistant has a rich ecosystem of real-time tools: dashboards, automations, monitoring, alerting.

`ha-archive-search` addresses an orthogonal problem: infrastructure-side inspection, offline configuration analysis, and audit-oriented export of extracted snapshot corpora.

This section is not marketing. It is a discipline of scope. Any feature proposal that gravitates toward real-time monitoring, runtime control, live dashboarding, or operational automation is by definition outside the project's purpose, regardless of its technical merit. The project's value comes from its narrow focus on configuration inspection and offline analysis.

The market for real-time Home Assistant tooling is saturated. The market for infrastructure-side configuration inspection, offline analysis, and audit-oriented export is structurally underserved. The project's relevance derives from this positioning, not from technical innovation alone.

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

**No "smart" semantic enrichment in the search layer.** The search layer is strictly structural. Inferential capabilities are confined to a separate archaeology layer (see §4 and §9), which carries its own doctrine and its own contract.

**No Elasticsearch, Solr, tantivy, or equivalent heavyweight indexing engine.** The corpus scale targeted by the project (hundreds of versions, gigabytes of text) does not justify the operational cost of these systems. Should performance become a real constraint, the response is to optimize the existing `rg`-based engine, not to adopt a different category of tool.

**No FastAPI, Django, or framework migration as long as Flask suffices.** Framework changes are accepted only when concrete functional requirements demand them, not on aesthetic grounds.

**No MQTT integration inside the project.** MQTT supervision of the corpus is a legitimate use case, but it belongs to consumers of the project's logs and HTTP endpoints, not to the project itself.

**No general-purpose regex search exposed to users.** Regex introduces ReDoS risk, opaque failure modes, and a steep UX curve. A bounded boolean grammar (see §8, v0.5.0) provides equivalent expressive power for realistic audit queries without these costs.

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

The four lower layers (Engine, Parser, Renderers, Machine-oriented exports) operate on a strict structural basis: their output is fully derivable from the corpus by deterministic transformation. The archaeology layer (§9) operates on an inferential basis: its output includes interpretations of the corpus that are not directly observable in it. The boundary between these two regimes is rigorously enforced.

---

## 5. Current state (v0.5.0)

This section reflects the actual state of the project as of v0.4.0.

### Delivered

- **Engine**:
  `rg`-backed search across versioned archive corpora, with compact and context output modes.

- **Compact protocol**:
  formal compact protocol contract (`v1`) with in-stream version marker:

  ```text
  # ha-archive-search compact v1
  ```

- **Parser**:
  `parse_compact_output()` produces a typed immutable `ParsedResults` model with protocol validation and compatibility handling.

- **HTML renderer**:
  structured grouped rendering with validated nominal rendering behavior.

- **Markdown export**:
  structured deterministic export validated through renderer golden tests.

- **Validation**:
  - parser compatibility tests;
  - engine contract tests;
  - renderer golden tests;
  - doctrine drift validation;
  - compact legacy compatibility validation.

- **CI**:
  GitHub Actions matrix validation on Python 3.11, 3.12, and 3.13.

- **Operational maturity**:
  - structured logging;
  - Docker healthcheck;
  - enriched `/health` endpoint;
  - doctrine validation integrated into CI and pre-commit.

### Engine invariants preserved

The engine remains intentionally simple:

- no indexing;
- no database;
- no JSON protocol;
- no realtime daemon;
- no semantic enrichment.

The compact protocol remains:

- human-readable;
- grepable;
- shell-friendly;
- dependency-light.

### Doctrinal alignment

The project now enforces explicit separation between:

- engine;
- parser;
- renderers;
- future machine-oriented exports;
- future archaeology.

The compact protocol is now formally contractualized.

### Open debts

See §6.

---

## 6. Open debts

The foundational protocol and validation debts identified during the v0.3.x cycle are now closed in v0.4.0.

Resolved:

- D1 — Formal compact format contract.
- D2 — In-stream format version marker.
- D3 — Engine-side footer contract validation.
- D4 — Renderer golden validation.
- D5 — Structured logging.
- D6 — Docker healthcheck.
- D7 — Single source of version.
- D8 — Multi-Python CI matrix.
- D9 — Doctrine drift validation.

The remaining roadmap now focuses on capability expansion rather than infrastructural stabilization.

---

## 7. Delivered roadmap milestones

### v0.3.2 — Operational hardening

Delivered.

Implemented:

- structured runtime logging;
- Docker healthcheck;
- multi-version CI matrix;
- doctrine drift validation;
- enriched operational health surface.

---

### v0.4.0 — Formal compact contract

Delivered.

Implemented:

- compact protocol v1;
- in-stream protocol marker;
- parser compatibility handling;
- engine ↔ parser contract validation;
- renderer golden validation;
- doctrinal compact protocol formalization.

---

## 8. Consolidated roadmap


### v0.5.0 — Machine-oriented JSONL export delivered

**Status.** Compact webapp JSONL export delivered. Four contracts produced and stabilized; all v0.5.0 sub-chantiers are now contractualized. Boolean grammar and broader API surfaces remain deferred.

**Objective.** Open the project to programmatic consumption and structured querying, without expanding the runtime model. The engine remains a single-term substring matcher; everything else is composed in the webapp.

**Scope.**

The release bundles four sub-chantiers, three of which are now contractualized.

- **Machine-oriented export.** A new output format on `/export`, consumable by RAG pipelines, LLM agents, diff engines, and audit tooling. Format: JSONL, versioned in-stream, with a closed schema and no optional fields. Distinct from the existing human-readable Markdown export by target consumer, never conflated. Specified in `contrat_machine_export.md` v0.3.

- **Bounded boolean search grammar.** Three operators (`AND`, `OR`, `NOT`) plus parentheses, case-sensitive, with double-quoted leaves for terms containing whitespace or operator characters. File-level granularity for boolean operations. `NOT` is bounded at parse time: an unbounded `NOT` (one that would require complementation against the unrestricted corpus) is refused. Decomposition into multiple `rg` invocations is performed by the webapp; the engine stays single-term. Specified in `contrat_search_grammar.md` v0.2.

- **Version filters.** Three mutually exclusive filter forms, applied pre-search: `version_range` (inclusive lexicographic range between two opaque identifiers), `last_n` (the N most recent versions by lexicographic order), `date_prefix` (string prefix match on identifiers). At most one filter is active per query. The filter layer treats version identifiers as opaque strings and does not couple to any specific archive naming convention. Specified in `contrat_filtres.md` v0.1.

- **Local search statistics.** Aggregated counters since process start, exposed via `GET /stats` as a JSON snapshot. Counters cover request totals, status breakdown (`nominal`, `truncated`, `timeout`, `validation_error`, `engine_error`), mode breakdown (`compact`, `boolean`), output format breakdown (`html`, `md`, `jsonl`), engine call totals, result aggregates, and duration min/max/avg. Opt-in via `HA_SEARCH_STATS_ENABLED`; when disabled, the endpoint returns HTTP 404 and no counter is incremented. The contract is deliberately strict: no per-request history, no query text, no file paths, no version identifiers, no timestamps, no client identifiers. The doctrinal frontier is *"/stats exposes the aggregated state of the process. It never exposes identifiable activity."* Specified in `contrat_stats.md` v0.1.

**Invariants preserved.**

- Engine remains the source of truth.
- The parser model remains structural.
- The corpus remains read-only.
- The doctrine of `roadmap.md` §3 (no regex, no SQL-like grammar, no opaque heuristics) is upheld by every contract.
- `ParsedResults` remains the canonical intermediate model; renderers (HTML, Markdown human, JSONL machine) consume it without modifying its semantics.

**Risks (updated).**

- The boolean grammar can be misused to construct queries that the engine cannot satisfy efficiently. *Mitigation*: query-size limits in `contrat_search_grammar.md` §6.5 cap worst-case engine invocations at 32 per query; existing per-call timeouts remain in force.
- The machine-oriented export becomes a contract once consumed by external tools. *Mitigation*: explicit in-stream versioning from day one (`contrat_machine_export.md` §8), closed schema, no extensibility-by-unknown-fields.
- The user's raw query input could be lost if only the canonicalized form is persisted. *Mitigation*: `contrat_machine_export.md` v0.3 adds `query.text_raw` alongside `query.text` for full traceability.
- The three new contracts increase the surface that the CLI and webapp must consistently expose. *Mitigation*: explicit transport-vs-format boundaries in each contract's §10–§11; CLI and webapp contracts to be patched in a dedicated step before implementation begins.

**Non-objectives.**

- No regex exposed to users (engine-internal use on individual leaf terms remains an implementation detail).
- No SQL-like query language.
- No persistent statistics.
- No archaeology inference.
- No composition of filters (mutual exclusion in v1; composition deferred per `contrat_filtres.md` §5).
- No multi-line match representation in the machine export (single-line scope in v1, multi-line deferred to a potential v2 with distinct discriminator per `contrat_machine_export.md` §5).
- No structured Markdown machine format (deferred per §10 with explicit reopening criteria).
- No case-insensitive search (deferred until a documented need emerges).

**Contracts produced.**

| Contract | Version | Scope |
|---|---|---|
| `contrat_machine_export.md` | v0.3 | JSONL stream format, header/match/footer schema, versioning rules, error policy, single-line scope |
| `contrat_search_grammar.md` | v0.2 | EBNF, leaf syntax, precedence, `bounded()` validation rule, normalization, execution strategy |
| `contrat_filtres.md` | v0.1 | Three filter forms, mutual exclusion, opaque-identifier semantics, lexicographic ordering, validation |
| `contrat_stats.md` | v0.1 | `/stats` endpoint, closed counter set, opt-in semantics, no-leak invariants, JSON response shape |

The four contracts are mutually consistent and cross-reference each other where boundaries meet (canonical form in JSONL header, filter composition with boolean grammar, error category disjointness, stats aggregation over the validation error surface). The composition rule between filters and boolean grammar is fixed in `contrat_filtres.md` §7.4: filters are pre-search, the boolean expression evaluates against the filtered corpus. The stats contract aggregates over the request lifecycle defined jointly by `contrat_search_grammar.md` and `contrat_filtres.md`, without exposing any per-request content (`contrat_stats.md` §3).

**Contracts pending.**

| Contract | Status | Blocker |
|---|---|---|
| `contrat_webapp.md` patch | pending | absorbs the four new contracts as transport surfaces |
| `contrat_moteur_cli.md` patch | pending | absorbs the JSONL output format and the v0.5.0 doctrinal alignments |

The CLI patch does not absorb the stats contract: per `contrat_stats.md` §10, stats are webapp-only in v1; the CLI surface remains unchanged on this dimension.

---

**Value.**

- The project becomes consumable by LLM-based audit tools, external diff engines, and integration pipelines via a deterministic, versioned, byte-stable format.
- Audit-grade queries (`automation AND temperature AND NOT template`) become expressible without leaving the structural search layer.
- Temporal scoping enables targeted regression investigation without scanning the entire corpus.
- The contractual surface produced by this release becomes the foundation on which v0.6.0 (archaeology) will compose without breaking the search-layer invariants.

**Estimated effort.** Design phase: complete (four contracts consolidated). CLI/webapp patches: one to two developer-days. Implementation of the four contractualized chantiers: four to six developer-days, with `/stats` being the smallest (counter increments at well-defined lifecycle points, no parser, no engine integration).

---

### v0.6.0 — Configuration archaeology

**Objective.** Introduce the inferential layer that gives the project its distinctive identity: understanding the evolution of a Home Assistant system over time.

**Scope.**

- Entity lifecycle queries: when did an entity first appear, when was it last present, has it been continuously present.
- Configuration drift detection: which files change frequently, which files remain stable, which versions introduce significant structural changes.
- Rename inference: detection of likely entity renames (e.g., `sensor.heating_temp` → `sensor.boiler_temp`) based on deterministic, documented rules. Always presented as inference with explicit confidence and alternatives. Never as fact.
- Timeline view: a minimal temporal visualization of the corpus, anchored on archive timestamps. Read-only, no interactivity beyond navigation.

**Doctrine.** This release introduces the archaeology layer. The layer is governed by a separate contract (`contrat_archaeology.md`) and operates under a distinct doctrine from the search layer. The fundamental invariant is the **fact/inference distinction** (§9). All inferential output must expose its confidence, the rules that produced it, and competing interpretations when applicable.

**Invariants preserved.**

- The search layer doctrine (no inference, no enrichment) is unchanged.
- The corpus remains read-only.
- All inference is deterministic and reproducible from the corpus alone.

**Risks.**

- The boundary between fact and inference can erode under feature pressure ("just one heuristic"). Mitigation: §9 invariants are enforced from day one, no exception.
- Rename inference is the most exposed surface to false positives. Mitigation: explicit confidence, alternative interpretations, refusal to infer in low-confidence cases.
- The archaeology layer can be confused with an "AI" feature, attracting irrelevant expectations. Mitigation: positioning explicitly emphasizes determinism, traceability, contestability.

**Non-objectives.**

- No machine learning.
- No probabilistic models with opaque parameters.
- No natural language interface.
- No automated remediation or suggestions.
- No coupling with the live Home Assistant instance.

**Value.**

- The project realizes a distinctive capability: configuration archaeology of long-lived Home Assistant systems.
- A category of questions previously requiring manual cross-referencing across archive versions becomes answerable in the tool.
- The fact/inference discipline produces output that can be safely cited in audit contexts, because its epistemic status is explicit.

**Estimated effort.** Five to seven developer-days, distributed over a design phase (contract drafting), an implementation phase (initial heuristics), and a hardening phase (test coverage on contested cases).

---

## 9. Archaeology doctrine (forward-looking)

This section defines the doctrine that will govern the archaeology layer introduced in v0.6.0. It is published in advance of the implementation because the discipline must precede the code. The detailed contract will live in `contrat_archaeology.md` and will refine, not contradict, what follows.

### 9.1 The fact / inference distinction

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

### 9.2 Fundamental invariants

The following invariants are non-negotiable. They define the archaeology layer's contract with its users.

> The archaeology layer never asserts inferred relationships as facts.

> Every inference must expose:
>   - confidence score
>   - deterministic rules applied
>   - competing interpretations when applicable

> No inference is produced from opaque heuristics. Every inferential rule is documented, reproducible, and contestable.

> The archaeology layer never depends on machine learning, probabilistic models with opaque parameters, or external services. All inference is deterministic.

### 9.3 Output structure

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

### 9.4 Why this matters

A configuration archaeology toolkit that conflates facts and inferences produces what amounts to a fabricated history. A user reading "sensor.foo was renamed to sensor.bar on 2026-01-12" without further qualification has no way to know whether this is an observation or an interpretation. If the interpretation is wrong, the user has been misled by their own tooling.

The fact/inference discipline is the project's response to this risk. It is also what distinguishes the project from generic search tools and from machine-learning-based audit tools. The project commits to never being a source of false history.

---

## 10. Deferred and rejected ideas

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

**Deferred: structured Markdown as a second machine-oriented export format.** Originally considered alongside JSONL during the v0.5.0 format decision. Deferred — not rejected — for the following reasons.

A single machine-oriented format suffices to validate the layer's architecture and to expose the project to programmatic consumption. Shipping two formats simultaneously would double the contract surface (two schemas, two golden test suites, two versioning streams) before any concrete consumer has exercised the first. This is precisely the premature architectural commitment pattern identified in §12.

JSONL was preferred for v1 on three grounds:

- it presents a typed, formally schematized contract that supports strict validation and byte-deterministic golden testing;
- it is manifestly distinct from the human-readable Markdown export already shipped in v0.4.0, eliminating any ambiguity about which export a consumer is receiving;
- its parser is native to every realistic consumer environment, where a structured-Markdown parser must be written ad-hoc and defended against grammar drift.

Structured Markdown remains a plausible second format. It carries genuine advantages JSONL does not: human inspectability without tooling, natural fit for some LLM ingestion patterns, transportability through documentation channels (issue trackers, wikis, email).

**Conditions for reopening this question.** Structured Markdown returns to active consideration when at least one of the following is observed:

1. a concrete consumer use case that the human Markdown export does not cover and that JSONL covers awkwardly (e.g., LLM ingestion of search results into a markdown-only context with strict token economy);
2. recurring demand from external integrators for a non-JSON serialization;
3. an audit context in which the machine export must be both programmatically consumable and human-auditable in a single artifact, without round-tripping.

Until one of these conditions is documented and persistent, the project ships JSONL only. If the question is reopened, the deferred format will be specified in a separate contract on the model of `contrat_machine_export.md`, with its own versioning stream independent of JSONL.

**Non-reasons for reopening.** Aesthetic preference, perceived alignment with surrounding ecosystems, or speculative future use cases do not satisfy the reopening conditions. The premature-commitment risk (§12) is structurally higher than the cost of waiting for a real signal.

---

## 11. Open questions

The following architectural questions remain open and will be resolved in the course of the corresponding release.

- **Machine-oriented export format choice (v0.5.0).** JSONL versus structured Markdown variant. Decision criteria: parser simplicity, LLM context window efficiency, human readability when needed. To be settled during v0.5.0 design.

- **Rename inference rule set (v0.6.0).** The deterministic rules used to detect probable renames must be enumerated and weighted before implementation. The current example (path similarity, device class, unit of measurement) is illustrative; the production rule set requires empirical calibration on real corpora.

- **Confidence threshold for displaying inferences (v0.6.0).** Below what confidence level should an inference be suppressed entirely rather than shown with a low score. To be settled during v0.6.0 design.

- **API surface for `/api/search` (post-v0.5.0).** A JSON endpoint exposing `ParsedResults` is plausible and aligned with the layered architecture. Open question: should this be introduced in v0.5.0 alongside machine-oriented exports, or deferred to v0.7.0 to avoid premature commitment to a data contract.

- **Promotion of `ParsedResults` to public API (long-term).** Currently flagged as internal with no backward compatibility guarantee before v1.0. The roadmap implies its eventual promotion. The conditions under which this promotion occurs (v1.0 release? specific consumer requirements?) are not yet defined.

---

## 12. Risk register

This section enumerates the principal risks to the project's long-term coherence. Each risk is paired with the structural defense already in place or planned.

**Feature creep.** External or internal pressure to add features that drift from the project's positioning. Defense: §3 non-goals, §9 rejected ideas, this document's role as a decision filter.

**Platform drift.** Gradual evolution toward a multi-tenant, authenticated, hosted product. Defense: §3 non-goals explicit on this point. Any contribution moving in this direction is filtered out by reference to §3.

**Fact / inference conflation.** Risk that the archaeology layer's outputs are consumed or rendered as if they were factual statements. Defense: §9 invariants enforced at the layer boundary, `[FACT]` / `[INFERENCE]` markers in all archaeology output, contract refusal of opaque heuristics.

**Opaque heuristics.** Risk that the archaeology layer accumulates undocumented rules over time, making its output non-reproducible. Defense: §9.2 invariant requiring every rule to be documented, reproducible, contestable. New rules cannot ship without contract amendment.

**Loss of determinism.** Risk that performance optimizations or convenience features introduce non-determinism (caching, indexing, ML, external services). Defense: §3 non-goals exclude the structural enablers of non-determinism. Every layer is required to produce identical outputs from identical corpus inputs.

**UI drift.** Risk that the HTML interface accumulates JavaScript-driven state management, drifting toward a SPA. Defense: §3 non-goals explicit on this point. JavaScript is permitted for accessibility and ergonomics only, never for state or rendering.

**Doctrinal drift in documentation.** Risk that contract documents accumulate contradictions across releases, as observed in the v0.3.0 → v0.3.1 cycle. Defense: D9 pre-commit hook scanning `docs/` for banned phrases. Audit checklist appended to every release procedure.

**Engine ↔ webapp coupling drift.** Risk that a future engine cosmetic change silently breaks the webapp parser. Defense: v0.4.0 formal contract (D1), in-stream version marker (D2), cross-layer fixture tests (D3), golden snapshot tests (D4).

**Premature architectural commitment.** Risk that early implementation choices (data model shape, export format, API surface) become load-bearing before they are validated by real usage. Defense: open questions in §10 are explicitly held open; `ParsedResults` carries an explicit pre-v1.0 stability disclaimer.

---

## 13. Governance

This document is the project's governance reference. Three rules apply.

**Amendment.** Changes to this document follow the same discipline as changes to source contracts (`contrat_webapp.md`, `contrat_moteur_cli.md`). An amendment is a deliberate act, traced in the commit history, justified in the commit message.

**Precedence.** When a feature proposal conflicts with this document, the document takes precedence. Resolving the conflict requires either amending the document (with justification) or rejecting the proposal.

**Visibility.** Every release candidate must be reviewed against §3 (non-goals), §6 (open debts), §8 (committed scope), and §11 (risks). A release that introduces a non-goal, ignores a committed debt, or materially alters a documented invariant is not releasable without prior amendment of this document.

---

## Appendix A — Document history

| Date | Version | Change |
|---|---|---|
| 2026-05-19 | 0.1 | Initial consolidation. Synthesis of v0.3.0 audit, v0.3.1 audit, and roadmap deliberation cycle. |
| 2026-05-19 | 0.2 | §1 and §2 repositioning: search/inspection/export as current identity; archaeology as planned v0.6.0 capability. |
