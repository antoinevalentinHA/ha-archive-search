"""Host names accepted by the application."""

from __future__ import annotations

import pytest

from ha_archive_search import webapp


def _get(host: str, method: str = "get", path: str = "/health") -> int:
    return getattr(webapp.app.test_client(), method)(path, headers={"Host": host}).status_code


def test_any_name_is_accepted_by_default():
    assert _get("anything.example") == 200


@pytest.mark.parametrize("host, code", [
    ("search.home.example", 200),
    ("SEARCH.home.example:8443", 200),
    ("127.0.0.1:8099", 200),
    ("attacker.example", 421),
    ("search.home.example.attacker.example", 421),
])
def test_only_listed_names_are_accepted(monkeypatch, host, code):
    monkeypatch.setattr(webapp, "ALLOWED_HOSTS", frozenset({"search.home.example"}))
    assert _get(host) == code


def test_an_unknown_name_cannot_search(monkeypatch):
    monkeypatch.setattr(webapp, "ALLOWED_HOSTS", frozenset({"search.home.example"}))
    assert _get("attacker.example", "post", "/export") == 421
