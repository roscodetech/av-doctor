"""Tests for audio_apo.py — analyzes registry-derived APO records."""
from checks.audio_apo import analyze_apos, APORecord


def test_no_third_party_apos_returns_no_findings():
    apos = [
        APORecord(device="Speakers", dll_path="C:\\Windows\\System32\\MSAudioDsp.dll",
                  vendor="Microsoft", exclusive_mode_allowed=False),
    ]
    findings = analyze_apos(apos)
    assert findings == []


def test_lenovo_apo_flagged_med():
    apos = [
        APORecord(device="Speakers", dll_path="C:\\Windows\\System32\\LenovoSmartAudio.dll",
                  vendor="Lenovo", exclusive_mode_allowed=True),
    ]
    findings = analyze_apos(apos)
    lenovo = next(f for f in findings if "Lenovo" in f.title)
    assert lenovo.severity == "MED"
    assert lenovo.remediation_id == "audio_disable_apo_enhancements"


def test_exclusive_mode_allowed_flagged():
    apos = [
        APORecord(device="Speakers", dll_path="C:\\Windows\\System32\\foo.dll",
                  vendor="Realtek", exclusive_mode_allowed=True),
    ]
    findings = analyze_apos(apos)
    titles = [f.title for f in findings]
    assert any("exclusive" in t.lower() for t in titles)


def test_dolby_apo_flagged():
    apos = [
        APORecord(device="Speakers", dll_path="C:\\Program Files\\Dolby\\DolbyAPO.dll",
                  vendor="Dolby Laboratories", exclusive_mode_allowed=False),
    ]
    findings = analyze_apos(apos)
    assert any("Dolby" in f.title for f in findings)
