from __future__ import annotations

import difflib
import re
from pathlib import Path

from sentinel.models import Finding, FindingSeverity, ReviewResult
from sentinel.ollama import OllamaClient
from sentinel.rules import ClauseRule, ComplianceRules


class LegalReviewEngine:
    def __init__(
        self,
        rules: ComplianceRules,
        sow_template_path: Path,
        risk_playbook_path: Path,
        ollama: OllamaClient,
    ) -> None:
        self.rules = rules
        self.sow_template_path = sow_template_path
        self.risk_playbook_path = risk_playbook_path
        self.ollama = ollama

    def review(self, contract_text: str, context: dict[str, str] | None = None) -> ReviewResult:
        normalized_text = contract_text.lower()
        findings: list[Finding] = []

        for rule in self.rules.forbidden:
            findings.extend(self._match_forbidden(rule, contract_text, normalized_text))

        for rule in self.rules.cautionary:
            findings.extend(self._match_cautionary(rule, contract_text, normalized_text))

        for rule in self.rules.must_include:
            finding = self._match_required(rule, normalized_text)
            if finding:
                findings.append(finding)

        template_alignment = self._compare_to_template(contract_text)
        if template_alignment:
            findings.append(template_alignment)

        findings.sort(key=lambda item: _severity_rank(item.severity))
        blocked = any(finding.severity in {FindingSeverity.CRITICAL, FindingSeverity.HIGH} for finding in findings)
        outcome = "blocked" if blocked else "approved"
        summary = self._build_summary(findings, outcome, context or {})
        model_notes = self._generate_model_notes(contract_text, findings, outcome)

        return ReviewResult(
            outcome=outcome,
            summary=summary,
            findings=findings,
            metadata={"finding_count": len(findings)},
            model_notes=model_notes,
        )

    def _match_forbidden(self, rule: ClauseRule, contract_text: str, normalized_text: str) -> list[Finding]:
        evidence = _collect_pattern_hits(rule.patterns, contract_text, normalized_text)
        if not evidence:
            return []
        return [
            Finding(
                code=rule.code,
                title=rule.title,
                severity=FindingSeverity(rule.severity),
                rationale=rule.description,
                evidence=evidence,
                remediation=rule.remediation,
            )
        ]

    def _match_cautionary(self, rule: ClauseRule, contract_text: str, normalized_text: str) -> list[Finding]:
        evidence = _collect_pattern_hits(rule.patterns, contract_text, normalized_text)
        if not evidence:
            return []
        return [
            Finding(
                code=rule.code,
                title=rule.title,
                severity=FindingSeverity(rule.severity),
                rationale=rule.description,
                evidence=evidence,
                remediation=rule.remediation,
            )
        ]

    def _match_required(self, rule: ClauseRule, normalized_text: str) -> Finding | None:
        if any(pattern.lower() in normalized_text for pattern in rule.patterns):
            return None
        return Finding(
            code=rule.code,
            title=rule.title,
            severity=FindingSeverity(rule.severity),
            rationale=rule.description,
            evidence=["Required clause not found in submitted agreement."],
            remediation=rule.remediation,
        )

    def _compare_to_template(self, contract_text: str) -> Finding | None:
        template_text = self.sow_template_path.read_text(encoding="utf-8")
        # A low similarity score is not an automatic reject, but it is a strong
        # signal that the draft drifted away from the pre-approved operating baseline.
        ratio = difflib.SequenceMatcher(a=template_text.lower(), b=contract_text.lower()).ratio()
        if ratio >= 0.35:
            return None
        return Finding(
            code="SOW_TEMPLATE_DRIFT",
            title="Contract deviates materially from the approved SOW baseline",
            severity=FindingSeverity.MEDIUM,
            rationale="The agreement differs sharply from the packaged template and should receive extra scrutiny.",
            evidence=[f"Template similarity ratio: {ratio:.2f}"],
            remediation="Reconcile the draft with the base SOW template or document why the deviation is acceptable.",
        )

    def _build_summary(self, findings: list[Finding], outcome: str, context: dict[str, str]) -> str:
        name = context.get("document_name", "contract")
        if not findings:
            return f"{name} passed Sentinel legal review with no clause violations detected."
        return f"{name} {outcome} Sentinel legal review with {len(findings)} finding(s)."

    def _generate_model_notes(self, contract_text: str, findings: list[Finding], outcome: str) -> str | None:
        playbook_excerpt = self.risk_playbook_path.read_text(encoding="utf-8")[:2500]
        prompt = (
            "You are Sentinel, a legal risk reviewer. Summarize the contract risk in 5 sentences max.\n"
            f"Outcome: {outcome}\n"
            f"Risk playbook:\n{playbook_excerpt}\n"
            f"Findings: {[finding.to_dict() for finding in findings]}\n"
            f"Contract excerpt:\n{contract_text[:4000]}"
        )
        return self.ollama.generate(model="qwen2.5-coder:14b", prompt=prompt)


def _collect_pattern_hits(patterns: list[str], original_text: str, normalized_text: str) -> list[str]:
    hits: list[str] = []
    for pattern in patterns:
        if pattern.lower() not in normalized_text:
            continue
        regex = re.compile(re.escape(pattern), flags=re.IGNORECASE)
        match = regex.search(original_text)
        if match:
            start = max(0, match.start() - 60)
            end = min(len(original_text), match.end() + 60)
            hits.append(original_text[start:end].strip())
        else:
            hits.append(pattern)
    return hits


def _severity_rank(severity: FindingSeverity) -> int:
    order = {
        FindingSeverity.CRITICAL: 0,
        FindingSeverity.HIGH: 1,
        FindingSeverity.MEDIUM: 2,
        FindingSeverity.LOW: 3,
    }
    return order[severity]
