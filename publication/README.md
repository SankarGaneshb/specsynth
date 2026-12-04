# SpecSynth — *Astronomy and Computing* Submission Package

**Manuscript Reference**: `ASCOM-D-26-00598` (*Astronomy and Computing*, submitted `2026-12-04`)

This directory contains an isolated, independently auditable software-paper submission package for **SpecSynth**, targeting *Astronomy and Computing* (Elsevier, article type: **Software Paper**).

> **Source Isolation Rule**: Existing scientific source files and manifests under [`paper/`](../paper/) and [`manuscripts/`](../manuscripts/) are **never** overwritten, moved, or silently edited from this workspace. All publication-specific revisions, audits, evidence registers, and export artifacts live strictly inside `publication/` on the `publication/astronomy-and-computing` branch.

---

## Directory Structure

| Path | Purpose | Authoritative / Generated |
| :--- | :--- | :--- |
| [`manuscript/manuscript.md`](manuscript/manuscript.md) | Revised, journal-oriented Software Paper manuscript in Markdown. | Authoritative source |
| [`manuscript/references.bib`](manuscript/references.bib) | Audited BibTeX bibliography for the revised manuscript (provenance from `paper/paper.bib`). | Authoritative source |
| [`manuscript/figures/`](manuscript/figures/) | Self-contained figure copies referenced by `manuscript.md` (provenance recorded in `evidence/reproducibility.md`). | Copied / self-contained |
| [`evidence/evidence_register.json`](evidence/evidence_register.json) | Machine-readable claim-to-evidence register mapping every quantitative claim to its classification (`E1`–`E4`), source manifest/script, commit, and disposition. | Authoritative source |
| [`evidence/benchmark_evidence.md`](evidence/benchmark_evidence.md) | Human-readable audit of all hardware, GPU, memory, and cluster benchmarks, distinguishing measured results from analytical projections. | Authoritative source |
| [`evidence/validation_evidence.md`](evidence/validation_evidence.md) | Human-readable audit of numerical accuracy, cosmology, TNG-to-JWST, and cross-code validation (including skipped live checks). | Authoritative source |
| [`evidence/reproducibility.md`](evidence/reproducibility.md) | Exact repository commit, release tag, environment, dependency versions, commands, and input/filter/data provenance. | Authoritative source |
| [`submission/cover_letter.md`](submission/cover_letter.md) | Cover letter to the *Astronomy and Computing* editorial office (`ASCOM-D-26-00598`). | Submitted (`ASCOM-D-26-00598`) |
| [`submission/highlights.md`](submission/highlights.md) | Elsevier journal highlights (strictly $\le 85$ characters per bullet, including spaces). | Submitted (`ASCOM-D-26-00598`) |
| [`submission/declarations.md`](submission/declarations.md) | Author-confirmed declarations (CRediT authorship, funding, competing interests, data/code availability, generative AI disclosure). | Submitted (`ASCOM-D-26-00598`) |
| [`submission/submission_checklist.md`](submission/submission_checklist.md) | Submission verification checklist tracking journal requirements, author confirmations, and `ASCOM-D-26-00598` submission. | Submitted (`ASCOM-D-26-00598`) |
| [`review/independent_review.md`](review/independent_review.md) | Scientific and engineering audit of physics formulas, complexity/memory bounds, storage reduction, and related-work comparisons. | Audit record |
| [`review/issues_register.md`](review/issues_register.md) | Register of discrepancies, unsubstantiated/stale claims, and blocking issues identified during audit and their resolutions. | Audit record |
| [`review/revision_history.md`](review/revision_history.md) | Chronological log of revisions and build/validation milestones tied to Git commits. | Audit record |
| [`archive/README.md`](archive/README.md) | Policy and provenance index for generated export files (e.g., `.docx` builds), kept separate from authoritative sources. | Policy / Generated |

---

## Source-of-Truth & Provenance Rules

1. **No Silent Edits to `paper/`**: All empirical manifests (`paper/benchmark_manifest*.json`, `paper/cross_validation_manifest.json`, `paper/filter_manifest.json`) remain untouched in `paper/`.
2. **Evidence Classification**: Every quantitative claim in `manuscript/manuscript.md` must appear in `evidence/evidence_register.json` with one of four classifications:
   - **E1 (Measured)**: Directly timed or measured in a recorded benchmark manifest or reproducible script run.
   - **E2 (Numerically Validated)**: Verified against an independent mathematical/double-precision reference or external library.
   - **E3 (Analytical / Projected)**: Derived from a mathematical model (e.g., Amdahl/weak-scaling efficiency or cloud spot-pricing extrapolation); never presented as an empirical cluster measurement.
   - **E4 (Not Yet Substantiated)**: Lacks a reproducible manifest or verified source; must be qualified, re-measured, or removed before submission.
3. **Fail-Closed Reporting**: Skipped checks (such as live `python-fsps` and `dsps` comparisons when those optional packages are absent) must be explicitly reported as skipped.

---

## Build & Export Process (Markdown $\rightarrow$ DOCX)

Generated submission exports (`.docx`) are written to `publication/archive/` via `publication/build_docx.py` (or Pandoc when available) **only after** all blocking items in `review/issues_register.md` are resolved.

```powershell
.\.venv\Scripts\python.exe publication/build_docx.py
```

---

## Review Gates

1. **Gate 1 — Evidence & Claim Audit**: Every quantitative claim in `manuscript/manuscript.md` is traced to `evidence/evidence_register.json` with zero `E4` unsubstantiated claims remaining in the manuscript.
2. **Gate 2 — Scientific & Engineering Audit**: Equations, conventions (AB mag, photon weighting, luminosity-distance dimming, Madau IGM, Charlot & Fall dust), complexity bounds, and related-work comparisons are verified against source code in `specsynth/`.
3. **Gate 3 — Export & Integrity Check**: Generated `.docx` in `publication/archive/` is inspected for equations, tables, embedded figures, references, and metadata.
4. **Gate 4 — Author Sign-Off**: Human author (**B. Sankar Ganesh**, ORCID `0009-0006-1590-1356`) confirms formal affiliation, declarations, release tag/DOI, and approves final files prior to portal upload.
