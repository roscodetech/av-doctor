"""Parse `pnputil /enum-drivers` output and flag stale/unsigned AV drivers."""
from __future__ import annotations
import logging
import re
import subprocess
from dataclasses import dataclass
from datetime import date

from report.finding import Finding, Severity

log = logging.getLogger(__name__)

# AV-relevant Windows class GUIDs.
_AV_CLASS_GUIDS = {
    "{4d36e972-e325-11ce-bfc1-08002be10318}": "Network",
    "{4d36e96c-e325-11ce-bfc1-08002be10318}": "Audio (MEDIA)",
    "{4d36e968-e325-11ce-bfc1-08002be10318}": "Display",
    "{ca3e7ab9-b4c3-4ae6-8251-579ef933890f}": "Camera (Image)",
    "{6bdd1fc6-810f-11d0-bec7-08002be2092f}": "Imaging",
    "{36fc9e60-c465-11cf-8056-444553540000}": "USB",
}


@dataclass(frozen=True)
class DriverRecord:
    published_name: str
    original_name: str
    provider: str
    class_name: str
    class_guid: str
    driver_date: date
    version: str
    signed: bool


def parse_pnputil_text(text: str) -> list[DriverRecord]:
    """Parse a pnputil /enum-drivers dump. Tolerant of missing fields."""
    records: list[DriverRecord] = []
    blocks = re.split(r"\n\s*\n", text)
    for block in blocks:
        b = block.strip()
        if not b or "Published Name" not in b:
            continue
        fields: dict[str, str] = {}
        for line in b.splitlines():
            m = re.match(r"\s*([\w ]+?)\s*:\s*(.+?)\s*$", line)
            if m:
                fields[m.group(1).strip()] = m.group(2).strip()
            else:
                # Handle lines like "Signer Name:   " (value is blank/whitespace)
                m2 = re.match(r"\s*([\w ]+?)\s*:\s*$", line)
                if m2:
                    fields[m2.group(1).strip()] = ""

        date_str = fields.get("Driver Version", "").strip()
        m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})\s+(\S+)", date_str)
        if not m:
            log.debug("skipping driver block, bad date: %r", date_str)
            continue
        mm, dd, yy, ver = m.groups()
        try:
            dt = date(int(yy), int(mm), int(dd))
        except ValueError:
            continue

        signer = fields.get("Signer Name", "").strip()
        records.append(DriverRecord(
            published_name=fields.get("Published Name", ""),
            original_name=fields.get("Original Name", ""),
            provider=fields.get("Provider Name", ""),
            class_name=fields.get("Class Name", ""),
            class_guid=fields.get("Class GUID", "").lower(),
            driver_date=dt,
            version=ver,
            signed=bool(signer),
        ))
    return records


def age_severity(d: date, *, today: date | None = None) -> Severity:
    """Severity from driver age, per spec: <18mo INFO, 18-23mo LOW, >=24mo MED."""
    today = today or date.today()
    months_old = (today.year - d.year) * 12 + (today.month - d.month)
    if months_old >= 24:
        return "MED"
    if months_old >= 18:
        return "LOW"
    return "INFO"


def _dedupe_drivers(records: list["DriverRecord"]) -> list["DriverRecord"]:
    """Keep only the newest copy per (original_name, provider).

    Windows driver store often holds multiple staged copies of the same .inf
    (e.g. hdxlvsst.inf 2023-09, 2023-12, 2024-05). Each would produce its
    own finding, polluting the report. The newest copy is the one currently
    bound — that's what callers care about.
    """
    best: dict[tuple[str, str], "DriverRecord"] = {}
    for d in records:
        key = (d.original_name.lower(), d.provider.lower())
        prev = best.get(key)
        if prev is None or d.driver_date > prev.driver_date:
            best[key] = d
    return list(best.values())


def findings_from_pnputil_text(text: str, *, today: date | None = None) -> list[Finding]:
    """Return findings only for AV-class drivers that are stale or unsigned."""
    today = today or date.today()
    out: list[Finding] = []
    for d in _dedupe_drivers(parse_pnputil_text(text)):
        if d.class_guid not in _AV_CLASS_GUIDS:
            continue

        # Unsigned in AV path = HIGH regardless of age.
        if not d.signed:
            out.append(Finding(
                severity="HIGH",
                title=f"Unsigned driver in AV path: {d.provider} {d.original_name}",
                source_module="driver_inventory",
                evidence={
                    "original_name": d.original_name,
                    "provider": d.provider,
                    "class": d.class_name,
                    "version": d.version,
                    "date": d.driver_date.isoformat(),
                },
                suspected_cause=(
                    "Driver is unsigned. Unsigned drivers bypass Microsoft "
                    "compatibility validation and are a common source of "
                    "instability in real-time paths."
                ),
                remediation_id="driver_update_old",
            ))
            continue

        sev = age_severity(d.driver_date, today=today)
        if sev == "INFO":
            continue
        out.append(Finding(
            severity=sev,
            title=f"Stale {d.class_name} driver: {d.provider} {d.original_name}",
            source_module="driver_inventory",
            evidence={
                "original_name": d.original_name,
                "provider": d.provider,
                "class": d.class_name,
                "version": d.version,
                "date": d.driver_date.isoformat(),
            },
            suspected_cause=(
                f"Driver dated {d.driver_date.isoformat()}. Vendors regularly "
                "ship latency and stability fixes; old drivers in the AV path "
                "are a primary cause of real-time stutters."
            ),
            remediation_id="driver_update_old",
        ))
    return out


def run_pnputil_enum() -> str:
    """Invoke pnputil /enum-drivers. Requires admin."""
    result = subprocess.run(
        ["pnputil", "/enum-drivers"],
        capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        log.warning("pnputil /enum-drivers exit=%d stderr=%s", result.returncode, result.stderr)
    return result.stdout


def audit_current_drivers() -> list[Finding]:
    return findings_from_pnputil_text(run_pnputil_enum())
