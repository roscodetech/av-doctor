"""Finding — immutable record of one diagnostic observation."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal, Mapping

Severity = Literal["HIGH", "MED", "LOW", "INFO"]
SEVERITY_ORDER: tuple[Severity, ...] = ("HIGH", "MED", "LOW", "INFO")


@dataclass(frozen=True)
class Finding:
    severity: Severity
    title: str
    source_module: str
    evidence: Mapping[str, str]
    suspected_cause: str
    remediation_id: str

    def __post_init__(self) -> None:
        if self.severity not in SEVERITY_ORDER:
            raise ValueError(
                f"Unknown severity {self.severity!r}; expected one of {SEVERITY_ORDER}"
            )
