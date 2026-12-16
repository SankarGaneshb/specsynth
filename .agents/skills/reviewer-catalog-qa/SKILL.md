---
name: reviewer-catalog-qa
description: >-
  Domain-specific reviewer skill for Persona 4: Catalog QA & Pipeline Engineers.
  Audits 4-tier Scientific Sentry QA invariants, quarantine/remediation safety,
  fail-closed behavior on malformed/NaN/Inf inputs, Dask/Zarr chunked pipeline
  determinism, and UI SentryAuditModal truth-in-reporting.
---

# Domain Reviewer Skill — Persona 4: Catalog QA & Pipeline Engineers

## Persona Mandate
Audit Specsynth & PerandamΨ from the perspective of a pipeline/survey QA engineer validating large catalogs and quarantining numerical or physical anomalies.

## Domain Audit Checklist
1. **4-Tier Scientific Sentry QA (`specsynth/sentry.py`, `tests/test_sentry.py`):**
   - Verify Tier 1 (numerical: NaN/Inf, schema), Tier 2 (physical: negative flux, magnitude bounds, impossible ages), Tier 3 (population variance), and Tier 4 (quarantine) checks.
   - Verify `specsynth sentry` and `specsynth clean-catalog` CLI commands fail closed on invalid inputs and preserve audit logs.
2. **Destructive Remediation Guardrails (`specsynth/mcp/server.py`, `specsynth/contracts/mcp.py`):**
   - Verify `specsynth_remediate_catalog` requires explicit `confirm_destructive=True` and approval/trust-anchor gates where applicable.
3. **UI Sentry Audit & Anomaly Triage (`SentryAuditModal.tsx`, `Navbar.tsx`):**
   - Verify `SentryAuditModal` fails closed offline or on bridge error (no mock fallback) and renders the live `ScientificResultContract` counts accurately.
   - Verify `Catalog Sentry: <pristine>/<total>` pill and `QC Failed Anomalies` filter match the underlying dataset manifest.
4. **Dask/Zarr Scalability & Determinism (`specsynth/core.py`, `specsynth/catalog.py`):**
   - Verify adaptive chunk sizing, batched Zarr writes, and deterministic RNG seeding (`[seed, loc]`) independent of cluster layout.
5. **Cross-View QA Invariants (`RP-03`, `RP-05`, `RP-07`):**
   - Verify 3D Lightcone/Stage surface `QC Anomaly` / `sentry_status` markers (`RP-03`), `sentry.py` validates SED spectral breaks (`measure_d4000_break`, `measure_uv_slope`, `RP-05`), and Discovery targets (`TNG-DISC-01`..`03`) carry `PRISTINE` Sentry status (`RP-07`).

## Output Format
1. Rate all 10 common parameters (`RP-01`–`RP-10` from `docs/governance/perandam_review_rubric.md`) using `1–5` or `N/A`, with 1-line `file:line` evidence for each rating.
2. Report `P0` / `P1` / `P2` findings with `file:line`, observed evidence, and expected fix, plus a Persona Verdict (`PASS` / `CONCERNS` / `FAIL`).
