"""Tests for av_doctor.py CLI argument parsing and orchestration shape."""
import argparse
import pytest
from av_doctor import build_parser


def test_parser_accepts_quick():
    parser = build_parser()
    args = parser.parse_args(["--quick"])
    assert args.mode == "quick"


def test_parser_accepts_full_with_duration():
    parser = build_parser()
    args = parser.parse_args(["--full", "--duration", "90"])
    assert args.mode == "full"
    assert args.duration == 90


def test_parser_accepts_report_only():
    parser = build_parser()
    args = parser.parse_args(["--report-only", "traces/foo.etl"])
    assert args.mode == "report-only"
    assert args.report_only == "traces/foo.etl"


def test_parser_default_mode_is_quick():
    parser = build_parser()
    args = parser.parse_args([])
    assert args.mode == "quick"


def test_parser_rejects_conflicting_modes():
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--quick", "--full"])
