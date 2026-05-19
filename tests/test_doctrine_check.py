"""Tests for scripts/check_doctrine.py."""

from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_doctrine.py"


def _run(docs_root: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(docs_root)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_clean_docs_tree_exits_zero(tmp_path: pathlib.Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "a.md").write_text(
        "# Vision\n\nThe webapp parses the compact stdout for structural rendering.\n",
        encoding="utf-8",
    )

    result = _run(docs)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""


def test_banned_phrase_exits_one_and_reports(tmp_path: pathlib.Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "contrat.md").write_text(
        "Some prelude.\n"
        "The webapp does not interpret, parse, or reformat the engine stdout.\n"
        "Some postlude.\n",
        encoding="utf-8",
    )

    result = _run(docs)

    assert result.returncode == 1
    assert "contrat.md:2:" in result.stderr
    assert "does not interpret, parse, or reformat" in result.stderr


def test_banned_phrase_case_insensitive(tmp_path: pathlib.Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "vision.md").write_text(
        "The export encapsulates IT; IT does not rewrite IT.\n",
        encoding="utf-8",
    )

    result = _run(docs)

    assert result.returncode == 1
    assert "vision.md:1:" in result.stderr


def test_banned_phrase_outside_docs_tree_is_ignored(tmp_path: pathlib.Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "ok.md").write_text("All good here.\n", encoding="utf-8")

    other = tmp_path / "notes"
    other.mkdir()
    (other / "scratch.md").write_text(
        "Reminder: the export encapsulates it; it does not rewrite it.\n",
        encoding="utf-8",
    )

    result = _run(docs)

    assert result.returncode == 0, result.stderr
