"""Tests for prereqs.py — admin + WPT detection logic."""
from pathlib import Path
from checks.prereqs import find_xperf, PrereqResult


def test_find_xperf_returns_path_if_exists(tmp_path: Path):
    fake = tmp_path / "xperf.exe"
    fake.write_text("not really xperf")
    found = find_xperf(extra_paths=[tmp_path])
    assert found == fake


def test_find_xperf_returns_none_if_missing(tmp_path: Path):
    found = find_xperf(extra_paths=[tmp_path])
    assert found is None


def test_prereq_result_summarizes():
    r = PrereqResult(is_admin=False, xperf_path=None)
    summary = r.summary()
    assert "Admin" in summary
    assert "xperf" in summary.lower()
