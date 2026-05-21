"""
Deprecation signaling tests.
"""

from ha_archive_search.engine import parse_args


def test_regex_flag_emits_deprecation_warning(capsys):
    parse_args(["--query", "foo", "--regex"])

    captured = capsys.readouterr()

    assert "--regex is deprecated" in captured.err
    assert "v0.6.0" in captured.err


def test_no_regex_flag_emits_no_warning(capsys):
    parse_args(["--query", "foo"])

    captured = capsys.readouterr()

    assert "--regex" not in captured.err