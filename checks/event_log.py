"""Summarize recent Windows event log errors relevant to the AV pipeline."""
from __future__ import annotations
import logging
import subprocess
from dataclasses import dataclass

from report.finding import Finding, Severity

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EventQuery:
    source: str
    log_name: str
    level: int   # 2 = Error, 3 = Warning
    severity_on_hit: Severity
    remediation_id: str


EVENT_QUERIES: tuple[EventQuery, ...] = (
    EventQuery("WHEA-Logger", "System", 2, "HIGH", "driver_update_old"),
    EventQuery("Kernel-PnP", "System", 3, "LOW", "driver_update_old"),
    EventQuery("Microsoft-Windows-Audio", "System", 2, "MED", "audio_disable_apo_enhancements"),
    EventQuery("Microsoft-Windows-USB-USBPORT", "System", 2, "MED", "power_disable_usb_selective_suspend"),
)


def _build_xpath(q: EventQuery, days: int = 7) -> str:
    # Last N days in ms.
    ms = days * 24 * 3600 * 1000
    return (
        f"*[System[Provider[@Name='{q.source}'] and "
        f"Level={q.level} and "
        f"TimeCreated[timediff(@SystemTime) <= {ms}]]]"
    )


def run_event_query(q: EventQuery, days: int = 7) -> tuple[int, str | None]:
    """Returns (count, last_seen_iso)."""
    xpath = _build_xpath(q, days=days)
    result = subprocess.run(
        ["wevtutil", "qe", q.log_name, "/q:" + xpath, "/f:text", "/c:1000"],
        capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        log.warning("wevtutil failed for %s: %s", q.source, result.stderr)
        return 0, None

    # Count occurrences of "Event[" or "Log Name:" headers as proxy for events.
    text = result.stdout
    count = text.count("Log Name:")
    last_seen: str | None = None
    # Best-effort: scan for last Date/Time stamp.
    for line in reversed(text.splitlines()):
        if line.strip().startswith("Date:"):
            last_seen = line.split(":", 1)[1].strip()
            break
    return count, last_seen


def summarize_event_counts(
    counts: dict[str, int],
    last_seen: dict[str, str | None],
) -> list[Finding]:
    out: list[Finding] = []
    for q in EVENT_QUERIES:
        n = counts.get(q.source, 0)
        if n <= 0:
            continue
        out.append(Finding(
            severity=q.severity_on_hit,
            title=f"{q.source} errors in last 7 days",
            source_module="event_log",
            evidence={
                "count": str(n),
                "last_seen": last_seen.get(q.source) or "unknown",
                "log": q.log_name,
                "level": str(q.level),
            },
            suspected_cause=(
                f"{q.source} logged {n} error(s) recently — indicates an "
                "active fault in this subsystem."
            ),
            remediation_id=q.remediation_id,
        ))
    return out


def audit_event_logs(days: int = 7) -> list[Finding]:
    counts: dict[str, int] = {}
    last_seen: dict[str, str | None] = {}
    for q in EVENT_QUERIES:
        n, ts = run_event_query(q, days=days)
        counts[q.source] = n
        last_seen[q.source] = ts
    return summarize_event_counts(counts, last_seen)
