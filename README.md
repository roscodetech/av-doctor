# av-doctor

Windows CLI diagnostic for real-time audio/video pipeline stalls during video calls (Teams, Google Meet, Zoom).

**Read-only.** Identifies likely root cause with evidence, prints exact remediation commands — never applies them.

## What it diagnoses

- DPC latency spikes from kernel drivers (Wi-Fi, audio, camera, USB, GPU)
- Power-plan settings hostile to real-time AV (USB selective suspend, low minimum P-state, PCIe ASPM, Wi-Fi power saving)
- Third-party audio APOs (Dolby, Realtek, Lenovo Smart Audio, Waves, Nahimic, Creative)
- Continuous-inference camera pipelines (Lenovo intelligent effects, Windows Studio Effects)
- Stale or unsigned drivers in the AV path
- Recent WHEA/Kernel-PnP/audio/USB event-log errors

## Install

```powershell
cd "C:\ROSCODE TECH\Utility Apps\av-doctor"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Optional (required for `--full` mode):
```powershell
winget install Microsoft.WindowsADK
```

## Usage

All commands must be run from an **elevated** PowerShell prompt (Right-click → Run as Administrator).

```powershell
# Quick scan — ~30s, no trace capture
python av_doctor.py --quick

# Full diagnostic — guided 60s trace during a live video call
python av_doctor.py --full

# Custom trace duration
python av_doctor.py --full --duration 120

# Re-analyze a prior trace
python av_doctor.py --report-only traces/2026-05-11_11-42.etl
```

Reports are written to `reports/av_doctor_YYYY-MM-DD_HHMM.md`.

## How `--full` mode works

1. Verifies admin elevation and xperf.exe is on PATH or in the Windows ADK.
2. Prompts you to start a video call (Teams/Meet/Zoom with camera on).
3. Records a 60-second ETW kernel trace (`xperf -on Latency+DISPATCHER`).
4. Stops the trace, runs `xperf -a dpcisr` to extract per-driver DPC stats.
5. Ranks drivers by DPC severity and combines with the other checks.
6. Produces a single markdown report with TL;DR, evidence, remediations, and appendix.

## Severity thresholds

| Severity | DPC duration | Other triggers |
|---|---|---|
| 🔴 HIGH | ≥1000µs | Unsigned driver in AV path; WHEA-Logger errors in last 7 days |
| 🟠 MED  | 500–999µs | Known-bad APO config; driver ≥24 months old |
| 🟡 LOW  | (n/a)     | Suboptimal power setting; driver 18–23 months old; HW-accel mismatch |
| ⚪ INFO | <500µs    | Context only — no remediation suggested |

## Safety

- No registry writes. No driver installs. No service restarts.
- Remediations are printed as exact copy-pasteable commands you run after reviewing each one.
- No telemetry, no network calls (except `prereqs.py` printing the ADK install URL).
- All output (reports, traces) stays local in the utility folder.

## Development

```powershell
pytest -v                 # unit + integration
pytest --cov=. --cov-report=term-missing
ruff check .
black .
```

## Out of scope

- Driver updating (use the `update-drivers/` utility next door).
- General system health (SFC, DISM, SMART) — different problem.
- Live monitoring — deferred. May ship as `av-doctor live` in a Phase 2.
- Auto-apply of remediations — explicitly user-controlled.

## Related spec

`docs/superpowers/specs/2026-05-11-av-doctor-design.md`
