# Controlled Claim-to-Reference Validation Matrix & 4-Workflow Inventory

This document establishes the controlled requirements/claim inventory and claim-to-reference validation matrix requested in [`SPECSYNTH_PROJECT_SCORECARD.md`](SPECSYNTH_PROJECT_SCORECARD.md) (§9.3 and §9.4) to advance **Gate G2 (Scientific correctness)**, **Gate G3 (Reproducibility)**, and **Gate G5 (Independent review)**.

> [!IMPORTANT]
> **Evidence Discipline:** Passing unit or integration tests (`E3`) verifies software conformance to specified contracts and bounded numerical checks; it does **not** by itself establish independent astrophysical validation (`E4`). Each claim below separates its current evidence level (`E0`–`E4`), exact verification command, independent reference, documented domain limits, and remaining gaps.

---

## 1. Controlled 14-Dimension Inventory (Scorecard Denominators)

| # | Dimension | Controlled Claim IDs | Current Maturity | Gate(s) |
|---:|---|---|---:|---|
| 1 | Architecture, scope and contracts | `ARCH-01`, `ARCH-02` | E3 | G4 |
| 2 | Core scientific engine and Python API | `CORE-01`, `CORE-02` | E3 | G2 |
| 3 | Cosmology and physical calculations | `PHYS-01`, `PHYS-02`, `PHYS-03`, `PHYS-04` | E3 (bounded) | G2 |
| 4 | Stellar population and spectral synthesis | `SPS-01`, `SPS-02` | E2–E3 | G2 |
| 5 | External engine integration | `EXT-01` | E2–E3 | G2, G5 |
| 6 | 3D galaxy modelling and source assets | `3D-01`, `3D-02` | E3 (controls) | G1, G2 |
| 7 | Cosmic-time and galaxy evolution | `EVO-01`, `EVO-02` | E2–E3 | G2 |
| 8 | Source provenance and execution provenance | `PROV-01`, `PROV-02` | E3 (controls) | G1 |
| 9 | Reproducibility and lineage | `REPRO-01` | E2–E3 | G3 |
| 10 | Python MCP interoperability | `MCP-01` | E3 | G4 |
| 11 | Node.js MCP and cross-runtime parity | `MCP-02` | E3 | G4 |
| 12 | PerandamΨ integrated research environment | `UI-01`, `UI-02` | E3 | G4 |
| 13 | Documentation and reviewer readiness | `DOC-01` | E2–E3 | G6 |
| 14 | Independent scientific review | `REV-01` | E0–E1 | G5 |

---

## 2. Bounded 4-Workflow Scientific Validation Matrix (Scorecard §9.4)

### Workflow 1 — Spectral Synthesis & In-Flight Photometry (`SPS-01`, `SPS-02`, `CORE-01`, `CORE-02`)
| Claim ID | Bounded Scientific Claim | Implementation | Automated Check (E3) | Independent Reference & Tolerance | Domain Limits / Exclusions | Gap to E4 |
|---|---|---|---|---|---|---|
| `CORE-01` | In-flight GEMM matrix contraction matches explicit full-spectrum integration followed by filter projection | `specsynth/core.py` (`synth_block`) | `tests/test_specsynth.py`, `tests/test_benchmark.py` | Direct explicit-SED integration; numerical precision within BLAS float64/float32 tolerances | Requires aligned wavelength grid across SSP and filter transmission curves | Clean-environment cross-check on survey-scale run |
| `SPS-01` | Multi-metallicity FSPS table parsing/export preserves age-major and metallicity-major grid layout and flux conservation | `specsynth/adapters/fsps.py` | `tests/test_validation_external.py::test_fsps_multiz_export_and_import` | Round-trip export/import & `scripts/cross_validate_sps.py` | Analytical `ToyAdapter` is strictly excluded from physical SPS claims | Full independent comparison against external `python-fsps` / BC03 / BPASS reference SEDs with uncertainty & parameter matching |
| `SPS-02` | Delayed-$\tau$ SFH mass integration conserves total stellar mass | `specsynth/sfh.py` | `tests/test_validation_external.py::test_sfh_delayed_tau_exact_mass_conservation` | Analytical integral of $\text{SFR}(t)$ | Parametric delayed-$\tau$ SFH | External review of SFH discretization error bounds |

