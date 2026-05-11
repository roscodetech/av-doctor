"""Tests for the remediations registry."""
import pytest
from report.remediations import REMEDIATIONS, Remediation, get_remediation


def test_every_remediation_has_required_fields():
    for rid, rem in REMEDIATIONS.items():
        assert isinstance(rem, Remediation), f"{rid} not a Remediation"
        assert rem.title, f"{rid} missing title"
        assert rem.commands, f"{rid} missing commands"
        assert rem.risk in ("safe", "moderate", "advanced"), f"{rid} bad risk"
        assert rem.rollback, f"{rid} missing rollback note"


def test_get_remediation_returns_known_id():
    rem = get_remediation("wifi_disable_uapsd")
    assert "Wi-Fi" in rem.title or "UAPSD" in rem.title


def test_get_remediation_raises_on_unknown():
    with pytest.raises(KeyError):
        get_remediation("not_a_real_id")


def test_known_remediation_ids_exist():
    # The check modules reference these by string; if any go missing the build breaks.
    required = {
        "wifi_disable_uapsd",
        "wifi_disable_power_saving",
        "power_min_processor_state_100",
        "power_disable_usb_selective_suspend",
        "power_disable_pcie_link_state",
        "audio_disable_apo_enhancements",
        "audio_disable_exclusive_mode_priority",
        "camera_disable_lenovo_effects",
        "camera_disable_studio_effects",
        "gpu_update_driver",
        "driver_update_old",
    }
    missing = required - REMEDIATIONS.keys()
    assert not missing, f"Missing remediation ids: {missing}"
