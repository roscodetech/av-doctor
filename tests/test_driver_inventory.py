"""Tests for driver_inventory.py — parses pnputil /enum-drivers."""
from datetime import date
from pathlib import Path
from checks.driver_inventory import parse_pnputil_text, age_severity

FIXTURE = Path(__file__).parent / "fixtures" / "pnputil_sample.txt"


def test_parse_pnputil_extracts_av_relevant_drivers():
    text = FIXTURE.read_text(encoding="utf-8")
    drivers = parse_pnputil_text(text)
    originals = {d.original_name for d in drivers}
    # Net, MEDIA (audio), Image (camera) are AV-relevant. Display would be too.
    assert "netwtw14.inf" in originals
    assert "hdaudio.inf" in originals
    assert "lenovocam.inf" in originals
    assert "somerando.inf" in originals


def test_parse_pnputil_parses_dates_correctly():
    text = FIXTURE.read_text(encoding="utf-8")
    drivers = parse_pnputil_text(text)
    netw = next(d for d in drivers if d.original_name == "netwtw14.inf")
    assert netw.driver_date == date(2024, 8, 12)
    assert netw.version == "22.180.0.4"


def test_parse_pnputil_detects_unsigned():
    text = FIXTURE.read_text(encoding="utf-8")
    drivers = parse_pnputil_text(text)
    rando = next(d for d in drivers if d.original_name == "somerando.inf")
    assert rando.signed is False


def test_age_severity_thresholds():
    today = date(2026, 5, 11)
    # 6 months old → INFO
    assert age_severity(date(2025, 11, 11), today=today) == "INFO"
    # 18 months → LOW
    assert age_severity(date(2024, 11, 11), today=today) == "LOW"
    # 24 months → MED
    assert age_severity(date(2024, 5, 11), today=today) == "MED"
    # 36 months → MED (still MED, not HIGH — age alone isn't HIGH per spec)
    assert age_severity(date(2023, 5, 11), today=today) == "MED"


def test_parse_pnputil_produces_findings_for_av_class_only():
    text = FIXTURE.read_text(encoding="utf-8")
    from checks.driver_inventory import findings_from_pnputil_text
    findings = findings_from_pnputil_text(text, today=date(2026, 5, 11))
    titles = [f.title for f in findings]
    # Old Realtek audio driver (2022) should be flagged.
    assert any("Realtek" in t and "hdaudio.inf" in t for t in titles)
    # Old unsigned driver should be flagged HIGH (unsigned + in AV path).
    unsigned = next(f for f in findings if "somerando.inf" in f.title)
    assert unsigned.severity == "HIGH"
