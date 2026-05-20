# Contract — Search query grammar (boolean v1)

**Document type**: layer contract
**Status**: consolidated draft, ready for v0.5.0 implementation
**Last revision**: 2026-05-20
**Audience**: maintainers, webapp implementers, CLI implementers, downstream tooling
**Companion documents**: `roadmap.md` §3, §8 (v0.5.0), §10; `contrat_webapp.md`; `contrat_moteur_cli.md`; `contrat_machine_export.md`

This contract governs the bounded boolean query grammar introduced in v0.5.0. It defines the surface syntax, the semantics, the validation rules, the execution strategy, and the boundaries with adjacent layers. It refines, and does not contradict, the layered architecture defined in `roadmap.md` §4 nor the engine simplicity invariants of §5.

---

## 1. Purpose

A single-term search (the v0.4.0 surface) answers the question *"where does `X` appear in the corpus?"*. A bounded boolean grammar answers compound questions that are operationally relevant for configuration archaeology:

- *"which files mention both `automation` and `temperature` but not `template`?"*
- *"which files reference either `sensor.heating_temp` or `sensor.boiler_temp`?"*
- *"which files mention `vmc` and one of the relay names but not the legacy `mode_secour`?"*

These questions are expressible as set operations on files. They do not require regex, do not require an index, do not require inferential capability. They are a structural extension of the existing search layer, not a new layer.

This contract defines the minimum grammar that covers these audit-grade questions while preserving the non-goals of `roadmap.md` §3 (no regex, no SQL-like language, no opaque heuristics).

---

## 2. Scope and non-scope

**In scope.**

- Three boolean operators: `AND`, `OR`, `NOT`.
- Grouping by parentheses.
- Two leaf forms: bare words and double-quoted strings.
- Case-sensitive matching by default.
- File-level granularity for boolean operations.
- Parse-time validation rejecting structurally unbounded queries.
- Decomposition into multiple single-term engine invocations; set algebra in the webapp.

**Out of scope.**

- Regular expressions in user-facing syntax. Internal use of `rg`'s regex engine on individual leaf terms remains an implementation detail, never exposed.
- Case-insensitive search. Deferred to a future version if a documented need arises.
- Alternative granularities (per-line, per-version). File-level is the only granularity in v1. If multi-granularity becomes necessary, it will be introduced through explicit operators in a future contract amendment, not as a configurable default.
- Field-scoped search (`file:foo bar`, `entity:sensor.x`). Out of scope for v1; the version-range and file-filter surface lives elsewhere (`contrat_webapp.md`, `contrat_moteur_cli.md`).
- Fuzzy matching, stemming, synonyms.
- Phrase proximity operators (`foo NEAR bar`).

---

## 3. Invariants

The following invariants are non-negotiable.

> The grammar is bounded. A query that cannot be reduced to a finite set of positive engine invocations followed by deterministic set algebra is invalid and refused at parse time.

> Every `NOT` operator filters a previously bounded set. A query containing an unbounded `NOT` is invalid at parse time, independently of runtime data.

> The grammar is deterministic. Identical queries against identical corpora produce identical result sets (modulo timestamps in the machine export header).

> The grammar is closed. The set of operators is `{AND, OR, NOT}` plus parentheses. No precedence-shifting flags, no alternative syntaxes, no aliases. Extensions require a contract amendment.

> The grammar is structural. No leaf, no operator, and no validation rule depends on inference, semantic enrichment, or external state. Leaf matching is delegated to the engine; everything else is set algebra.

---

## 4. Surface syntax

### 4.1 Lexical structure

The query is a UTF-8 string. Tokens are:

| Token | Form |
|---|---|
| Operator | one of `AND`, `OR`, `NOT`, case-sensitive, surrounded by whitespace or parentheses |
| Left paren | `(` |
| Right paren | `)` |
| Bare word | one or more characters from `[A-Za-z0-9_.:/\-]`, not equal to a reserved operator |
| Quoted string | `"` followed by any sequence of characters with `\\` and `\"` as escapes, terminated by `"` |
| Whitespace | one or more space, tab, or newline characters, used only as a token separator |

