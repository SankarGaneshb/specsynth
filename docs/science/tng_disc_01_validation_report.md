# TNG-DISC-01 — Scientific Validation, JWST Feasibility & FSPS Verification Report

> **Issue:** #50 | **Base Commit:** `c8cefdc` | **Target Record:** [`tng_disc_01_target_record.json`](tng_disc_01_target_record.json) | **JWST Feasibility Note:** [`tng_disc_01_jwst_feasibility.md`](tng_disc_01_jwst_feasibility.md)

Every statement below is tagged as **[verified]**, **[computed]**, **[assumed]**, or **[unresolved]**.

---

## 1. Target Identity & Redshift Discrepancy
- **[verified]** `TNG-DISC-01` is an illustrative synthetic Little Red Dot scenario (`is_synthetic_scenario: true`) recorded in [`scripts/export_tng_web_dataset.py`](../../scripts/export_tng_web_dataset.py), [`tng_goods_s_mock_508.json`](../../perandam-psi/src/data/tng_goods_s_mock_508.json), [`tng_jwst_deep_field.json`](../../perandam-psi/src/data/tng_jwst_deep_field.json), and Issue #5 at **$z = 6.85$**, $\mathrm{RA} = 53.169^\circ$, $\mathrm{Dec} = -27.801^\circ$.
- **[verified]** The $z = 7.20$ value from the external review specification is a discrepancy and is documented in [`tng_disc_01_target_record.json`](tng_disc_01_target_record.json) without modifying #5.

## 2. JWST Wavelength Coverage, Acquisition & Visibility
- **[verified]** STScI JDox nominal mode ranges: NIRSpec G395H/F290LP covers **$2.87$–$5.27\ \mu\mathrm{m}$** ($R \sim 2,700$); NIRSpec PRISM/CLEAR covers **$0.60$–$5.30\ \mu\mathrm{m}$** ($R \approx 30$–$300$); MIRI MRS covers **$4.90$–$27.90\ \mu\mathrm{m}$** (Channel 1 SHORT $\sim 4.90$–$5.74\ \mu\mathrm{m}$).
- **[computed]** For $\mathrm{H}\alpha$ ($\lambda_{\mathrm{rest}} = 6562.8\ \mathrm{\AA}$): at $z = 6.85$, $\lambda_{\mathrm{obs}} = 5.1518\ \mu\mathrm{m}$ (within G395H/F290LP, near the $5.27\ \mu\mathrm{m}$ edge); at $z = 7.20$, $\lambda_{\mathrm{obs}} = 5.3815\ \mu\mathrm{m}$ (**outside** G395H/F290LP and PRISM/CLEAR).
- **[verified]** NIRSpec WATA ($1.6'' \times 1.6''$ S1600A1, pointing-only, FS/IFU/BOTS, `F110W`/`F140X`/`CLEAR` TA filters) vs. MSATA (5–8 Gaia-aligned stars, pointing+roll, MOS) are distinguished per STScI JDox. Unverified generic `"V < 20 mag within 2 arcmin"` claims were removed from [`ProposalGeneratorModal.tsx`](../../perandam-psi/src/components/ProposalGeneratorModal.tsx).
- **[computed]** Ecliptic coordinates for $(\mathrm{RA}=53.169^\circ, \mathrm{Dec}=-27.801^\circ)$ are $\lambda = 41.1876^\circ$, $\beta = -45.1982^\circ$ (`astropy.coordinates.BarycentricTrueEcliptic`).
- **[unresolved]** Exact annual observing date windows and Pandeia ETC spectroscopic SNR (for both NIRSpec G395H/PRISM and MIRI MRS at $m_{\mathrm{F444W}} \approx 25.04\ \mathrm{mag}$) remain unverified by STScI `jwst_gtvt` / Pandeia ETC; hardcoded mock windows were removed from the UI.

## 3. FSPS Grid, SFH & Cosmological Consistency
- **[verified]** Bundled genuine FSPS grid [`fsps_genuine_chabrier_mist.spec`](../../sample_models/fsps/fsps_genuine_chabrier_mist.spec) has `is_genuine_fsps=True`, `imf=chabrier`, `isochrone=mist`, `col_order=age_major`, `N_WAVE=1245`, `N_AGE=25` ($10^6$–$1.35\times 10^{10}\ \mathrm{yr}$), `N_MET=1` ($Z=0.019$), units $L_\odot\,\mathrm{\AA}^{-1}\,M_\odot^{-1}$. (`python-fsps` is not installed in the local Python 3.13 environment; tests use the bundled ASCII grid.)
- **[computed]** Under `TNG_COSMOLOGY` (Planck 2015: $H_0=67.74$, $\Omega_m=0.3089$), cosmic age is **$0.7866\ \mathrm{Gyr}$** at $z=6.85$ and **$0.7369\ \mathrm{Gyr}$** at $z=7.20$.
- **[verified]** `compute_delayed_tau_sfh` in [`specsynth/sfh.py`](../../specsynth/sfh.py) and `sfh_from_params` in [`specsynth/core.py`](../../specsynth/core.py) now validate grid monotonicity, finiteness, positivity, and optional cosmic-age consistency (`t_onset_gyr <= t_universe(z)`). The catalogue value `t_onset = 1.0 Gyr` exceeds $t_{\mathrm{universe}}(6.85)$ and is rejected when `redshift=6.85` is passed; UI Python snippets in [`ProposalGeneratorModal.tsx`](../../perandam-psi/src/components/ProposalGeneratorModal.tsx) and [`GalaxyInspector.tsx`](../../perandam-psi/src/components/GalaxyInspector.tsx) were also fixed to pass `log10(Z)` instead of linear `Z` and `allow_analytical=True` when using `find_default_fsps_grid()`.

