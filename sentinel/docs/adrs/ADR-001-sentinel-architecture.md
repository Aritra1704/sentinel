# ADR-001: Sentinel as a Local Polling Gatekeeper

## Status

Accepted

## Context

Sentinel needs to review sensitive contracts and source code without sending that material to third-party services. It also needs to operate continuously and independently of user interaction.

## Decision

Sentinel will run as a persistent Python worker that polls a PostgreSQL `task_board`. It will execute legal reviews and code hygiene checks locally, using Ollama for optional reasoning summaries and local scanners for deterministic enforcement.

## Consequences

- The service can be deployed on a single macOS host with PM2.
- Sensitive data remains local to the machine.
- PostgreSQL acts as the shared coordination layer between Sentinel and other agents.
- The worker can operate even if Ollama is unavailable because deterministic scanning remains built in.
