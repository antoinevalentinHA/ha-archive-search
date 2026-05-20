# Contract — Machine-oriented export (JSONL v1)

**Document type**: layer contract
**Status**: draft, awaiting v0.5.0 design review
**Last revision**: 2026-05-20
**Audience**: maintainers, downstream integrators, RAG/LLM pipeline authors
**Companion documents**: `roadmap.md` §4, §8 (v0.5.0), §11; `contrat_webapp.md`; `contrat_moteur_cli.md`

This contract governs the machine-oriented export layer introduced in v0.5.0. It defines the format, the invariants, the versioning rules, and the validation surface. It refines, and does not contradict, the layered architecture defined in `roadmap.md` §4.

---

## 1. Purpose

The machine-oriented export layer exposes the structural results of a search in a form consumable by external programmatic agents: RAG pipelines, LLM-based audit tools, diff engines, ingestion scripts.

It is a **renderer**, in the sense of `roadmap.md` §4: it operates on the parsed model (`ParsedResults`) and produces a serialized representation. It does not search, does not interpret, does not enrich.

It is distinguished from the existing Markdown export by its target consumer: the Markdown export targets human readers, the machine export targets programmatic consumers. The two outputs are not interchangeable and must never be conflated.

---

## 2. Format choice

The format for v1 is **JSON Lines (JSONL)**: one independent JSON object per line, UTF-8, LF-terminated. No outer array, no enclosing object, no preamble other than a single header line (see §4).

This choice is justified by:

- native parser availability in every target consumer language;
- line-by-line streamability without loading the full payload in memory;
- a formal, typed schema that supports deterministic golden testing;
- unambiguous distinction from the human-readable Markdown export already shipped in v0.4.0;
- absence of grammar drift risk: a JSON object either conforms to the schema or fails validation, with no intermediate degraded state.

Alternative formats (structured Markdown, classical JSON array) were considered and deferred. See `roadmap.md` §10.

---

## 3. Invariants

The following invariants are non-negotiable. They define the contract with downstream consumers.

> The export is a pure structural reformulation of `ParsedResults`. It never adds, removes, infers, summarizes, or reorders content beyond what the parsed model expresses.

> Every line is an independently valid JSON object. A consumer can parse line N without parsing lines 1..N-1, except for the header which fixes the contract version.

> The format is versioned in-stream (see §4). A consumer that does not recognize the declared version must refuse the input, not attempt graceful degradation.

> The export is deterministic. Identical `ParsedResults` inputs produce byte-identical JSONL outputs across runs, hosts, and Python versions covered by the CI matrix.

> The export contains no inferential content. Confidence scores, rename hypotheses, drift assessments, and similar archaeology-layer artifacts are out of scope and will never appear in this format. They are governed by a separate contract (`contrat_archaeology.md`, forthcoming).

---

## 4. Stream structure

A v1 export is a UTF-8 text stream composed of:

1. **One header line**, a JSON object with the following exact shape:

```json
{"type":"header","format":"ha-archive-search-machine","version":"v1","emitted_at":"2026-05-20T14:32:11Z","query":{"text":"sensor.heating_temp","text_raw":"sensor.heating_temp","mode":"compact","grammar_version":null,"filters":{"version_range":null,"last_n":null,"date_prefix":null}}}
```

   The header is mandatory. It is always the first line. A stream without a header is invalid.

2. **Zero or more match lines**, each a JSON object representing one match record (see §5).

3. **One footer line**, a JSON object with the following exact shape:

```json
{"type":"footer","match_count":47,"version_count":12,"file_count":8,"truncated":false,"elapsed_ms":214}
```

   The footer is mandatory. It is always the last line. A stream without a footer is incomplete and must be rejected.

Lines are separated by a single LF (`\n`). No CR. No trailing blank line. No comment lines. No pretty-printing — each JSON object is serialized in compact form, on a single line.

The header / match / footer discriminator is the `type` field, with allowed values `"header"`, `"match"`, `"footer"`. No other values are valid in v1.

---

## 5. Match line schema

A match line has the following shape:

```json
{
  "type": "match",
  "version": "2026-01-11_03-15_x",
  "version_index": 142,
  "file": "automations/heating.yaml",
  "line_number": 42,
  "content": "    - sensor.heating_temp",
  "match_span": [6, 26]
}
```

Field semantics:

