"""Tests for trace_capture.py — wrap xperf invocations."""
from pathlib import Path
from unittest.mock import patch, MagicMock
from checks.trace_capture import build_capture_command, build_analyze_command


def test_capture_command_uses_latency_provider(tmp_path: Path):
    cmd = build_capture_command(xperf=Path("xperf.exe"), output_etl=tmp_path / "trace.etl")
    assert "xperf.exe" in cmd[0] or cmd[0] == "xperf.exe"
    assert "-on" in cmd
    assert any("Latency" in c for c in cmd)
    assert any("Profile" in c for c in cmd)


def test_analyze_command_runs_dpcisr(tmp_path: Path):
    etl = tmp_path / "trace.etl"
    csv = tmp_path / "dpc.csv"
    cmd = build_analyze_command(xperf=Path("xperf.exe"), etl=etl, out_csv=csv)
    assert "-i" in cmd
    assert str(etl) in cmd
    assert "dpcisr" in " ".join(cmd).lower()
    assert str(csv) in cmd
