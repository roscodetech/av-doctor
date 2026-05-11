"""Audit `powercfg /query` output for AV-pipeline-hostile settings."""
from __future__ import annotations
import logging
import re
import subprocess
from typing import Iterable

from report.finding import Finding

log = logging.getLogger(__name__)


# Each rule: (setting_guid, title, parser, evaluator)
# Parser turns hex index → meaningful value. Evaluator returns (severity, remediation_id) or None.

_USB_SELECTIVE_SUSPEND_GUID = "48e6b7a6-50f5-4782-a5d4-53bb8f07e226"
_MIN_PROC_STATE_GUID = "893dee8e-2bef-41e0-89c6-b55d0929964c"
_PCIE_ASPM_GUID = "ee12f906-d277-404b-b6da-e5fa1a576df5"
_WIFI_POWER_SAVING_GUID = "12bbebe6-58d6-4636-95bb-3217ef867c1a"


def _parse_settings(text: str) -> dict[str, int]:
    """Return setting_guid → AC index (decimal)."""
    settings: dict[str, int] = {}
    current_setting: str | None = None
    for line in text.splitlines():
        m = re.search(r"Power Setting GUID:\s*([0-9a-fA-F-]+)", line)
        if m:
            current_setting = m.group(1).lower()
            continue
        m = re.search(r"Current AC Power Setting Index:\s*0x([0-9a-fA-F]+)", line)
        if m and current_setting is not None:
            settings[current_setting] = int(m.group(1), 16)
            current_setting = None
    return settings


def audit_power_query_text(text: str) -> list[Finding]:
    """Parse powercfg /query text, return findings for known-bad settings."""
    settings = _parse_settings(text)
    out: list[Finding] = []

    usb = settings.get(_USB_SELECTIVE_SUSPEND_GUID)
    if usb is not None and usb != 0:
        out.append(Finding(
            severity="LOW",
            title="USB selective suspend enabled",
            source_module="power_plan",
            evidence={"ac_value": str(usb)},
            suspected_cause=(
                "USB hubs sleep between transfers; internal camera/mic hub "
                "re-wake adds latency at frame boundaries."
            ),
            remediation_id="power_disable_usb_selective_suspend",
        ))

    proc = settings.get(_MIN_PROC_STATE_GUID)
    if proc is not None and proc < 100:
        severity = "MED" if proc <= 10 else "LOW"
        out.append(Finding(
            severity=severity,
            title=f"Minimum processor state {proc}% on AC",
            source_module="power_plan",
            evidence={"ac_value_percent": str(proc)},
            suspected_cause=(
                "Low minimum P-state lets the CPU drop to deep idle. Waking "
                "back up under call load causes audible coil whine and audio glitches."
            ),
            remediation_id="power_min_processor_state_100",
        ))

    aspm = settings.get(_PCIE_ASPM_GUID)
    if aspm is not None and aspm != 0:
        out.append(Finding(
            severity="LOW",
            title="PCIe Link State Power Management active",
            source_module="power_plan",
            evidence={"ac_value": str(aspm)},
            suspected_cause=(
                "ASPM sleeps PCIe links including Wi-Fi/GPU, adding latency "
                "to packet and frame delivery."
            ),
            remediation_id="power_disable_pcie_link_state",
        ))

    wifi = settings.get(_WIFI_POWER_SAVING_GUID)
    if wifi is not None and wifi != 0:
        severity = "MED" if wifi >= 2 else "LOW"
        out.append(Finding(
            severity=severity,
            title="Wi-Fi adapter power saving mode active",
            source_module="power_plan",
            evidence={"ac_value": str(wifi)},
            suspected_cause=(
                "Wi-Fi radio sleeps between traffic bursts, causing latency "
                "spikes that audio buffers cannot absorb on a video call."
            ),
            remediation_id="wifi_disable_power_saving",
        ))

    return out


def run_powercfg_query() -> str:
    """Invoke powercfg /query on the active scheme. Requires no admin for read."""
    result = subprocess.run(
        ["powercfg", "/query", "SCHEME_CURRENT"],
        capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        log.warning("powercfg /query exited %d: %s", result.returncode, result.stderr)
    return result.stdout


def audit_current_power_plan() -> list[Finding]:
    """Live wrapper: run powercfg, audit the output."""
    return audit_power_query_text(run_powercfg_query())
