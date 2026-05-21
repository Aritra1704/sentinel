from __future__ import annotations

import os
import socket
from dataclasses import dataclass
from pathlib import Path


def _package_file(*parts: str) -> Path:
    return Path(__file__).resolve().parent.joinpath(*parts)


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class SentinelConfig:
    database_url: str
    ollama_url: str
    worker_id: str
    poll_interval_seconds: int
    lease_seconds: int
    enable_ollama: bool
    task_board_table: str
    rules_path: Path
    sow_template_path: Path
    risk_playbook_path: Path

    @classmethod
    def from_env(cls) -> "SentinelConfig":
        return cls(
            database_url=os.getenv("SENTINEL_DATABASE_URL", "postgresql://localhost:5432/sentinel"),
            ollama_url=os.getenv("SENTINEL_OLLAMA_URL", "http://127.0.0.1:11434"),
            worker_id=os.getenv("SENTINEL_WORKER_ID", socket.gethostname()),
            poll_interval_seconds=int(os.getenv("SENTINEL_POLL_INTERVAL_SECONDS", "15")),
            lease_seconds=int(os.getenv("SENTINEL_LEASE_SECONDS", "120")),
            enable_ollama=_env_flag("SENTINEL_ENABLE_OLLAMA", True),
            task_board_table=os.getenv("SENTINEL_TASK_BOARD_TABLE", "task_board"),
            rules_path=Path(
                os.getenv(
                    "SENTINEL_RULES_PATH",
                    _package_file("docs", "compliance_rules.json"),
                )
            ),
            sow_template_path=Path(
                os.getenv(
                    "SENTINEL_SOW_TEMPLATE_PATH",
                    _package_file("docs", "templates", "sow_base.md"),
                )
            ),
            risk_playbook_path=Path(
                os.getenv(
                    "SENTINEL_RISK_PLAYBOOK_PATH",
                    _package_file("docs", "risk_playbook.md"),
                )
            ),
        )
