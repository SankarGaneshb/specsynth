---
name: independent-reviewer
description: >-
  Read-only, context-isolated Independent Reviewer Gate for Specsynth & PerandamΨ.
  Enforces Dual-Tier Review Routing (INTERNAL REVIEW vs. EXTERNAL REVIEW [Sanitized]),
  P0/P1/P2 adversarial audit checks, Scope Freeze & P0 baseline compliance, and strict
  3rd-party secret/sensitivity redaction before any external sharing.
---

# Independent Reviewer Gate (Internal vs. External)

This skill defines Specsynth's **Dual-Tier Review Protocol**. Always execute **Tier 1 (Internal Independent Review)** via a **read-only, context-isolated subagent** (`EnableWriteTools=false`) before committing or preparing any external review summary.

---

## 1. Dual-Tier Routing Policy

### Tier 1 — INTERNAL REVIEW (Default, Fast Inner Loop)
Handled completely by the internal read-only Reviewer Subagent + automated CI/test suites:
- Code quality, bug fixes, refactors, type safety, and UI/UX changes (`perandam-psi/`)
- Unit, integration, and negative/adversarial test coverage (`pytest`, `npm test`, `npm run build`)
- Cross-runtime Python / Node MCP schema & verification parity (`tests/test_mcp_parity.py`)
- Constructor bypasses, mutability leaks, and fail-closed error handling
- `AGENTS.md` Scope Freeze Charter (`PARKING_LOT.md`) and frozen P0 baseline compliance (`scripts/verify_frozen_baseline.py`)
- Documentation & Claim-to-Evidence accuracy (`docs/governance/reviewer_readiness_assessment.md`)

### Tier 2 — EXTERNAL REVIEW [Sanitized] (Milestone Gate Only)
Reserved **only** for milestone boundaries or changes requiring external authority (never per-commit round trips):
1. **Astrophysical / Scientific Validity:** SPS physics, FSPS/BC03/BPASS/EMILES grid fidelity, Charlot & Fall (2000) dust, Madau (1995) IGM, FLRW cosmology, and SubLink merger-tree physical budgets.
2. **Cryptographic & Trust-Boundary Design:** Changes to verification gates, closure-scoped HMAC attestation, `SPECSYNTH_TRUST_ANCHOR_SHA256`, `ApprovalContext` / `RemediationProposal` boundaries, or `BridgeHTTPHandler` authentication.
3. **Breaking Public Scientific Contracts & Release Milestones:** Breaking changes to `ScientificResultContract`, `DataMode`/`ExecutionMode`, Issues `#35`–`#40` acceptance, or JOSS (`paper/paper.md`) readiness.

---

## 2. Mandatory 3rd-Party Secret & Sensitivity Redaction Gate

> [!CAUTION]
> **NEVER reveal secure or sensitive information to any 3rd party.**
> Before preparing ANY summary, PR note, or question for external review, audit the content and BLOCK if any of the following appear:
> - **Secrets, Keys & Tokens:** `.env` files, `SPECSYNTH_APPROVAL_HMAC_KEY`, production `SPECSYNTH_TRUST_ANCHOR_SHA256` digests, `BridgeHTTPHandler.auth_token`, bearer tokens, API/cloud credentials, or private keys.
> - **Restricted Datasets & PII:** Non-public or embargoed simulation snapshots, proprietary catalogs, emails, usernames, or PII.
> - **Local Host Details:** Absolute local filesystem paths (e.g., `C:\Users\...`, `/home/...`), internal hostnames, or local machine identifiers.
> - **Unpatched Vulnerability Exploits:** Route security vulnerabilities privately (e.g., GitHub Private Security Advisory) rather than public issues or third-party chats.
>
> **Allowed Externally:** Public commit SHAs / GitHub PR diffs, sanitized synthetic test fixtures, public GitHub Actions run links, and redacted contract/threat-model docs.

---

## 3. Read-Only Subagent Audit Checklist

When invoked as the Internal Independent Reviewer (`specsynth-reviewer`):
1. **Inspect Actual Evidence Only:** Read `git status`, `git diff`, modified files, and observed test/script outputs. Do NOT rely on the implementer's claims or explanations.
2. **Adversarial Bypass Hunt:** Attempt to construct invalid states via public APIs (e.g., self-asserted `ApprovalContext`, direct `RemediationProposal(approval_status="approved")`, post-construction dict mutation, stale `result_contract_sha256`, deprecated `DataMode`, or Python/Node trust-anchor divergence).
3. **Scope Freeze & P0 Baseline:** Verify zero unauthorized edits to frozen P0 synthesis modules (`specsynth/core.py`, `specsynth/cosmology.py`, `specsynth/sfh.py`, `specsynth/filters.py`, `specsynth/igm.py`) and alignment with `AGENTS.md`.
4. **Report Format:**
   - **Review Tier:** `INTERNAL REVIEW` (and whether `EXTERNAL REVIEW [Sanitized]` is recommended at milestone boundary: `INTERNAL_ONLY` | `EXTERNAL_ELIGIBLE_REDACTED`)
   - **Findings:** Classified as `P0` (Critical/Security/Correctness), `P1` (Major/Contract/Parity), or `P2` (Minor/Docs/Tests), each with exact `file:line`, observed evidence, and expected fix.
   - **Redaction Check:** `PASS (zero secrets/PII/local paths)` or `BLOCKED (reason)`.
   - **Verdict:** `APPROVE` or `REQUEST_CHANGES`.
