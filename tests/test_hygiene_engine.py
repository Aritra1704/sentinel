from pathlib import Path

from sentinel.hygiene_engine import HygieneEngine
from sentinel.ollama import OllamaClient
from sentinel.scanners import PIIScanner, SecretScanner


def test_hygiene_engine_blocks_secrets_and_pii(tmp_path: Path) -> None:
    sample = tmp_path / "app.py"
    sample.write_text(
        "\n".join(
            [
                "API_KEY = 'super-secret-value-123456789'",
                "OWNER_EMAIL = 'owner@example.com'",
                "PHONE = '555-123-4567'",
            ]
        ),
        encoding="utf-8",
    )
    engine = HygieneEngine(
        secret_scanner=SecretScanner(),
        pii_scanner=PIIScanner(),
        ollama=OllamaClient(base_url="http://127.0.0.1:11434", enabled=False),
    )

    result = engine.review(tmp_path, context={"delivery_name": "sample-app"})

    assert result.outcome == "blocked"
    assert len(result.findings) >= 2
