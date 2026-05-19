"""
Engine compact format — contract tests (D3).

This module materializes the coupling between `engine.py` and the
webapp parser. It imports both:

- the engine producer functions (`format_footer`, `format_compact`)
  and the canonical separator constant (`SEP_LIGHT`);
- the webapp consumer regexes (`SUMMARY_RE_NOMINAL`,
  `SUMMARY_RE_TRUNCATED`, `SUMMARY_RE_TIMEOUT`, `COMPACT_LINE_RE`).

For each branch of the compact format contract (v1) defined in
`docs/contrat_moteur_cli.md`, the engine output is asserted to be
matched by the webapp regex that consumes it. A test failing here
means the contract documented in v0.4.0 no longer describes the
engine's actual output: the contract is to be corrected, or the
engine, or the regex — but the divergence must not stay silent.

This file does not test:

- the version marker `# ha-archive-search compact v1`. The marker
  is documented in D1 but its emission is implemented in D2; a test
  is added there.
- context mode output. Context mode is explicitly out of the
  stability contract (see contrat_moteur_cli.md, "Out-of-scope
  changes").
- TTY-conditional color output. Coloring is conditional and
  documented as such; testing it would require TTY mocking, which
  is disproportionate to the value.
- parser robustness against pathological inputs (e.g. path
  containing `:<digits>:`). That belongs to the webapp parser test
  suite, not to engine-side fixture tests.

Refs:
    docs/roadmap.md §6 D3, §7 v0.4.0
    docs/contrat_moteur_cli.md §Output format, §Format stability
"""

from __future__ import annotations

from ha_archive_search.engine import (
    COMPACT_FORMAT_MARKER,
    SEP_LIGHT,
    Match,
    SearchResult,
    format_compact,
    format_footer,
    print_output,
)
from ha_archive_search.webapp import (
    COMPACT_LINE_RE,
    SUMMARY_RE_NOMINAL,
    SUMMARY_RE_TIMEOUT,
    SUMMARY_RE_TRUNCATED,
)


def _status_line(footer: str) -> str:
    """Return the status line of a footer (second of the two output lines)."""
    lines = footer.splitlines()
    assert len(lines) == 2, f"footer must be 2 lines (separator + status), got {len(lines)}: {footer!r}"
    return lines[1]


def test_nominal_footer_matches_webapp_nominal_regex() -> None:
    """A nominal engine footer is recognized by SUMMARY_RE_NOMINAL."""
    result = SearchResult(
        matches=[],
        versions_count=2,
        shown_count=3,
        total_count=3,
        truncated=False,
        duration_s=0.18,
        timed_out=False,
    )

    footer = format_footer(result)
    status_line = _status_line(footer)

    assert SUMMARY_RE_NOMINAL.fullmatch(status_line), (
        f"nominal status line not matched by SUMMARY_RE_NOMINAL: {status_line!r}"
    )
    assert not SUMMARY_RE_TRUNCATED.fullmatch(status_line)
    assert not SUMMARY_RE_TIMEOUT.fullmatch(status_line)


def test_truncated_footer_matches_webapp_truncated_regex() -> None:
    """A truncated engine footer is recognized by SUMMARY_RE_TRUNCATED."""
    result = SearchResult(
        matches=[],
        versions_count=2,
        shown_count=200,
        total_count=1247,
        truncated=True,
        duration_s=0.32,
        timed_out=False,
    )

    footer = format_footer(result)
    status_line = _status_line(footer)

    assert SUMMARY_RE_TRUNCATED.fullmatch(status_line), (
        f"truncated status line not matched by SUMMARY_RE_TRUNCATED: {status_line!r}"
    )
    assert not SUMMARY_RE_NOMINAL.fullmatch(status_line)
    assert not SUMMARY_RE_TIMEOUT.fullmatch(status_line)


def test_timeout_footer_matches_webapp_timeout_regex() -> None:
    """A timeout engine footer is recognized by SUMMARY_RE_TIMEOUT."""
    result = SearchResult(
        matches=[],
        versions_count=2,
        shown_count=50,
        total_count=50,
        truncated=False,
        duration_s=30.0,
        timed_out=True,
    )

    footer = format_footer(result)
    status_line = _status_line(footer)

    assert SUMMARY_RE_TIMEOUT.fullmatch(status_line), (
        f"timeout status line not matched by SUMMARY_RE_TIMEOUT: {status_line!r}"
    )
    assert not SUMMARY_RE_NOMINAL.fullmatch(status_line)
    assert not SUMMARY_RE_TRUNCATED.fullmatch(status_line)


