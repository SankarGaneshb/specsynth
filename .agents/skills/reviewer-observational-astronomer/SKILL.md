---
name: reviewer-observational-astronomer
description: >-
  Domain-specific reviewer skill for Persona 2: Observational Astronomers & JWST
  Proposal Planners. Audits photometry conventions, AB zero-point, 10 ks ETC noise
  assumptions, Mahalanobis outlier interpretation, JWST mode wavelength coverage,
  WATA/MSATA target acquisition, and visibility claims.
---

# Domain Reviewer Skill — Persona 2: Observational Astronomers & JWST Proposal Planners

## Persona Mandate
Audit Specsynth & PerandamΨ from the perspective of an extragalactic observer evaluating JWST/HST/Roman/Euclid detectability, outlier candidates, and observing feasibility.

## Domain Audit Checklist
1. **Photometric Conventions & Filter Provenance (`specsynth/filters.py`, `filter_manifest.json`, `perandam-psi/src/utils/physics.ts`):**
   - Verify photon-counting bandpass integration ($\int F_\lambda T(\lambda)\lambda\,d\lambda / \int T(\lambda)\lambda\,d\lambda$), pivot wavelength, and AB zero-point ($3631\ \mathrm{Jy} \leftrightarrow m_{\mathrm{AB}} = 0.000$).
   - Verify STScI/SVO filter provenance and Python/JS parity (`|\Delta m| < 0.02\ \mathrm{mag}`).
2. **Detection Limits & Uncertainty Framing (`Photometry` tab, `physics.ts`):**
   - Verify 10 ks NIRCam $5\sigma$ point-source limits and `SECURE` / `MARGINAL` / `UPPER_LIMIT` thresholds are explicitly labeled as simplified reference depths (not Pandeia ETC).
3. **Discovery & Outlier Interpretation (`DiscoveryHypothesisCard.tsx`, `export_tng_web_dataset.py`):**
   - Verify Mahalanobis distance $D_M$ and $\chi^2_6$ $p$-value are framed as descriptive outliers under the 6D synthetic reference model—never conflated with 1D Gaussian discovery significance.
   - Verify AGN/torus/broad-line limitations are explicitly stated.
4. **JWST Observing Feasibility (`ProposalGeneratorModal.tsx`, `docs/science/tng_disc_01_jwst_feasibility.md`):**
   - Verify mode wavelength coverage (e.g., NIRSpec G395H/F290LP $2.87$–$5.27\ \mu\mathrm{m}$, PRISM/CLEAR $0.60$–$5.30\ \mu\mathrm{m}$, MIRI MRS $4.90$–$27.90\ \mu\mathrm{m}$).
   - Verify WATA (`S1600A1`, pointing-only) vs. MSATA (5–8 Gaia stars, pointing+roll) accuracy and removal of unverified hardcoded date windows.
5. **Responsiveness & AI Proposal Assistant MCP (`RP-10`):**
   - Verify `psi_query_hypotheses` and `psi_inspect_galaxy` return accurate outlier/photometry payloads and UI remains responsive under LoAF/CLS budgets.

## Output Format
1. Rate all 10 common parameters (`RP-01`–`RP-10` from `docs/governance/perandam_review_rubric.md`) using `1–5` or `N/A`, with 1-line `file:line` evidence for each rating.
2. Report `P0` / `P1` / `P2` findings with `file:line`, observed evidence, and expected fix, plus a Persona Verdict (`PASS` / `CONCERNS` / `FAIL`).
