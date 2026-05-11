"""Mapping from remediation_id -> concrete fix commands."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

Risk = Literal["safe", "moderate", "advanced"]


@dataclass(frozen=True)
class Remediation:
    title: str
    explanation: str
    commands: tuple[str, ...]   # exact copy-pasteable shell commands
    risk: Risk
    rollback: str               # how to undo


REMEDIATIONS: dict[str, Remediation] = {
    "wifi_disable_uapsd": Remediation(
        title="Disable Intel Wi-Fi U-APSD power saving",
        explanation=(
            "Intel Wi-Fi U-APSD aggressively sleeps the radio between packets, "
            "causing DPC latency spikes when traffic resumes. Disabling it pins "
            "the radio active — uses slightly more battery, eliminates the stall."
        ),
        commands=(
            'reg add "HKLM\\SYSTEM\\CurrentControlSet\\Services\\Netwtw14\\Parameters" /v EnableUAPSD /t REG_DWORD /d 0 /f',
            'pnputil /restart-device "PCI\\VEN_8086*"',
        ),
        risk="moderate",
        rollback='reg delete "HKLM\\SYSTEM\\CurrentControlSet\\Services\\Netwtw14\\Parameters" /v EnableUAPSD /f',
    ),
    "wifi_disable_power_saving": Remediation(
        title="Set Wi-Fi adapter to Maximum Performance",
        explanation=(
            "Wi-Fi power saving mode trades latency for battery. On a call this "
            "causes packet bursts that the audio buffer can't absorb."
        ),
        commands=(
            'powercfg /setacvalueindex SCHEME_CURRENT SUB_WIRELESS 12bbebe6-58d6-4636-95bb-3217ef867c1a 0',
            'powercfg /setactive SCHEME_CURRENT',
        ),
        risk="safe",
        rollback='powercfg /setacvalueindex SCHEME_CURRENT SUB_WIRELESS 12bbebe6-58d6-4636-95bb-3217ef867c1a 3 ; powercfg /setactive SCHEME_CURRENT',
    ),
    "power_min_processor_state_100": Remediation(
        title="Pin minimum processor state to 100% on AC",
        explanation=(
            "Allowing the CPU to drop to a low P-state causes audible coil whine "
            "and audio buffer underruns as the chip wakes back up under call load."
        ),
        commands=(
            'powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMIN 100',
            'powercfg /setactive SCHEME_CURRENT',
        ),
        risk="safe",
        rollback='powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMIN 5 ; powercfg /setactive SCHEME_CURRENT',
    ),
    "power_disable_usb_selective_suspend": Remediation(
        title="Disable USB selective suspend",
        explanation=(
            "Internal mic/camera USB hubs suspend between frames. Re-wakeup adds "
            "latency at the start of each frame batch, audible as a brief stall."
        ),
        commands=(
            'powercfg /setacvalueindex SCHEME_CURRENT SUB_USB USBSETTING 0',
            'powercfg /setactive SCHEME_CURRENT',
        ),
        risk="safe",
        rollback='powercfg /setacvalueindex SCHEME_CURRENT SUB_USB USBSETTING 1 ; powercfg /setactive SCHEME_CURRENT',
    ),
    "power_disable_pcie_link_state": Remediation(
        title="Disable PCIe link state power management",
        explanation=(
            "ASPM puts PCIe links to sleep — including the Wi-Fi card and GPU. "
            "Waking these adds latency to the AV pipeline."
        ),
        commands=(
            'powercfg /setacvalueindex SCHEME_CURRENT SUB_PCIEXPRESS ASPM 0',
            'powercfg /setactive SCHEME_CURRENT',
        ),
        risk="safe",
        rollback='powercfg /setacvalueindex SCHEME_CURRENT SUB_PCIEXPRESS ASPM 2 ; powercfg /setactive SCHEME_CURRENT',
    ),
    "audio_disable_apo_enhancements": Remediation(
        title="Disable third-party audio enhancements (Dolby/Realtek/Lenovo APOs)",
        explanation=(
            "APOs run DSP on every audio buffer. A poorly-written or stale APO "
            "blocks the audio thread and causes glitches across all apps."
        ),
        commands=(
            '# Manual: Right-click speaker → Sounds → Playback tab → select device → Properties → Enhancements → "Disable all enhancements"',
            '# Then test a call. If fixed, the APO is the culprit and should be uninstalled or updated.',
        ),
        risk="safe",
        rollback="Re-enable enhancements via the same dialog.",
    ),
    "audio_disable_exclusive_mode_priority": Remediation(
        title="Disable 'Allow applications to take exclusive control'",
        explanation=(
            "When an app takes exclusive control of the audio device, other "
            "audio streams (including system sounds) can cause buffer mode "
            "transitions and audible glitches."
        ),
        commands=(
            '# Manual: Right-click speaker → Sounds → Playback → device Properties → Advanced → uncheck "Allow applications to take exclusive control of this device"',
        ),
        risk="safe",
        rollback="Re-check the box via the same dialog.",
    ),
    "camera_disable_lenovo_effects": Remediation(
        title="Disable Lenovo Vantage camera effects",
        explanation=(
            "Lenovo's intelligent camera effects run continuous neural-net "
            "inference on the video stream, consuming GPU/CPU and stalling "
            "audio threads on shared cores."
        ),
        commands=(
            '# Open Lenovo Vantage → Device → Display & Camera → toggle off all Smart/Intelligent effects',
            'Get-Service "LenovoIntelligentVision*" | Stop-Service -Force',
            'Get-Service "LenovoIntelligentVision*" | Set-Service -StartupType Disabled',
        ),
        risk="moderate",
        rollback='Get-Service "LenovoIntelligentVision*" | Set-Service -StartupType Automatic ; Start-Service "LenovoIntelligentVision*"',
    ),
    "camera_disable_studio_effects": Remediation(
        title="Disable Windows Studio Effects",
        explanation=(
            "Win11 Studio Effects (eye contact, background blur, auto framing) "
            "run an NPU/GPU pipeline per frame. Adds latency and shared-load contention."
        ),
        commands=(
            '# Settings → Bluetooth & devices → Cameras → select integrated camera → toggle off all effects',
        ),
        risk="safe",
        rollback="Re-toggle the effects on via the same Settings page.",
    ),
    "gpu_update_driver": Remediation(
        title="Update GPU driver from vendor (not Lenovo Vantage)",
        explanation=(
            "Lenovo Vantage ships GPU drivers months behind vendor releases. "
            "Real-time video encoding/decoding regressions are often fixed in "
            "later vendor builds."
        ),
        commands=(
            '# Intel iGPU: https://www.intel.com/content/www/us/en/download-center/home.html',
            '# NVIDIA: https://www.nvidia.com/Download/index.aspx',
            '# AMD: https://www.amd.com/en/support',
            '# Use the vendor installer, choose Clean Install.',
        ),
        risk="moderate",
        rollback="DDU (Display Driver Uninstaller) in safe mode, then reinstall prior driver.",
    ),
    "driver_update_old": Remediation(
        title="Update an outdated driver in the AV path",
        explanation=(
            "Driver is >18 months old; vendors regularly fix latency regressions. "
            "Check vendor site directly, not Lenovo Vantage or Norton."
        ),
        commands=(
            '# Identify vendor from the inventory finding, then visit vendor support site.',
            '# For Intel WiFi: winget install --id Intel.WiFi --source winget',
        ),
        risk="moderate",
        rollback="Roll back via Device Manager → driver Properties → Roll Back Driver.",
    ),
}


def get_remediation(remediation_id: str) -> Remediation:
    if remediation_id not in REMEDIATIONS:
        raise KeyError(f"No remediation registered for id={remediation_id!r}")
    return REMEDIATIONS[remediation_id]
