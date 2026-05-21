# Sentinel Compliance Memory: Implementation Plan

## 1. Overview
The "Compliance Memory" module transforms Sentinel from a static, rule-based gatekeeper into a learning system. It persists the history of compliance findings, human feedback (via `grill-me`), and resolution patterns, allowing Sentinel to evolve and reduce false positives over time.

## 2. Technical Architecture

### A. Compliance Memory Store (PostgreSQL)
We will extend the database schema to include a `compliance_memory` table.
- `id`: PK
- `finding_type`: (e.g., "SECRET_DETECTED", "IP_CLAUSE_MISSING")
- `context_hash`: A hash of the file path/contract content for de-duplication.
- `resolution`: (e.g., "FALSE_POSITIVE", "FIXED", "MANUAL_OVERRIDE")
- `feedback`: Text explanation provided by the user via `grill-me`.
- `created_at`: Timestamp.

### B. The Inference Layer (`KnowledgeInjector`)
Before `LegalEngine` or `HygieneEngine` executes a check:
1. It queries `compliance_memory` for historical findings related to the current `project_id` or `finding_type`.
2. It injects relevant "Resolution Context" into the Ollama prompt.
   * *Example:* "Note: A previous finding of this type in `src/config.py` was marked as a False Positive because it was a mock secret."

## 3. Feedback Loop (`grill-me` Integration)
When a user "grills" Sentinel via the `grill-me` skill about a blocked task:
1. The user provides feedback (e.g., "This is a false positive").
2. Sentinel records this interaction in the `compliance_memory` table.
3. The next time Sentinel encounters the same pattern, it will consult the memory to bypass or downgrade the severity of the finding.

## 4. Implementation Stages

### Phase 1: Database Expansion
- Add `compliance_memory` table migration script to `sentinel/docs/schema.sql`.
- Create `MemoryRepository` class in `sentinel/db.py` to handle CRUD operations for memory logs.

### Phase 2: Memory Integration in Engines
- Update `LegalEngine` to query `compliance_memory` before generating LLM notes.
- Update `HygieneEngine` to cross-reference identified PII/Secrets against known "Ignore-patterns" stored in memory.

### Phase 3: Feedback Loop Hook
- Update `SentinelService` to accept a `feedback_event` from the `grill-me` tool.
- Implement `MemoryRepository.record_feedback(task_id, finding_code, user_feedback)` to persist user input.

## 5. Intelligence Upgrade
- Instead of static Regex, the `PIIScanner` will now be able to query the registry to filter out specific file paths or patterns that have been previously marked as "Safe" by the user.

## 6. Success Criteria
- **Reduction in Noise:** False positives are minimized through historical record-keeping.
- **Context Awareness:** Sentinel identifies if a specific client (via project context) has historically strict or loose legal requirements.
- **Auditability:** Every manual override is captured in the database with user reasoning attached, ensuring full transparency for legal audits.
