"""GPU driver age check (Intel/NVIDIA/AMD)."""
from __future__ import annotations
import logging
import subprocess
from dataclasses import dataclass
from datetime import date

from report.finding import Finding

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class GPUInfo:
    name: str
    vendor: str
    driver_version: str
    driver_date: date


def analyze_gpu(gpus: list[GPUInfo], *, today: date | None = None) -> list[Finding]:
    today = today or date.today()
    out: list[Finding] = []
    for g in gpus:
        months_old = (today.year - g.driver_date.year) * 12 + (today.month - g.driver_date.month)
        if months_old < 12:
            continue
        sev = "MED" if months_old >= 18 else "LOW"
        out.append(Finding(
            severity=sev,
            title=f"GPU driver outdated: {g.vendor} {g.name}",
            source_module="gpu_acceleration",
            evidence={
                "vendor": g.vendor,
                "name": g.name,
                "version": g.driver_version,
                "date": g.driver_date.isoformat(),
                "months_old": str(months_old),
            },
            suspected_cause=(
                f"{g.vendor} GPU driver is {months_old} months old. The iGPU "
                "handles real-time video encode/decode in calls; old drivers "
                "regularly carry latency regressions that get fixed upstream."
            ),
            remediation_id="gpu_update_driver",
        ))
    return out


def _enumerate_gpus_live() -> list[GPUInfo]:
    ps = (
        "Get-CimInstance Win32_VideoController "
        "| Select-Object Name,AdapterCompatibility,DriverVersion,DriverDate "
        "| ConvertTo-Json -Compress"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        return []
    import json, re
    try:
        data = json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        data = [data]
    out: list[GPUInfo] = []
    for entry in data:
        date_field = str(entry.get("DriverDate") or "")
        # WMI returns dates like /Date(1707091200000)/ or 20240801000000.000000+000
        m = re.match(r".*(\d{8})", date_field)
        if not m:
            continue
        ds = m.group(1)
        try:
            d = date(int(ds[:4]), int(ds[4:6]), int(ds[6:8]))
        except ValueError:
            continue
        out.append(GPUInfo(
            name=str(entry.get("Name") or ""),
            vendor=str(entry.get("AdapterCompatibility") or ""),
            driver_version=str(entry.get("DriverVersion") or ""),
            driver_date=d,
        ))
    return out


def audit_gpu_drivers() -> list[Finding]:
    return analyze_gpu(_enumerate_gpus_live())
