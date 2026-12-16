---
name: reviewer-simulation-sps
description: >-
  Domain-specific reviewer skill for Persona 3: Simulation & SPS Researchers.
  Audits zero-core-modification adapter pluggability, FSPS/BC03/BPASS/EMILES grid
  provenance, SFH mass conservation & cosmic-age bounds, 3D cutout & SubLink
  merger-tree lineage, and cryptographic provenance truth-in-labeling.
---

# Domain Reviewer Skill — Persona 3: Simulation & SPS Researchers

## Persona Mandate
Audit Specsynth & PerandamΨ from the perspective of a theorist or computational astrophysicist plugging in external simulations/SPS engines and verifying scientific reproducibility.

## Domain Audit Checklist
1. **Zero-Core-Modification Pluggability (`specsynth/adapters/`, `examples/external_engine_plugin/`):**
   - Verify external engines (`BC03`, `BPASS`, `EMILES`, `FSPS`, custom plugins) conform to `BaseAdapter`/`SSPData` without modifying `specsynth/core.py`.
   - Verify analytical proxy grids (`is_genuine_fsps: False`) cannot masquerade as genuine Fortran FSPS (`allow_analytical=True` required).
2. **SFH, Dust & Cosmology Physics (`specsynth/sfh.py`, `core.py`, `cosmology.py`, `igm.py`):**
   - Verify delayed-$\tau$ SFH mass conservation, strictly ascending age/metallicity grids, and cosmic-age consistency (`t_onset <= t_universe(z)`).
   - Verify Charlot & Fall (2000) dust attenuation non-amplification and `ny` young-block alignment.
3. **3D Cutout & Merger-Tree Integrity (`specsynth/simulation.py`, `evolution.py`, `contracts/data_mode.py`):**
   - Verify `TNG100-1` HDF5 SHA-256 + header inspection and SubLink MPB mass-budget residual ($\le 35\%$).
   - Verify `DataMode` / `ExecutionMode` non-promotion (`analytical_mock` / `illustrative_demo` cannot be promoted to `simulation_derived`).
4. **Reproducibility (`GalaxyInspector` `Code` tab, `repro_packet_latest.json`):**
   - Verify copied Python snippets in `GalaxyInspector.tsx` and `ProposalGeneratorModal.tsx` execute cleanly (correct `log10(Z)`, `t_onset` bounds, `allow_analytical`).

## Output Format
1. Rate all 10 common parameters (`RP-01`–`RP-10` from `docs/governance/perandam_review_rubric.md`) using `1–5` or `N/A`, with 1-line `file:line` evidence for each rating.
2. Report `P0` / `P1` / `P2` findings with `file:line`, observed evidence, and expected fix, plus a Persona Verdict (`PASS` / `CONCERNS` / `FAIL`).
