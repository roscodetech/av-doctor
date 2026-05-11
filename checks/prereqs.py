"""Detect admin elevation and Windows Performance Toolkit availability."""
from __future__ import annotations
import ctypes
import logging
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

log = logging.getLogger(__name__)

_DEFAULT_WPT_PATHS = (
    Path(r"C:\Program Files (x86)\Windows Kits\10\Windows Performance Toolkit"),
    Path(r"C:\Program Files\Windows Kits\10\Windows Performance Toolkit"),
)


@dataclass(frozen=True)
class PrereqResult:
    is_admin: bool
    xperf_path: Path | None

    def summary(self) -> str:
        admin = "yes" if self.is_admin else "NO — relaunch in an elevated shell"
        xperf = str(self.xperf_path) if self.xperf_path else "NOT FOUND — install with: winget install Microsoft.WindowsADK"
        return f"Admin: {admin}\nxperf: {xperf}"


def is_admin() -> bool:
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


def find_xperf(extra_paths: Iterable[Path] = ()) -> Path | None:
    """Locate xperf.exe.

    When *extra_paths* is supplied those directories are searched exclusively
    (useful for tests with tmp_path).  When omitted the system PATH and the
    known default WPT install locations are searched instead.
    """
    extra = list(extra_paths)
    if extra:
        for c in extra:
            f = c / "xperf.exe"
            if f.exists():
                return f
        return None

    # System PATH
    which = shutil.which("xperf")
    if which:
        return Path(which)
    # Known default WPT install locations
    for c in _DEFAULT_WPT_PATHS:
        f = c / "xperf.exe"
        if f.exists():
            return f
    return None


def gather_prereqs() -> PrereqResult:
    return PrereqResult(is_admin=is_admin(), xperf_path=find_xperf())
