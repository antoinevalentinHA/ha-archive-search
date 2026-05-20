# Contract — Version filters (v1)

**Document type**: layer contract
**Status**: consolidated draft, ready for v0.5.0 implementation
**Last revision**: 2026-05-20
**Audience**: maintainers, webapp implementers, CLI implementers, downstream tooling
**Companion documents**: `roadmap.md` §3, §8 (v0.5.0); `contrat_webapp.md`; `contrat_moteur_cli.md`; `contrat_machine_export.md`; `contrat_search_grammar.md`

This contract governs the version-filter surface introduced in v0.5.0. It defines the three filter forms, their mutual exclusion, their semantics, their validation rules, and their boundaries with adjacent layers. It is transport-agnostic: the same grammar is consumed by the webapp and by the CLI, and the same canonical representation appears in the JSONL machine export header.

---

## 1. Purpose

A search across a long-lived corpus typically does not need to scan every version. Realistic audit questions are temporally scoped:

- *"in the last 12 versions, where does `sensor.heating_temp` appear?"*
- *"between versions `2026-01-09_03-15_x` and `2026-01-15_04-22_x`, when was the dehumidifier reconciliation introduced?"*
- *"what changed in January 2026?"*

These three patterns correspond to three filter forms: a bounded range, a recent-window, and a date-prefix selection. Together they cover the operational need. They are intentionally narrow: a richer query language (e.g., "every Tuesday in Q1") is not in scope, would re-open the regex-vs-bounded-grammar question of `roadmap.md` §3, and is not justified by observed audit needs.

This contract defines the minimum filter surface that covers these questions while preserving determinism, transport-agnosticism, and decoupling from the version identifier format.

---

## 2. Scope and non-scope

**In scope.**

- Three filter forms: `version_range`, `last_n`, `date_prefix`.
- Mutual exclusion: at most one filter active per query.
- Opaque-identifier semantics: the contract does not parse, validate, or interpret the structure of version identifiers.
- Lexicographic ordering as the single ordering authority for `last_n` and `version_range`.
- Inclusive/inclusive bounds for `version_range`.
- Parse-time validation; runtime evaluation never invalidates a filter, it only returns an empty or non-empty subset.

**Out of scope.**

- Combined filters (e.g., `last_n` restricted to a `date_prefix`). Composability is deferred; if a documented need emerges, a future contract version may introduce explicit composition with an explicit operator.
- File-path filters (`only in automations/`, `exclude tests/`). File-path filtering is a separate concern that will live in a future contract amendment if justified.
- Calendar-aware date filtering (`last_month`, `this_quarter`). The `date_prefix` form is structural, not calendar-aware. Calendar semantics are out of scope.
- Filters expressed against derived metadata (e.g., "versions where a given entity was first introduced"). These belong to the archaeology layer (`roadmap.md` §9), not the filter layer.
- Negative filters (`exclude_versions`). Out of scope in v1.

---

## 3. Invariants

The following invariants are non-negotiable.

> The three filter forms are mutually exclusive. At most one of `version_range`, `last_n`, `date_prefix` is non-null per query. A query specifying two or more non-null filters is invalid at parse time.

> The filter layer is opaque with respect to version identifier structure. It does not parse identifiers as dates, sequence numbers, or any other typed form. It treats them as strings to be compared lexicographically.

> The ordering of versions in the corpus is determined exclusively by lexicographic comparison of identifier strings. There is no secondary ordering source.

> Filter evaluation is deterministic. Identical filter values against an identical corpus snapshot produce identical version subsets.

> Filter validation occurs at parse time. A filter that is syntactically well-formed but selects zero versions at runtime is valid; it produces an empty result set, which is itself a legitimate audit answer.

> The filter layer is structural. No filter form depends on inference, semantic enrichment, or external state. Every filter is reducible to a string comparison or a count.

---

## 4. Filter forms

### 4.1 `version_range`

