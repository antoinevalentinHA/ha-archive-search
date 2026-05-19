#!/usr/bin/env python3
"""
Doctrine drift check.

Scans markdown files under docs/ for v0.2.x doctrinal phrases that
contradict the v0.3.x structural rendering doctrine. These phrases
were explicitly identified by the v0.3.0 consolidated audit (B2) as
incompatible with the current contract:

    - the webapp now parses the engine compact stdout for structural
      rendering;
    - structured Markdown export is delivered, not encapsulated.

Any reappearance of these phrases in docs/ is treated as documentary
regression. This script enforces that boundary in pre-commit and CI.

Exit codes:
    0  no banned phrase found
    1  at least one banned phrase found

Output format on failure (one line per hit):
    <path>:<line>: banned phrase: <phrase>

Scope: docs/ tree only. Markdown files only (.md).
Matching: case-insensitive, exact substring.

See also:
    docs/roadmap.md §6 D9
    AUDIT_v0_3_0_consolidation.md §B2
"""

from __future__ import annotations

import pathlib
import sys


BANNED_PHRASES: tuple[str, ...] = (
    "does not interpret, parse, or reformat",
    "does not interpret, aggregate, or reformat",
    "It encapsulates it",
    "it does not parse it",
    "The export encapsulates it; it does not rewrite it",
    "without parsing, reformatting, or aggregating",
    "minimal envelope around the exact CLI engine stdout",
)


def find_banned_phrases(
    docs_root: pathlib.Path,
    banned: tuple[str, ...] = BANNED_PHRASES,
) -> list[tuple[pathlib.Path, int, str, str]]:
    """
    Walk docs_root for .md files, return list of (path, lineno, phrase, line).

    Matching is case-insensitive. Each (file, line) pair is reported once
    per banned phrase that appears in it.
    """
    hits: list[tuple[pathlib.Path, int, str, str]] = []

    if not docs_root.exists():
        return hits

    banned_lower = [(phrase, phrase.lower()) for phrase in banned]

    for path in sorted(docs_root.rglob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        for lineno, line in enumerate(text.splitlines(), start=1):
            line_lower = line.lower()
            for original, lower in banned_lower:
                if lower in line_lower:
                    hits.append((path, lineno, original, line.strip()))

    return hits


def main(argv: list[str] | None = None) -> int:
    """
    Run the doctrine check.

    argv[1], if present, overrides the docs/ root (used by tests).
    Default root: docs/ relative to current working directory.
    """
    argv = argv if argv is not None else sys.argv
    docs_root = pathlib.Path(argv[1]) if len(argv) > 1 else pathlib.Path("docs")

    hits = find_banned_phrases(docs_root)

    if not hits:
        return 0

    for path, lineno, phrase, _line in hits:
        print(f"{path}:{lineno}: banned phrase: {phrase}", file=sys.stderr)

    return 1


if __name__ == "__main__":
    sys.exit(main())
