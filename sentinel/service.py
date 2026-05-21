from __future__ import annotations

import logging
import time
from pathlib import Path

from sentinel.config import SentinelConfig
from sentinel.db import TaskBoardRepository
from sentinel.hygiene_engine import HygieneEngine
from sentinel.legal_engine import LegalReviewEngine
from sentinel.models import ReviewResult, TaskRecord, TaskType


LOGGER = logging.getLogger(__name__)


class SentinelService:
    def __init__(
        self,
        config: SentinelConfig,
        repository: TaskBoardRepository,
        legal_engine: LegalReviewEngine,
        hygiene_engine: HygieneEngine,
    ) -> None:
        self.config = config
        self.repository = repository
        self.legal_engine = legal_engine
        self.hygiene_engine = hygiene_engine

    def run_forever(self) -> None:
        LOGGER.info("Sentinel started with worker_id=%s", self.config.worker_id)
        while True:
            task = self.repository.fetch_next_task(
                worker_id=self.config.worker_id,
                lease_seconds=self.config.lease_seconds,
            )
            if not task:
                time.sleep(self.config.poll_interval_seconds)
                continue
            self._process_task(task)

    def process_once(self) -> bool:
        task = self.repository.fetch_next_task(
            worker_id=self.config.worker_id,
            lease_seconds=self.config.lease_seconds,
        )
        if not task:
            return False
        self._process_task(task)
        return True

    def _process_task(self, task: TaskRecord) -> None:
        LOGGER.info("Processing task %s (%s)", task.id, task.task_type.value)
        try:
            # Refresh the lease before doing work so long-running scans do not get
            # reclaimed by another worker mid-execution.
            self.repository.heartbeat(task.id, self.config.worker_id, self.config.lease_seconds)
            result = self._dispatch(task)
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("Task %s failed", task.id)
            self.repository.fail(task.id, self.config.worker_id, str(exc))
            return
        self.repository.complete(task.id, self.config.worker_id, result)
        LOGGER.info("Task %s completed with outcome=%s", task.id, result.outcome)

    def _dispatch(self, task: TaskRecord) -> ReviewResult:
        if task.task_type == TaskType.LEGAL_REVIEW:
            contract_text = str(task.payload.get("contract_text", "")).strip()
            if not contract_text:
                raise ValueError("LEGAL_REVIEW payload is missing contract_text")
            return self.legal_engine.review(contract_text=contract_text, context=task.payload)

        if task.task_type == TaskType.COMPLIANCE_CHECK:
            target_path = task.payload.get("target_path")
            if not target_path:
                raise ValueError("COMPLIANCE_CHECK payload is missing target_path")
            path = Path(str(target_path)).expanduser().resolve()
            if not path.exists():
                raise FileNotFoundError(f"Target path does not exist: {path}")
            return self.hygiene_engine.review(target_path=path, context=task.payload)

        raise ValueError(f"Unsupported task type: {task.task_type}")
