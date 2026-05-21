from pathlib import Path

from sentinel.legal_engine import LegalReviewEngine
from sentinel.ollama import OllamaClient
from sentinel.rules import ComplianceRules


def test_legal_review_blocks_predatory_terms() -> None:
    rules = ComplianceRules.load(Path("sentinel/docs/compliance_rules.json"))
    engine = LegalReviewEngine(
        rules=rules,
        sow_template_path=Path("sentinel/docs/templates/sow_base.md"),
        risk_playbook_path=Path("sentinel/docs/risk_playbook.md"),
        ollama=OllamaClient(base_url="http://127.0.0.1:11434", enabled=False),
    )

    contract = """
    Client will pay all invoices on net 90 terms.
    Contractor accepts unlimited liability for all damages of any kind.
    """
    result = engine.review(contract, context={"document_name": "bad-contract.md"})

    assert result.outcome == "blocked"
    assert any(finding.code == "NET_90_TERMS" for finding in result.findings)
    assert any(finding.code == "UNLIMITED_LIABILITY" for finding in result.findings)


def test_legal_review_passes_baseline_sow() -> None:
    rules = ComplianceRules.load(Path("sentinel/docs/compliance_rules.json"))
    template_path = Path("sentinel/docs/templates/sow_base.md")
    engine = LegalReviewEngine(
        rules=rules,
        sow_template_path=template_path,
        risk_playbook_path=Path("sentinel/docs/risk_playbook.md"),
        ollama=OllamaClient(base_url="http://127.0.0.1:11434", enabled=False),
    )

    result = engine.review(template_path.read_text(encoding="utf-8"))

    assert result.outcome == "approved"
