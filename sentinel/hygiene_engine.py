from __future__ import annotations

from pathlib import Path

from sentinel.models import Finding, FindingSeverity, ReviewResult
from sentinel.ollama import OllamaClient
from sentinel.scanners import PIIScanner, SecretScanner


class HygieneEngine:
    def __init__(self, secret_scanner: SecretScanner, pii_scanner: PIIScanner, ollama: OllamaClient) -> None:
        self.secret_scanner = secret_scanner
        self.pii_scanner = pii_scanner
        self.ollama = ollama

    def review(self, target_path: Path, context: dict[str, str] | None = None) -> ReviewResult:
        findings: list[Finding] = []
        secret_artifact = self.secret_scanner.scan(target_path)
        pii_artifact = self.pii_scanner.scan(target_path)
        findings.extend(secret_artifact.findings)
        findings.extend(pii_artifact.findings)
        findings.sort(key=lambda item: _severity_rank(item.severity))

        blocked = any(finding.severity in {FindingSeverity.CRITICAL, FindingSeverity.HIGH} for finding in findings)
        outcome = "blocked" if blocked else "approved"
        delivery_name = (context or {}).get("delivery_name", target_path.name)
        summary = (
            f"{delivery_name} failed compliance hygiene review with {len(findings)} finding(s)."
            if findings
            else f"{delivery_name} passed compliance hygiene review and earned a cleanliness certificate."
        )
        model_notes = self._generate_model_notes(target_path, findings, outcome)

        return ReviewResult(
            outcome=outcome,
            summary=summary,
            findings=findings,
            metadata={
                "scanners": {
                    "secret_scanner": secret_artifact.metadata,
                    "pii_scanner": pii_artifact.metadata,
                }
            },
            model_notes=model_notes,
        )

    def _generate_model_notes(self, target_path: Path, findings: list[Finding], outcome: str) -> str | None:
        prompt = (
            "You are Sentinel, a delivery compliance gatekeeper. Summarize the code hygiene decision in 5 sentences max.\n"
            f"Outcome: {outcome}\n"
            f"Repository path: {target_path}\n"
            f"Findings: {[finding.to_dict() for finding in findings[:20]]}"
        )
        return self.ollama.generate(model="qwen2.5-coder:7b", prompt=prompt)


def _severity_rank(severity: FindingSeverity) -> int:
    order = {
        FindingSeverity.CRITICAL: 0,
        FindingSeverity.HIGH: 1,
        FindingSeverity.MEDIUM: 2,
        FindingSeverity.LOW: 3,
    }
    return order[severity]
