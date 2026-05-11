"""Tests for power_plan.py — audits powercfg /query output."""
from pathlib import Path
from checks.power_plan import audit_power_query_text

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "powercfg_query_sample.txt"


def test_audit_flags_usb_selective_suspend_enabled():
    text = FIXTURE_PATH.read_text(encoding="utf-8")
    findings = audit_power_query_text(text)
    titles = [f.title for f in findings]
    assert any("USB selective suspend" in t for t in titles)


def test_audit_flags_low_min_processor_state():
    text = FIXTURE_PATH.read_text(encoding="utf-8")
    findings = audit_power_query_text(text)
    proc = next(f for f in findings if "Minimum processor state" in f.title)
    assert proc.severity in ("LOW", "MED")
    assert proc.evidence["ac_value_percent"] == "5"


def test_audit_flags_pcie_aspm_active():
    text = FIXTURE_PATH.read_text(encoding="utf-8")
    findings = audit_power_query_text(text)
    titles = [f.title for f in findings]
    assert any("PCIe" in t or "Link State" in t for t in titles)


def test_audit_flags_wifi_power_saving():
    text = FIXTURE_PATH.read_text(encoding="utf-8")
    findings = audit_power_query_text(text)
    titles = [f.title for f in findings]
    assert any("Wi-Fi" in t or "Wireless" in t for t in titles)


def test_audit_clean_powerplan_returns_no_findings():
    clean = """
  Subgroup GUID: 0012ee47-9041-4b5d-9b77-535fba8b1442
    Power Setting GUID: 48e6b7a6-50f5-4782-a5d4-53bb8f07e226
      Current AC Power Setting Index: 0x00000000
  Subgroup GUID: 54533251-82be-4824-96c1-47b60b740d00
    Power Setting GUID: 893dee8e-2bef-41e0-89c6-b55d0929964c
      Current AC Power Setting Index: 0x00000064
  Subgroup GUID: 501a4d13-42af-4429-9fd1-a8218c268e20
    Power Setting GUID: ee12f906-d277-404b-b6da-e5fa1a576df5
      Current AC Power Setting Index: 0x00000000
  Subgroup GUID: 19cbb8fa-5279-450e-9fac-8a3d5fedd0c1
    Power Setting GUID: 12bbebe6-58d6-4636-95bb-3217ef867c1a
      Current AC Power Setting Index: 0x00000000
"""
    findings = audit_power_query_text(clean)
    assert findings == []
