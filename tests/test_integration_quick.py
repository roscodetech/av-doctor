"""End-to-end smoke for --quick: runs against the live host, asserts a report is produced."""
import os
import sys
import re
import subprocess
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(
    os.name != "nt",
    reason="av-doctor is Windows-only; integration test requires Windows.",
)


def test_quick_run_produces_report(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(HERE)
    # Use the same Python that runs pytest.
    result = subprocess.run(
        [sys.executable, "av_doctor.py", "--quick"],
        capture_output=True, text=True, timeout=120,
        encoding="utf-8", errors="replace",
    )
    assert result.returncode == 0, f"av_doctor.py exited {result.returncode}: {result.stderr}"
    m = re.search(r"Report:\s*(.+\.md)", result.stdout)
    assert m, f"No 'Report:' line in stdout. stdout:\n{result.stdout}"
    report_path = Path(m.group(1).strip())
    assert report_path.exists(), f"Reported path missing: {report_path}"
    text = report_path.read_text(encoding="utf-8")
    for section in ("# AV Doctor Report", "## TL;DR", "## Evidence", "## Remediations", "## Appendix"):
        assert section in text, f"missing section {section}"
