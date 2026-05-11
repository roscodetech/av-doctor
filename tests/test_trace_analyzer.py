"""Tests for trace_analyzer.py — parses xperf dpcisr CSV into Findings."""
from pathlib import Path
import pytest
from checks.trace_analyzer import analyze_dpcisr_csv, classify_dpc_severity

FIXTURE = Path(__file__).parent / "fixtures" / "dpcisr_sample.csv"


def test_classify_dpc_severity_thresholds():
    assert classify_dpc_severity(50) == "INFO"
    assert classify_dpc_severity(499) == "INFO"
    assert classify_dpc_severity(500) == "MED"
    assert classify_dpc_severity(999) == "MED"
    assert classify_dpc_severity(1000) == "HIGH"
    assert classify_dpc_severity(1840) == "HIGH"


def test_analyze_dpcisr_produces_findings_for_high_offenders():
    findings = analyze_dpcisr_csv(FIXTURE)
    titles = [f.title for f in findings]
    # Netwtw14 (1840us) and LenovoCamera (1120us) must produce HIGH findings.
    assert any("Netwtw14.sys" in t for t in titles)
    assert any("LenovoCamera.sys" in t for t in titles)
    # ntoskrnl.exe (60us) should NOT produce a finding (INFO is filtered out).
    assert not any("ntoskrnl.exe" in t for t in titles)


def test_analyze_dpcisr_evidence_contains_max_and_total():
    findings = analyze_dpcisr_csv(FIXTURE)
    netw = next(f for f in findings if "Netwtw14.sys" in f.title)
    assert netw.evidence["max_dpc_us"] == "1840"
    assert netw.evidence["total_dpc_ms"] == "412.000"
    assert netw.severity == "HIGH"


def test_analyze_dpcisr_findings_use_correct_remediation_id():
    findings = analyze_dpcisr_csv(FIXTURE)
    netw = next(f for f in findings if "Netwtw14.sys" in f.title)
    # Wi-Fi driver should map to wifi_disable_uapsd.
    assert netw.remediation_id == "wifi_disable_uapsd"


def test_analyze_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        analyze_dpcisr_csv(Path("does/not/exist.csv"))