## 4. Dust Attenuation & Spectral Synthesis
- **[verified]** [`attenuation_curve`](../../specsynth/core.py) implements Charlot & Fall (2000) power-law $k(\lambda) = (\lambda / 5500\ \mathrm{\AA})^\gamma$ with $\gamma_{\mathrm{diffuse}}=-0.7$, $\gamma_{\mathrm{birth}}=-1.3$, and $\tau_V = A_V / (2.5 / \ln 10) \approx A_V / 1.085736$. Birth-cloud attenuation applies to `age < 1e7 yr` (`ny = int((ages < 1e7).sum()) * len(mets)` in age-major order).
- **[verified]** [`synth_block`](../../specsynth/core.py) now validates 2D shapes, `sfh.shape[1] == ssp.shape[0]`, `0 <= n_young_k <= K`, and non-negative $\tau_d, \tau_b$.

## 5. Independent Photometry & Python/JS Parity
- **[verified]** Filter curves in [`specsynth/data/filters/`](../../specsynth/data/filters/filter_manifest.json) are STScI/SVO photon-counting total system throughput tables (`response_type: "photon"`).
- **[verified]** [`tests/test_tng_disc_01_validation.py`](../../tests/test_tng_disc_01_validation.py) independently integrates raw CSVs with `numpy.trapezoid`, confirms $m_{\mathrm{AB}} = 0.000 \pm 0.005\ \mathrm{mag}$ for a flat $3631\ \mathrm{Jy}$ source across all 6 JWST NIRCam bands (`F090W`–`F444W`), and verifies `project_per_galaxy_photometry_chunk` agrees to $|\Delta m| < 0.01\ \mathrm{mag}$.
- **[verified]** Executable cross-language parity test in [`tests/test_tng_disc_01_validation.py`](../../tests/test_tng_disc_01_validation.py) runs Node.js (`--experimental-strip-types`) on [`perandam-psi/src/utils/physics.ts`](../../perandam-psi/src/utils/physics.ts) with identical frozen `TNG-DISC-01` inputs and asserts $|\Delta m| < 0.02\ \mathrm{mag}$ for all 6 bands.

## 6. Scientific Limitations & Mahalanobis Rarity
- **[verified]** The stellar-population forward model cannot establish or exclude an AGN interpretation (no accretion disk, hot-dust torus, or broad emission lines). Deferred AGN/nebular modeling is recorded as `PL-008` in [`PARKING_LOT.md`](../../PARKING_LOT.md) and noted in [`ProposalGeneratorModal.tsx`](../../perandam-psi/src/components/ProposalGeneratorModal.tsx).
- **[computed]** In [`tng_goods_s_mock_508.json`](../../perandam-psi/src/data/tng_goods_s_mock_508.json) ($N=508$), the 6D feature vector $x = [\log M_*, \log_{10}\max(10^{-3}, \mathrm{SFR}), z, A_V, \mathrm{F150W}-\mathrm{F444W}, \mathrm{F200W}-\mathrm{F277W}]$ for `TNG-DISC-01` is `[9.85, 0.5798, 6.85, 0.25, 3.49, 0.90]`. With sample covariance + $10^{-4} I_6$ regularization: $D_M = 5.4308$, $\chi^2_6 = 29.4938$, $p_{\chi^2_6} = 4.905 \times 10^{-5}$ (Top 1.77% empirical rank). Sensitivity: $D_M = 5.4330$ ($\mathrm{reg}=10^{-6}$), $5.2910$ ($\mathrm{reg}=10^{-2}$), and $5.6019$ (leave-one-out $N=507$). The static `5.10` in `discovery_profile.rarity_sigma` is a stale pre-export literal from `export_tng_web_dataset.py`.
- **[assumed]** $D_M$ is a descriptive Mahalanobis distance under this synthetic 6D mock reference model, **not** a 1D Gaussian discovery significance ($5.4\sigma$ 1D would imply $p \sim 3 \times 10^{-8}$, whereas $\chi^2_6$ gives $p = 4.9 \times 10^{-5}$).