### Workflow 2 — Cosmology & Physical Calculations (`PHYS-01`–`PHYS-04`)
| Claim ID | Bounded Scientific Claim | Implementation | Automated Check (E3) | Independent Reference & Tolerance | Domain Limits / Exclusions | Gap to E4 |
|---|---|---|---|---|---|---|
| `PHYS-01` | `FlatLambdaCDM` luminosity/angular-diameter/comoving distances and lookback time agree with numerical quadrature and `astropy.cosmology` | `specsynth/cosmology.py` | `tests/test_validation_external.py::test_cosmology_against_exact_flrw_integral`, `test_astropy_flrw_cosmology_direct_parity` | Gauss-Legendre quadrature & Astropy `FlatLambdaCDM` across $z \in [0.01, 10.0]$ | Flat $\Lambda\text{CDM}$ only ($\Omega_k = 0$, constant $w = -1$) | External reviewer sign-off on documented domain limits |
| `PHYS-02` | AB magnitude zero-point ($3631\,\text{Jy} \leftrightarrow m_{\rm AB} = 0.0000$) and physical constants match Astropy | `specsynth/filters.py`, `specsynth/core.py` | `tests/test_validation_external.py::test_ab_magnitude_zero_point_against_astropy_flux_density`, `test_physical_constants_against_astropy` | Astropy units/constants & STScI filter curves | Assumes $f_\nu$ AB convention | Independent audit of filter transmission provenance |
| `PHYS-03` | Charlot & Fall (2000) dust attenuation satisfies line-of-sight non-amplification ($F_{\rm obs} \le F_{\rm int}$) | `specsynth/core.py` | `tests/test_validation_external.py::test_dust_attenuation_non_amplification_invariant` | Analytical $e^{-\tau(\lambda)} \le 1$ for $\tau \ge 0$ | Continuum attenuation only; no far-IR dust re-emission | External review of dust-model assumptions |
| `PHYS-04` | Madau (1995) IGM transmission reproduces unabsorbed redward continuum ($T=1$), Ly$\alpha$ valley, and Lyman-limit ($912\,\text{\AA}$) edge | `specsynth/igm.py` | `tests/test_validation_external.py::test_madau_igm_unabsorbed_redward`, `test_madau_igm_lyman_limit_photoelectric` | Madau (1995) analytical transmission | Deterministic mean IGM curve; stochastic sightline variance excluded | External comparison against Inoue+ (2014) or sightline ensembles |

### Workflow 3 — 3D Galaxy Modelling & Source Assets (`3D-01`, `3D-02`, `PROV-01`)
| Claim ID | Bounded Scientific Claim | Implementation | Automated Check (E3) | Independent Reference & Tolerance | Domain Limits / Exclusions | Gap to E4 |
|---|---|---|---|---|---|---|
| `3D-01` | IllustrisTNG-100 cutout ingestion preserves particle counts, IDs, coordinates, and fail-closed SHA-256 + HDF5 header verification | `specsynth/simulation.py`, `specsynth/contracts/data_mode.py` | `tests/test_simulation_3d.py`, `tests/test_scientific_provenance_truth.py` | TNG100-1 Snapshot 99 Subhalo 424601 (`sample_models/3d/tng100_subhalo_real.hdf5`) | Single reference subhalo; multi-morphology suite parked (`PL-004`) | Independent verification of raw TNG API cutout bytes, licensing/access terms, and physical units |
| `3D-02` | Comoving-to-physical, CoM, and angular-momentum frame transforms preserve spatial invariants | `specsynth/transforms.py` | `tests/test_simulation_3d.py` | Rigid-body Euclidean invariants | Non-periodic local cutout frame | External review of coordinate/frame conventions |

### Workflow 4 — Cosmic-Time & Galaxy Evolution (`EVO-01`, `EVO-02`)
| Claim ID | Bounded Scientific Claim | Implementation | Automated Check (E3) | Independent Reference & Tolerance | Domain Limits / Exclusions | Gap to E4 |
|---|---|---|---|---|---|---|
| `EVO-01` | SubLink Main Progenitor Branch maintains parent-child tree connectivity across $z \in [0.0, 8.5]$ | `specsynth/evolution.py` | `tests/test_evolution.py`, `tests/test_merger_tree_evolution.py` | TNG100-1 SubLink tree (`sample_models/evolution/tng100_subhalo_424601_sublink_tree.json`) | 10-snapshot MPB track | Independent lineage check against TNG SubLink API |
| `EVO-02` | Merger-tree stellar mass accounting and Leitner-Kravtsov (2011) recycling stay within physical residual budget ($\le 35\%$) | `specsynth/evolution.py` | `tests/test_merger_tree_evolution.py` | TNG SubLink progenitor mass & LK11 recycling curve | Residual budget accounts for tidal stripping and gas accretion | External astrophysicist review of mass-budget assumptions |

---

## 3. Clean-Environment Reproducibility & External Review Checklist (G3, G5)

1. **Clean-Environment Reproduction (`REPRO-01`):**
   - Run full Python validation suite: `pytest tests/test_validation_external.py tests/test_simulation_3d.py tests/test_merger_tree_evolution.py -v`
   - Run forward-development baseline gate: `python scripts/verify_frozen_baseline.py --mode forward --target HEAD --require-base-ancestor --strict`
   - Record exact commit SHA, Python/Astropy/NumPy/h5py versions, and output JSON artifacts.
2. **External Astrophysicist Review Package (`REV-01`):**
   - Bounded scope: Workflows 1–4 above (`CORE-01`, `SPS-01`, `PHYS-01`–`PHYS-04`, `3D-01`, `EVO-01`–`EVO-02`).
   - Output: Named reviewer sign-off, confirmed domain limits, and any E4 findings logged in [`SPECSYNTH_PROJECT_SCORECARD.md`](SPECSYNTH_PROJECT_SCORECARD.md).
