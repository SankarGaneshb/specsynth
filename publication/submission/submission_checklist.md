# *Astronomy and Computing* Submission Checklist

**Manuscript Reference**: `ASCOM-D-26-00598` (submitted `2026-12-04`)

## Package & Evidence Gates
- [x] Isolated `publication/` workspace created on branch `publication/astronomy-and-computing`; `paper/` files untouched.
- [x] `publication/README.md` documents structure, provenance, build workflow, and review gates.
- [x] Claim-to-evidence register (`evidence/evidence_register.json`) maps all material quantitative claims (`CLM-01`–`CLM-12`).
- [x] Stale GPU numbers (`258,812` / `4.51x`) corrected to committed manifest (`250,758 gal/s`, `4.38x`, `paper/benchmark_manifest_gpu_t4.json`).
- [x] Future-dated placeholder (`May 2027`) removed.
- [x] TNG-to-JWST multi-core vs. single-core rates and elapsed vs. synthesis times separated (`paper/benchmark_manifest_tng_jwst.json`).
- [x] Skipped live `python-fsps` and `DSPS` checks explicitly disclosed (`paper/cross_validation_manifest.json`).
- [x] Analytical projections (`E3`) separated from empirical measurements (`E1`).
- [x] Scientific equations, conventions (AB mag, photon weighting, Madau IGM, Charlot & Fall dust), and storage reduction (`99.4%–99.9%`) audited against `specsynth/`.
- [x] Highlights drafted and verified $\le 85$ characters per bullet.
- [x] Reproducible DOCX export generated in `publication/archive/` (`specsynth_astronomy_and_computing.docx`: 82 paragraphs, 1 table, 3 figures, 22 cited entries, 0 missing keys).

## Author Confirmations Required Before Portal Upload
- [x] **Formal Affiliation**: Confirmed as `"Independent Researcher"` by B. Sankar Ganesh (2026-12-04).
- [x] **Contact Email**: `b.sankarganesh@gmail.com` added to `manuscript.md`, `cover_letter.md`, and `declarations.md`.
- [x] **Funding**: Confirmed no external grant/funding received (`declarations.md`, 2026-12-04).
- [x] **Competing Interests**: Confirmed no competing financial interests or personal relationships (`declarations.md` and `manuscript.md`, 2026-12-04).
- [x] **Software Archive**: Confirmed GitHub repository + `v1.0.0` release tag only (no Zenodo DOI minted), and verify no duplicate submission to JOSS.
- [x] **Journal Portal Verification**: Verified *Astronomy and Computing* Software Paper submission requirements and submitted to the Elsevier Editorial Manager portal as `ASCOM-D-26-00598` (2026-12-04).
