# specsynth: Cloud-Native Distributed Infrastructure for Survey-Scale Astrophysical Spectral Synthesis

**Author**: B. Sankar Ganesh ([ORCID: 0009-0006-1590-1356](https://orcid.org/0009-0006-1590-1356))  
**Affiliation**: Independent Researcher *(Author to confirm preferred formal affiliation prior to submission)*  
**Target Journal**: *Astronomy and Computing* (Elsevier — Software Paper)  
**Software Version**: `v1.0.0` (`https://github.com/SankarGaneshb/specsynth`)

---

## Abstract

Forward-modeling synthetic spectra and broadband photometry for $10^6$ to $10^9$ simulated galaxies is a central computational bottleneck for interpreting wide-field cosmological surveys such as the Vera C. Rubin Observatory's Legacy Survey of Space and Time (LSST), *Euclid*, and the Nancy Grace Roman Space Telescope. We present `specsynth`, an open-source Python framework that reformulates composite stellar population synthesis (SPS) as a memory-bounded, out-of-core matrix-streaming pipeline built on chunked Zarr storage over `fsspec`, Dask distributed task graphs, NumPy/OpenBLAS, and optional CuPy GPU contractions. By decoupling offline Simple Stellar Population (SSP) basis compilation from online chunked synthesis, galaxy star formation histories stream from local filesystems or cloud object stores (`s3://`, `gs://`, `abfs://`), contract against pre-compiled SSP grids, undergo Charlot & Fall two-component dust attenuation, cosmological luminosity-distance scaling, and Madau intergalactic medium (IGM) absorption, and project directly into calibrated photon-counting bandpasses in-flight without persisting multi-terabyte intermediate spectra. Against independent `float64` baselines, `float32` streaming achieves a maximum relative spectral error of $9.87 \times 10^{-7}$ ($2{,}000$ galaxies, $K=60, W=1{,}200$) and photometric agreement within $2.96 \times 10^{-7}\text{ mag}$ across 16 calibrated JWST, HST, and SDSS filters ($500$ galaxies). On standardized $50{,}000$-galaxy workloads, `specsynth` sustains $57{,}978\text{ galaxies s}^{-1}$ on a 12-core workstation CPU and $250{,}758\text{ galaxies s}^{-1}$ on an NVIDIA Tesla T4 GPU ($4.38\times$ speedup over a paired cloud VM CPU baseline at $57{,}265\text{ galaxies s}^{-1}$), while maintaining flat single-process sequential chunk RSS ($237.4\text{ MB}$ across $10^5\text{--}10^6$ galaxies) and reaching $53{,}814\text{ galaxies s}^{-1}$ in a 3-node Kubernetes run backed by shared NFS.

**Keywords**: Stellar population synthesis; Synthetic photometry; Distributed computing; Dask; Zarr; GPU acceleration; Cosmological surveys

---

## 1. Introduction & Statement of Need

Cosmological hydrodynamical simulations such as IllustrisTNG [@pillepich2018simulating] and large semi-analytic mock catalogs routinely contain $10^6$ to $10^9$ simulated galaxies. Translating their star formation histories (SFHs), metallicities, and dust properties into survey-ready broadband photometry for the Vera C. Rubin Observatory's LSST [@ivezic2019lsst], *Euclid* [@mellier2025euclid], and the Nancy Grace Roman Space Telescope [@akeson2019wfirst] exposes three recurring systems bottlenecks:

1. **Intermediate Storage Explosion**: Evaluating high-resolution spectra ($W \approx 2{,}000\text{--}10{,}000$ wavelength bins) for $10^8$ galaxies produces multiple terabytes of intermediate spectral arrays that are frequently discarded immediately after integrating into 5–15 photometric bands.
2. **Memory & Serialization Overhead**: Wrapping stateful single-galaxy Fortran/C integrators inside parallel loops duplicates per-worker model state and often assumes POSIX shared filesystems (NFS/Lustre), whereas monolithic in-memory NumPy arrays exhaust host RAM or GPU VRAM as catalog sizes grow.
3. **Silent Catalog Corruption at Scale**: Manual inspection of individual spectral energy distributions (SEDs) is infeasible across millions of simulated subhalos, allowing unphysical edge cases (zero-metallicity singularities, negative fluxes, or out-of-range spectral breaks) to propagate silently into downstream analyses.

`specsynth` addresses these bottlenecks for survey simulation teams, mock-catalog builders, and extragalactic researchers who need deterministic, memory-bounded, cloud-native forward modeling from standard SSP libraries across laptops, GPUs, and Kubernetes/HPC clusters.

---

## 2. State of the Field & Architectural Rationale

The astrophysical SPS ecosystem spans several mature software paradigms optimized for distinct scientific workflows:

- **Single-Galaxy Precision & SED Inference**: `FSPS` [@conroy2009propagation] and `BC03` [@bruzual2003stellar] provide foundational stellar evolution libraries and spectral integrators, while `Prospector` [@johnson2021prospector] and `BAGPIPES` [@carnall2018bagpipes] wrap them for Bayesian parameter inference on observed galaxies. These tools excel at detailed per-object modeling and MCMC/nested-sampling inference rather than out-of-core forward modeling of $10^7\text{--}10^9$ mock galaxies.
- **Differentiable & Neural Emulators**: `DSPS` [@hearin2023dsps] provides JAX-based differentiable SPS for gradient-driven inference and fast in-memory GPU evaluation, while `SPECULATOR` [@alsing2020speculator] trains neural surrogates for rapid spectral approximation. However, `DSPS` targets in-memory JAX arrays rather than distributed cloud object-store streaming, and neural emulators introduce surrogate approximation errors and require retraining whenever SSP grids, IMFs, or dust laws change.
- **Object-Oriented Synthetic Observable Frameworks**: `Synthesizer` [@lovell2025synthesizer; @roper2026synthesizer] provides a comprehensive, extensible Python framework for generating synthetic spectra, emission lines, images, and photometry from cosmological simulations using rich galaxy/grid abstractions and photoionization models.

**Build vs. Contribute Rationale**: Rather than re-implementing nebular photoionization or Bayesian SED fitting already well served by `Synthesizer`, `Prospector`, and `DSPS`, `specsynth` was built as a focused, lightweight execution engine dedicated to a narrower problem: **strictly memory-bounded, out-of-core Zarr/Dask/CuPy streaming with in-flight filter contraction** and zero shared-filesystem requirements. Because `specsynth` consumes standardized $(K, W)$ SSP matrices via pluggable adapters (BC03, E-MILES [@vazdekis2016uv], FSPS, a dedicated BPASS adapter [@eldridge2017binary], or generic FITS/HDF5/NPZ grids), it complements upstream SSP generators and simulation frameworks by scaling linear continuum, dust, and IGM photometric projection over local or cloud storage.

---

## 3. Software Design & Physical Model

`specsynth` separates offline SSP grid compilation from online chunked synthesis so that transient worker working-set memory remains strictly $O(N_{\text{chunk}}(K + W))$ independent of total catalog size $N$ (Figure 1).

![Figure 1: Streaming worker execution pipeline with in-flight filter projection.](figures/fig1_pipeline.png)

### 3.1 Physical Model & In-Flight Contraction

For each galaxy $g$, composite flux density follows the Charlot & Fall (2000) two-component dust attenuation model [@charlot2000simple]:

$$F_g(\lambda) = D_g(\lambda)\left[\sum_{k \in \text{old}} \mathrm{SFH}[g,k]\,\mathrm{SSP}[k,\lambda] + B_g(\lambda)\sum_{k \in \text{young}} \mathrm{SFH}[g,k]\,\mathrm{SSP}[k,\lambda]\right]$$

where young stellar populations ($< 10^7\text{ yr}$, `YOUNG_AGE_YR = 1.0e7`) experience additional birth-cloud attenuation $B_g(\lambda) = \exp(-\tau_b(\lambda / 5500\,\text{\AA})^{\alpha_b})$ on top of diffuse ISM attenuation $D_g(\lambda) = \exp(-\tau_d(\lambda / 5500\,\text{\AA})^{\alpha_d})$ (defaulting to $\alpha_d = -0.7$, $\alpha_b = -1.3$). Per galaxy chunk, this evaluates as two dense `float32` GEMM calls (`SFH @ SSP`) backed by NumPy/OpenBLAS [@harris2020array] on CPU or CuPy/cuBLAS [@okuta2017cupy] on NVIDIA GPUs.

Cosmological snapshot and per-galaxy lightcone modes shift wavelengths ($\lambda_{\text{obs}} = \lambda_{\text{rest}}(1+z)$), optionally apply `FlatLambdaCDM` luminosity-distance dimming ($F_\lambda = L_{\lambda/(1+z)} / [4\pi D_L^2(1+z)]$, with $D_C(z)$ integrated via 100-node Gauss–Legendre quadrature and $L_\odot = 3.828 \times 10^{33}\text{ erg s}^{-1}$ when `--distance-dimming` is requested), and evaluate Madau (1995) IGM transmission [@madau1995radiative] across four Lyman-series transitions ($\text{Ly}\alpha$–$\text{Ly}\delta$) plus Lyman-continuum absorption ($\tau_{\text{eff}}$ clipped to $50.0$).

When broadband photometry is requested, chunk spectra are contracted in-flight against a pre-built photon-counting filter projection matrix ($\mathbf{Phot} = \mathbf{F}_{\text{chunk}}\mathbf{M}_{\text{filter}}$, where $F_{\text{band}} = \int F_\lambda(\lambda) T(\lambda)\lambda\,\mathrm{d}\lambda / \int T(\lambda)\lambda\,\mathrm{d}\lambda$) using bundled calibrated JWST NIRCam, HST ACS/WFC3, and SDSS curves (or user-supplied ASCII tables) and immediately discarded. Converting $F_\lambda$ to $F_\nu = F_\lambda (\lambda_{\text{piv}}^2 / c)$ yields standard AB magnitudes $m_{\text{AB}} = -2.5\log_{10}(F_\nu) - 48.60$ [@oke1983ab]. Compared to persisting full `float32` spectra ($4W$ bytes/galaxy), storing $B$ `float32` photometric bands ($4B$ bytes/galaxy) reduces uncompressed persistent output volume by $1 - B/W$—corresponding to **99.4%–99.9%** for $B = 7$ NIRCam bands across $W = 1{,}200\text{--}10{,}000$ wavelength bins.

### 3.2 Engineering Trade-offs & Quality Sentry

- **`float32` Streaming GEMM vs. `float64` Precision**: Matrix contractions execute in `float32` to double cache and VRAM bandwidth, while cosmological distance scaling and filter normalization execute in `float64`.
- **Worker, Client & Scheduler Memory Hierarchy**: `compute_adaptive_chunk_size` budgets $(2W + K + B) \times 4\text{ bytes}$ per galaxy so worker working-set memory stays $O(N_{\text{chunk}}(K + W))$. Because naive Dask task graphs [@rocklin2015dask] accumulate $O(N / N_{\text{chunk}})$ task metadata on the scheduler/client, `write_many_batched` (`--batch-chunks`) executes chunk writes in sliding windows of $B_{\text{batch}}$ blocks, bounding active scheduler graph state to $O(B_{\text{batch}})$.
- **Pluggable Adapters & Quality Sentry**: Standardized adapters ingest BC03 `.ised`/ASCII, E-MILES FITS, FSPS, BPASS ASCII/FITS, and generic FITS/HDF5/NPZ grids alongside multi-format catalogs (Parquet, FITS, HDF5, CSV). An integrated four-tier quality sentry (`specsynth.sentry`) validates finite positivity, dust energy conservation, $D_n(4000)$ breaks, UV slopes, and population color spread without halting cluster execution.

---

## 4. Verification, Validation & Benchmarks

To separate empirical measurements from numerical validation and capacity models, all quantitative results are tracked in the package evidence register (`publication/evidence/evidence_register.json`).

### 4.1 Numerical Accuracy & Cross-Code Validation

1. **Spectral Precision (`float32` vs. `float64`)**: Evaluated against an independent serial `float64` reference over $2{,}000$ galaxies ($K = 60$, $W = 1{,}200$; `paper/benchmark_manifest.json`), `specsynth` achieves a maximum relative spectral error of $9.87 \times 10^{-7}$ (mean $8.77 \times 10^{-8}$, median $7.21 \times 10^{-8}$, RMSE $2.24 \times 10^{-11}$).
2. **Cosmology & 16-Band Photometric Cross-Validation**: Using `scripts/cross_validate_sps.py` (`paper/cross_validation_manifest.json`), `specsynth.cosmology.FlatLambdaCDM` agrees with Astropy [@astropy2022] and a 2,000-node FLRW quadrature reference to $\le 8.51 \times 10^{-14}$ relative error in comoving and luminosity distances across $z \in [0.05, 6.0]$ (`planck18` and `concordance`). Across $500$ IllustrisTNG-like galaxies at $z = 2.0$, `specsynth` agrees with an independent `float64` integrator to $\max |\Delta m_{\text{AB}}| = 2.96 \times 10^{-7}\text{ mag}$ across all 16 calibrated JWST, HST, and SDSS filters. Optional live `python-fsps` and `DSPS` comparison hooks are included in the script but were **skipped** in the recorded manifest because those packages were not installed in the test environment.

### 4.2 End-to-End Simulation-to-Telescope Validation: TNG → JWST NIRCam

The TNG-to-JWST validation workflow (`scripts/validate_tng_jwst.py`, `paper/benchmark_manifest_tng_jwst.json`) couples a 2,500-point FSPS library (`chabrier` IMF, `mist` isochrones, $91.2\,\text{\AA}\text{--}10\,\mu\text{m}$) with IllustrisTNG Flat $\Lambda\text{CDM}$ cosmology ($H_0 = 67.74\text{ km s}^{-1}\text{Mpc}^{-1}$, $\Omega_m = 0.3089$) and six SHA-256-verified STScI JWST NIRCam bands (`F090W`–`F444W`). Across a stratified 100-galaxy TNG-100 sample ($z \in [0.22, 3.88]$, $\log_{10}(M_*/M_\odot) \in [9.06, 11.46]$), `specsynth` achieves a maximum relative flux error of $4.77 \times 10^{-8}$ (mean $1.03 \times 10^{-8}$, photometric RMSE $5.59 \times 10^{-23}\text{ erg s}^{-1}\text{cm}^{-2}\text{\AA}^{-1}$) and 100% quality-sentry pass rate (Figure 2). The validation script completes in $1.18\text{ s}$ total elapsed time ($0.112\text{ s}$ synthesis time), sustaining $896.6\text{ galaxies s}^{-1}$ end-to-end ($1{,}510.5\text{ galaxies s}^{-1}$ pure GEMM contraction) on a 14-thread workstation CPU and $446.2\text{ galaxies s}^{-1}$ on a single-core laptop CPU; the companion interactive notebook (`notebooks/tng-jwst/01_tng_jwst_synthetic_photometry.ipynb`) runs in $2.04\text{ s}$.

![Figure 2: End-to-end spectral energy distributions and synthetic JWST NIRCam photometry overlay for representative star-forming (left) and quiescent (right) IllustrisTNG galaxies.](figures/fig2_sed_photometry_overlay.png)

### 4.3 Empirical Hardware Benchmarks & Analytical Projections

Table 1 summarizes the measured single-node and multi-node benchmarks. On a standardized $50{,}000$-galaxy workload ($K = 60$, $W = 1{,}200$, 5 timed runs after 2 warmups), a 12-core Windows workstation CPU (`scipy-openblas`) sustains $57{,}978\text{ galaxies s}^{-1}$ ($0.8624 \pm 0.0577\text{ s}$, $17.12\text{ GFLOPS}$; `paper/benchmark_manifest.json`). On a Kaggle Linux VM with an NVIDIA Tesla T4 GPU (CuPy 14.0.1 / CUDA 13.0), `specsynth` sustains $250{,}758\text{ galaxies s}^{-1}$ ($0.1994 \pm 0.0037\text{ s}$, $74.02\text{ GFLOPS}$) end-to-end including host-to-device transfers—a $4.38\times$ speedup over the paired cloud VM CPU baseline ($57{,}265\text{ galaxies s}^{-1}$, $0.8731 \pm 0.0157\text{ s}$; `paper/benchmark_manifest_gpu_t4.json`).

| Environment | Workload ($N, K, W$) | Mean Runtime (s) | Measured Throughput ($\text{gal s}^{-1}$) | Notes / Provenance |
| :--- | :--- | :---: | :---: | :--- |
| Workstation CPU (12C/14T, `scipy-openblas`) | $50{,}000,\; 60,\; 1{,}200$ | $0.8624 \pm 0.0577$ | $57{,}978$ | 5 runs (`benchmark_manifest.json`) |
| Cloud VM CPU (Linux 2C/4T, `scipy-openblas`) | $50{,}000,\; 60,\; 1{,}200$ | $0.8731 \pm 0.0157$ | $57{,}265$ | 5 runs (`benchmark_manifest_gpu_t4.json`) |
| Cloud GPU (NVIDIA Tesla T4, CuPy 14.0.1) | $50{,}000,\; 60,\; 1{,}200$ | $0.1994 \pm 0.0037$ | $250{,}758$ | $4.38\times$ vs. paired VM CPU (`benchmark_manifest_gpu_t4.json`) |
| OCI OKE 3-Node Kubernetes (Shared NFS) | $100{,}000,\; 120,\; 2{,}000$ | $1.86$ ($n=1$) | $53{,}814$ | Single run, 7 NIRCam bands (`benchmark_manifest_oci_oke_3node.json`) |

In single-process sequential chunking (`publication/regenerate_figures.py --fig3-only`, $N_{\text{chunk}} = 20{,}000$, $W = 1{,}200$), measured process RSS remains flat at $237.4\text{ MB}$ ($237.38\text{ MB}$ across $10^5$ to $10^6$ galaxies; Figure 3; note that this reflects sequential single-process chunk RSS rather than multi-worker Dask cluster memory). On a 3-node Oracle Container Engine for Kubernetes (OKE) cluster backed by in-cluster shared NFS, a single-run ($n=1$) distributed execution of $100{,}000$ galaxies ($K = 120$, $W = 2{,}000$, 7 NIRCam bands) completed in $1.86\text{ s}$ ($53{,}814\text{ galaxies s}^{-1}$, max relative error $8.16 \times 10^{-7}$; `paper/benchmark_manifest_oci_oke_3node.json`). By contrast, running 3 workers on a single host (`paper/benchmark_manifest_cluster_scaling.json`) exhibits OpenBLAS thread contention ($0.77\times$ speedup vs. 1 worker), underscoring the need for multi-node isolation or explicit BLAS thread pinning.

![Figure 3: Measured single-process sequential chunk RSS ($N_{\text{chunk}} = 20{,}000$) compared against theoretical unchunked spectral memory footprint.](figures/fig3_memory_usage.png)

Multi-worker strong/weak scaling up to 64 workers and cloud spot-cost estimates reported in `paper/benchmark_manifest.json` (e.g., $24.0\text{ s}$ / $\$0.02$ for $10^7$ galaxies on 8 workers; $336.9\text{ s}$ / $\$4.20$ for $10^9$ galaxies on 64 workers at 75–85% efficiency) are **analytical projections** anchored to the $57{,}978\text{ galaxies s}^{-1}$ single-node baseline rather than empirical 64-node cluster measurements.

---

## 5. Reproducibility, Data Availability & Impact

`specsynth` (`v1.0.0`) is open-source software released under the repository `https://github.com/SankarGaneshb/specsynth`, accompanied by an automated `pytest` test suite, CI workflows, and reproducible CLI/benchmark scripts. A canonical $100{,}000$-galaxy lightcone benchmark catalog ($z \in [0.05, 3.8]$) with `float64` ground-truth photometry across 16 calibrated JWST, HST, and SDSS bandpasses is publicly archived on Hugging Face under DOI [`10.57967/hf/11635`](https://doi.org/10.57967/hf/11635) [@sankar_ganesh_bala_krishnan_2026].

---

## CRediT Authorship Contribution Statement

**B. Sankar Ganesh**: Conceptualization, Methodology, Software, Validation, Formal analysis, Investigation, Data curation, Writing – original draft, Writing – review & editing, Visualization.

## Declaration of Competing Interest

The author declares no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper *(to be confirmed by the author prior to submission)*.

## Declaration of Generative AI and AI-Assisted Technologies in the Writing Process

Generative AI coding and writing assistants (Google Gemini / Antigravity and Claude-class models) were used during the development of `specsynth` to assist with test scaffolding, documentation drafting, refactoring of adapter/CLI boilerplate, and manuscript editing. All scientific problem framing, astrophysical equations, architectural design decisions, numerical verification tolerances, benchmark execution, and final code and manuscript review were directed and verified by the human author, who takes full responsibility for the software and paper.

## Acknowledgements

The author thanks the developers of the open-source scientific Python and astronomy software ecosystems—specifically Dask, Zarr, NumPy, CuPy, and Astropy—and the creators of public SSP libraries (BC03, FSPS, E-MILES, BPASS) whose open models enable reproducible extragalactic forward modeling.

## References
