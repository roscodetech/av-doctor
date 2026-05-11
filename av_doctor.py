"""av-doctor — Windows real-time AV pipeline diagnostic CLI."""
from __future__ import annotations
import argparse
import logging
import platform
import socket
import sys
from datetime import datetime
from pathlib import Path

from checks import (
    prereqs,
    trace_capture,
    trace_analyzer,
    driver_inventory,
    power_plan,
    audio_apo,
    camera_pipeline,
    usb_hubs,
    gpu_acceleration,
    event_log,
)
from report.builder import build_report
from report.finding import Finding

HERE = Path(__file__).resolve().parent
TRACES_DIR = HERE / "traces"
REPORTS_DIR = HERE / "reports"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("av_doctor")


class _ReportOnlyAction(argparse.Action):
    """Store the ETL path and set mode='report-only' simultaneously."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: str | list | None,
        option_string: str | None = None,
    ) -> None:
        setattr(namespace, "report_only", values)
        setattr(namespace, "mode", "report-only")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="av-doctor",
        description="Diagnose real-time audio/video pipeline stalls on Windows.",
    )
    group = p.add_mutually_exclusive_group()
    group.add_argument("--quick", dest="mode", action="store_const", const="quick",
                       help="All checks except trace capture (~30s).")
    group.add_argument("--full", dest="mode", action="store_const", const="full",
                       help="Guided trace capture during a live call + all checks.")
    group.add_argument("--report-only", dest="mode", metavar="ETL",
                       action=_ReportOnlyAction,
                       help="Re-analyze an existing ETL trace.")
    p.add_argument("--duration", type=int, default=60,
                   help="Trace duration in seconds (--full only). Default: 60.")
    p.set_defaults(mode="quick", report_only=None)
    return p


def _machine_string() -> str:
    return f"{platform.node()} ({socket.gethostname()})"


def _os_string() -> str:
    return f"Windows {platform.release()} build {platform.version()}"


def _gather_quick_findings() -> list[Finding]:
    findings: list[Finding] = []
    for name, fn in (
        ("power_plan", power_plan.audit_current_power_plan),
        ("driver_inventory", driver_inventory.audit_current_drivers),
        ("audio_apo", audio_apo.audit_audio_apos),
        ("camera_pipeline", camera_pipeline.audit_camera_pipeline),
        ("usb_hubs", usb_hubs.audit_usb_hubs),
        ("gpu_acceleration", gpu_acceleration.audit_gpu_drivers),
        ("event_log", event_log.audit_event_logs),
    ):
        try:
            log.info("running %s", name)
            findings.extend(fn())
        except Exception as exc:  # noqa: BLE001 — never crash on one bad check
            log.exception("check %s failed: %s", name, exc)
    return findings


def _gather_full_findings(*, duration: int) -> tuple[list[Finding], Path | None]:
    pr = prereqs.gather_prereqs()
    if not pr.is_admin:
        log.error("Admin required for --full. Relaunch in elevated PowerShell.")
        sys.exit(2)
    if pr.xperf_path is None:
        log.error("xperf not found. Install Windows ADK: winget install Microsoft.WindowsADK")
        sys.exit(3)

    etl = trace_capture.capture_trace(
        xperf=pr.xperf_path,
        traces_dir=TRACES_DIR,
        duration_seconds=duration,
        prompt=True,
    )
    csv = trace_capture.analyze_trace(xperf=pr.xperf_path, etl=etl, out_dir=TRACES_DIR)
    findings = list(trace_analyzer.analyze_dpcisr_csv(csv))
    findings.extend(_gather_quick_findings())
    return findings, etl


def _gather_report_only(etl: Path) -> tuple[list[Finding], Path]:
    pr = prereqs.gather_prereqs()
    if pr.xperf_path is None:
        log.error("xperf required for --report-only.")
        sys.exit(3)
    csv = trace_capture.analyze_trace(xperf=pr.xperf_path, etl=etl, out_dir=TRACES_DIR)
    findings = list(trace_analyzer.analyze_dpcisr_csv(csv))
    findings.extend(_gather_quick_findings())
    return findings, etl


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    mode = "report-only" if args.report_only else args.mode

    trace_path: Path | None = None
    if mode == "quick":
        findings = _gather_quick_findings()
    elif mode == "full":
        findings, trace_path = _gather_full_findings(duration=args.duration)
    elif mode == "report-only":
        findings, trace_path = _gather_report_only(Path(args.report_only))
    else:
        raise AssertionError(f"unreachable mode {mode}")

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    out_path = REPORTS_DIR / f"av_doctor_{stamp}.md"
    report = build_report(
        findings=findings,
        machine=_machine_string(),
        os_build=_os_string(),
        run_mode=mode,
        generated_at=datetime.now(),
        trace_path=str(trace_path) if trace_path else None,
    )
    out_path.write_text(report, encoding="utf-8")
    log.info("Report written: %s", out_path)
    print(f"\nReport: {out_path}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
