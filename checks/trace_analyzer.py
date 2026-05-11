"""Parse xperf dpcisr CSV output and rank drivers by DPC severity."""
from __future__ import annotations
import csv
import logging
from pathlib import Path

from report.finding import Finding, Severity

log = logging.getLogger(__name__)

# Thresholds in microseconds, per spec.
_THRESHOLD_HIGH_US = 1000
_THRESHOLD_MED_US = 500

# Driver .sys → (vendor name, remediation_id)
_DRIVER_MAP: dict[str, tuple[str, str]] = {
    "netwtw14.sys": ("Intel Wi-Fi (Netwtw14)", "wifi_disable_uapsd"),
    "netwtw10.sys": ("Intel Wi-Fi (Netwtw10)", "wifi_disable_uapsd"),
    "netwtw08.sys": ("Intel Wi-Fi (Netwtw08)", "wifi_disable_uapsd"),
    "hdaudbus.sys": ("HD Audio Bus", "audio_disable_apo_enhancements"),
    "portcls.sys": ("Audio Port Class", "audio_disable_apo_enhancements"),
    "usbport.sys": ("USB Port Driver", "power_disable_usb_selective_suspend"),
    "lenovocamera.sys": ("Lenovo Camera", "camera_disable_lenovo_effects"),
    "igdkmd64.sys": ("Intel iGPU (igdkmd64)", "gpu_update_driver"),
    "nvlddmkm.sys": ("NVIDIA Display", "gpu_update_driver"),
    "amdkmdag.sys": ("AMD Display", "gpu_update_driver"),
}


def classify_dpc_severity(max_dpc_us: int) -> Severity:
    """Map a max-DPC duration to a severity per spec thresholds."""
    if max_dpc_us >= _THRESHOLD_HIGH_US:
        return "HIGH"
    if max_dpc_us >= _THRESHOLD_MED_US:
        return "MED"
    return "INFO"


def analyze_dpcisr_csv(csv_path: Path) -> list[Finding]:
    """Parse xperf dpcisr output, return one Finding per offender (MED+ only)."""
    if not csv_path.exists():
        raise FileNotFoundError(f"DPC CSV not found: {csv_path}")

    findings: list[Finding] = []
    with csv_path.open(encoding="utf-8") as f:
        reader = csv.DictReader(f, skipinitialspace=True)
        for row in reader:
            driver = (row.get("Driver") or "").strip()
            if not driver:
                continue
            try:
                max_us = int(row["Max Inclusive Duration (us)"])
            except (KeyError, ValueError) as exc:
                log.warning("Skipping row for %s: %s", driver, exc)
                continue

            severity = classify_dpc_severity(max_us)
            if severity == "INFO":
                continue

            vendor, remediation_id = _DRIVER_MAP.get(
                driver.lower(), (driver, "driver_update_old")
            )

            findings.append(
                Finding(
                    severity=severity,
                    title=f"{vendor} DPC latency ({driver})",
                    source_module="trace_analyzer",
                    evidence={
                        "driver": driver,
                        "max_dpc_us": str(max_us),
                        "total_dpc_ms": (row.get("Total Inclusive Duration (ms)") or "").strip(),
                        "count": (row.get("Count") or "").strip(),
                    },
                    suspected_cause=(
                        f"{vendor} held the CPU for {max_us}µs — "
                        + ("freeze threshold (>=1000µs)." if severity == "HIGH"
                           else "audio-glitch threshold (>=500µs).")
                    ),
                    remediation_id=remediation_id,
                )
            )
    return findings
