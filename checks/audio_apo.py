"""Detect third-party audio APOs and exclusive-mode misconfigurations."""
from __future__ import annotations
import logging
from dataclasses import dataclass

from report.finding import Finding

log = logging.getLogger(__name__)

_THIRD_PARTY_VENDORS = ("dolby", "realtek", "lenovo", "waves", "nahimic", "creative")


@dataclass(frozen=True)
class APORecord:
    device: str
    dll_path: str
    vendor: str
    exclusive_mode_allowed: bool


def _is_third_party(vendor: str, dll_path: str) -> bool:
    v = vendor.lower()
    p = dll_path.lower()
    return any(s in v or s in p for s in _THIRD_PARTY_VENDORS)


def analyze_apos(apos: list[APORecord]) -> list[Finding]:
    out: list[Finding] = []
    seen_exclusive = False
    for apo in apos:
        if _is_third_party(apo.vendor, apo.dll_path):
            out.append(Finding(
                severity="MED",
                title=f"{apo.vendor} audio APO active on {apo.device}",
                source_module="audio_apo",
                evidence={
                    "device": apo.device,
                    "dll": apo.dll_path,
                    "vendor": apo.vendor,
                },
                suspected_cause=(
                    f"{apo.vendor} APO runs DSP on every audio buffer. "
                    "Buggy or stale APOs are a common source of cross-app audio glitches."
                ),
                remediation_id="audio_disable_apo_enhancements",
            ))
        if apo.exclusive_mode_allowed and not seen_exclusive:
            out.append(Finding(
                severity="LOW",
                title=f"Exclusive mode allowed on {apo.device}",
                source_module="audio_apo",
                evidence={"device": apo.device},
                suspected_cause=(
                    "Apps taking exclusive control cause buffer-mode transitions "
                    "that other apps' streams stall through."
                ),
                remediation_id="audio_disable_exclusive_mode_priority",
            ))
            seen_exclusive = True
    return out


def enumerate_apos_live() -> list[APORecord]:
    """Walk registry under MMDevices to enumerate active APOs.

    Returns [] on any failure — this is best-effort and integration-tested.
    """
    try:
        import winreg  # type: ignore[import-not-found]
    except ImportError:
        return []
    apos: list[APORecord] = []
    base = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as render:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(render, i)
                except OSError:
                    break
                i += 1
                # Read Properties\{guid}\FxProperties etc. Best-effort.
                # For brevity in scaffold: only attempt to read device friendly name.
                try:
                    with winreg.OpenKey(render, sub + r"\Properties") as props:
                        name = ""
                        j = 0
                        while True:
                            try:
                                vname, vval, _ = winreg.EnumValue(props, j)
                            except OSError:
                                break
                            j += 1
                            if vname.endswith(",14"):  # PKEY_Device_FriendlyName
                                name = str(vval)
                        if name:
                            apos.append(APORecord(
                                device=name,
                                dll_path="(live enumeration scaffold — see TODO)",
                                vendor="unknown",
                                exclusive_mode_allowed=False,
                            ))
                except OSError:
                    continue
    except OSError as exc:
        log.warning("audio APO enumeration failed: %s", exc)
    return apos


def audit_audio_apos() -> list[Finding]:
    # NOTE: enumerate_apos_live() is a scaffold. It reads device names but does NOT
    # yet parse FxProperties to extract real APO DLL paths and vendors — so analyze_apos()
    # cannot match against _THIRD_PARTY_VENDORS in production. This module is effectively
    # a no-op against the live system today; third-party audio vendors like Nahimic, Dolby,
    # and Lenovo Smart Audio are still surfaced via driver_inventory.py because they install
    # signed kernel drivers visible to pnputil. Completing the FxProperties walk is a
    # follow-up task; until then unit-test coverage of analyze_apos() stands as the
    # contract for what the analyzer will do once live data is wired in.
    return analyze_apos(enumerate_apos_live())