| Field | Type | Required | Meaning |
|---|---|---|---|
| `type` | string, literal `"match"` | yes | discriminator |
| `version` | string | yes | corpus version identifier, verbatim as it appears on disk |
| `version_index` | integer ≥ 0 | yes | ordinal position of the version in the corpus, ascending by timestamp |
| `file` | string | yes | path relative to the version root, POSIX separators |
| `line_number` | integer ≥ 1 | yes | 1-indexed line number in the file |
| `content` | string | yes | full line content, verbatim, without trailing newline |
| `match_span` | `[int, int]` or `null` | yes | half-open character range `[start, end)` of the match within `content`, or `null` if span is not computable |

No optional fields in v1. Every field is always present, even when the value is `null`. This makes consumer code simpler and guarantees schema stability under reordering.

Field ordering inside the JSON object is fixed in the order above. This is required for byte-deterministic golden tests, even though JSON in general does not mandate key ordering.

---

## 6. Header schema

| Field | Type | Required | Meaning |
|---|---|---|---|
| `type` | string, literal `"header"` | yes | discriminator |
| `format` | string, literal `"ha-archive-search-machine"` | yes | format identity, distinguishes from any other JSONL stream |
| `version` | string, literal `"v1"` in this contract | yes | format version, see §7 |
| `emitted_at` | string, RFC 3339 UTC | yes | timestamp of emission, second precision, `Z` suffix |
| `query` | object | yes | the query that produced the stream, see below |

The `query` object has the following fixed shape:

```json
{"text":"sensor.heating_temp","text_raw":"sensor.heating_temp","mode":"compact","grammar_version":null,"filters":{"version_range":null,"last_n":null,"date_prefix":null}}
```

In compact mode, `text` and `text_raw` are byte-identical. No normalization, trimming, or canonicalization is applied.

The `filters` sub-object exposes the v0.5.0 version-range filter surface. In v1, all three filter fields are present and may be `null`. The grammar of non-null values follows the engine CLI surface and is defined in `contrat_moteur_cli.md`.

---

## 7. Footer schema

| Field | Type | Required | Meaning |
|---|---|---|---|
| `type` | string, literal `"footer"` | yes | discriminator |
| `match_count` | integer ≥ 0 | yes | total number of match lines in the stream |
| `version_count` | integer ≥ 0 | yes | number of distinct versions represented |
| `file_count` | integer ≥ 0 | yes | number of distinct files represented |
| `truncated` | boolean | yes | true iff the engine hit a configured result limit |
| `elapsed_ms` | integer ≥ 0 | yes | wall-clock duration of the underlying engine call |

`match_count` must equal the number of `"type":"match"` lines observed between header and footer. This is a consumer-side integrity check.

---

## 8. Versioning

The format version is declared in the header field `version`. v1 is the current contract. Future versions follow these rules:

**Breaking changes** require a version bump (`v2`, `v3`, …). A breaking change is any of:

- removing a field;
- renaming a field;
- changing a field's type;
- changing the meaning of an existing field;
- changing the discriminator scheme;
- reordering fields within a line (because of the deterministic-ordering invariant).

**Non-breaking changes** require no version bump but must be announced in the project changelog. A non-breaking change is, exclusively:

- adding a new optional field whose absence is equivalent to a documented default. Adding a new mandatory field is breaking.

The webapp and the CLI emit one version at a time. There is no auto-negotiation. A consumer requests v1 (or a future version) by parameter, and the producer either emits that version or returns an error.

A v1 producer never emits any line whose schema is not described in this document. There is no extensibility-by-unknown-fields. Consumers may rely on the closed schema.

---

## 9. Determinism

The export is byte-deterministic across runs given identical inputs. This is required for golden tests and for downstream pipelines that hash exports for change detection.

Determinism is enforced at four points:

1. **Match ordering**: matches are emitted in the order produced by the engine (`rg`), which is itself deterministic given a fixed corpus. No re-sorting in the renderer.
2. **Field ordering** within each JSON object, fixed by this contract (§5, §6, §7).
3. **JSON serialization**: compact form (no spaces after `:` or `,`), no trailing whitespace, ASCII-safe escaping disabled (UTF-8 retained as-is).
4. **Timestamps**: `emitted_at` is the only non-deterministic field by nature. Golden tests must use a frozen-clock fixture to stabilize it.

A test in the v0.5.0 validation suite asserts byte-identity of two consecutive exports of the same query against the same corpus, modulo the `emitted_at` field.

---

## 10. Error handling

