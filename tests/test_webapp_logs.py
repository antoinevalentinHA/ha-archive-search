"""Logs never hold the searched text, which may be a password being looked for."""

from __future__ import annotations

import logging
import subprocess

import pytest

from ha_archive_search import webapp

SECRET = "Sup3rS3cret"


@pytest.mark.parametrize("outcome", [
    subprocess.CompletedProcess([], 0, "", ""),
    subprocess.TimeoutExpired(["search", SECRET], 1),
    OSError("cannot start"),
])
def test_the_query_is_not_logged(tmp_path, monkeypatch, caplog, outcome):
    monkeypatch.setattr(webapp, "VERSIONS_ROOT", tmp_path)
    monkeypatch.setattr(webapp, "SEARCH_CLI", tmp_path)

    def run(*_args, **_kwargs):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(webapp.subprocess, "run", run)
    caplog.set_level(logging.DEBUG)
    webapp.run_search_cli(SECRET, {})
    assert "query_length=11" in caplog.text
    assert SECRET not in caplog.text
