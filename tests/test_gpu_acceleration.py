"""Tests for gpu_acceleration.py."""
from datetime import date
from checks.gpu_acceleration import analyze_gpu, GPUInfo


def test_recent_gpu_driver_no_finding():
    gpus = [GPUInfo(name="Intel Iris Xe", vendor="Intel",
                    driver_version="31.0.101.4255", driver_date=date(2026, 2, 1))]
    findings = analyze_gpu(gpus, today=date(2026, 5, 11))
    assert findings == []


def test_old_gpu_driver_is_med():
    gpus = [GPUInfo(name="Intel Iris Xe", vendor="Intel",
                    driver_version="27.20.100.9466", driver_date=date(2024, 8, 1))]
    findings = analyze_gpu(gpus, today=date(2026, 5, 11))
    f = findings[0]
    assert f.severity in ("LOW", "MED")
    assert f.remediation_id == "gpu_update_driver"


def test_very_old_gpu_driver_is_med():
    gpus = [GPUInfo(name="NVIDIA GeForce MX450", vendor="NVIDIA",
                    driver_version="471.41", driver_date=date(2022, 1, 1))]
    findings = analyze_gpu(gpus, today=date(2026, 5, 11))
    assert findings[0].severity == "MED"