The reserved operator keywords `AND`, `OR`, `NOT` are case-sensitive. The lowercase forms `and`, `or`, `not` are **not operators**: they are bare words and match literally in the corpus. This is intentional: it eliminates the ambiguity of mixed-case queries and gives users an obvious way to search for the literal strings `and`, `or`, `not` when needed.

A bare word that resembles an operator but does not match its exact form (`AnD`, `aND`, …) is a bare word.

### 4.2 Leaf semantics

**Bare word** `foo`: matches the literal substring `foo` in lines of corpus files, case-sensitively.

**Quoted string** `"foo bar"`: matches the literal substring `foo bar`, case-sensitively. Quoting is required when the term contains whitespace or any character outside the bare-word set, including operator characters used literally (e.g., `"AND/OR table"`).

Escapes inside quoted strings:

| Escape | Meaning |
|---|---|
| `\\` | a single backslash `\` |
| `\"` | a literal double quote `"` |

No other escape is defined in v1. Other backslash sequences (`\n`, `\t`, …) are invalid at parse time, not silently interpreted. This prevents ambiguity about whether `\n` means a newline character or the literal two-character string `\n`.

### 4.3 Operator precedence

Precedence, from tightest to loosest binding:

1. parentheses
2. `NOT` (unary prefix)
3. `AND` (binary, left-associative)
4. `OR` (binary, left-associative)

So `foo AND bar OR baz` parses as `(foo AND bar) OR baz`, and `NOT foo AND bar` parses as `(NOT foo) AND bar`.

Implicit `AND` is not supported. `foo bar` is **not** equivalent to `foo AND bar`; it is a parse error. A query must use explicit operators between adjacent terms. This is a deliberate choice: implicit `AND` is convenient on small surfaces but creates ambiguity in mixed grammars and is impossible to extend safely later.

### 4.4 Grammar (EBNF)

```ebnf
query       = or_expr ;
or_expr     = and_expr , { "OR" , and_expr } ;
and_expr    = not_expr , { "AND" , not_expr } ;
not_expr    = [ "NOT" ] , atom ;
atom        = leaf | "(" , or_expr , ")" ;
leaf        = bare_word | quoted_string ;
```

This grammar is unambiguous, left-recursion-free, and parseable by a hand-written recursive-descent parser without lookahead beyond one token.

---

## 5. Semantics

### 5.1 Result granularity

A result is a tuple `(version, file)`. The result set of any sub-expression is a set of such tuples, with no duplicates.

A leaf `T` evaluates to the set `R(T) = { (version, file) : at least one line of file in version matches T literally }`.

This granularity choice is deliberate (see `roadmap.md` §8 v0.5.0). A file is the natural unit of cohesion for Home Assistant configuration: an automation file, a package, an MQTT sensor declaration. Line-level granularity for boolean operations would be too restrictive (`automation AND template` would rarely match anything because the two terms are unlikely to appear on the same line). Version-level granularity would be too permissive on mature corpora (almost every version contains almost every common term somewhere).

### 5.2 Operator semantics

For sub-expressions `P` and `Q` with result sets `R(P)` and `R(Q)`:

| Expression | Result set |
|---|---|
| `P AND Q` | `R(P) ∩ R(Q)` |
| `P OR Q` | `R(P) ∪ R(Q)` |
| `P AND NOT Q` | `R(P) ∖ R(Q)` |
| `(P)` | `R(P)` |

`NOT` is **not** a standalone operator in the runtime sense. It cannot evaluate to a set on its own (the complement of `R(Q)` against what? the entire corpus? the file system?). It only contributes to set difference through the combination `AND NOT`. This is enforced syntactically by the bounding rule in §6.

### 5.3 Final result presentation

After boolean evaluation, the result set `R(query)` contains file tuples. For presentation to the user (HTML, Markdown human, JSONL machine), the webapp re-fetches the actual match lines for each qualified file, from the **positive leaves only** of the query.

Concretely: for the query `foo AND bar AND NOT baz`, the webapp:

1. evaluates the boolean expression on file tuples to get the qualified set `Q`;
2. for each `(version, file) ∈ Q`, re-runs `rg` for each positive leaf (`foo`, `bar`) against that specific file and collects the matching lines;
3. emits these lines through the existing renderers.

Negative leaves (`baz` in the example) do not contribute lines to the output. They are filter-only. The output is a faithful representation of *why each file qualified positively*, not of *what was excluded*.

This rule ensures that the JSONL machine export (`contrat_machine_export.md`) remains compatible: every emitted `match` line corresponds to a real, positively-matching occurrence in the corpus.

---

## 6. Validation rules

These rules are enforced at parse time. A query violating any of them is refused with a structured error, never executed.

### 6.1 Syntactic validity

The query must parse against the EBNF in §4.4. Common syntax errors:

- unmatched parenthesis
- consecutive operators (`foo AND OR bar`)
- trailing operator (`foo AND`)
- leading binary operator (`AND foo`)
- adjacent leaves without operator (`foo bar`)
- empty quoted string (`""`) — see §6.4
- unterminated quoted string
- invalid escape sequence inside a quoted string

### 6.2 NOT bounding rule

This is the central validation rule. It enforces the invariant from §3:

> A `NOT` sub-expression at any point in the AST must be evaluable only as part of a set difference. Concretely: for every `NOT` node in the AST, the smallest enclosing scope must contain at least one *guaranteed positive contribution* that bounds the result set.

Formally, define a function `bounded(node)` over AST nodes:

- `bounded(leaf) = True`
- `bounded(NOT(x)) = False` — a NOT expression is never self-bounding
- `bounded(AND(x, y)) = bounded(x) ∨ bounded(y)` — AND is bounded if at least one operand is
- `bounded(OR(x, y)) = bounded(x) ∧ bounded(y)` — OR is bounded only if both operands are
- `bounded(PAREN(x)) = bounded(x)`

A query is valid iff `bounded(root) = True`.

**Examples.**

| Query | `bounded`? | Reason |
|---|---|---|
| `foo` | True | bare leaf |
| `foo AND bar` | True | both leaves bounded |
| `foo AND NOT bar` | True | AND with at least one bounded operand |
| `NOT foo` | False | unbounded NOT at root |
| `foo OR NOT bar` | False | OR with one unbounded operand |
| `(foo AND NOT bar) OR baz` | True | both OR operands are bounded |
| `(foo OR NOT bar) AND baz` | True | AND has `baz` as bounded operand |
| `NOT foo AND bar` | True | parses as `(NOT foo) AND bar`; AND has `bar` bounded |
| `NOT (foo OR bar)` | False | NOT at root, no bounded sibling |

The asymmetry between `AND` and `OR` is the key insight: an unbounded sub-expression in an `OR` infects the whole disjunction (because the result set must include unbounded contributions), while an unbounded sub-expression in an `AND` is rendered safe by any bounded sibling (because the bounded sibling caps the result set, and the unbounded NOT only ever removes from it).

### 6.3 Operator arity

`AND` and `OR` are binary. `NOT` is unary prefix. Postfix `NOT` (`foo NOT`) is invalid syntactically (caught by §6.1). Chained `NOT NOT foo` is **syntactically valid** but semantically equivalent to `foo`; the validator does not reject it but the parser normalizes it (see §7.2).

### 6.4 Leaf constraints

A leaf term must be non-empty after parsing.

- The bare word grammar guarantees at least one character.
- The quoted string `""` is empty and is **invalid**. The decision is conservative: an empty literal substring matches every line, which has no useful semantic and creates a degenerate query.

A quoted string may contain only the escape sequences defined in §4.2.

### 6.5 Query size limits

A query may contain at most:

- 32 leaves
- 16 NOT operators
- 64 operators in total (AND + OR + NOT combined)
- 16 levels of parenthesis nesting

These limits are deliberately conservative for v1. They protect against pathological queries and bound the worst-case engine invocations. They may be relaxed in a future version if a documented need arises. A query exceeding any limit is refused at parse time with a specific error indicating which limit was violated.

---

## 7. Parsing and normalization

### 7.1 Parser surface

The parser is a hand-written recursive-descent parser over the EBNF in §4.4. It produces an AST whose nodes are exactly the productions of the grammar. The parser is the single authority for syntactic validity: no second-pass regex check, no fallback heuristic.

### 7.2 Normalization

After parsing and before validation, the AST is normalized through a fixed sequence of transformations:

1. **Double negation elimination.** `NOT NOT x` → `x`. Applied recursively until no double-NOT remains.
2. **Single-child parenthesis removal.** `(x)` where `x` is a leaf or a NOT expression → `x`. Parentheses around AND/OR sub-expressions are preserved because they may shift precedence.
3. **Operator chain normalization.** A flat chain `a AND b AND c` is stored as a left-associative binary tree `AND(AND(a, b), c)`. Same for `OR`. This makes set-algebra evaluation order explicit.

Normalization is deterministic and idempotent. Two queries that normalize to the same AST are equivalent and will produce identical result sets. The normalized AST is what's used for validation (§6) and execution (§8).

### 7.3 Echoed query

The webapp must echo the parsed and normalized query back to the user in a canonical form, so the user can verify their intent was correctly understood. The canonical form:

- uses uppercase operators (`AND`, `OR`, `NOT`);
- uses single spaces around binary operators and after `NOT`;
- uses parentheses only where required by precedence;
- preserves quoting only where required by leaf content (a bare word that was quoted is re-emitted bare).

Example: the input `foo  AND  NOT(bar OR baz)` is echoed as `foo AND NOT (bar OR baz)`.

The canonical form is the textual representation of the normalized AST. It is what appears in the JSONL header's `query.text` field (`contrat_machine_export.md` §6). The user's verbatim input is preserved separately as `query.text_raw` in the same header object, for audit and traceability.

---

## 8. Execution strategy

### 8.1 Decomposition

Execution decomposes the validated AST into a finite set of single-term engine invocations and combines their results via set algebra in the webapp. The engine itself remains unchanged: it still answers single-term queries.

For each positive leaf `T` in the AST, the webapp invokes the engine once and parses the result into a set of `(version, file)` tuples. The webapp memoizes these sets within the lifetime of one query, so a leaf appearing multiple times in the AST (e.g., `(foo AND bar) OR (foo AND baz)`) triggers only one engine invocation for `foo`.

Negative leaves (those under a `NOT` node) are also evaluated to result sets. They are used only in set-difference operations and never contribute lines to the final output (§5.3).

### 8.2 Evaluation order

The AST is evaluated bottom-up. Each internal node combines the result sets of its children according to §5.2. The engine is never re-invoked during set-algebra evaluation; all leaf evaluations occur first, then set operations.

Short-circuit evaluation is **not** used. Even when a sub-expression is already empty, all leaves are evaluated, because:

- the cost of an engine invocation is bounded and predictable;
- determinism is easier to guarantee when execution order does not depend on intermediate results;
- short-circuit evaluation would interact subtly with timeout policies and result caching.

### 8.3 Per-leaf engine call

Each engine call uses the existing v0.4.0 compact protocol (`contrat_moteur_cli.md`), with the leaf term as the search string. Bare words and quoted strings are passed to the engine identically: the engine treats them as literal substrings. The webapp is responsible for escaping any character that `rg` would interpret as regex metacharacter — but since the engine is invoked in **fixed-string mode** (`rg -F` or equivalent), no escaping is required beyond shell-level argument passing.

### 8.4 Timeouts and limits

Each leaf invocation respects the existing per-call timeout configured at the webapp level. A boolean query inherits a global timeout that bounds the total wall-clock duration of all leaf calls combined. If the global timeout fires:

- the query is aborted;
- no partial JSONL is emitted (per `contrat_machine_export.md` §10);
- the user receives an HTTP 504 or equivalent error.

The boolean query limits of §6.5 ensure that the worst case is bounded: at most 32 engine calls per query, each bounded by the per-call timeout.

---

## 9. Error reporting

A query failing validation is reported to the user with a structured error:

| Field | Meaning |
|---|---|
| `error_type` | one of: `syntax_error`, `unbounded_not`, `empty_leaf`, `size_limit`, `invalid_escape` |
| `message` | a human-readable description |
| `position` | character offset in the input where the error was detected, or `null` if not localizable |
| `excerpt` | a short slice of the input around `position`, with a `^` marker, or `null` |

The error surface is identical in the webapp (HTML form validation, JSON for API consumers) and the CLI (stderr message and non-zero exit code). The error categories are stable across v0.5.x; new categories require a contract amendment.

---

## 10. Boundaries

This contract governs the query grammar itself. It does not govern:

- **The transport.** Queries are submitted through the webapp form, the webapp API, or the CLI. Each transport defines its own framing (query string parameter, JSON body, CLI argument). The grammar is identical in all three; only the framing differs.
- **The version-range and file filters.** These are pre-search filters applied before the boolean grammar is evaluated, defined in `contrat_webapp.md` and `contrat_moteur_cli.md`. The grammar operates on whatever subset of the corpus the filters select.
- **The result presentation.** Renderer selection (HTML, Markdown human, JSONL machine) is orthogonal to the grammar. The grammar produces a result set; renderers serialize it.
- **The archaeology layer.** No grammar construct triggers inferential evaluation. The grammar is structural-only.

---

## 11. Versioning

The grammar is versioned independently of the JSONL machine export (`contrat_machine_export.md`) and of the engine compact protocol (`contrat_moteur_cli.md`).

The current grammar is **boolean v1**. Future versions follow the same discipline as the machine export contract:

**Breaking changes** require a version bump (`v2`, `v3`, …). A breaking change is:

- adding, removing, or renaming an operator;
- changing operator precedence or associativity;
- changing leaf syntax (escape rules, reserved characters);
- changing case sensitivity defaults;
- changing the bounding rule (§6.2);
- changing result granularity (§5.1).

**Non-breaking changes** require no version bump but must be announced in the changelog:

- relaxing a size limit (§6.5);
- adding a new error category in §9 (consumers do not exhaustively switch on error categories).

The grammar version is not declared inline in queries (queries are short and user-written; an inline version marker would be intrusive). It is declared at the API or CLI level (`?grammar_version=v1` or `--grammar v1`), with `v1` as the default. When `v2` ships, `v1` remains accepted for a deprecation window of at least one minor release.

---

## 12. Validation

The v0.5.0 validation surface for this contract includes:

- **Parser tests**: every example query in this document is covered by a positive or negative test asserting parse success/failure with the expected AST or error category.
- **AST normalization tests**: golden tests asserting that equivalent inputs normalize to identical ASTs (e.g., `NOT NOT foo` and `foo`).
- **Bounding validation tests**: every example in the §6.2 table is covered, plus property-based tests generating random ASTs and checking the `bounded` function against an independent reference implementation.
- **Echoed query tests**: golden tests on the canonical form produced by §7.3 for a fixture set of inputs.
- **Execution tests**: against a fixture corpus, asserting that boolean queries produce the expected `(version, file)` set and that the lines emitted to the renderer are exactly those of positive leaves on qualified files.
- **Limit tests**: queries exceeding each limit in §6.5 are refused with the correct error category.
- **Determinism tests**: identical queries against the fixture corpus produce identical result sets across runs.
- **Doctrine drift tests**: the v0.4.0 doctrine validation surface is extended with a check that no banned phrasing (suggesting inference, smartness, semantic enrichment) appears in this contract or in implementation comments.

---

## 13. Amendment

Amendments to this contract follow the discipline defined in `roadmap.md` §13. Any change to §3 (invariants), §4 (surface syntax), §5 (semantics), §6 (validation rules), or §8 (execution strategy) requires:

- a documented justification in the commit message;
- a version bump if the change is breaking per §11;
- an update to the validation suite (§12);
- a corresponding entry in the changelog.

Non-doctrinal clarifications (typography, examples, cross-references) may be amended without version bump.

---

## Appendix A — Worked examples

The following examples illustrate the full pipeline from input to executed result, on an imagined corpus.

### A.1 Simple intersection

Input: `automation AND temperature`

Parsing: `AND(automation, temperature)`
Normalization: unchanged.
Bounding: `bounded(AND(automation, temperature)) = bounded(automation) ∨ bounded(temperature) = True`. Valid.
Echo: `automation AND temperature`
Execution:
- `R(automation)` = set of `(version, file)` containing the substring `automation` on some line.
- `R(temperature)` = idem for `temperature`.
- Result = `R(automation) ∩ R(temperature)`.
Presentation: for each qualified file, lines matching `automation` and lines matching `temperature` are emitted (deduplicated per line).

### A.2 Filter with NOT

Input: `automation AND NOT template`

Parsing: `AND(automation, NOT(template))`
Normalization: unchanged.
Bounding: `bounded(AND(automation, NOT(template))) = bounded(automation) ∨ bounded(NOT(template)) = True ∨ False = True`. Valid.
Echo: `automation AND NOT template`
Execution:
- `R(automation)` evaluated.
- `R(template)` evaluated (as a filter set).
- Result = `R(automation) ∖ R(template)`.
Presentation: for each qualified file, only lines matching `automation` are emitted. Lines matching `template` are *not* emitted (per §5.3).

### A.3 Refused query — unbounded NOT

Input: `NOT deprecated`

Parsing: `NOT(deprecated)`
Bounding: `bounded(NOT(deprecated)) = False`. Refused.
Error: `unbounded_not`, message *"NOT must be combined with at least one positive expression. Try `something AND NOT deprecated`."*

### A.4 Refused query — unbounded NOT inside OR

Input: `foo OR NOT bar`

Parsing: `OR(foo, NOT(bar))`
Bounding: `bounded(OR(foo, NOT(bar))) = bounded(foo) ∧ bounded(NOT(bar)) = True ∧ False = False`. Refused.
Error: `unbounded_not`, message *"In an OR expression, every operand must be self-bounded. The right operand of OR is unbounded."*

### A.5 Compound query with quoted leaf

Input: `"sensor.heating_temp" OR "sensor.boiler_temp"`

Parsing: `OR("sensor.heating_temp", "sensor.boiler_temp")`
Bounding: True.
Echo: `"sensor.heating_temp" OR "sensor.boiler_temp"` — quoting preserved because the leaves contain a dot.
Execution:
- Two engine calls, one per leaf.
- Result = `R("sensor.heating_temp") ∪ R("sensor.boiler_temp")`.

### A.6 Nested expression

Input: `(automation OR script) AND temperature AND NOT template`

Parsing: `AND(AND(OR(automation, script), temperature), NOT(template))`
Bounding: True at every level. Valid.
Echo: `(automation OR script) AND temperature AND NOT template`
Execution:
- Four engine calls: `automation`, `script`, `temperature`, `template`.
- Combine: `((R(automation) ∪ R(script)) ∩ R(temperature)) ∖ R(template)`.

---

## Appendix B — Document history

| Date | Version | Change |
|---|---|---|
| 2026-05-20 | 0.1 | Initial draft. Companion to `roadmap.md` §8 v0.5.0 scope and to `contrat_machine_export.md`. |
| 2026-05-20 | 0.2 | §7.3 corrected: the canonical form goes into `query.text`, but the user's raw input is also preserved in `query.text_raw` (per `contrat_machine_export.md` v0.3). Traceability requirement now explicit. |
