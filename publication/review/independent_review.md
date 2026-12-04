# Independent Scientific & Engineering Audit

**Target Journal**: *Astronomy and Computing* (Elsevier — Software Paper)  
**Software Version Audited**: `specsynth v1.0.0` (commit `b124c5d917977613f398acc3f81bdf22affe3a81`)  
**Audit Date**: 2026-12-04

---

## 1. Astrophysical & Mathematical Model Audit

Every physical equation and convention in the revised manuscript was verified directly against the implementation in `specsynth/`:

| Component | Source Module | Verified Implementation | Audit Finding |
| :--- | :--- | :--- | :--- |
| **Dust Attenuation & Age Threshold** | `specsynth/core.py` (`YOUNG_AGE_YR`, `attenuation_curve`, `synth_block`) | Two-component Charlot & Fall (2000) screen: `YOUNG_AGE_YR = 1.0e7` yr; $k(\lambda) = (\lambda / 5500\,\text{\AA})^\alpha$; $F_g(\lambda) = \exp(-\tau_d k_d)[ \mathrm{SFH}_{\text{old}}\mathrm{SSP}_{\text{old}} + \exp(-\tau_b k_b)\mathrm{SFH}_{\text{young}}\mathrm{SSP}_{\text{young}} ]$. | **Consistent.** Power-law attenuation indices default to $\alpha_d = -0.7$ and $\alpha_b = -1.3$. |
| **IGM Attenuation** | `specsynth/igm.py` (`madau_transmission`) | Madau (1995) prescription with 4 Lyman-series transitions ($\text{Ly}\alpha$ $1215.67\,\text{\AA}$, $\text{Ly}\beta$ $1025.72\,\text{\AA}$, $\text{Ly}\gamma$ $972.54\,\text{\AA}$, $\text{Ly}\delta$ $949.74\,\text{\AA}$) plus Lyman-continuum photoelectric absorption below $911.75(1+z)\,\text{\AA}$, clipped to $\tau_{\text{eff}} \le 50.0$. | **Consistent.** Note that `paper/paper.md` mentions Madau (1995) without noting the 4-line Lyman-series truncation and $\tau \le 50$ numerical clip; the revised manuscript documents this explicitly. |
| **Cosmology & Redshift Dimming** | `specsynth/cosmology.py` (`FlatLambdaCDM`, `redshift_flux`) | Flat $\Lambda\text{CDM}$ with 100-node Gauss–Legendre quadrature for $D_C(z)$, $D_L(z) = (1+z)D_C(z)$, $F_\lambda(\lambda_{\text{obs}}) = L_\lambda(\lambda_{\text{rest}}) / [4\pi D_L^2(1+z)]$, and $L_\odot = 3.828 \times 10^{33}\text{ erg s}^{-1}$ (IAU 2015). | **Consistent.** Cross-validated against Astropy and 2000-node FLRW quadrature to $\le 8.51 \times 10^{-14}$ relative error (`paper/cross_validation_manifest.json`). |
| **Filter Integration (Photon Weighting)** | `specsynth/filters.py` (`build_filter_projection_matrix`, `FilterCurve.pivot_wavelength`) | Photon-counting integration $F_{\text{band}} = \int F_\lambda(\lambda) T(\lambda)\lambda\,\mathrm{d}\lambda / \int T(\lambda)\lambda\,\mathrm{d}\lambda$ via `np.gradient(wave)`, with pivot wavelength $\lambda_{\text{piv}} = \sqrt{\int T(\lambda)\lambda\,\mathrm{d}\lambda / \int [T(\lambda)/\lambda]\,\mathrm{d}\lambda}$. | **Consistent.** All 16 bundled curves in `specsynth/data/filters/` are photon-response tables (`response_type: "photon"`) verified via SHA-256. |
| **AB Magnitude Convention** | `specsynth/filters.py` (`f_lambda_to_f_nu`, `flux_to_ab_mag`) | $F_\nu = F_\lambda (\lambda_{\text{piv}}^2 / c)$ with $c = 2.99792458 \times 10^{18}\,\text{\AA s}^{-1}$; $m_{\text{AB}} = -2.5 \log_{10}(\max(F_\nu, 10^{-35})) - 48.60$. | **Consistent.** Standard Oke & Gunn (1983) AB zero-point (`-48.60` in cgs). |

---

## 2. Complexity, Memory-Boundedness & Storage Reduction Audit

1. **Worker Working-Set Memory**: Per chunk of $N_{\text{chunk}}$ galaxies, `compute_adaptive_chunk_size` in `specsynth/core.py` budgets $(2W + K + B) \times 4\text{ bytes}$ per galaxy (`float32` contraction buffer, intermediate spectra, and photometry), keeping transient worker working-set memory $O(N_{\text{chunk}}(K + W))$ independent of total catalog size $N$.
2. **Client & Scheduler Memory**: Naive Dask task graphs accumulate $O(N/N_{\text{chunk}})$ task metadata on the scheduler/client. `write_many_batched` in `specsynth/core.py` submits and gathers chunk tasks in sliding windows of `batch_chunks = B` blocks, bounding active scheduler/client graph state to $O(B)$ blocks.
3. **Sequential RSS vs. Cluster Memory**: The `261.5–261.8 MB` RSS measurement (`fig4_memory_usage.png`) is a **single-process sequential chunk RSS** measurement (`N_chunk = 20,000`, $W = 1,200$), not a distributed multi-worker RSS trace. This distinction is explicitly stated in the revised manuscript.
4. **Output-Storage Reduction**: Persisting $B$ `float32` photometric bands instead of $W$ `float32` spectral bins yields an exact uncompressed reduction ratio of $1 - B/W$. For $B = 7$ JWST NIRCam bands:
   - $W = 1,200 \implies 99.42\%$ reduction
   - $W = 2,000 \implies 99.65\%$ reduction
   - $W = 4,000 \implies 99.83\%$ reduction
   - $W = 10,000 \implies 99.93\%$ reduction
   The unconditional `> 99.9%` phrasing in `paper/paper.md` is therefore corrected to **99.4%–99.9%** across $W = 1,200\text{--}10,000$.

---

## 3. Related-Work & Comparative Claims Audit

- **`FSPS` & `BC03`**: Foundational stellar evolution and spectral libraries; `specsynth` consumes their pre-computed SSP grids via adapters rather than replacing stellar evolution physics.
- **`Prospector` & `BAGPIPES`**: Bayesian SED inference frameworks designed for per-galaxy MCMC/nested sampling on observed spectra/photometry, whereas `specsynth` targets forward-modeling of large simulated catalogs.
- **`DSPS` & `SPECULATOR`**: `DSPS` provides JAX-based differentiable SPS for gradient-based inference and fast in-memory GPU evaluation; `SPECULATOR` trains neural network emulators for rapid spectral evaluation with an approximation error trade-off. Both serve distinct niches from out-of-core Zarr/Dask streaming.
- **`Synthesizer`**: Comprehensive object-oriented framework for synthetic observables (spectra, emission lines, images, photometry) with rich photoionization models; `specsynth` focuses narrowly on out-of-core Zarr/Dask/CuPy linear continuum + dust + IGM photometric contraction.
- **Audit Conclusion**: Comparisons in the revised manuscript are factual, architectural, and non-dismissive, with no unsupported performance superiority claims over external codes.
