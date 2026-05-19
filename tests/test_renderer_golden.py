from jinja2 import Environment, FileSystemLoader

from ha_archive_search.webapp import (
    ParsedResults,
    VersionResult,
    FileResult,
    Hit,
    Summary,
    build_markdown_export,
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