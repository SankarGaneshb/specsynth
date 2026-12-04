# Scientific & Numerical Validation Evidence Audit

This document audits all numerical accuracy, cosmological, astrophysical, and cross-code validation claims for **SpecSynth**.

---

## 1. `float32` Streaming GEMM vs. Serial `float64` Reference (`CLM-05`, E2 Numerically Validated)

- **Source Manifest**: [`paper/benchmark_manifest.json`](../../paper/benchmark_manifest.json) (`category_1_correctness`)
- **Workload**: $2{,}000$ galaxies, $K = 60$, $W = 1{,}200$.
- **Measured Residuals**:
  - Max relative spectral error: `9.87e-07` (tolerance `< 5.0e-4`) — **PASS**
  - Mean relative spectral error: `8.77e-08` (tolerance `< 1.0e-5`) — **PASS**
  - Median relative spectral error: `7.21e-08` (tolerance `< 1.0e-5`) — **PASS**
  - Root-mean-square error (RMSE): `2.24e-11`
- **GPU & OKE Verification**:
  - Tesla T4 (`paper/benchmark_manifest_gpu_t4.json`, 2,000 galaxies): max rel. error `8.52e-07`, mean `8.54e-08`, RMSE `2.02e-11` — **PASS**.
  - 3-node OCI OKE (`paper/benchmark_manifest_oci_oke_3node.json`, 200 galaxies): max rel. error `8.16e-07`, mean `1.82e-07`, median `1.53e-07` — **PASS**.

---

## 2. Cross-Code & Multi-Band Photometric Validation (`CLM-06`, `CLM-07`, `CLM-08`)

- **Source Manifest**: [`paper/cross_validation_manifest.json`](../../paper/cross_validation_manifest.json)
- **Timestamp**: `2026-11-21T20:00:01.508909+00:00`
- **Git Commit**: `9f1255067ca3e29cf08c06da82cb2b8ccbbc19be`
- **Reproducibility Command**: `python scripts/cross_validate_sps.py --n-gal 500 --output paper/cross_validation_manifest.json`

### 2.1 Cosmology vs. Astropy & 2000-Node FLRW Quadrature (`CLM-07`, E2)
- Tested across $z \in [0.05, 6.0]$ for `planck18` ($H_0 = 67.4$, $\Omega_m = 0.315$) and `concordance` ($H_0 = 70.0$, $\Omega_m = 0.300$):
  - `planck18`: max rel. err comoving distance `8.51e-14`, luminosity distance `8.51e-14` — **PASS**.
  - `concordance`: max rel. err comoving distance `8.23e-14`, luminosity distance `8.23e-14` — **PASS**.

### 2.2 16-Band Photometry vs. Independent `float64` Reference (`CLM-06`, E2)
- Evaluated on $500$ TNG-like galaxies at $z = 2.0$ across 16 calibrated bands (7 JWST NIRCam, 4 HST ACS/WFC3, 5 SDSS):
  - Overall max $|\Delta m_{\text{AB}}|$: **`2.96e-07 mag`** (well below `< 1e-3 mag` threshold) — **PASS**.
  - Per-survey max $|\Delta m_{\text{AB}}|$: JWST NIRCam `1.57e-07 mag`, HST `2.96e-07 mag`, SDSS `2.61e-07 mag`.
  - Astrophysical sanity checks: dust reddening $\Delta(\text{F150W} - \text{F444W}) = +0.333\text{ mag}$ (`dust_reddens_spectrum: true`); median dust-free $(\text{F090W} - \text{F200W})$ quiescent (`1.462 mag`) redder than star-forming (`0.987 mag`) (`quiescent_redder_than_sf: true`).

### 2.3 Optional Live `python-fsps` and `DSPS` Hooks (`CLM-08`, E4 Skipped)
- In `paper/cross_validation_manifest.json`:
  - `live_python_fsps`: `"status": "skipped_not_installed"`
  - `live_dsps`: `"status": "skipped_not_installed"`
- **Fail-Closed Reporting**: The revised manuscript explicitly states that live `python-fsps` and `dsps` comparisons were **skipped** in the recorded manifest because those optional external packages were not installed in the test environment; they are not implied to have passed.

---

## 3. TNG-to-JWST NIRCam End-to-End Validation (`CLM-09`, E1 & E2)

- **Source Manifest**: [`paper/benchmark_manifest_tng_jwst.json`](../../paper/benchmark_manifest_tng_jwst.json)
- **Timestamp**: `2026-11-21T21:58:31Z`
- **Configuration**: 100 IllustrisTNG-100 sample galaxies ($z \in [0.22, 3.88]$), FSPS (`chabrier` IMF, `mist` isochrones), TNG Planck 2015 cosmology ($H_0 = 67.74$, $\Omega_m = 0.3089$), Charlot & Fall (2000) dust, Madau (1995) IGM, 6 JWST NIRCam bands (`F090W`, `F150W`, `F200W`, `F277W`, `F356W`, `F444W`), $W = 2{,}500$.
- **Numerical Accuracy (E2)**:
  - Max relative flux error: `4.77e-08`
  - Mean relative flux error: `1.03e-08`
  - Photometric RMSE: `5.59e-23 erg s^-1 cm^-2 A^-1`
  - Quality sentry: `PASSED`, `100.0%` pristine fraction.
- **Runtime & Throughput Decomposition (E1)**:
  - Total script elapsed time: `1.18 s`
  - Pipeline synthesis time: `0.112 s`
  - Full-pipeline synthesis (multi-core workstation CPU, 14 logical threads): `896.6 galaxies/s`
  - Pure GEMM matrix contraction (`sfh @ ssp` + dust, multi-core workstation CPU): `1,510.5 galaxies/s`
  - Full-pipeline synthesis (single-core / battery-constrained laptop CPU): `446.2 galaxies/s`
  - Interactive notebook (`notebooks/tng-jwst/01_tng_jwst_synthetic_photometry.ipynb`) execution: `2.04 s`
- **Audit Correction**: `paper/paper.md` (line 74) previously attributed `1,510.5 gal/s` and `896.6 gal/s` to a "single CPU core" while citing the `2.04 s` notebook runtime. The revised manuscript separates these exact measurement boundaries.

---

## 4. Calibrated Filter Throughput Provenance

- **Source Manifest**: [`paper/filter_manifest.json`](../../paper/filter_manifest.json)
- All 16 bundled filter transmission curves (7 JWST NIRCam, 4 HST ACS/WFC3, 5 SDSS) are stored as CSV tables under `specsynth/data/filters/` with `response_type: "photon"` and verified at runtime via SHA-256 checksums (`specsynth.filters.verify_filter_registry()`).
