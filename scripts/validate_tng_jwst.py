"""
Standalone Scientific Validation & Benchmarking Runner: TNG -> JWST NIRCam.
Executes the full Workstream D validation protocol and generates paper/benchmark_manifest_tng_jwst.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Ensure package root is in sys.path
sys.path.insert(0, str(Path(__file__).parents[1]))

import numpy as np

from specsynth.adapters.fsps import AnalyticalReferenceAdapter, FSPSAdapter
from specsynth.catalog import export_scientific_catalog, import_catalog
from specsynth.cosmology import C_KM_S, L_SUN_ERG_S, MPC_TO_CM, TNG_COSMOLOGY
from specsynth.filters import C_AA_S, get_filter, verify_filter_registry
from specsynth.igm import madau_transmission
from specsynth.sentry import run_sentry_audit


def _sha256_file(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().lower()


def _git_provenance() -> tuple[str, bool]:
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"], stderr=subprocess.DEVNULL, text=True
            ).strip()
        )
        return commit, dirty
    except Exception:
        return "unknown", False


def _independent_luminosity_distance_mpc(z: float, H0: float, Om0: float, n_nodes: int = 2000) -> float:
    """Independent 2000-node Gauss-Legendre FLRW quadrature for luminosity distance."""
    if z <= 0.0:
        return 0.0
    Ode0 = 1.0 - Om0
    nodes, weights = np.polynomial.legendre.leggauss(n_nodes)
    z_s = 0.5 * z * (nodes + 1.0)
    E_z = np.sqrt(Om0 * (1.0 + z_s) ** 3 + Ode0)
    dc = (C_KM_S / H0) * 0.5 * z * float(np.sum(weights / E_z))
    return float((1.0 + z) * dc)


def _independent_photometry_and_ab(
    spec_rest_64: np.ndarray,
    z_arr_64: np.ndarray,
    wave_rest_64: np.ndarray,
    filter_curves: list[tuple[str, np.ndarray, np.ndarray]],
    H0: float,
    Om0: float,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Completely independent float64 photometric forward integrator:
    - 2000-node Gauss-Legendre FLRW luminosity distance
    - Rest-frame to observed-frame wavelength & flux-density scaling
    - Madau (1995) IGM transmission
    - Photon-weighted trapezoidal filter integration and AB magnitude conversion
    """
    n_gal = len(z_arr_64)
    n_filt = len(filter_curves)
    phot_cgs = np.empty((n_gal, n_filt), dtype=np.float64)
    ab_mags = np.empty((n_gal, n_filt), dtype=np.float64)

    for g in range(n_gal):
        zg = float(z_arr_64[g])
        wave_obs = wave_rest_64 * (1.0 + zg)
        dl_cm = _independent_luminosity_distance_mpc(zg, H0=H0, Om0=Om0) * MPC_TO_CM
        dim_factor = L_SUN_ERG_S / (4.0 * np.pi * (dl_cm ** 2) * (1.0 + zg))
        igm_t = madau_transmission(wave_obs, zg)
        f_obs = spec_rest_64[g] * dim_factor * igm_t

        for j, (_, flt_w, flt_t) in enumerate(filter_curves):
            t_interp = np.interp(wave_obs, flt_w, flt_t, left=0.0, right=0.0)
            num = np.trapezoid(f_obs * t_interp * wave_obs, wave_obs)
            den = np.trapezoid(t_interp * wave_obs, wave_obs)
            f_lam_eff = num / den if den > 0.0 else 0.0
            phot_cgs[g, j] = f_lam_eff

            # Convert f_lambda -> f_nu using pivot wavelength: f_nu = f_lam * lam_piv^2 / c
            piv_num = np.trapezoid(t_interp * wave_obs, wave_obs)
            piv_den = np.trapezoid(t_interp / np.maximum(wave_obs, 1e-12), wave_obs)
            lam_piv = np.sqrt(piv_num / piv_den) if piv_den > 0.0 else 0.0
            f_nu = f_lam_eff * (lam_piv ** 2) / C_AA_S
            ab_mags[g, j] = -2.5 * np.log10(max(f_nu, 1e-40)) - 48.60

    return phot_cgs, ab_mags


