"""Tests for the Finding dataclass."""
import pytest
from report.finding import Finding, Severity, SEVERITY_ORDER


def test_finding_is_frozen():
    f = Finding(
        severity="HIGH",
        title="Test",
        source_module="test",
        evidence={"k": "v"},
        suspected_cause="cause",
        remediation_id="rid_test",
    )
    with pytest.raises(Exception):
        f.severity = "LOW"  # type: ignore[misc]


def test_severity_order_is_high_to_info():
    assert SEVERITY_ORDER == ("HIGH", "MED", "LOW", "INFO")


def test_finding_requires_known_severity():
    # Runtime validation, not just type-hint
    with pytest.raises(ValueError):
        Finding(
            severity="CATASTROPHIC",  # type: ignore[arg-type]
            title="x",
            source_module="x",
            evidence={},
            suspected_cause="x",
            remediation_id="x",
        )