Selects versions whose identifier falls within an inclusive lexicographic range.

**Syntax.** Two opaque identifier strings: a lower bound and an upper bound. Transport-specific encoding is left to the consuming contract (`contrat_webapp.md`, `contrat_moteur_cli.md`); the canonical representation in this contract is a JSON object:

```json
{"from":"2026-01-09_03-15_x","to":"2026-01-15_04-22_x"}
```

**Semantics.** A version `v` is selected iff `from ≤ v ≤ to` under lexicographic byte comparison. Both bounds are inclusive.

**Validation rules.**

- Both `from` and `to` are non-empty strings.
- `from ≤ to` lexicographically. A range with `from > to` is invalid at parse time (empty range expressible only via runtime, not via syntax that would silently swallow the user's mistake).
- The strings need not correspond to actual versions in the corpus. A range `from = "2025-11-01_x"` and `to = "2026-12-31_x"` selects every version whose identifier sorts within those bounds, regardless of which specific identifiers exist.

**Example.** Range `{"from":"2026-01-09","to":"2026-01-15"}` selects identifiers `2026-01-09_03-15_x`, `2026-01-10_03-15_x`, …, `2026-01-15_04-22_x`. It does not select `2026-01-16_x` (above the upper bound) nor `2025-12-31_x` (below the lower bound). It also selects `2026-01-09` exactly (if such an identifier exists), and `2026-01-12_aardvark` (any character ≥ `_`).

### 4.2 `last_n`

Selects the N most recent versions by lexicographic order.

**Syntax.** A positive integer.

```json
{"n":12}
```

**Semantics.** The corpus identifiers are sorted lexicographically in ascending order, and the last `N` are selected. If the corpus contains fewer than `N` versions, all are selected and no error is raised.

**Validation rules.**

- `n` is a strict positive integer (`n ≥ 1`).
- `n ≤ 1000`. This upper bound protects against pathological queries. Tightening or relaxing this limit in a future contract version is a non-breaking change.

**Example.** On a corpus of 200 versions, `last_n = 12` selects the 12 highest lexicographically. On a corpus of 5 versions, `last_n = 12` selects all 5 (no error).

### 4.3 `date_prefix`

Selects versions whose identifier starts with a given string.

**Syntax.** A non-empty string.

```json
{"prefix":"2026-01"}
```

**Semantics.** A version `v` is selected iff `v.startswith(prefix)` under byte-wise comparison. The contract makes no assumption about what the prefix represents calendrically: it is a string prefix, period.

**Validation rules.**

- `prefix` is a non-empty string.
- `prefix` length ≤ 64 characters. This bound is generous (typical prefixes are 4–10 characters) and protects against pathological inputs. A prefix longer than the longest identifier in the corpus is syntactically valid and selects zero versions at runtime.

**Example.** `prefix = "2026-01"` selects every identifier starting with `2026-01`. `prefix = "2026-01-09_03"` selects identifiers from that specific archive run if such a convention exists. The contract does not validate that the prefix corresponds to a recognizable date format.

---

## 5. Mutual exclusion

At most one of `version_range`, `last_n`, `date_prefix` is non-null per query. The remaining two must be `null`. A query with two or more non-null filters is invalid at parse time.

This rule is enforced by the contracts that consume this one:

- `contrat_webapp.md`: HTTP parameters are mapped such that at most one filter parameter is accepted per request; conflicting parameters produce HTTP 400.
- `contrat_moteur_cli.md`: CLI flags are mutually exclusive; conflicting flags produce a non-zero exit code with a clear error message.
- `contrat_machine_export.md` §6: the JSONL header's `filters` sub-object always contains all three fields, with exactly zero or one non-null.

The rationale for exclusion rather than composition is twofold:

1. **Doctrinal simplicity.** Each filter form answers a distinct question. Composing them creates expressive surfaces (`last 12 versions matching prefix 2026-01`) whose audit semantics are non-obvious and whose validation requires combinatorial reasoning. The cost is disproportionate to the gain on the project's target scale.
2. **Decoupling of ordering and prefix matching.** `last_n` and `version_range` both rely on lexicographic ordering. `date_prefix` is a set membership predicate. Composing them would force the contract to specify whether `last_n` applies before or after `date_prefix`, which is precisely the kind of decision that drifts over time.

If a real use case demands composition (e.g., "the last 12 versions of January 2026"), a future contract version will introduce explicit composition with an explicit operator. Until then, the user can issue two separate queries.

---

## 6. Canonical representation

The canonical representation of the filter surface is a JSON object with exactly three fields, always present, in this fixed order:

```json
{"version_range":null,"last_n":null,"date_prefix":null}
```

Each field is either `null` or the structured value defined in §4. The "all-null" case represents "no filter applied" (the entire corpus is in scope).

**Field ordering** is fixed: `version_range`, `last_n`, `date_prefix`. Same rationale as `contrat_machine_export.md` §5: byte-deterministic golden tests require explicit key ordering.

**Embedded field ordering** within `version_range` is `from` then `to`. Within `last_n`, the only field is `n`. Within `date_prefix`, the only field is `prefix`.

This canonical form is what appears in the JSONL machine export header (`contrat_machine_export.md` §6, `query.filters` field).

---

## 7. Evaluation

Filter evaluation is a deterministic transformation from `(corpus, filter)` to a subset of version identifiers.

### 7.1 Corpus enumeration

The corpus is enumerated as the set of version identifiers actually present at filesystem level at query time. The enumeration is sorted lexicographically in ascending order. No caching, no precomputed index — the enumeration is performed at each query and is deterministic given a stable filesystem state.

### 7.2 Per-filter evaluation

| Filter | Evaluation |
|---|---|
| `version_range = {from, to}` | iterate the sorted enumeration, keep `v` iff `from ≤ v ≤ to` |
| `last_n = {n}` | take the last `min(n, |enumeration|)` entries of the sorted enumeration |
| `date_prefix = {prefix}` | iterate the sorted enumeration, keep `v` iff `v.startswith(prefix)` |
| all null | the entire sorted enumeration |

### 7.3 Ordering of filtered output

The output of filter evaluation preserves the lexicographic ascending order. Downstream consumers (the search engine, the renderers) receive versions in chronological-by-convention order, matching their normal expectation for v0.4.0 single-term searches.

### 7.4 Composition with the boolean grammar

Filters are pre-search: they restrict the set of versions that the boolean grammar (`contrat_search_grammar.md`) will operate on. The boolean grammar evaluates its expression against `R(corpus_after_filter)`, not against the full corpus. This composition is fixed and not configurable.

Formally, for a query with filter `F` and boolean expression `E`:

```
final_result = evaluate(E, filter(corpus, F))
```

A leaf `T` in the boolean grammar still evaluates to a set of `(version, file)` tuples (`contrat_search_grammar.md` §5.1), but `version` is restricted to the filtered subset.

---

## 8. Validation rules summary

These rules are enforced at parse time. A query violating any of them is refused with a structured error, never executed.

| Rule | Reference | Error category |
|---|---|---|
| At most one filter non-null | §5 | `conflicting_filters` |
| `version_range.from` non-empty | §4.1 | `invalid_range` |
| `version_range.to` non-empty | §4.1 | `invalid_range` |
| `version_range.from ≤ version_range.to` | §4.1 | `invalid_range` |
| `last_n.n` is positive integer | §4.2 | `invalid_last_n` |
| `last_n.n ≤ 1000` | §4.2 | `invalid_last_n` |
| `date_prefix.prefix` non-empty | §4.3 | `invalid_prefix` |
| `date_prefix.prefix` ≤ 64 chars | §4.3 | `invalid_prefix` |

A filter that is syntactically valid but selects zero versions at runtime is **not** an error. It produces a header, no match lines, and a footer with `match_count = 0`. This is consistent with `contrat_machine_export.md` §10: a successful zero-result query is a fully valid stream.

---

## 9. Error reporting

A filter failing validation is reported through the same structured error surface as the boolean grammar (`contrat_search_grammar.md` §9):

| Field | Meaning |
|---|---|
| `error_type` | one of: `conflicting_filters`, `invalid_range`, `invalid_last_n`, `invalid_prefix` |
| `message` | a human-readable description |
| `position` | character offset in the input where the error was detected, or `null` if not localizable |
| `excerpt` | a short slice of the input around `position`, or `null` |

The error categories defined here are disjoint from the boolean grammar error categories. A query can fail at most one of {grammar validation, filter validation} per parse pass; the layer that fails first short-circuits.

---

## 10. Boundaries

This contract governs the filter grammar itself. It does not govern:

- **The transport encoding.** How filters are encoded in HTTP query strings, JSON request bodies, CLI flags, or any other surface is the concern of `contrat_webapp.md` and `contrat_moteur_cli.md`. Each transport defines its own framing; the canonical JSON form in §6 is the reference shape, but transport-specific encodings are equivalent as long as they round-trip to the canonical form.
- **The version identifier format.** The contract treats identifiers as opaque strings. The actual format of identifiers (date-prefixed, hash-suffixed, free-form) is the concern of the archive-producing tool (`ha-state-archive`), not of the filter layer. A corpus whose identifiers do not sort chronologically by lexicographic order will produce surprising `last_n` results — this is documented, not hidden.
- **The boolean grammar.** Filter composition with boolean expressions is fixed (§7.4) but the grammar of the boolean expression itself is governed by `contrat_search_grammar.md`.
- **The archaeology layer.** Filters are pre-search structural restrictions on the corpus. They do not interact with the inferential capabilities of the archaeology layer (`roadmap.md` §9). When archaeology ships in v0.6.0, its contract will specify how it consumes filtered subsets, if at all.

---

## 11. Versioning

The filter grammar is versioned independently of the JSONL machine export (`contrat_machine_export.md`), the boolean grammar (`contrat_search_grammar.md`), and the engine compact protocol.

The current filter grammar is **v1**. Future versions follow the same discipline as the other contracts:

**Breaking changes** require a version bump (`v2`, `v3`, …):

- adding or removing a filter form;
- changing the mutual exclusion rule (e.g., introducing composition);
- changing bound inclusivity (e.g., switching `version_range` from inclusive to half-open);
- changing the ordering authority (lexicographic → timestamp-based);
- changing the canonical representation in §6 (field ordering, field names, type changes);
- changing validation rules in a way that rejects previously-valid queries.

**Non-breaking changes** require no version bump but must appear in the changelog:

- relaxing a size limit (e.g., raising `last_n` ceiling above 1000);
- adding a new error category (consumers do not exhaustively switch on error categories);
- tightening a validation rule that was previously under-specified.

Like the boolean grammar, the filter version is not declared inline in the filter object itself. It is declared at the API or CLI level (`?filters_version=v1` or `--filters v1`), with `v1` as the default. When `v2` ships, `v1` remains accepted for a deprecation window of at least one minor release.

---

## 12. Validation

The v0.5.0 validation surface for this contract includes:

- **Parser tests**: every example filter in this document is covered by a positive or negative test asserting parse success/failure with the expected canonical form or error category.
- **Mutual exclusion tests**: every pair of non-null filters produces `conflicting_filters`.
- **Boundary tests**: lexicographic edge cases for `version_range` (equal bounds, single-character bounds, prefix-shared bounds), `last_n` (n=1, n=corpus_size, n > corpus_size, n = 1000, n = 1001), `date_prefix` (empty corpus, no match, full-corpus match).
- **Determinism tests**: identical filter against identical corpus snapshot produces identical version subset.
- **Composition tests**: combined with the boolean grammar (`contrat_search_grammar.md`), verify that the boolean expression operates only on filtered versions.
- **Canonical form tests**: golden tests on the JSON canonical form for each filter, including the all-null case.
- **Round-trip tests**: every transport-specific encoding (webapp HTTP, CLI flag) round-trips losslessly to the canonical form.

---

## 13. Amendment

Amendments to this contract follow the discipline defined in `roadmap.md` §13. Any change to §3 (invariants), §4 (filter forms), §5 (mutual exclusion), §6 (canonical representation), or §7 (evaluation) requires:

- a documented justification in the commit message;
- a version bump if the change is breaking per §11;
- an update to the validation suite (§12);
- a corresponding entry in the changelog.

Non-doctrinal clarifications (typography, examples, cross-references) may be amended without version bump.

---

## Appendix A — Worked examples

### A.1 `version_range`, simple

Filter (canonical):
```json
{"version_range":{"from":"2026-01-09_03-15_x","to":"2026-01-15_04-22_x"},"last_n":null,"date_prefix":null}
```

Corpus: 200 versions, lexicographically sorted, including the two bounds.
Result: versions whose identifier sorts between the bounds inclusive. If 7 versions exist in that range, all 7 are selected.

### A.2 `version_range`, empty result

Filter:
```json
{"version_range":{"from":"2030-01-01","to":"2030-12-31"},"last_n":null,"date_prefix":null}
```

Corpus: no version starts with `2030`.
Result: empty version set. The query is syntactically valid. Downstream: the boolean grammar evaluates against an empty corpus, producing zero matches, producing a valid JSONL stream with `match_count = 0`.

### A.3 `version_range`, refused at parse

Filter:
```json
{"version_range":{"from":"2026-02-01","to":"2026-01-01"},"last_n":null,"date_prefix":null}
```

`from > to` lexicographically. Refused at parse with `invalid_range`, message: *"version_range.from must be lexicographically ≤ version_range.to (got from='2026-02-01', to='2026-01-01')."*

### A.4 `last_n`, smaller-than-corpus

Filter:
```json
{"version_range":null,"last_n":{"n":12},"date_prefix":null}
```

Corpus: 200 versions.
Result: the 12 highest by lexicographic order.

### A.5 `last_n`, larger-than-corpus

Filter:
```json
{"version_range":null,"last_n":{"n":500},"date_prefix":null}
```

Corpus: 47 versions.
Result: all 47 versions. No error, no warning.

### A.6 `date_prefix`, calendar-like

Filter:
```json
{"version_range":null,"last_n":null,"date_prefix":{"prefix":"2026-01"}}
```

Corpus contains identifiers `2026-01-09_x`, `2026-01-15_x`, `2026-02-01_x`, `2025-12-30_x`.
Result: `2026-01-09_x`, `2026-01-15_x`.

### A.7 `date_prefix`, non-calendar

Filter:
```json
{"version_range":null,"last_n":null,"date_prefix":{"prefix":"v12"}}
```

Corpus contains identifiers `v12.3_x`, `v12.4_x`, `v11.7_x`.
Result: `v12.3_x`, `v12.4_x`. The contract does not require identifiers to be dates.

### A.8 Mutual exclusion violation

Filter:
```json
{"version_range":{"from":"2026-01-01","to":"2026-01-31"},"last_n":{"n":5},"date_prefix":null}
```

Two non-null filters. Refused at parse with `conflicting_filters`, message: *"At most one filter is allowed per query. Got: version_range, last_n."*

### A.9 All null (no filter)

Filter:
```json
{"version_range":null,"last_n":null,"date_prefix":null}
```

The full corpus is in scope. This is the v0.4.0-equivalent behavior.

---

## Appendix B — Document history

| Date | Version | Change |
|---|---|---|
| 2026-05-20 | 0.1 | Initial draft. Companion to `roadmap.md` §8 v0.5.0 scope, to `contrat_machine_export.md`, and to `contrat_search_grammar.md`. |