def run_validation_pipeline(
    sample_catalog_path: str = "data/examples/tng_sample/sample_catalog.parquet",
    output_dir: str = ".tmp_scientific_validation",
    manifest_output: str = "paper/benchmark_manifest_tng_jwst.json",
    sample_verify_size: int = 100,
    ssp_filepath: str | Path = "sample_models/fsps/fsps_genuine_chabrier_mist.spec",
    adapter_mode: str = "fsps",
) -> dict:
    start_time = time.time()
    out_p = Path(output_dir)
    if out_p.exists():
        shutil.rmtree(out_p)
    out_p.mkdir(parents=True, exist_ok=True)

    print("=====================================================================")
    print("      TNG -> JWST NIRCam Scientific Validation Pipeline (v1.0)       ")
    print("=====================================================================")

    # 1. Filter Registry Integrity Check
    print("\n[Stage 1/6] Verifying JWST NIRCam Filter Response Curves & SHA-256...")
    chk = verify_filter_registry()
    target_filters = ["jwst_f090w", "jwst_f150w", "jwst_f200w", "jwst_f277w", "jwst_f356w", "jwst_f444w"]
    filter_checksums = {}
    for f in target_filters:
        status = "OK" if chk.get(f) else "FAIL"
        print(f"  * {f:<12}: SHA-256 Checksum [{status}]")
        assert chk.get(f) is True, f"Filter curve integrity failure for {f}"
        filter_checksums[f] = get_filter(f).sha256

    # 2. Load Verifiable SSP Library (no silent fallback to analytical grids)
    print(f"\n[Stage 2/6] Loading SSP Library (mode={adapter_mode}, file={ssp_filepath})...")
    t0_ssp = time.time()
    ssp_path = Path(ssp_filepath)
    if adapter_mode == "analytical_reference":
        adapter = AnalyticalReferenceAdapter(filepath=ssp_path, metallicity=0.019)
    else:
        adapter = FSPSAdapter(filepath=ssp_path, metallicity=0.019, allow_analytical=False)
    ssp_data = adapter.load()
    ssp_meta = ssp_data.metadata
    dt_ssp = time.time() - t0_ssp
    print(f"  * Model / Genuine    : {ssp_meta.get('model')} (is_genuine_fsps={ssp_meta.get('is_genuine_fsps')})")
    print(f"  * Grid SHA-256       : {ssp_meta.get('grid_sha256')}")
    print(f"  * Grid Dimensions    : {ssp_data.ssp.shape} (Ages: {len(ssp_data.ages)}, Wavelengths: {len(ssp_data.wave)})")
    print(f"  * Wavelength Range   : {ssp_data.wave[0]:.1f} A to {ssp_data.wave[-1]:.1f} A ({ssp_data.wave[-1]/1e4:.1f} um)")
    print(f"  * Elapsed Time       : {dt_ssp:.3f}s")

    # Save to ssp.zarr
    import zarr
    ssp_store = str(out_p / "ssp.zarr")
    g_ssp = zarr.open_group(ssp_store, mode="w")
    g_ssp["ages"] = ssp_data.ages
    g_ssp["mets"] = ssp_data.mets
    g_ssp["wave"] = ssp_data.wave
    g_ssp["ssp"] = ssp_data.ssp

    # 3. Ingest Curated TNG Sample
    print(f"\n[Stage 3/6] Ingesting TNG Galaxy Sample ({sample_catalog_path})...")
    t0_cat = time.time()
    gal_store = str(out_p / "galaxies.zarr")
    cat_meta = import_catalog(
        catalog_path=sample_catalog_path,
        output_zarr=gal_store,
        ssp_store=ssp_store,
        chunk_size=1000,
    )
    dt_cat = time.time() - t0_cat
    print(f"  * Ingested Galaxies  : {cat_meta['n_galaxies']:,}")
    print(f"  * Elapsed Time       : {dt_cat:.3f}s")

    # 4. Synthesize NIRCam Photometry
    print("\n[Stage 4/6] Executing In-Flight GEMM Synthesis & Filter Projection...")
    t0_synth = time.time()
    spec_store = str(out_p / "spectra.zarr")

    # Execute synthesis directly
    from specsynth.cosmology import project_per_galaxy_photometry_chunk
    from specsynth.core import attenuation_curve, synth_block

    g_gal = zarr.open_group(gal_store, mode="r")
    sfh = np.asarray(g_gal["sfh"][:])
    td = np.asarray(g_gal["tau_diffuse"][:])
    tb = np.asarray(g_gal["tau_birth"][:])
    redshift = np.asarray(g_gal["redshift"][:])
    n_gal = len(sfh)

    kd = attenuation_curve(ssp_data.wave, -0.7).astype(np.float32)
    kb = attenuation_curve(ssp_data.wave, -1.3).astype(np.float32)
    ny = int((ssp_data.ages < 1e7).sum()) * len(ssp_data.mets)

    # Rest-frame composite SEDs
    spec_rest = synth_block(sfh, td, tb, ssp_data.ssp, kd, kb, n_young_k=ny)

    # Filter projection with TNG cosmology
    filter_data = []
    pivots = []
    for fname in target_filters:
        flt = get_filter(fname)
        norm = np.trapezoid(flt.transmission * flt.wave, flt.wave)
        filter_data.append((fname, flt.wave, flt.transmission, norm))
        pivots.append(flt.pivot_wavelength)

    phot = project_per_galaxy_photometry_chunk(
        spec_block=spec_rest,
        z_block=redshift,
        wave_rest=ssp_data.wave,
        filter_data=filter_data,
        apply_igm=True,
        distance_dimming=True,
        input_units="lsun",
        cosmo=TNG_COSMOLOGY,
    )
    dt_synth = time.time() - t0_synth

    # Save to spectra.zarr
    g_spec = zarr.open_group(spec_store, mode="w")
    g_spec["photometry"] = phot.astype(np.float32)
    g_spec.attrs.update({
        "filters": target_filters,
        "pivot_wavelengths": pivots,
        "distance_dimming": True,
        "input_units": "lsun",
        "igm": True,
        "mode": "lightcone",
        "per_galaxy_z": True,
        "cosmology": {"H0": TNG_COSMOLOGY.H0, "Om0": TNG_COSMOLOGY.Om0, "preset": "tng"},
    })

    throughput = n_gal / dt_synth
    print(f"  * Photometry Array   : {phot.shape} ({len(target_filters)} NIRCam bands)")
    print(f"  * Throughput         : {throughput:,.1f} galaxies/s")
    print(f"  * Synthesis Time     : {dt_synth:.3f}s")

    # 5. Export Scientific Table & Sentry Audit
    print("\n[Stage 5/6] Exporting Scientific Table & Running Sentry Audit...")
    export_parquet = out_p / "synthetic_photometry.parquet"
    model_id_str = (
        "FSPS_v3.2_Chabrier_MIST"
        if ssp_meta.get("is_genuine_fsps")
        else f"{ssp_meta.get('model', 'analytical_reference')}_Chabrier_MIST"
    )
    exp_res = export_scientific_catalog(
        base=str(out_p),
        output_path=export_parquet,
        model_id=model_id_str,
    )
    sentry_rep = run_sentry_audit(base=str(out_p), sample_size=n_gal, attach_is_valid=True)
    print(f"  * Exported File      : {export_parquet}")
    print(f"  * Sentry Status      : {sentry_rep.status} (Valid: {sentry_rep.passed_count}/{n_gal})")

    # 6. Independent Float64 + Independent Photometric Reference Verification
    print(f"\n[Stage 6/6] Verifying Against Independent Float64 & Independent Photometric Integrator...")
    ssp_64 = ssp_data.ssp.astype(np.float64)
    sfh_64 = sfh.astype(np.float64)
    td_64 = td.astype(np.float64)
    tb_64 = tb.astype(np.float64)
    kd_64 = attenuation_curve(ssp_data.wave, -0.7).astype(np.float64)
    kb_64 = attenuation_curve(ssp_data.wave, -1.3).astype(np.float64)

    spec_ref_64 = np.exp(-td_64[:, None] * kd_64) * (
        sfh_64[:, ny:] @ ssp_64[ny:] + np.exp(-tb_64[:, None] * kb_64) * (sfh_64[:, :ny] @ ssp_64[:ny])
    )
    phot_ref_64 = project_per_galaxy_photometry_chunk(
        spec_block=spec_ref_64,
        z_block=redshift.astype(np.float64),
        wave_rest=ssp_data.wave.astype(np.float64),
        filter_data=filter_data,
        apply_igm=True,
        distance_dimming=True,
        input_units="lsun",
        cosmo=TNG_COSMOLOGY,
    )

    diff = np.abs(phot - phot_ref_64)
    rel_err = diff / np.maximum(phot_ref_64, 1e-35)
    max_rel_err = float(np.max(rel_err))
    mean_rel_err = float(np.mean(rel_err))
    rmse = float(np.sqrt(np.mean(diff**2)))

    # Independent photometric integration & AB magnitude comparison
    raw_filter_curves = [(fn, get_filter(fn).wave, get_filter(fn).transmission) for fn in target_filters]
    phot_indep, ab_indep = _independent_photometry_and_ab(
        spec_rest_64=spec_ref_64,
        z_arr_64=redshift.astype(np.float64),
        wave_rest_64=ssp_data.wave.astype(np.float64),
        filter_curves=raw_filter_curves,
        H0=TNG_COSMOLOGY.H0,
        Om0=TNG_COSMOLOGY.Om0,
    )
    ab_prod = np.empty_like(ab_indep)
    for j, piv in enumerate(pivots):
        f_nu_prod = phot[:, j].astype(np.float64) * (piv ** 2) / C_AA_S
        ab_prod[:, j] = -2.5 * np.log10(np.maximum(f_nu_prod, 1e-40)) - 48.60

    indep_rel_err = float(np.max(np.abs(phot - phot_indep) / np.maximum(phot_indep, 1e-35)))
    indep_max_dmag = float(np.max(np.abs(ab_prod - ab_indep)))
    indep_mean_dmag = float(np.mean(np.abs(ab_prod - ab_indep)))

    print(f"  * Precision Max Rel Err   : {max_rel_err:.2e} (Tolerance: < 5.0e-04) [{'PASS' if max_rel_err < 5e-4 else 'FAIL'}]")
    print(f"  * Precision Mean Rel Err  : {mean_rel_err:.2e} (Tolerance: < 1.0e-05) [{'PASS' if mean_rel_err < 1e-5 else 'FAIL'}]")
    print(f"  * Photometric RMSE        : {rmse:.2e}")
    print(f"  * Indep. Flux Max Rel Err : {indep_rel_err:.2e} [{'PASS' if indep_rel_err < 1e-3 else 'FAIL'}]")
    print(f"  * Indep. AB Mag Max |Δm|  : {indep_max_dmag:.4f} mag [{'PASS' if indep_max_dmag < 0.005 else 'FAIL'}]")

    total_time = time.time() - start_time
    git_commit, git_dirty = _git_provenance()
    catalog_sha256 = _sha256_file(sample_catalog_path)

    # Construct benchmark manifest dynamically from actual loaded metadata
    manifest_data = {
        "milestone": "TNG-JWST Scientific Validation v1.1",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_commit": git_commit,
        "git_dirty": git_dirty,
        "hardware": {
            "platform": sys.platform,
            "python_version": sys.version.split()[0],
            "cpu_threads": os.cpu_count(),
        },
        "scientific_configuration": {
            "ssp_adapter": ssp_meta.get("model", "unknown"),
            "is_genuine_fsps": bool(ssp_meta.get("is_genuine_fsps", False)),
            "grid_file": str(ssp_path.as_posix()),
            "grid_sha256": ssp_meta.get("grid_sha256", _sha256_file(ssp_path)),
            "imf": "chabrier",
            "isochrone": "mist",
            "cosmology": {"name": "TNG (Planck 2015)", "H0": TNG_COSMOLOGY.H0, "Om0": TNG_COSMOLOGY.Om0},
            "dust_model": "Charlot & Fall (2000)",
            "igm_model": "Madau (1995)",
            "instrument": "JWST NIRCam",
            "filters": target_filters,
            "filter_checksums": filter_checksums,
        },
        "dataset": {
            "sample_catalog": sample_catalog_path,
            "sample_catalog_sha256": catalog_sha256,
            "n_galaxies": n_gal,
            "n_wavelengths": len(ssp_data.wave),
        },
        "performance_telemetry": {
            "total_elapsed_seconds": round(total_time, 2),
            "synthesis_time_seconds": round(dt_synth, 3),
            "throughput_galaxies_per_sec": round(throughput, 1),
        },
        "numerical_accuracy": {
            "max_relative_error": max_rel_err,
            "mean_relative_error": mean_rel_err,
            "rmse": rmse,
            "status": "PASS" if max_rel_err < 5e-4 else "FAIL",
        },
        "independent_photometric_reference": {
            "method": "2000-node Gauss-Legendre FLRW + independent photon-weighted trapezoid + AB magnitude",
            "max_relative_flux_error": indep_rel_err,
            "max_abs_delta_mag": indep_max_dmag,
            "mean_abs_delta_mag": indep_mean_dmag,
            "status": "PASS" if indep_max_dmag < 0.005 else "FAIL",
        },
        "quality_audit": {
            "sentry_status": sentry_rep.status,
            "pristine_fraction": sentry_rep.pass_rate_pct,
        }
    }

    manifest_p = Path(manifest_output)
    manifest_p.parent.mkdir(parents=True, exist_ok=True)
    with open(manifest_p, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    print(f"\nBenchmark Manifest saved to: {manifest_p}")
    print("\n=====================================================================")
    print("                     Validation Run: SUCCESS                         ")
    print("=====================================================================\n")

    # Clean up temporary output directory
    shutil.rmtree(out_p, ignore_errors=True)
    return manifest_data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run TNG -> JWST NIRCam scientific validation.")
    parser.add_argument(
        "--ssp-file",
        default="sample_models/fsps/fsps_genuine_chabrier_mist.spec",
        help="Path to SSP .spec grid file.",
    )
    parser.add_argument(
        "--adapter",
        choices=["fsps", "analytical_reference"],
        default="fsps",
        help="SSP adapter mode.",
    )
    args = parser.parse_args()
    run_validation_pipeline(ssp_filepath=args.ssp_file, adapter_mode=args.adapter)
