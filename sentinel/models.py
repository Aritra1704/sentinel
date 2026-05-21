from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class TaskType(StrEnum):
    LEGAL_REVIEW = "LEGAL_REVIEW"
    COMPLIANCE_CHECK = "COMPLIANCE_CHECK"


class TaskStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    BLOCKED = "blocked"
    FAILED = "failed"


class FindingSeverity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass(slots=True)
class TaskRecord:
    id: str
    task_type: TaskType
    status: TaskStatus
    payload: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    assigned_agent: str = "sentinel"
    locked_by: str | None = None
    lease_expires_at: datetime | None = None


@dataclass(slots=True)
class Finding:
    code: str
    title: str
    severity: FindingSeverity
    rationale: str
    evidence: list[str] = field(default_factory=list)
    remediation: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "title": self.title,
            "severity": self.severity.value,
            "rationale": self.rationale,
            "evidence": self.evidence,
            "remediation": self.remediation,
        }


@dataclass(slots=True)
class ReviewResult:
    outcome: str
    summary: str
    findings: list[Finding]
    metadata: dict[str, Any] = field(default_factory=dict)
    model_notes: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "outcome": self.outcome,
            "summary": self.summary,
            "findings": [finding.to_dict() for finding in self.findings],
            "metadata": self.metadata,
            "model_notes": self.model_notes,
        }
