from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

try:
    import psycopg
    from psycopg.rows import dict_row
except ModuleNotFoundError:  # pragma: no cover - exercised only on unprovisioned machines.
    psycopg = None
    dict_row = None

from sentinel.models import ReviewResult, TaskRecord, TaskStatus, TaskType


class TaskBoardRepository:
    def __init__(self, database_url: str, table_name: str) -> None:
        self.database_url = database_url
        self.table_name = table_name

    @contextmanager
    def connection(self) -> Iterator[Any]:
        if psycopg is None:
            raise RuntimeError(
                "psycopg is not installed. Install project dependencies before using database-backed Sentinel commands."
            )
        with psycopg.connect(self.database_url, row_factory=dict_row) as conn:
            yield conn

    def init_schema(self) -> None:
        schema_path = Path(__file__).resolve().parent / "docs" / "schema.sql"
        ddl = schema_path.read_text(encoding="utf-8").replace("__TASK_BOARD_TABLE__", self.table_name)
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(ddl)
            conn.commit()

    def fetch_next_task(self, worker_id: str, lease_seconds: int) -> TaskRecord | None:
        lease_until = datetime.now(UTC) + timedelta(seconds=lease_seconds)
        sql = f"""
        WITH candidate AS (
            SELECT id
            FROM {self.table_name}
            WHERE assigned_agent = 'sentinel'
              AND status = 'pending'
              AND (lease_expires_at IS NULL OR lease_expires_at < NOW())
            ORDER BY created_at ASC
            LIMIT 1
            FOR UPDATE SKIP LOCKED
        )
        UPDATE {self.table_name} board
        SET status = 'running',
            locked_by = %(worker_id)s,
            lease_expires_at = %(lease_until)s,
            started_at = COALESCE(started_at, NOW()),
            heartbeat_at = NOW(),
            updated_at = NOW()
        FROM candidate
        WHERE board.id = candidate.id
        RETURNING board.*;
        """
        # The CTE makes lease acquisition atomic so multiple Sentinel workers can
        # poll the same board without double-processing a task.
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, {"worker_id": worker_id, "lease_until": lease_until})
                row = cur.fetchone()
            conn.commit()
        return _row_to_task(row) if row else None

    def heartbeat(self, task_id: str, worker_id: str, lease_seconds: int) -> None:
        lease_until = datetime.now(UTC) + timedelta(seconds=lease_seconds)
        sql = f"""
        UPDATE {self.table_name}
        SET heartbeat_at = NOW(),
            lease_expires_at = %(lease_until)s,
            updated_at = NOW()
        WHERE id = %(task_id)s
          AND locked_by = %(worker_id)s;
        """
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, {"task_id": task_id, "worker_id": worker_id, "lease_until": lease_until})
            conn.commit()

    def complete(self, task_id: str, worker_id: str, result: ReviewResult) -> None:
        status = TaskStatus.DONE if result.outcome == "approved" else TaskStatus.BLOCKED
        sql = f"""
        UPDATE {self.table_name}
        SET status = %(status)s,
            result = %(result)s::jsonb,
            blocked_reason = %(blocked_reason)s,
            completed_at = NOW(),
            lease_expires_at = NULL,
            updated_at = NOW()
        WHERE id = %(task_id)s
          AND locked_by = %(worker_id)s;
        """
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    sql,
                    {
                        "status": status.value,
                        "result": json.dumps(result.to_dict()),
                        "blocked_reason": result.summary if status == TaskStatus.BLOCKED else None,
                        "task_id": task_id,
                        "worker_id": worker_id,
                    },
                )
            conn.commit()

    def fail(self, task_id: str, worker_id: str, reason: str) -> None:
        sql = f"""
        UPDATE {self.table_name}
        SET status = 'failed',
            blocked_reason = %(reason)s,
            completed_at = NOW(),
            lease_expires_at = NULL,
            updated_at = NOW()
        WHERE id = %(task_id)s
          AND locked_by = %(worker_id)s;
        """
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, {"task_id": task_id, "worker_id": worker_id, "reason": reason})
            conn.commit()


def _row_to_task(row: dict | None) -> TaskRecord | None:
    if row is None:
        return None
    return TaskRecord(
        id=str(row["id"]),
        task_type=TaskType(row["task_type"]),
        status=TaskStatus(row["status"]),
        payload=row.get("payload") or {},
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        assigned_agent=row.get("assigned_agent") or "sentinel",
        locked_by=row.get("locked_by"),
        lease_expires_at=row.get("lease_expires_at"),
    )
