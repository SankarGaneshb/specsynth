# Benchmark Evidence Audit

This document audits all performance, memory, and scaling claims for **SpecSynth**, separating **E1 (Measured)** empirical runs from **E3 (Analytical / Projected)** capacity models.

---

## 1. Single-Node CPU Baseline (`CLM-01`, E1 Measured)

- **Source Manifest**: [`paper/benchmark_manifest.json`](../../paper/benchmark_manifest.json)
- **Timestamp**: `2026-11-11T16:06:09Z`
- **Git Commit**: `a718e9e48d543a1fd8b6366e4884a19d33036655`
- **Hardware & Environment**: Windows 11 (`AMD64`), Intel 12 physical / 14 logical cores, 15.49 GB RAM, Python 3.13.1, NumPy 2.5.4 (`scipy-openblas`), Dask 2026.8.0, Zarr 3.4.2, `fsspec` 2026.9.0, Astropy 8.0.2.
- **Workload**: $N = 50{,}000$ galaxies, $K = 60$ SSP templates, $W = 1{,}200$ wavelengths, 5 timed runs after 2 warmups (`14.76 GFLOPs` total).
- **Measured Result**:
  - Mean elapsed time: `0.8624 ± 0.0577 s`
  - Throughput: `57,978.1 galaxies/s`
  - Compute rate: `17.12 GFLOPS`

---

## 2. NVIDIA Tesla T4 GPU vs. Paired Cloud VM CPU (`CLM-02`, E1 Measured)

- **Source Manifest**: [`paper/benchmark_manifest_gpu_t4.json`](../../paper/benchmark_manifest_gpu_t4.json)
- **Timestamp**: `2026-11-25T17:26:19Z`
- **Git Commit**: `98fb2f6da7562e8836615f9612cf74c2fed5dd57` (`git_dirty: false`)
- **Hardware & Environment**: Linux `6.18.55+` (`x86_64`), 2 physical / 4 logical CPU cores, 31.35 GB RAM, NVIDIA Tesla T4 (14.56 GB VRAM), CuPy 14.0.1, CUDA 13.0, Python 3.13.16, NumPy 2.1.3, Dask 2026.1.1, Zarr 3.4.2.
- **Workload**: $N = 50{,}000$ galaxies, $K = 60$, $W = 1{,}200$, 5 timed runs after 2 warmups.
- **Measured Results**:
  - **Paired Cloud VM CPU (`cpu_blas`)**: `0.8731 ± 0.0157 s`, **`57,265.2 galaxies/s`**, `16.90 GFLOPS`.
  - **Cloud GPU (`gpu_cupy`)**: `0.1994 ± 0.0037 s`, **`250,758.4 galaxies/s`**, `74.02 GFLOPS`, **`4.38×` speedup** vs. paired CPU baseline.
- **Audit Correction**: `paper/paper.md` (line 78) and `docs/guides/validation-and-benchmarks.md` previously reported `258,812 gal/s` (`4.51×` vs. `57,344 gal/s`) from an earlier run prior to commit `5d5ebe9`. The revised manuscript uses the committed manifest values (`250,758 gal/s`, `4.38×` vs. `57,265 gal/s`).

---

## 3. Single-Process Sequential Chunk RSS (`CLM-03`, E1 Measured — Script-Backed)

- **Source**: [`publication/regenerate_figures.py`](../../publication/regenerate_figures.py) (`--fig3-only`), producing `publication/manuscript/figures/fig3_memory_usage.png` (and earlier `scripts/generate_paper_figures.py` producing `paper/figures/fig4_memory_usage.png`).
- **Workload & Scope**: Sequential single-process loop in `N_chunk = 20,000` chunks across $100{,}000$, $250{,}000$, $500{,}000$, and $1{,}000{,}000$ galaxies ($K = 60$, $W = 1{,}200$) with `psutil.Process().memory_info().rss` sampled while chunk arrays (`spec`, `sfh`, `p`, `phot`) are live in memory.
- **Reported Values**: `237.38 MB` (`237.4 MB`) flat peak RSS across $10^5$–$10^6$ galaxies in the isolated `2026-12-04` run (consistent with the `261.5–261.8 MB` flat RSS observed in the earlier `scripts/generate_paper_figures.py` run).
- **Audit Qualification & Provenance Gap**:
  1. This measures **single-process sequential chunk RSS**, not Dask distributed worker, scheduler, or client graph memory.
  2. No standalone JSON manifest is archived in `paper/` for this RSS sweep (only the generating script and PNG figure). This is recorded in [`../review/issues_register.md`](../review/issues_register.md).

