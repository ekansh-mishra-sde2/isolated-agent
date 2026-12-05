"""Rule thresholds with their policy sources — interface stub (TDD red phase)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Threshold:
    value: float
    source: str
    evidence: str


ALL_THRESHOLDS: dict[str, Threshold] = {}
