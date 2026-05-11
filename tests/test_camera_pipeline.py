"""Tests for camera_pipeline.py."""
from checks.camera_pipeline import analyze_camera_state, CameraState


def test_clean_camera_state_no_findings():
    state = CameraState(
        lenovo_effects_service_running=False,
        windows_studio_effects_enabled=False,
        cameras=["Integrated Camera"],
    )
    assert analyze_camera_state(state) == []


def test_lenovo_effects_running_is_med():
    state = CameraState(
        lenovo_effects_service_running=True,
        windows_studio_effects_enabled=False,
        cameras=["Integrated Camera"],
    )
    findings = analyze_camera_state(state)
    lenovo = next(f for f in findings if "Lenovo" in f.title)
    assert lenovo.severity == "MED"
    assert lenovo.remediation_id == "camera_disable_lenovo_effects"


def test_studio_effects_enabled_is_low():
    state = CameraState(
        lenovo_effects_service_running=False,
        windows_studio_effects_enabled=True,
        cameras=["Integrated Camera"],
    )
    findings = analyze_camera_state(state)
    studio = next(f for f in findings if "Studio" in f.title)
    assert studio.severity == "LOW"
    assert studio.remediation_id == "camera_disable_studio_effects"


def test_both_enabled_produces_two_findings():
    state = CameraState(
        lenovo_effects_service_running=True,
        windows_studio_effects_enabled=True,
        cameras=["Integrated Camera"],
    )
    assert len(analyze_camera_state(state)) == 2
