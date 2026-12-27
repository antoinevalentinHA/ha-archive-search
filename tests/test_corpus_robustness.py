"""Real searches on corpora that a third party may have."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from ha_archive_search import engine, webapp

VERSION = "2026-12-01_04-45_Demo_ab1"


@pytest.fixture(params=["rg", "grep"])
def search(request, tmp_path, monkeypatch, capsys):
    if not engine.shutil.which(request.param):
        pytest.skip(f"{request.param} is not installed")
    if request.param == "grep":
        monkeypatch.setattr(engine, "RG_CANDIDATES", [])

    def run(files: dict[str, bytes], *extra: str, root: str = "versions"):
        corpus = tmp_path / root
        for name, content in files.items():
            path = corpus / VERSION / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        monkeypatch.setattr(engine, "VERSIONS_ROOT", corpus)
        code = engine.main(["--query", "kitchen", *extra])
        captured = capsys.readouterr()
        return code, webapp.parse_compact_output(captured.out), captured

    return run


def hits(parsed) -> dict[str, list[str]]:
    return {f.path: [h.content for h in f.hits] for v in parsed.versions for f in v.files}


def test_a_file_in_another_encoding_does_not_fail_the_search(search):
    code, parsed, _ = search({"a.yaml": b"a: kitchen\n", "b.yaml": b"name: caf\xe9 kitchen\n"})
    assert code == 0
    assert hits(parsed)["a.yaml"] == ["a: kitchen"]


@pytest.mark.parametrize("separator", ["\u2028", "\x0c", "\x85"])
def test_a_line_is_never_cut(search, separator):
    line = f"x: kitchen {separator} after"
    _, parsed, _ = search({"a.yaml": line.encode() + b"\n"})
    assert hits(parsed) == {"a.yaml": [line]}


def test_windows_line_endings_are_not_part_of_the_content(search):
    _, parsed, _ = search({"a.yaml": b"x: kitchen\r\n"})
    assert hits(parsed) == {"a.yaml": ["x: kitchen"]}


@pytest.mark.parametrize("root", ["logs/versions", "temp/versions", "deps/x/versions"])
def test_exclusions_do_not_apply_to_the_parents_of_the_corpus(search, root):
    _, parsed, _ = search({"a.yaml": b"kitchen\n", "logs/b.yaml": b"kitchen\n",
                           ".storage/c.json": b"kitchen\n"}, root=root)
    assert set(hits(parsed)) == {"a.yaml"}


def test_documentation_scope(search, monkeypatch):
    monkeypatch.setattr(engine, "DOCS_DIR", "docs")
    files = {"a.yaml": b"kitchen\n", "docs/b.md": b"kitchen\n"}
    assert set(hits(search(files, "--docs-only")[1])) == {"docs/b.md"}
    assert set(hits(search(files, "--exclude-docs")[1])) == {"a.yaml"}


def test_context_mode(search):
    _, _, captured = search({"a.yaml": b"before\nkitchen\nafter\n"}, "--mode", "context")
    assert "a.yaml:2" in captured.out and "before" in captured.out and "after" in captured.out


def test_a_version_removed_by_retention_is_skipped(search, monkeypatch):
    real = engine.list_version_dirs
    monkeypatch.setattr(engine, "list_version_dirs", lambda: [
        engine.VERSIONS_ROOT / "2026-11-01_04-45_Gone_cd2", *real()])
    code, parsed, captured = search({"a.yaml": b"kitchen\n"}, "--all-versions")
    assert code == 0 and parsed.summary.versions == 1
    assert "removed meanwhile" in captured.err


def test_an_unreadable_file_gives_an_explanation(search, monkeypatch):
    # Simulated: the test suite may run as root, which can read everything.
    monkeypatch.setattr(engine.subprocess, "run", lambda *_, **__: SimpleNamespace(
        returncode=2, stdout="", stderr=""))
    code, _, captured = search({"a.yaml": b"kitchen\n"})
    assert code == engine.EXIT_ENVIRONMENT and "cannot be read" in captured.err


def test_the_configured_timeout_reaches_the_engine(monkeypatch):
    monkeypatch.setattr(webapp, "TIMEOUT_SECONDS", 25)
    command = webapp.build_command("x", {})
    assert command[command.index("--timeout") + 1] == "25"


def test_an_engine_timeout_is_reported_as_such(tmp_path, monkeypatch):
    monkeypatch.setattr(webapp, "VERSIONS_ROOT", tmp_path)
    monkeypatch.setattr(webapp, "SEARCH_CLI", Path(os.devnull))
    monkeypatch.setattr(webapp.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 3, "", ""))
    response = webapp.app.test_client().post("/search", data={"query": "x"})
    assert response.status_code == 504 and b"too long" in response.data
