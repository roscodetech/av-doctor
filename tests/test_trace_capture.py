"""Tests for trace_capture.py — wrap xperf invocations."""
from pathlib import Path
from unittest.mock import patch, MagicMock
from checks.trace_capture import build_capture_command, build_analyze_command, analyze_trace


def test_capture_command_uses_latency_provider(tmp_path: Path):
    cmd = build_capture_command(xperf=Path("xperf.exe"), output_etl=tmp_path / "trace.etl")
    assert "xperf.exe" in cmd[0] or cmd[0] == "xperf.exe"
    assert "-on" in cmd
    assert any("Latency" in c for c in cmd)
    assert any("Profile" in c for c in cmd)


def test_capture_command_sizes_up_etw_buffers(tmp_path: Path):
    """Default ETW buffer sizing drops events under Latency+DISPATCHER +
    stackwalk Profile load; the capture command must request larger buffers
    so xperf -a doesn't refuse to analyze the trace afterward."""
    cmd = build_capture_command(xperf=Path("xperf.exe"), output_etl=tmp_path / "trace.etl")
    assert "-BufferSize" in cmd
    assert "-MinBuffers" in cmd
    assert "-MaxBuffers" in cmd


def test_analyze_command_runs_dpcisr(tmp_path: Path):
    etl = tmp_path / "trace.etl"
    csv = tmp_path / "dpc.csv"
    cmd = build_analyze_command(xperf=Path("xperf.exe"), etl=etl, out_csv=csv)
    assert "-i" in cmd
    assert str(etl) in cmd
    assert "dpcisr" in " ".join(cmd).lower()
    assert str(csv) in cmd


def test_analyze_trace_tolerates_lost_events_when_csv_produced(tmp_path: Path):
    """xperf -a returns nonzero and warns 'Events were lost' under heavy
    load, but still writes a usable CSV — this should not be fatal."""
    etl = tmp_path / "trace.etl"
    etl.write_bytes(b"fake")
    csv = tmp_path / "trace_dpcisr.csv"
    csv.write_text("Timer,DPC,ISR\n1,2,3\n")

    fake_result = MagicMock(
        returncode=1,
        stdout="",
        stderr="61550 Events were lost in this trace.  Data may be unreliable.",
    )
    with patch("subprocess.run", return_value=fake_result):
        out = analyze_trace(xperf=Path("xperf.exe"), etl=etl, out_dir=tmp_path)

    assert out == csv


def test_analyze_trace_raises_on_unrelated_failure(tmp_path: Path):
    """A genuine xperf failure (not the lost-events warning) must still raise."""
    etl = tmp_path / "trace.etl"
    etl.write_bytes(b"fake")

    fake_result = MagicMock(returncode=1, stdout="", stderr="ETL file is corrupt")
    with patch("subprocess.run", return_value=fake_result):
        try:
            analyze_trace(xperf=Path("xperf.exe"), etl=etl, out_dir=tmp_path)
            assert False, "expected RuntimeError"
        except RuntimeError as e:
            assert "corrupt" in str(e)
