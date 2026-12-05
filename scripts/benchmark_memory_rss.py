"""
Reproducible Memory RSS Benchmark Runner for Specsynth.
Measures peak RSS across:
1. Streaming chunked synthesis (100k vs 500k vs 1M galaxies in 20,000-galaxy chunks).
2. Supported streaming catalog ingestion formats (Parquet, HDF5, CSV) at increasing catalog sizes.

Outputs: paper/benchmark_manifest_memory.json
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
import psutil
import zarr

sys.path.insert(0, str(Path(__file__).parents[1]))

from specsynth.adapters.toy import build_toy_ssp
from specsynth.catalog import import_catalog
from specsynth.core import attenuation_curve, synth_block


def _git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
        ).strip()
    except Exception:
        return "unknown"


def _rss_mb() -> float:
    return psutil.Process(os.getpid()).memory_info().rss / (1024.0 ** 2)


def measure_streaming_synthesis_rss(
    n_gal_list: tuple[int, ...] = (100_000, 500_000, 1_000_000),
    chunk_size: int = 20_000,
) -> list[dict[str, Any]]:
    """Measure peak RSS during sequential chunked synthesis at increasing catalog sizes."""
    _, _, wave, ssp = build_toy_ssp(n_age=25, n_met=1, n_wave=1200)
    kd = attenuation_curve(wave, -0.7).astype(np.float32)
    kb = attenuation_curve(wave, -1.3).astype(np.float32)
    rng = np.random.default_rng(42)

    results: list[dict[str, Any]] = []
    for n_gal in n_gal_list:
        t0 = time.perf_counter()
        rss_start = _rss_mb()
        peak_rss = rss_start
        n_chunks = (n_gal + chunk_size - 1) // chunk_size

        for c in range(n_chunks):
            cur = min(chunk_size, n_gal - c * chunk_size)
            sfh = rng.uniform(0.0, 1.0, (cur, 25)).astype(np.float32)
            td = rng.uniform(0.1, 1.0, cur).astype(np.float32)
            tb = rng.uniform(0.1, 1.5, cur).astype(np.float32)
            out = synth_block(sfh, td, tb, ssp, kd, kb, n_young_k=5)
            del sfh, td, tb, out
            peak_rss = max(peak_rss, _rss_mb())

        dt = time.perf_counter() - t0
        results.append({
            "n_galaxies": n_gal,
            "chunk_size": chunk_size,
            "rss_start_mb": round(rss_start, 2),
            "peak_rss_mb": round(peak_rss, 2),
            "rss_delta_mb": round(peak_rss - rss_start, 2),
            "elapsed_seconds": round(dt, 3),
        })
    return results


def _write_synthetic_catalog(path: Path, fmt: str, n_gal: int) -> None:
    rng = np.random.default_rng(123)
    cols = {
        "log_mstar": rng.uniform(9.0, 11.5, n_gal).astype(np.float32),
        "t_onset": rng.uniform(1.0, 12.0, n_gal).astype(np.float32),
        "tau": rng.uniform(0.2, 3.0, n_gal).astype(np.float32),
        "metallicity": np.full(n_gal, 0.019, dtype=np.float32),
        "tau_diffuse": rng.uniform(0.05, 0.8, n_gal).astype(np.float32),
        "tau_birth": rng.uniform(0.1, 1.2, n_gal).astype(np.float32),
        "redshift": rng.uniform(0.1, 4.0, n_gal).astype(np.float32),
    }
    if fmt == "parquet":
        import pyarrow as pa
        import pyarrow.parquet as pq
        pq.write_table(pa.table(cols), str(path))
    elif fmt == "hdf5":
        import h5py
        with h5py.File(path, "w") as f:
            for k, v in cols.items():
                f.create_dataset(k, data=v)
    elif fmt == "csv":
        import csv
        keys = list(cols.keys())
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(keys)
            for i in range(n_gal):
                writer.writerow([float(cols[k][i]) for k in keys])
    else:
        raise ValueError(f"Unsupported format: {fmt}")


def measure_streaming_catalog_rss(
    sizes: tuple[int, ...] = (5_000, 25_000),
    chunk_size: int = 2_500,
) -> dict[str, list[dict[str, Any]]]:
    """Measure peak RSS for chunked streaming ingestion across Parquet, HDF5, and CSV."""
    tmp_dir = Path(tempfile.mkdtemp(prefix="specsynth_mem_bench_"))
    try:
        ages, mets, wave, ssp = build_toy_ssp(n_age=20, n_met=1, n_wave=200)
        ssp_store = str(tmp_dir / "ssp.zarr")
        g_ssp = zarr.open_group(ssp_store, mode="w")
        g_ssp["ages"] = ages
        g_ssp["mets"] = mets
        g_ssp["wave"] = wave
        g_ssp["ssp"] = ssp

        ext_map = {"parquet": ".parquet", "hdf5": ".h5", "csv": ".csv"}
        out_by_fmt: dict[str, list[dict[str, Any]]] = {}

        for fmt, ext in ext_map.items():
            fmt_results: list[dict[str, Any]] = []
            for n_gal in sizes:
                cat_path = tmp_dir / f"cat_{n_gal}{ext}"
                gal_store = str(tmp_dir / f"gal_{fmt}_{n_gal}.zarr")
                _write_synthetic_catalog(cat_path, fmt, n_gal)

                rss_before = _rss_mb()
                t0 = time.perf_counter()
                import_catalog(
                    catalog_path=cat_path,
                    output_zarr=gal_store,
                    ssp_store=ssp_store,
                    chunk_size=chunk_size,
                    streaming=True,
                )
                dt = time.perf_counter() - t0
                rss_after = _rss_mb()
                fmt_results.append({
                    "n_galaxies": n_gal,
                    "chunk_size": chunk_size,
                    "rss_before_mb": round(rss_before, 2),
                    "rss_after_mb": round(rss_after, 2),
                    "rss_delta_mb": round(rss_after - rss_before, 2),
                    "elapsed_seconds": round(dt, 3),
                })
            out_by_fmt[fmt] = fmt_results
        return out_by_fmt
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_memory_benchmark(
    manifest_output: str = "paper/benchmark_manifest_memory.json",
) -> dict[str, Any]:
    synth_rss = measure_streaming_synthesis_rss()
    catalog_rss = measure_streaming_catalog_rss()

    manifest = {
        "milestone": "Reproducible Memory & Streaming RSS Benchmark v1.0",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_commit": _git_commit(),
        "hardware": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "cpu_count_logical": psutil.cpu_count(logical=True),
            "total_ram_gb": round(psutil.virtual_memory().total / (1024 ** 3), 2),
        },
        "streaming_synthesis_rss": synth_rss,
        "streaming_catalog_ingestion_rss": catalog_rss,
    }

    out_p = Path(manifest_output)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with open(out_p, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return manifest


if __name__ == "__main__":
    res = run_memory_benchmark()
    print(json.dumps(res, indent=2))
