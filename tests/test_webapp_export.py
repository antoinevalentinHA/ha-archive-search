from types import SimpleNamespace

from ha_archive_search import webapp


def test_jsonl_export_returns_502_when_engine_footer_is_invalid(monkeypatch):
    client = webapp.app.test_client()

    def fake_run_search_cli(query, options):
        return SimpleNamespace(
            returncode=0,
            stdout="# ha-archive-search compact v1\n[v1] f.yaml:1: hello",
            stderr="",
        ), None, 200

    monkeypatch.setattr(webapp, "run_search_cli", fake_run_search_cli)

    response = client.post(
        "/export",
        data={
            "query": "hello",
            "format": "jsonl",
            "latest": "on",
        },
    )

    assert response.status_code == 502
    assert b"JSONL export refused" in response.data