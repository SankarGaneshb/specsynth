# External Astrophysicist Review Package (`REV-01` / Gates G1, G2, G5)

> **Review Tier:** `TIER 2 — EXTERNAL REVIEW [Sanitized]`  
> **Governance Authority:** [`SPECSYNTH_PROJECT_SCORECARD.md`](SPECSYNTH_PROJECT_SCORECARD.md) & [`claim_validation_matrix.md`](claim_validation_matrix.md)  
> **Scope:** Bounded 4-Workflow Scientific Validation + Issue `#50` (`TNG-DISC-01`) Evidence Package

---

## 1. Bounded Workflows Under Review

| Workflow / Claim IDs | Scientific Claim Summary | Primary Code & Tests | Independent Reference / Tolerance |
|---|---|---|---|
| **Workflow 1 (`CORE-01`, `SPS-01`, `SPS-02`)** | In-flight GEMM contraction, FSPS multi-Z table parsing, delayed-$\tau$ SFH mass conservation & cosmic-age validation | `specsynth/core.py`, `specsynth/sfh.py`, `specsynth/adapters/fsps.py`, `tests/test_cross_validation.py`, `tests/test_validation_external.py` | Direct explicit-SED integration; `python-fsps` hook (`< 1e-3` rel. spectral error via Docker/WSL2 guide) |
| **Workflow 2 (`PHYS-01`–`PHYS-04`, `#50`)** | Flat $\Lambda$CDM cosmology, AB zero-point ($3631\ \mathrm{Jy}$), Charlot & Fall (2000) dust, Madau (1995) IGM, `TNG-DISC-01` JWST photometry & Python/JS parity | `specsynth/cosmology.py`, `specsynth/filters.py`, `specsynth/igm.py`, `tests/test_tng_disc_01_validation.py`, `docs/science/tng_disc_01_validation_report.md` | `astropy.cosmology`, raw STScI/SVO CSV trapezoid integration (`< 0.01\ \mathrm{mag}`), Node.js parity (`< 0.02\ \mathrm{mag}`) |
| **Workflow 3 (`3D-01`, `3D-02`, `PROV-01`)** | IllustrisTNG-100 Snapshot 99 Subhalo 424601 cutout ingestion, fail-closed SHA-256 + HDF5 header check, coordinate transforms | `specsynth/simulation.py`, `specsynth/transforms.py`, `tests/test_simulation_3d.py`, `tests/test_scientific_provenance_truth.py` | `sample_models/3d/tng100_subhalo_real.hdf5` (SHA-256 `8f5853a5...`) |
| **Workflow 4 (`EVO-01`, `EVO-02`)** | SubLink MPB tree connectivity ($z \in [0, 8.5]$) & Leitner-Kravtsov (2011) mass-budget accounting ($\le 35\%$ residual) | `specsynth/evolution.py`, `tests/test_evolution.py`, `tests/test_merger_tree_evolution.py` | `sample_models/evolution/tng100_subhalo_424601_sublink_tree.json` (SHA-256 `10ac5935...`) |

---

## 2. Independent Verification Commands (Reproducible)

1. **Clean-environment reproduction packet (`REPRO-01`):**
   ```bash
   python scripts/generate_repro_packet.py
   ```
2. **Live `python-fsps` cross-validation (`SPS-01`, Linux/Docker/WSL2):**
   See [`docs/governance/fsps_docker_wsl_guide.md`](fsps_docker_wsl_guide.md).
3. **Forward-development baseline gate:**
   ```bash
   python scripts/verify_frozen_baseline.py --mode forward --require-base-ancestor --strict
   ```

---

## 2.5 Pre-Release 10-Parameter × 5-Persona Internal Gate (`RP-01`–`RP-10`)

All 10 parameters in [`perandam_review_rubric.md`](perandam_review_rubric.md) achieved **`>= 4`** across all 5 personas (`persona-reviewer`, `APPROVE`, `Redaction Check: PASS`, `REPRO-01`: `62` Python passed / `1` skipped `python-fsps`, `51/51` PerandamΨ JS tests passed, `FORWARD_VERIFIED`):
- `RP-01`–`RP-10` lowest rating across Personas 1–5: **`4`** (0 open `P0`/`P1`/`P2` findings).

---

## 3. External Reviewer Sign-Off Record (HIL Gate G5 & G1)

> [!NOTE]
> Complete this section after independent external astrophysical review to close **Gate G5** and advance **Dimension 14** from `E0–E1` to `E4` in `SPECSYNTH_PROJECT_SCORECARD.md`.

- **Reviewer Name & Affiliation:** `[PENDING EXTERNAL REVIEWER]`
- **Reviewed Commit SHA:** `[RECORD EXACT COMMIT SHA]`
- **Date of Review:** `[YYYY-MM-DD]`
- **Workflows & Gates Examined:** `[ ] Workflow 1 (G2)  [ ] Workflow 2 (G2)  [ ] Workflow 3 (G1/G2)  [ ] Workflow 4 (G2)  [ ] Filter & TNG100-1 Provenance (G1)`
- **Disposition:** `[ ] APPROVED FOR E4  [ ] APPROVED WITH CONDITIONS  [ ] REJECTED`
- **Findings / Confirmed Domain Limits:**
  - *(Record external findings, confirmed parameter bounds, and any required follow-up issues here.)*