def test_footer_structure_is_separator_then_status_line() -> None:
    """Every footer starts with SEP_LIGHT followed by exactly one status line."""
    result = SearchResult(
        matches=[],
        versions_count=1,
        shown_count=0,
        total_count=0,
        truncated=False,
        duration_s=0.04,
        timed_out=False,
    )

    footer = format_footer(result)
    lines = footer.splitlines()

    assert len(lines) == 2, f"footer must be 2 lines, got {len(lines)}: {footer!r}"
    assert lines[0] == SEP_LIGHT, f"first line must be SEP_LIGHT, got {lines[0]!r}"
    assert SUMMARY_RE_NOMINAL.fullmatch(lines[1]), (
        f"zero-result status line not matched by SUMMARY_RE_NOMINAL: {lines[1]!r}"
    )


def test_compact_hit_line_matches_webapp_compact_regex() -> None:
    """Hit lines emitted by format_compact() are parsable by COMPACT_LINE_RE."""
    result = SearchResult(
        matches=[
            Match(
                version="2026-05-08_08-39_HomeAssistant_v2024.5_abc123",
                file="automations/heating/control.yaml",
                line_number=42,
                line="  condition: state sensor.temperature_outdoor",
                before=[],
                after=[],
            ),
            Match(
                version="2026-04-15_18-12_HomeAssistant_v2024.4",
                file="lovelace/dashboards/ups.yaml",
                line_number=58,
                line="entity: sensor.ups_charge",
                before=[],
                after=[],
            ),
        ],
        versions_count=2,
        shown_count=2,
        total_count=2,
        truncated=False,
        duration_s=0.05,
        timed_out=False,
    )

    lines = format_compact(result)

    assert len(lines) == 2, f"expected 2 hit lines, got {len(lines)}"
    for line in lines:
        m = COMPACT_LINE_RE.match(line)
        assert m is not None, f"hit line not parsable by COMPACT_LINE_RE: {line!r}"
        assert m.group("version")
        assert m.group("path")
        assert m.group("line").isdigit()


def test_compact_hit_line_preserves_trailing_whitespace_in_content() -> None:
    """format_compact() emits the source line verbatim, including trailing whitespace.

    This is a v1 contract obligation (contrat_moteur_cli.md, "content verbatim,
    including leading or trailing whitespace") and a non-regression guard for
    the B3 fix delivered in v0.3.1.
    """
    payload_with_trailing = "  entity: sensor.ups_charge   "
    result = SearchResult(
        matches=[
            Match(
                version="2026-05-08_08-39_x",
                file="config.yaml",
                line_number=10,
                line=payload_with_trailing,
                before=[],
                after=[],
            ),
        ],
        versions_count=1,
        shown_count=1,
        total_count=1,
        truncated=False,
        duration_s=0.01,
        timed_out=False,
    )

    lines = format_compact(result)

    assert len(lines) == 1
    line = lines[0]
    m = COMPACT_LINE_RE.match(line)
    assert m is not None, f"hit line not parsable: {line!r}"

    expected_suffix = ": " + payload_with_trailing
    assert line.endswith(expected_suffix), (
        f"trailing whitespace not preserved verbatim. "
        f"expected suffix {expected_suffix!r}, got line {line!r}"
    )


def test_print_output_emits_compact_format_marker_first(capsys) -> None:
    """Compact mode stdout starts with the compact v1 marker."""
    result = SearchResult(
        matches=[],
        versions_count=1,
        shown_count=0,
        total_count=0,
        truncated=False,
        duration_s=0.01,
        timed_out=False,
    )

    class Args:
        mode = "compact"

    print_output(result, Args())

    stdout = capsys.readouterr().out.splitlines()

    assert stdout[0] == COMPACT_FORMAT_MARKER
    assert stdout[1] == SEP_LIGHT


def test_print_output_does_not_emit_marker_in_context_mode(capsys) -> None:
    """Context mode is intentionally outside the compact stability contract."""
    result = SearchResult(
        matches=[],
        versions_count=1,
        shown_count=0,
        total_count=0,
        truncated=False,
        duration_s=0.01,
        timed_out=False,
    )

    class Args:
        mode = "context"

    print_output(result, Args())

    stdout = capsys.readouterr().out.splitlines()

    assert COMPACT_FORMAT_MARKER not in stdout
    assert stdout[0] == SEP_LIGHT