---

## 4. Multi-Node Kubernetes Benchmark (`CLM-04`, E1 Measured)

- **Source Manifest**: [`paper/benchmark_manifest_oci_oke_3node.json`](../../paper/benchmark_manifest_oci_oke_3node.json)
- **Timestamp**: `2026-11-15T01:26:51+05:30`
- **Git Commit & Image**: `a718e9e48d543a1fd8b6366e4884a19d33036655`, `docker.io/bsankarganesh/specsynth:latest` (`sha256:fb6d2bbd33218ce590db96e2228966f03359f676c71027eda80412dcb617c39d`).
- **Cluster & Storage Configuration**: 3-node Oracle Container Engine for Kubernetes (OKE) cluster (`VM.Standard.E3.Flex`, Oracle Linux 8.10, `cri-o 1.36.3`, `dask-kubernetes-operator 2026.3.0`) with **in-cluster shared NFS over VCN** (`10.96.140.121:2049`). Note that although `specsynth` supports `s3://`, `gs://`, and `abfs://` via `fsspec`, this specific 3-node benchmark used shared NFS rather than cloud object storage.
- **Workload**: $N = 100{,}000$ galaxies, `chunk_size = 20,000` (5 row blocks), $K = 120$ (`30 ages × 4 metallicities`), $W = 2{,}000$, $z = 2.0$, Madau IGM, 7 JWST NIRCam bands.
- **Measured Result**: `1.86 s` (single run `n = 1`), **`53,814 galaxies/s`**, `51.7 GFLOPS`, 3 active workers across 3 distinct physical VMs.
- **Contrast with Local Single-Host Multi-Worker Scaling**: [`paper/benchmark_manifest_cluster_scaling.json`](../../paper/benchmark_manifest_cluster_scaling.json) (60,000 galaxies on one 12-core Windows host) shows 1 worker at `4,531.0 gal/s`, 2 workers at `6,644.2 gal/s` (`1.47×`), and 3 workers dropping to `3,470.1 gal/s` (`0.77×`, `0.26` efficiency) due to single-host OpenBLAS thread contention—demonstrating why distributed scaling requires multi-node isolation or explicit BLAS thread pinning (`OMP_NUM_THREADS=1`).

---

## 5. Analytical Cluster Scaling & Cloud Economics (`CLM-10`, E3 Analytical / Projected)

- **Source Manifest**: [`paper/benchmark_manifest.json`](../../paper/benchmark_manifest.json) (`category_3_distributed_scaling`, `projected_cluster_scaling`, `category_4_cloud_economics`).
- **Explicit Classification**: **E3 (Analytical / Projected)**, anchored to the `57,978 gal/s` single-node baseline using an analytical 85%-efficiency scaling model and GCP Spot VM pricing (`$0.088/hr` per 8 vCPU):
  - Strong scaling (10M galaxies, 1–64 workers): `172.5 s` (1 worker) $\rightarrow$ `3.6 s` (64 workers, `0.75` efficiency).
  - Weak scaling (500k galaxies/worker): `8.6 s` expected runtime within 5–10% network overhead.
  - Cloud economics: `24.0 s` / `$0.02` (10M), `63.4 s` / `$0.25` (100M), `336.9 s` / `$4.20` (1B).
- **Disposition**: Never presented as measured multi-node cluster results; explicitly labeled as analytical capacity projections.
