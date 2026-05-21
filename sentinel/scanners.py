from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from sentinel.models import Finding, FindingSeverity


SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "AWS_ACCESS_KEY": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "STRIPE_LIVE_KEY": re.compile(r"\bsk_live_[0-9a-zA-Z]{16,}\b"),
    "GENERIC_API_KEY": re.compile(r"\b(api[_-]?key|secret|token)\b\s*[:=]\s*[\"'][^\"']{8,}[\"']", re.IGNORECASE),
}

PII_PATTERNS: dict[str, re.Pattern[str]] = {
    "EMAIL_ADDRESS": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
    "PHONE_NUMBER": re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?){2}\d{4}\b"),
    "US_STREET_ADDRESS": re.compile(r"\b\d{1,6}\s+[A-Za-z0-9.\s]+(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr)\b"),
}

TEXT_EXTENSIONS = {
    ".env",
    ".js",
    ".json",
    ".jsx",
    ".md",
    ".py",
    ".sql",
    ".sh",
    ".ts",
    ".tsx",
    ".txt",
    ".yaml",
    ".yml",
}

IGNORE_DIRS = {".git", "node_modules", ".venv", "dist", "build", "__pycache__"}


@dataclass(slots=True)
class ScanArtifact:
    findings: list[Finding]
    metadata: dict[str, object]


class SecretScanner:
    def scan(self, root: Path) -> ScanArtifact:
        findings = self._run_external_scanner(root)
        if findings is not None:
            return ScanArtifact(findings=findings, metadata={"scanner": "external"})
        # The built-in regex pass keeps Sentinel functional even on bare machines
        # where dedicated scanners have not been installed yet.
        findings = self._run_builtin_scan(root)
        return ScanArtifact(findings=findings, metadata={"scanner": "builtin"})

    def _run_external_scanner(self, root: Path) -> list[Finding] | None:
        for command in (["gitleaks", "detect", "--no-git", "--source", str(root), "--report-format", "json"],):
            try:
                proc = subprocess.run(command, capture_output=True, text=True, check=False)
            except FileNotFoundError:
                continue
            if proc.returncode not in {0, 1}:
                continue
            if not proc.stdout.strip():
                return []
            try:
                payload = json.loads(proc.stdout)
            except json.JSONDecodeError:
                continue
            findings = []
            for item in payload:
                findings.append(
                    Finding(
                        code="SECRET_DETECTED",
                        title=f"Potential secret in {item.get('File', 'unknown file')}",
                        severity=FindingSeverity.CRITICAL,
                        rationale=item.get("Description", "External secret scanner flagged a possible credential."),
                        evidence=[f"{item.get('File')}:{item.get('StartLine')}"],
                        remediation="Rotate the secret, remove it from source, and replace it with environment-based configuration.",
                    )
                )
            return findings

        for command in (["trufflehog", "filesystem", str(root), "--json"],):
            try:
                proc = subprocess.run(command, capture_output=True, text=True, check=False)
            except FileNotFoundError:
                continue
            if proc.returncode not in {0, 183}:
                continue
            findings = []
            for line in proc.stdout.splitlines():
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                findings.append(
                    Finding(
                        code="SECRET_DETECTED",
                        title=f"Potential secret in {item.get('SourceName', 'unknown source')}",
                        severity=FindingSeverity.CRITICAL,
                        rationale="TruffleHog flagged a credential-like value.",
                        evidence=[item.get("SourceMetadata", {}).get("Data", {}).get("Filesystem", {}).get("file", "unknown")],
                        remediation="Remove or rotate the secret and re-scan before delivery.",
                    )
                )
            return findings

        return None

    def _run_builtin_scan(self, root: Path) -> list[Finding]:
        findings: list[Finding] = []
        for path in _iter_text_files(root):
            text = _safe_read_text(path)
            if text is None:
                continue
            for code, pattern in SECRET_PATTERNS.items():
                for match in pattern.finditer(text):
                    findings.append(
                        Finding(
                            code=code,
                            title=f"Potential secret in {path}",
                            severity=FindingSeverity.CRITICAL,
                            rationale="A high-risk credential pattern was found in the delivery workspace.",
                            evidence=[_line_snippet(path, text, match.start())],
                            remediation="Move the secret to an environment variable or secret manager and rotate the exposed value.",
                        )
                    )
        return findings


class PIIScanner:
    def scan(self, root: Path) -> ScanArtifact:
        findings: list[Finding] = []
        for path in _iter_text_files(root):
            text = _safe_read_text(path)
            if text is None:
                continue
            for code, pattern in PII_PATTERNS.items():
                for match in pattern.finditer(text):
                    findings.append(
                        Finding(
                            code=code,
                            title=f"Potential PII in {path}",
                            severity=FindingSeverity.HIGH if code != "EMAIL_ADDRESS" else FindingSeverity.MEDIUM,
                            rationale="Possible personally identifiable information was detected in the deliverable.",
                            evidence=[_line_snippet(path, text, match.start())],
                            remediation="Remove or mask the PII before sending the codebase to the client or sales lead.",
                        )
                    )
        return ScanArtifact(findings=findings, metadata={"scanner": "builtin"})


def _iter_text_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in IGNORE_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in TEXT_EXTENSIONS or path.name in {".env", ".env.local"}:
            yield path


def _safe_read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None


def _line_snippet(path: Path, text: str, offset: int) -> str:
    line_no = text.count("\n", 0, offset) + 1
    line = text.splitlines()[line_no - 1] if text.splitlines() else ""
    return f"{path}:{line_no}: {line.strip()}"
