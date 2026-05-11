# av-doctor

Windows CLI diagnostic for real-time audio/video pipeline stalls during video calls (Teams, Google Meet, Zoom).

Read-only. Identifies likely root cause with evidence, prints exact remediation commands — never applies them.

## Status
Under construction. See `docs/superpowers/plans/2026-05-11-av-doctor.md`.

## Quick start

```powershell
# From an elevated PowerShell prompt
cd "C:\ROSCODE TECH\Utility Apps\av-doctor"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python av_doctor.py --quick
```
