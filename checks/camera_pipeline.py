"""Detect continuous-inference camera pipelines (Lenovo effects, Studio Effects)."""
from __future__ import annotations
import logging
import subprocess
from dataclasses import dataclass, field

from report.finding import Finding

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CameraState:
    lenovo_effects_service_running: bool
    windows_studio_effects_enabled: bool
    cameras: list[str] = field(default_factory=list)


def analyze_camera_state(state: CameraState) -> list[Finding]:
    out: list[Finding] = []
    if state.lenovo_effects_service_running:
        out.append(Finding(
            severity="MED",
            title="Lenovo camera intelligent effects service active",
            source_module="camera_pipeline",
            evidence={
                "service_running": "true",
                "cameras": ", ".join(state.cameras) or "(none enumerated)",
            },
            suspected_cause=(
                "Lenovo's intelligent camera service runs per-frame neural-net "
                "inference, consuming GPU/CPU and stalling audio threads on "
                "shared cores."
            ),
            remediation_id="camera_disable_lenovo_effects",
        ))
    if state.windows_studio_effects_enabled:
        out.append(Finding(
            severity="LOW",
            title="Windows Studio Effects enabled",
            source_module="camera_pipeline",
            evidence={
                "studio_effects": "enabled",
                "cameras": ", ".join(state.cameras) or "(none enumerated)",
            },
            suspected_cause=(
                "Studio Effects (eye contact, background blur, auto framing) "
                "run a per-frame NPU/GPU pipeline that adds latency and "
                "shared-resource contention to the AV path."
            ),
            remediation_id="camera_disable_studio_effects",
        ))
    return out


def _lenovo_camera_service_running() -> bool:
    """Best-effort detection via sc query of known Lenovo camera services."""
    candidates = ("LenovoIntelligentVisionService", "LenovoIntelligentCamera")
    for svc in candidates:
        result = subprocess.run(
            ["sc", "query", svc],
            capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
        )
        if "RUNNING" in result.stdout.upper():
            return True
    return False


def _studio_effects_enabled() -> bool:
    """Read Windows Studio Effects toggle from registry. Returns False on failure."""
    try:
        import winreg  # type: ignore[import-not-found]
    except ImportError:
        return False
    key_path = r"Software\Microsoft\Windows\CurrentVersion\MediaCapture\Camera"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            val, _ = winreg.QueryValueEx(k, "EnableStudioEffects")
            return bool(val)
    except OSError:
        return False


def _enumerate_cameras() -> list[str]:
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-PnpDevice -Class Camera -Status OK | Select-Object -ExpandProperty FriendlyName"],
        capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        return []
    return [ln.strip() for ln in result.stdout.splitlines() if ln.strip()]


def audit_camera_pipeline() -> list[Finding]:
    state = CameraState(
        lenovo_effects_service_running=_lenovo_camera_service_running(),
        windows_studio_effects_enabled=_studio_effects_enabled(),
        cameras=_enumerate_cameras(),
    )
    return analyze_camera_state(state)
