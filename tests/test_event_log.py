"""Tests for event_log.py — counts AV-relevant Windows event log errors."""
from checks.event_log import summarize_event_counts, EVENT_QUERIES


def test_event_queries_cover_required_sources():
    sources = {q.source for q in EVENT_QUERIES}
    assert "WHEA-Logger" in sources
    assert "Kernel-PnP" in sources
    # Audio service errors
    assert any("Audio" in s for s in sources)


def test_summarize_zero_counts_returns_no_findings():
    counts = {q.source: 0 for q in EVENT_QUERIES}
    last_seen = {q.source: None for q in EVENT_QUERIES}
    findings = summarize_event_counts(counts, last_seen)
    assert findings == []


def test_summarize_whea_error_is_high():
    counts = {"WHEA-Logger": 3}
    counts.update({q.source: 0 for q in EVENT_QUERIES if q.source != "WHEA-Logger"})
    last_seen = {q.source: None for q in EVENT_QUERIES}
    last_seen["WHEA-Logger"] = "2026-05-09T14:22:00"
    findings = summarize_event_counts(counts, last_seen)
    whea = next(f for f in findings if "WHEA" in f.title)
    assert whea.severity == "HIGH"
    assert whea.evidence["count"] == "3"


def test_summarize_audio_errors_med():
    counts = {q.source: 0 for q in EVENT_QUERIES}
    counts["Microsoft-Windows-Audio"] = 5
    last_seen = {q.source: "2026-05-10T09:00:00" for q in EVENT_QUERIES}
    findings = summarize_event_counts(counts, last_seen)
    aud = next(f for f in findings if "Audio" in f.title)
    assert aud.severity == "MED"
