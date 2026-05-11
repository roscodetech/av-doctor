"""Enumerate USB hubs and flag internal hubs with selective-suspend enabled."""
from __future__ import annotations
import logging
import subprocess
from dataclasses import dataclass

from report.finding import Finding

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class HubRecord:
    instance_id: str
    is_internal: bool
    suspend_enabled: bool


def analyze_hubs(hubs: list[HubRecord]) -> list[Finding]:
    out: list[Finding] = []
    for h in hubs:
        if h.is_internal and h.suspend_enabled:
            out.append(Finding(
                severity="LOW",
                title=f"Internal USB hub has selective suspend enabled: {h.instance_id}",
                source_module="usb_hubs",
                evidence={"instance_id": h.instance_id, "suspend_enabled": "true"},
                suspected_cause=(
                    "Internal USB hubs host the built-in camera and microphone. "
                    "Selective suspend introduces wakeup latency at frame boundaries."
                ),
                remediation_id="power_disable_usb_selective_suspend",
            ))
    return out


def _enumerate_usb_hubs_live() -> list[HubRecord]:
    """Best-effort via PowerShell; returns [] on failure."""
    ps = (
        "Get-PnpDevice -Class USB -PresentOnly "
        "| Where-Object { $_.FriendlyName -match 'Hub' } "
        "| Select-Object InstanceId,FriendlyName "
        "| ConvertTo-Json -Compress"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        log.warning("usb hub enumeration failed: %s", result.stderr)
        return []
    import json
    try:
        data = json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        data = [data]
    out: list[HubRecord] = []
    for entry in data:
        iid = str(entry.get("InstanceId", ""))
        # Heuristic: instance IDs starting with "USB\\ROOT_HUB" are internal root hubs.
        is_internal = iid.upper().startswith("USB\\ROOT_HUB")
        # Suspend-enabled detection from registry is fragile; defer to powercfg's
        # global setting and treat all internal hubs as suspending if the global
        # USBSETTING flag is on. For now mark False; power_plan.py covers the global flag.
        out.append(HubRecord(instance_id=iid, is_internal=is_internal, suspend_enabled=False))
    return out


def audit_usb_hubs() -> list[Finding]:
    # In practice this finding fires via power_plan.py's global USB selective-suspend
    # check. This module's per-hub findings only fire if a future enhancement reads
    # per-device SelectiveSuspendEnabled from the registry. Live enumeration is here
    # as scaffolding for that follow-up.
    return analyze_hubs(_enumerate_usb_hubs_live())
