# Sentinel

Sentinel is a local-first Python service that acts as the legal and compliance gatekeeper for a freelance delivery workflow. It continuously polls a PostgreSQL `task_board`, picks up review work, and blocks risky contracts or unsafe code deliveries before they move downstream.

## What It Implements

- A persistent polling daemon for `LEGAL_REVIEW` and `COMPLIANCE_CHECK` tasks
- A contract review engine driven by `compliance_rules.json`
- A code hygiene engine that scans for secrets and PII
- Optional Ollama-based local reasoning for richer legal and remediation summaries
- A bootstrap SQL schema for teams that do not yet have a shared `task_board`
- PM2 process configuration for 24/7 execution

## Expected Task Payloads

### `LEGAL_REVIEW`

```json
{
  "contract_text": "Full SOW or contract contents",
  "document_name": "acme-sow-v3.md",
  "counterparty": "Acme Inc."
}
```

### `COMPLIANCE_CHECK`

```json
{
  "target_path": "/absolute/path/to/project",
  "delivery_name": "acme-webapp-v2",
  "notes": "Optional context"
}
```

## Quick Start

1. Create a virtual environment and install the package.
2. Copy `.env.example` to `.env` and adjust values.
3. If you need a local schema, run `sentinel init-db`.
4. Start the daemon with `sentinel run`.

## Environment Variables

- `SENTINEL_DATABASE_URL`: PostgreSQL connection string.
- `SENTINEL_OLLAMA_URL`: Ollama base URL. Defaults to `http://127.0.0.1:11434`.
- `SENTINEL_WORKER_ID`: Unique worker identifier. Defaults to the hostname.
- `SENTINEL_POLL_INTERVAL_SECONDS`: Poll cadence. Defaults to `15`.
- `SENTINEL_LEASE_SECONDS`: Task lease duration. Defaults to `120`.
- `SENTINEL_ENABLE_OLLAMA`: Set to `true` to enable Ollama summaries.
- `SENTINEL_RULES_PATH`: Override the packaged compliance rules path.
- `SENTINEL_SOW_TEMPLATE_PATH`: Override the packaged SOW template path.
- `SENTINEL_RISK_PLAYBOOK_PATH`: Override the packaged legal risk playbook path.
- `SENTINEL_TASK_BOARD_TABLE`: Override the default table name `task_board`.

## Notes

- Sentinel assumes it owns only tasks assigned to agent `sentinel`.
- Secrets scanning prefers `gitleaks` or `trufflehog` if they are installed; otherwise it falls back to built-in regex scanning.
- The built-in SQL schema is intentionally explicit so the service can run independently of any wider platform repo.
