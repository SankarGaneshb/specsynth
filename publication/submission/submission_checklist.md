# *Astronomy and Computing* Submission Checklist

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
- [ ] **Formal Affiliation**: Confirm `"Independent Researcher"` or provide institutional affiliation + country.
- [ ] **Contact Email**: Provide corresponding author email for `cover_letter.md` and the Elsevier Editorial Manager portal.
- [ ] **Funding & Competing Interests**: Confirm standard no-funding / no-competing-interest declarations in `declarations.md`.
- [ ] **Software Archive DOI**: Mint/confirm Zenodo DOI for `v1.0.0` (if applicable) and verify no duplicate submission to JOSS.
- [ ] **Journal Portal Verification**: Verify current *Astronomy and Computing* Software Paper word limits, highlights count, and required metadata fields in the Elsevier Editorial Manager portal at upload time.
