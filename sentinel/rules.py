from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class ClauseRule:
    code: str
    title: str
    severity: str
    description: str
    patterns: list[str]
    remediation: str


@dataclass(slots=True)
class ComplianceRules:
    must_include: list[ClauseRule]
    forbidden: list[ClauseRule]
    cautionary: list[ClauseRule]

    @classmethod
    def load(cls, path: Path) -> "ComplianceRules":
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            must_include=[ClauseRule(**item) for item in raw.get("must_include", [])],
            forbidden=[ClauseRule(**item) for item in raw.get("forbidden", [])],
            cautionary=[ClauseRule(**item) for item in raw.get("cautionary", [])],
        )
