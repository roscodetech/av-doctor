"""Aggregate findings into the final markdown report."""
from __future__ import annotations
from datetime import datetime
from typing import Iterable

from report.finding import Finding, SEVERITY_ORDER
from report.remediations import get_remediation

_SEV_EMOJI = {"HIGH": "🔴", "MED": "🟠", "LOW": "🟡", "INFO": "⚪"}


def rank_findings(findings: Iterable[Finding]) -> list[Finding]:
    """Sort by severity (HIGH → INFO). Stable within a severity."""
    order = {s: i for i, s in enumerate(SEVERITY_ORDER)}
    return sorted(findings, key=lambda f: order[f.severity])


def build_report(
    findings: Iterable[Finding],
    machine: str,
    os_build: str,
    run_mode: str,
    generated_at: datetime,
    trace_path: str | None,
) -> str:
    ranked = rank_findings(findings)
    ts = generated_at.strftime("%Y-%m-%d %H:%M")

    out: list[str] = []
    out.append(f"# AV Doctor Report — {ts}")
    out.append(f"Machine: {machine} | {os_build} | run mode: --{run_mode}")
    out.append("")

    out.append("## TL;DR — Ranked Suspects")
    if not ranked:
        out.append("No findings — system clean against current checks.")
        out.append("")
    else:
        TLDR_CAP = 10
        for i, f in enumerate(ranked[:TLDR_CAP], 1):
            emoji = _SEV_EMOJI[f.severity]
            out.append(f"{i}. {emoji} {f.severity:<5} {f.title}")
        if len(ranked) > TLDR_CAP:
            out.append(f"_(+{len(ranked) - TLDR_CAP} more — see Evidence section)_")
        out.append("")

    out.append("## Evidence")
    if not ranked:
        out.append("_None._")
        out.append("")
    else:
        for i, f in enumerate(ranked, 1):
            out.append(f"### {i}. {f.title}")
            out.append(f"- Source: `{f.source_module}`")
            out.append(f"- Suspected cause: {f.suspected_cause}")
            if f.evidence:
                out.append("- Evidence:")
                for k, v in f.evidence.items():
                    out.append(f"  - `{k}`: {v}")
            out.append("")

    out.append("## Remediations")
    if not ranked:
        out.append("_No remediations — no findings._")
        out.append("")
    else:
        # Dedupe by remediation_id, preserving order of first appearance, and
        # count how many findings each remediation addresses. Avoids 20× identical blocks.
        seen: dict[str, int] = {}
        order: list[str] = []
        for f in ranked:
            if f.remediation_id not in seen:
                seen[f.remediation_id] = 0
                order.append(f.remediation_id)
            seen[f.remediation_id] += 1
        for i, rid in enumerate(order, 1):
            rem = get_remediation(rid)
            n = seen[rid]
            count_suffix = f"  *(addresses {n} findings)*" if n > 1 else ""
            out.append(f"### {i}. {rem.title}  *(risk: {rem.risk})*{count_suffix}")
            out.append(rem.explanation)
            out.append("")
            out.append("Commands:")
            out.append("```")
            for cmd in rem.commands:
                out.append(cmd)
            out.append("```")
            out.append(f"Rollback: `{rem.rollback}`")
            out.append("")

    out.append("## Appendix")
    if trace_path:
        out.append(f"- Trace file: `{trace_path}` (re-analyze with `--report-only`)")
    out.append(f"- Generated: {ts}")
    out.append("")

    return "\n".join(out)
