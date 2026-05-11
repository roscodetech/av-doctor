"""Tests for usb_hubs.py."""
from checks.usb_hubs import analyze_hubs, HubRecord


def test_no_internal_hubs_with_suspend_returns_no_findings():
    hubs = [HubRecord(instance_id="USB\\ROOT_HUB30", is_internal=True, suspend_enabled=False)]
    assert analyze_hubs(hubs) == []


def test_internal_hub_with_suspend_enabled_is_low():
    hubs = [HubRecord(instance_id="USB\\ROOT_HUB30", is_internal=True, suspend_enabled=True)]
    findings = analyze_hubs(hubs)
    assert len(findings) == 1
    assert findings[0].severity == "LOW"
    assert findings[0].remediation_id == "power_disable_usb_selective_suspend"


def test_external_hub_with_suspend_is_info_skipped():
    hubs = [HubRecord(instance_id="USB\\VID_05E3", is_internal=False, suspend_enabled=True)]
    # External hubs (USB sticks, dongles) are fine to suspend — not flagged.
    assert analyze_hubs(hubs) == []
