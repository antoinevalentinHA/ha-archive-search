import json
import pytest

from jinja2 import Environment, FileSystemLoader

from ha_archive_search.webapp import (
    ParsedResults,
    VersionResult,
    FileResult,
    Hit,
    Summary,
    build_markdown_export,
    build_jsonl_export,
)


env = Environment(
    loader=FileSystemLoader("src/ha_archive_search/templates"),
    autoescape=True,
)

template = env.get_template("index.html")


def render_html(parsed):
    return template.render(
        app_name="ha-archive-search",
        query="sensor.test",
        output="",
        error="",
        parsed=parsed,
        context=False,
        latest=False,
        all_versions=False,
        exclude_docs=False,
        docs_only=False,
    )


def test_markdown_export_golden_nominal_compact_v1():
    stdout = (
        "# ha-archive-search compact v1\n"
        "[2026-05-18_x] config.yaml:42: hello\n"
        "3 results across 2 versions  •  duration 0.18 s"
    )

    markdown = build_markdown_export(
        query="sensor.test",
        options={
            "context": False,
            "latest": False,
            "all_versions": False,
            "exclude_docs": False,
            "docs_only": False,
        },
        stdout=stdout,
    )

    assert "# ha-archive-search — Results" in markdown
    assert "## Query" in markdown
    assert "## Summary" in markdown
    assert "## Results" in markdown

    assert "- Results: `3`" in markdown
    assert "- Versions: `2`" in markdown
    assert "- Duration: `0.18 s`" in markdown

    assert "### `2026-05-18_x`" in markdown
    assert "#### `config.yaml` — 1 occurrence" in markdown
    assert "- **L42** — ` hello`" in markdown

    assert "Summary parsing: `failed`" not in markdown


def test_jsonl_export_golden_nominal_compact_v1(monkeypatch):
    stdout = (
        "# ha-archive-search compact v1\n"
        "[2026-05-18_x] config.yaml:42: hello\n"
        "1 result across 1 version  •  duration 0.18 s"
    )

    monkeypatch.setattr(
        "ha_archive_search.webapp.jsonl_timestamp",
        lambda: "2026-05-20T13:42:41Z",
    )

    jsonl = build_jsonl_export(
        query="sensor.test",
        options={
            "context": False,
            "latest": False,
            "all_versions": False,
            "exclude_docs": False,
            "docs_only": False,
        },
        stdout=stdout,
    )

    expected = (
        '{"type":"header","format":"ha-archive-search-machine","version":"v1","emitted_at":"2026-05-20T13:42:41Z","query":{"text":"sensor.test","text_raw":"sensor.test","mode":"compact","grammar_version":null,"filters":{"version_range":null,"last_n":null,"date_prefix":null}}}\n'
        '{"type":"match","version":"2026-05-18_x","version_index":0,"file":"config.yaml","line_number":42,"content":" hello","match_span":null}\n'
        '{"type":"footer","match_count":1,"version_count":1,"file_count":1,"truncated":false,"elapsed_ms":180}\n'
    )

    assert jsonl == expected

    for line in jsonl.splitlines():
        json.loads(line)


def test_jsonl_export_rejects_context_mode():
    stdout = "whatever"

    try:
        build_jsonl_export(
            query="sensor.test",
            options={
                "context": True,
                "latest": False,
                "all_versions": False,
                "exclude_docs": False,
                "docs_only": False,
            },
            stdout=stdout,
        )
    except ValueError as exc:
        assert "compact mode" in str(exc)
    else:
        raise AssertionError("Expected ValueError for JSONL export in context mode")


def test_html_render_golden_nominal_summary():
    parsed = ParsedResults(
        versions=(
            VersionResult(
                version="2026-05-18_x",
                files=(
                    FileResult(
                        path="config.yaml",
                        hits=(
                            Hit(line=42, content=" hello"),
                        ),
                    ),
                ),
            ),
        ),
        summary=Summary(
            status="nominal",
            count=3,
            total=None,
            versions=2,
            duration="0.18",
            raw_footer=None,
        ),
    )

    html = render_html(parsed)

    assert '3 results' in html
    assert '2 versions' in html
    assert '0.18 s' in html

    assert '2026-05-18_x' in html
    assert 'config.yaml' in html
    assert 'hello' in html
    assert 'L42' in html

    assert 'class="badge badge-status badge-status-truncated"' not in html
    assert 'class="badge badge-status badge-status-timeout"' not in html


def _jsonl_options() -> dict[str, bool]:
    return {
        "context": False,
        "latest": False,
        "all_versions": False,
        "exclude_docs": False,
        "docs_only": False,
    }


def test_jsonl_export_refuses_when_footer_missing():
    stdout = "# ha-archive-search compact v1\n[v1] f.yaml:1: hello"

    with pytest.raises(ValueError, match="footer missing or unrecognized"):
        build_jsonl_export("q", _jsonl_options(), stdout)


def test_jsonl_export_refuses_on_timeout_footer():
    stdout = (
        "# ha-archive-search compact v1\n"
        "[v1] f.yaml:1: hello\n"
        "query timeout: 1 partial result (not guaranteed) across 1 version  •  duration 30.00 s"
    )

    with pytest.raises(ValueError, match="timeout"):
        build_jsonl_export("q", _jsonl_options(), stdout)


def test_jsonl_export_refuses_on_unrecognized_footer():
    stdout = (
        "# ha-archive-search compact v1\n"
        "[v1] f.yaml:1: hello\n"
        "engine completed in 42 milliseconds"
    )

    with pytest.raises(ValueError, match="footer missing or unrecognized"):
        build_jsonl_export("q", _jsonl_options(), stdout)


def test_jsonl_export_version_index_is_zero_based_in_result_stream(
    monkeypatch,
):
    stdout = (
        "# ha-archive-search compact v1\n"
        "[2026-05-18_x] config.yaml:42: hello\n"
        "[2026-05-19_y] config.yaml:43: world\n"
        "2 results across 2 versions  •  duration 0.18 s"
    )

    monkeypatch.setattr(
        "ha_archive_search.webapp.jsonl_timestamp",
        lambda: "2026-05-20T13:42:41Z",
    )

    jsonl = build_jsonl_export(
        query="sensor.test",
        options=_jsonl_options(),
        stdout=stdout,
    )

    matches = [
        json.loads(line)
        for line in jsonl.splitlines()
        if '"type":"match"' in line
    ]

    assert matches[0]["version_index"] == 0
    assert matches[1]["version_index"] == 1
