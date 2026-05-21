# Sentinel Implementation Plan: The Compliance Gatekeeper

## 1. Executive Summary
**Sentinel** is the dedicated Legal and Compliance Agent for the Freelance OS ecosystem. It acts as an autonomous gatekeeper that ensures every contract is safe to sign and every codebase is secure to deliver. Sentinel operates 24/7 as a persistent background process, monitoring the shared `task_board` for review requests.

## 2. Strategic Positioning
Sentinel sits between the **Sales Lead (`freelance-os`)** and the **Developer (`localclaw`)**, enforcing safety at both the "Input" (Contracts/SOW) and "Output" (Deliverables/Code) stages of the freelance lifecycle.

## 3. Core Architecture
- **Runtime:** Persistent Python-based service running 24/7 on macOS (via `launchd` or `pm2`).
- **Communication:** Polls the shared PostgreSQL `task_board` table.
- **Cost Efficiency:** Offloads heavy reasoning and scanning tasks to **Ollama** local models whenever possible.
- **Security:** Operates locally to prevent sensitive contract data or codebase secrets from leaving the host machine.

## 4. Operational Gates

### Gate 1: Contractual Integrity (`LEGAL_REVIEW`)
- **Action:** Audits generated SOWs or incoming client contracts.
- **Local Model:** `qwen2.5-coder:14b` (for complex text analysis and reasoning).
- **Checks:**
  - Verify IP Ownership (must remain with freelancer until final payment).
  - Check Payment Terms (no "net-90" or predatory milestones).
  - Flag high-liability clauses (unlimited liability, broad non-competes).
- **Skills Integration:** Uses `grill_with_docs_skill` to cross-reference contracts against a private "Risk Playbook."

### Gate 2: Deliverable Hygiene (`COMPLIANCE_CHECK`)
- **Action:** Scans the codebase before delivery to the Sales Lead.
- **Local Model:** `qwen2.5-coder:7b` (for fast pattern recognition in code).
- **Tools:**
  - **TruffleHog/Gitleaks:** Scan for hardcoded secrets (API keys, AWS tokens).
  - **Grep/Regex:** Scrub PII (Phone numbers, emails, addresses).
- **Outcome:** Generates a "Cleanliness Certificate" or blocks delivery with a remediation list.

## 5. Skills Framework
Sentinel will inherit and utilize core skills from the `freelance-os` library:
- **`grill-me` (`grill_with_docs_skill`):** To allow the user to "grill" Sentinel on why it blocked a certain task.
- **`ubiquitous_language_skill`:** To ensure legal terms match the technical project definitions.
- **`adr_skill`:** To document legal decisions as Architecture Decision Records (ADRs).

## 6. Local LLM Strategy (Ollama)
To minimize costs and maximize privacy, Sentinel will use a tiered model approach:
- **Tier 1 (Light Scanning):** `qwen2.5-coder:1.5b` for initial PII scanning.
- **Tier 2 (Logic & Reasoning):** `qwen2.5-coder:14b` for contract analysis (recommended for its strong reasoning in mid-size).
- **Tier 3 (Alternative):** `mistral-nemo:12b` (Recommended addition for superior multilingual legal understanding).

## 7. Implementation Roadmap
1. **Phase 1: Environment Setup**
   - Create Python skeleton for persistent polling.
   - Link to shared PostgreSQL `task_board`.
2. **Phase 2: The Legal Engine**
   - Implement SOW template validation.
   - Define `compliance_rules.json` for clause flagging.
3. **Phase 3: The Hygiene Engine**
   - Integrate secrets scanning tools.
   - Build PII detection regex patterns.
4. **Phase 4: 24/7 Deployment**
   - Setup `pm2` process management.
   - Implement heartbeat monitoring and logs.

## 8. Requirements for Next Steps
- Define the `compliance_rules.json` (The "Law" of the system).
- Draft the `sow_base.md` template in `sentinel/docs/templates/`.
- Setup a dedicated Ollama model endpoint for Sentinel.
