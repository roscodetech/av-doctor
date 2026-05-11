"""Tests for the markdown report builder."""
from datetime import datetime
from report.finding import Finding
from report.builder import build_report, rank_findings


def _fake_findings() -> list[Finding]:
    return [
        Finding(
            severity="LOW",
            title="USB selective suspend enabled",
            source_module="power_plan",
            evidence={"setting": "enabled"},
            suspected_cause="USB suspend latency on internal hub",
            remediation_id="power_disable_usb_selective_suspend",
        ),
        Finding(
            severity="HIGH",
            title="Intel Wi-Fi DPC latency",
            source_module="trace_analyzer",
            evidence={"max_dpc_us": "1840", "driver": "Netwtw14.sys"},
            suspected_cause="Wi-Fi driver blocking CPU",
            remediation_id="wifi_disable_uapsd",
        ),
        Finding(
            severity="MED",
            title="Lenovo Smart Audio APO active",
            source_module="audio_apo",
            evidence={"apo": "LenovoSmartAudio.dll"},
            suspected_cause="Audio post-processing DSP",
            remediation_id="audio_disable_apo_enhancements",
        ),
    ]


def test_rank_findings_orders_high_med_low_info():
    ordered = rank_findings(_fake_findings())
    assert [f.severity for f in ordered] == ["HIGH", "MED", "LOW"]


def test_build_report_returns_markdown_with_sections():
    report = build_report(
        findings=_fake_findings(),
        machine="LENOVO ThinkPad X1",
        os_build="Windows 11 26200",
        run_mode="full",
        generated_at=datetime(2026, 5, 11, 11, 42),
        trace_path="traces/2026-05-11_11-42.etl",
    )
    assert "# AV Doctor Report" in report
    assert "## TL;DR" in report
    assert "## Evidence" in report
    assert "## Remediations" in report
    assert "## Appendix" in report
    assert "Intel Wi-Fi DPC latency" in report
    assert "Netwtw14.sys" in report
    # HIGH appears before MED in TL;DR
    tldr_idx = report.index("## TL;DR")
    evidence_idx = report.index("## Evidence")
    tldr_block = report[tldr_idx:evidence_idx]
    assert tldr_block.index("Intel Wi-Fi") < tldr_block.index("Lenovo Smart Audio")


def test_build_report_with_no_findings_says_clean():
    report = build_report(
        findings=[],
        machine="x",
        os_build="x",
        run_mode="quick",
        generated_at=datetime(2026, 5, 11, 11, 42),
        trace_path=None,
    )
    assert "No findings" in report or "clean" in report.lower()
