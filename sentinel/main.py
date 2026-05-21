from __future__ import annotations

import argparse
import json
from pathlib import Path

from sentinel.config import SentinelConfig
from sentinel.db import TaskBoardRepository
from sentinel.hygiene_engine import HygieneEngine
from sentinel.legal_engine import LegalReviewEngine
from sentinel.logging_utils import configure_logging
from sentinel.ollama import OllamaClient
from sentinel.rules import ComplianceRules
from sentinel.scanners import PIIScanner, SecretScanner
from sentinel.service import SentinelService


def build_service(config: SentinelConfig) -> SentinelService:
    repository = TaskBoardRepository(config.database_url, config.task_board_table)
    ollama = OllamaClient(base_url=config.ollama_url, enabled=config.enable_ollama)
    rules = ComplianceRules.load(config.rules_path)
    legal_engine = LegalReviewEngine(
        rules=rules,
        sow_template_path=config.sow_template_path,
        risk_playbook_path=config.risk_playbook_path,
        ollama=ollama,
    )
    hygiene_engine = HygieneEngine(secret_scanner=SecretScanner(), pii_scanner=PIIScanner(), ollama=ollama)
    return SentinelService(
        config=config,
        repository=repository,
        legal_engine=legal_engine,
        hygiene_engine=hygiene_engine,
    )


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="Sentinel compliance gatekeeper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("run", help="Run the persistent Sentinel worker")
    subparsers.add_parser("init-db", help="Create the task_board schema if it does not exist")

    legal_parser = subparsers.add_parser("legal-review", help="Run a one-off legal review")
    legal_parser.add_argument("contract_file", type=Path)

    hygiene_parser = subparsers.add_parser("compliance-check", help="Run a one-off compliance check")
    hygiene_parser.add_argument("target_path", type=Path)

    args = parser.parse_args()
    config = SentinelConfig.from_env()
    service = build_service(config)

    if args.command == "run":
        service.run_forever()
        return

    if args.command == "init-db":
        service.repository.init_schema()
        print(f"Initialized schema for table {config.task_board_table}")
        return

    if args.command == "legal-review":
        result = service.legal_engine.review(args.contract_file.read_text(encoding="utf-8"))
        print(json.dumps(result.to_dict(), indent=2))
        return

    if args.command == "compliance-check":
        result = service.hygiene_engine.review(args.target_path.resolve())
        print(json.dumps(result.to_dict(), indent=2))
        return


if __name__ == "__main__":
    main()