If the underlying engine fails (corpus missing, `rg` error, timeout, validation failure), the renderer emits no JSONL stream at all. Error signaling occurs exclusively at the transport layer (HTTP status code or CLI exit code).

A producer either emits a fully valid JSONL stream or emits no stream. Partial streams and mixed success/error payloads are forbidden.

A renderer that has started emitting matches and then encounters a fatal error must still emit a valid footer. A truncated stream without footer is a contract violation on the producer side.

---

## 11. Boundaries

This contract governs the JSONL format itself. It does not govern:

- **The transport.** The format may be served over HTTP (webapp `/export?format=jsonl`), written to a file (CLI `--output foo.jsonl`), or piped to stdout. Transport is the concern of `contrat_webapp.md` and `contrat_moteur_cli.md`.
- **The query grammar.** The boolean grammar introduced in v0.5.0 is a separate concern (`contrat_search_grammar.md`, forthcoming). The export format only records the resolved query text in its header.
- **The archaeology layer.** No inferential content ever appears in this format. Archaeology has its own export surface, governed by `contrat_archaeology.md`.

---

## 12. Validation

The v0.5.0 validation surface for this contract includes:

- **Schema tests**: every emitted line validates against a JSON Schema (`schemas/machine_export_v1.schema.json`) checked into the repository.
- **Golden tests**: a fixture corpus produces a known JSONL output; the test asserts byte-identity modulo `emitted_at`.
- **Round-trip test**: parse the JSONL stream back into an equivalent `ParsedResults`, assert equality with the source `ParsedResults`. This proves that the export is lossless with respect to the parsed model.
- **Determinism test**: two consecutive exports of the same query produce identical bytes (modulo `emitted_at`).
- **Doctrine drift test**: the v0.4.0 doctrine-drift validation surface is extended to scan the renderer for banned phrasing patterns that suggest inferential intent (e.g., "likely", "probably", "appears to").

---

## 13. Open questions

The following points are deliberately left open and must be settled before v0.5.0 release.

- **Error footer convention.** Whether failed exports emit a footer with an `error` field, or rely exclusively on HTTP-level / exit-code error signaling with no JSONL body at all. The second option is simpler and aligned with the "either valid or no stream" principle, but loses the ability to inspect partial progress. Decision: defer to v0.5.0 design phase.
- **`match_span` semantics for multi-line matches.** `rg`'s context mode can produce match records that span multiple lines. v1 of this contract assumes single-line matches. If multi-line support is required, a follow-up amendment will define the representation. Decision: confirm scope of v0.5.0 — multi-line out, or in.
- **Compression.** Large corpora may benefit from gzipped JSONL over HTTP. This is a transport concern, not a format concern, and belongs to `contrat_webapp.md` if introduced.

---

## 14. Amendment

Amendments to this contract follow the discipline defined in `roadmap.md` §13. Any change to §3 (invariants), §5–§7 (schemas), or §8 (versioning rules) requires:

- a documented justification in the commit message;
- a version bump if the change is breaking per §8;
- an update to the validation suite (§12);
- a corresponding entry in the changelog.

Non-doctrinal clarifications (typography, examples, cross-references) may be amended without version bump.

---

## Appendix A — Full example stream

```jsonl
{"type":"header","format":"ha-archive-search-machine","version":"v1","emitted_at":"2026-05-20T14:32:11Z","query":{"text":"sensor.heating_temp","text_raw":"sensor.heating_temp","mode":"compact","grammar_version":null,"filters":{"version_range":null,"last_n":12,"date_prefix":null}}}
{"type":"match","version":"2026-01-09_03-15_x","version_index":140,"file":"configuration.yaml","line_number":118,"content":"  - platform: template","match_span":null}
{"type":"match","version":"2026-01-10_03-15_x","version_index":141,"file":"automations/heating.yaml","line_number":42,"content":"    entity_id: sensor.heating_temp","match_span":[15,34]}
{"type":"match","version":"2026-01-11_03-15_x","version_index":142,"file":"automations/heating.yaml","line_number":42,"content":"    entity_id: sensor.heating_temp","match_span":[15,34]}
{"type":"footer","match_count":3,"version_count":3,"file_count":2,"truncated":false,"elapsed_ms":214}
```

---

## Appendix B — Document history

| Date | Version | Change |
|---|---|---|
| 2026-05-20 | 0.1 | Initial draft. Companion to `roadmap.md` §8 v0.5.0 scope. |
