# Revision History (`publication/review/revision_history.md`)

| Date | Branch / Commit | Summary of Changes | Author / Agent |
| :--- | :--- | :--- | :--- |
| 2026-12-04 | `publication/astronomy-and-computing` (from `b124c5d`) | Created isolated `publication/` workspace; audited `paper/paper.md`, `paper/paper.bib`, and all 8 JSON manifests in `paper/`; built `evidence_register.json` (`CLM-01`–`CLM-12`); resolved blocking discrepancies (`ISS-01`–`ISS-09`); drafted `manuscript/manuscript.md`, `references.bib`, and `submission/` materials. | AI Audit & Draft (pending author review) |
| 2026-12-04 | `publication/astronomy-and-computing` | Added `publication/build_docx.py` and generated `publication/archive/specsynth_astronomy_and_computing.docx` (82 paragraphs, 1 table, 3 embedded figures, 22 resolved citations, 0 missing keys). | AI Build & Validation |
| 2026-12-04 | `publication/astronomy-and-computing` | Resolved Independent Reviewer P1/P2 findings: regenerated `fig2_sed_photometry_overlay.png` (unclipped $L_\lambda$ limits + visible NIRCam markers) and `fig3_memory_usage.png` (Figure 3 title + single-process RSS legend), rounded `57.9k` to `58.0k gal/s` in `highlights.md`, and rebuilt `.docx`. | AI Review Fix |
| 2026-12-04 | `publication/astronomy-and-computing` | Re-ran Figure 3 in an isolated process (`--fig3-only`, `237.38 MB` flat RSS across 100k–1M galaxies), aligned `manuscript.md`, `evidence_register.json`, and `benchmark_evidence.md`, and rebuilt `.docx`. | AI Verification |
| 2026-12-04 | `main` | Recorded *Astronomy and Computing* submission reference `ASCOM-D-26-00598` across `publication/` documentation, submission checklist, cover letter, declarations, manuscript metadata, and reproducibility specification. | Author & AI |
