"""Guided ETW capture using xperf."""
from __future__ import annotations
import logging
import subprocess
import time
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)

# Default ETW buffers are far too small for Latency+DISPATCHER with -stackwalk
# Profile: on a busy machine the logger drops thousands of events ("Events
# were lost in this trace") before the 60s capture even finishes, and xperf
# -a then refuses to trust the data. Sizing these up avoids the drop.
BUFFER_SIZE_KB = 1024
MIN_BUFFERS = 128
MAX_BUFFERS = 512


def build_capture_command(*, xperf: Path, output_etl: Path) -> list[str]:
    return [
        str(xperf),
        "-on", "Latency+DISPATCHER",
        "-stackwalk", "Profile",
        "-BufferSize", str(BUFFER_SIZE_KB),
        "-MinBuffers", str(MIN_BUFFERS),
        "-MaxBuffers", str(MAX_BUFFERS),
        "-f", str(output_etl),
    ]


def build_stop_command(*, xperf: Path, output_etl: Path) -> list[str]:
    return [str(xperf), "-d", str(output_etl)]


def build_analyze_command(*, xperf: Path, etl: Path, out_csv: Path) -> list[str]:
    return [str(xperf), "-i", str(etl), "-o", str(out_csv), "-a", "dpcisr"]


def capture_trace(
    *,
    xperf: Path,
    traces_dir: Path,
    duration_seconds: int,
    prompt: bool = True,
) -> Path:
    """Run a guided capture, returning the produced ETL path."""
    traces_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    etl = traces_dir / f"{stamp}.etl"

    if prompt:
        print(
            "\n=== AV-DOCTOR — guided trace capture ===\n"
            f"About to record a {duration_seconds}s kernel trace.\n"
            "1) Start a video call NOW (Teams, Meet, or Zoom — with camera on).\n"
            "2) Reproduce the zzzz/freeze/stall by talking and moving on camera.\n"
            "3) Press Enter to begin recording.\n"
        )
        input(">>> Press Enter when the call is live: ")

    log.info("Starting xperf capture: %s", etl)
    start = subprocess.run(
        build_capture_command(xperf=xperf, output_etl=etl),
        capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
    )
    if start.returncode != 0:
        raise RuntimeError(f"xperf start failed: {start.stderr or start.stdout}")

    log.info("Capturing for %ds...", duration_seconds)
    print(f"Recording for {duration_seconds} seconds. Keep the call active.")
    time.sleep(duration_seconds)

    log.info("Stopping xperf capture")
    stop = subprocess.run(
        build_stop_command(xperf=xperf, output_etl=etl),
        capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
    )
    if stop.returncode != 0:
        raise RuntimeError(f"xperf stop failed: {stop.stderr or stop.stdout}")
    if not etl.exists():
        raise RuntimeError(f"xperf produced no trace file at {etl}")
    return etl


def analyze_trace(*, xperf: Path, etl: Path, out_dir: Path) -> Path:
    """Run xperf -a dpcisr on an ETL, return path to produced CSV."""
    out_dir.mkdir(parents=True, exist_ok=True)
    csv = out_dir / (etl.stem + "_dpcisr.csv")
    result = subprocess.run(
        build_analyze_command(xperf=xperf, etl=etl, out_csv=csv),
        capture_output=True, text=True, check=False, encoding="utf-8", errors="replace",
    )
    output = result.stderr or result.stdout
    if result.returncode != 0:
        if "Events were lost" in output and csv.exists() and csv.stat().st_size > 0:
            log.warning(
                "xperf reported dropped events during capture; analysis may "
                "be less precise, but continuing with the produced CSV: %s",
                output.strip(),
            )
        else:
            raise RuntimeError(f"xperf analyze failed: {output}")
    if not csv.exists():
        raise RuntimeError(f"xperf produced no CSV at {csv}")
    return csv
