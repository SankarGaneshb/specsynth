# Reproducibility & Provenance Specification

This document records the exact software version, commits, dependencies, commands, input data provenance, and figure provenance required for an independent reviewer to reproduce **SpecSynth** results.

---

## 1. Software & Repository Identifiers

- **Repository**: `https://github.com/SankarGaneshb/specsynth`
- **Manuscript Reference**: `ASCOM-D-26-00598` (*Astronomy and Computing*, submitted `2026-12-04`)
- **Package Version**: `1.0.0` (Git tag `v1.0.0` at commit `defc49bb6ea5d342c03058cb16944c3ada035aad`)
- **Submission Branch Base Commit (`main`)**: `b124c5d917977613f398acc3f81bdf22affe3a81`
- **Archival Code DOI**: *None minted; software is referenced via the GitHub repository and `v1.0.0` release tag (`defc49bb6ea5d342c03058cb16944c3ada035aad`), as confirmed by the author on 2026-12-04.*
- **Archival Reference Dataset DOI**: `10.57967/hf/11635` (Hugging Face `Sreeganesh/specsynth-benchmark-100k`, Revision `1ae60aa`).

---

## 2. Core Dependencies (`requirements.txt` & Verified `.venv`)

Minimum requirements in [`requirements.txt`](../../requirements.txt):
- Python `>= 3.10`
- `numpy>=2.0`, `dask[distributed]>=2024.12`, `zarr>=2.16`, `fsspec>=2024.6`, `psutil>=5.9`, `astropy>=5.0`, `h5py>=3.8`, `pytest>=7.0`
- Optional object-store drivers: `s3fs`, `gcsfs`, `adlfs`
- Optional GPU backend: `cupy` (CUDA 12/13)

Recorded manifest environments:
- **Workstation CPU (`paper/benchmark_manifest.json`)**: Windows 11, Python `3.13.1`, NumPy `2.5.4` (`scipy-openblas`), Dask `2026.8.0`, Zarr `3.4.2`, `fsspec` `2026.9.0`, Astropy `8.0.2`.
- **Kaggle Tesla T4 GPU (`paper/benchmark_manifest_gpu_t4.json`)**: Linux `6.18.55+` x86_64, Python `3.13.16`, NumPy `2.1.3`, Dask `2026.1.1`, Zarr `3.4.2`, CuPy `14.0.1`, CUDA `13.0`.
- **OCI OKE 3-Node Cluster (`paper/benchmark_manifest_oci_oke_3node.json`)**: Oracle Linux `8.10`, container image `docker.io/bsankarganesh/specsynth:latest` (`sha256:fb6d2bbd33218ce590db96e2228966f03359f676c71027eda80412dcb617c39d`), Python `3.12.7`, NumPy `2.1.2`, Dask `2024.12.0`, Zarr `2.18.2`.

---

## 3. Reproduction Commands

### Automated Test Suite
```bash
pytest -v
```

### End-to-End CLI Smoke Test
```bash
python specsynth.py --base /tmp/run1 --workers 2 --memory-limit 1GB make-ssp --adapter toy --n-age 40 --n-met 4 --n-wave 2000
python specsynth.py --base /tmp/run1 --workers 2 --memory-limit 1GB make-sfh --n-gal 50000 --chunk 10000
python specsynth.py --base /tmp/run1 --workers 2 --memory-limit 1GB synth --filters jwst_nircam --redshift 2.5 --igm
python specsynth.py --base /tmp/run1 verify
```

### Benchmark & Validation Scripts
- **Single-node CPU benchmark**: `python specsynth.py benchmark --n-gal 50000 --n-runs 5 --n-warmup 2`
- **Kaggle Tesla T4 GPU benchmark**: `python scripts/run_kaggle_gpu.py --username <kaggle_user> --n-gal 50000 --n-runs 5`
- **Cross-code validation**: `python scripts/cross_validate_sps.py --n-gal 500 --output paper/cross_validation_manifest.json`
- **TNG-to-JWST validation**: `python scripts/validate_tng_jwst.py`
- **OCI OKE 3-node cluster benchmark**: `bash scripts/run_oci_benchmark.sh`
- **Figure generation (including sequential RSS sweep)**: `python scripts/generate_paper_figures.py`

---

## 4. Input Data & Filter Provenance

- **TNG-100 Demonstration Catalog**: `data/examples/tng_sample/sample_catalog.parquet` (100 stratified IllustrisTNG-100 galaxies, $z \in [0.22, 3.88]$, $\log_{10}(M_*/M_\odot) \in [9.06, 11.46]$).
- **Calibrated Filter Curves (`specsynth/data/filters/*.csv`)**: 16 photon-counting throughput curves (7 JWST NIRCam, 4 HST ACS/WFC3, 5 SDSS DR12) from STScI / SVO Filter Profile Service, SHA-256 verified against `paper/filter_manifest.json` and `specsynth.filters.FILTER_REGISTRY`.

---

## 5. Figure Provenance (`publication/manuscript/figures/`)

To keep `publication/manuscript/` self-contained without modifying `paper/`, referenced figures are copied from `paper/figures/`:

| Submission Figure | Source File | Generating Script / Provenance |
| :--- | :--- | :--- |
| `fig1_pipeline.png` | `paper/figures/fig1_pipeline.png` | `scripts/generate_paper_figures.py` (`make_fig1_pipeline`) |
| `fig2_sed_photometry_overlay.png` | `publication/regenerate_figures.py` | Regenerated from `data/examples/tng_sample/sample_catalog.parquet` + FSPS grid with auto-scaled $L_\lambda$ limits (`[y_min, y_max]`) so SED and NIRCam photometry markers are unclipped |
| `fig3_memory_usage.png` | `publication/regenerate_figures.py` | Regenerated using `make_fig4_memory_usage` logic with Figure 3 title and explicit `"Measured Single-Process Chunk RSS (MB)"` legend |
