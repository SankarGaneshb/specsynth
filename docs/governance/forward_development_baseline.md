# Forward-Development Baseline & Historical Audit Model (Issue #42)

Specsynth separates **historical frozen-scope auditing** from **ongoing forward-development verification** so historical evidence remains immutable and reproducible while new engineering work is evaluated against the current accepted baseline.

---

## 1. Immutable Historical References vs. Active Forward Baseline

| Role | Commit SHA / Ref | Purpose |
|---|---|---|
| **Immutable Historical Scope Freeze** | `8e36648d7bad3959cdd8ed32c0232f0370fec461` (`p0-architecture-freeze`) | Original P0 architecture-freeze baseline (Issue #29 / P6). Preserved permanently for historical audit reproduction. |
| **Historical Accepted Implementation** | `eee0f15e88ecc0f2842c8852878a27504535bb24` | Accepted implementation checkpoint established by the historical review. |
| **Historical Evidence Checkpoint** | `0e78bee74ca53bc08311577a30325baba2d88b35` | Evidence-only commit recording verification artifacts for `eee0f15`; not an implementation baseline. |
| **Active Forward-Development Baseline** | `b329a274492ae32daa7d4a2d57daffc438d80631` (`FORWARD_BASELINE_SHA`) | Accepted starting point for ongoing forward development (verified in CI Run #141). |

- **No implicit advancement:** Normal builds, tests, and verification runs **never** move `FORWARD_BASELINE_SHA`. Advancing the forward baseline requires an explicit, reviewed code change to `specsynth/governance/baseline_verifier.py` after CI and independent review acceptance.

---

## 2. How PRs and Commits Are Assessed

### Mandatory Checks (CI)
1. **Forward-Development Baseline Gate (`--mode forward --strict`)**:
   - On pull requests: compares `git merge-base <PR_BASE_SHA> HEAD` to `HEAD`.
   - On `main` pushes: compares `FORWARD_BASELINE_SHA` to `HEAD` with `--require-base-ancestor`, explicitly verifying via `git merge-base --is-ancestor` that `FORWARD_BASELINE_SHA` is an ancestor of `HEAD` and failing closed if they have diverged.
   - Fails closed (`exit 1`) on unresolvable/shallow history, diverged main-branch ancestry, or Git errors.
   - Legitimate core changes after the forward baseline are **not** rejected merely because they differ from `8e36648`.
2. **Python Test & Validation Suite (`pytest -v`, `scripts/test_end_to_end_validation.py`)** across Python `3.10`, `3.11`, `3.12`, and `3.13`.
3. **PerandamΨ Frontend Gates (`npm test`, `npm run build`, `npm run test:e2e`)** including Engine Heartbeat, `ScientificResultContract` export parity, and performance budgets.
4. **Enduring Quality & Security Invariants**: data-mode isolation, fail-closed asset verification, cryptographic provenance, and Python/Node MCP parity.

### Informational / On-Demand Checks
- **Historical Frozen-Scope Audit (`--mode historical`)**: reproduces the original `8e36648` assessment against `ROADMAP_CORE_ALLOWLIST`. Run when explicitly auditing historical P0–P6 compliance.

---

## 3. Reproducible CLI Commands

### Forward-Change Verification (Default CI Gate)
```bash
# Compare current branch/HEAD against FORWARD_BASELINE_SHA (b329a27) using merge-base
python scripts/verify_frozen_baseline.py --mode forward --strict --output baseline_verification_report.json

# Compare a PR branch against a specific base branch or commit
python scripts/verify_frozen_baseline.py --mode forward --base origin/main --target HEAD --strict
```

### Historical Frozen-Scope Audit (Reproducing `8e36648`)
```bash
# Reproduce the immutable P0 historical audit in strict mode
python scripts/verify_frozen_baseline.py --mode historical --baseline 8e36648d7bad3959cdd8ed32c0232f0370fec461 --strict --output historical_audit_report.json
```
