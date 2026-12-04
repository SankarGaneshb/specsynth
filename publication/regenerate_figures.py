#!/usr/bin/env python3
"""Regenerate self-contained publication figures in publication/manuscript/figures/."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import psutil

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from specsynth.adapters.toy import build_toy_ssp
from specsynth.core import YOUNG_AGE_YR, _gen_params, attenuation_curve, sfh_from_params, synth_block
from specsynth.filters import build_filter_projection_matrix

FIG_DIR = Path(__file__).resolve().parent / "manuscript" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def make_fig2_sed_photometry_overlay() -> None:
    import pyarrow.parquet as pq
    from specsynth.adapters.fsps import FSPSAdapter, find_default_fsps_grid
    from specsynth.cosmology import TNG_COSMOLOGY, project_per_galaxy_photometry_chunk, redshift_flux
    from specsynth.filters import get_filter
    from specsynth.igm import madau_transmission

    ref_grid = find_default_fsps_grid()
    assert ref_grid is not None, "FSPS reference grid not found"
    ssp_data = FSPSAdapter(filepath=ref_grid, metallicity=0.019).load()

    table = pq.read_table(REPO_ROOT / "data" / "examples" / "tng_sample" / "sample_catalog.parquet")
    df = {col: table[col].to_numpy() for col in table.column_names}
    sf_idx = 0  # tng100_subhalo_009873 (star-forming, z=1.00)
    q_idx = 3   # tng100_subhalo_006212 (quiescent, z=0.87)

    params = np.column_stack([
        df["log_mstar"], df["t_onset"], df["tau"], df["metallicity"], df["tau_diffuse"], df["tau_birth"]
    ])
    sfh = sfh_from_params(params, ssp_data.ages, ssp_data.mets)
    kd = attenuation_curve(ssp_data.wave, -0.7).astype(np.float32)
    kb = attenuation_curve(ssp_data.wave, -1.3).astype(np.float32)
    ny = int((ssp_data.ages < YOUNG_AGE_YR).sum()) * len(ssp_data.mets)

    spec_dust = synth_block(sfh, df["tau_diffuse"], df["tau_birth"], ssp_data.ssp, kd, kb, n_young_k=ny)
    spec_nodust = synth_block(
        sfh,
        np.zeros_like(df["tau_diffuse"]),
        np.zeros_like(df["tau_birth"]),
        ssp_data.ssp,
        kd,
        kb,
        n_young_k=ny,
    )

    filters_six = ["jwst_f090w", "jwst_f150w", "jwst_f200w", "jwst_f277w", "jwst_f356w", "jwst_f444w"]
    palette = ["#1b9e77", "#d95f02", "#7570b3", "#e7298a", "#66a61e", "#e6ab02"]
    filter_data, pivots, fwhms = [], [], []
    for fname in filters_six:
        flt = get_filter(fname)
        norm = np.trapezoid(flt.transmission * flt.wave, flt.wave)
        filter_data.append((fname, flt.wave, flt.transmission, norm))
        pivots.append(flt.pivot_wavelength)
        above = flt.wave[flt.transmission >= np.max(flt.transmission) / 2.0]
        fwhms.append(float(above[-1] - above[0]))

    phot_two = project_per_galaxy_photometry_chunk(
        spec_block=spec_dust[[sf_idx, q_idx]],
        z_block=df["redshift"][[sf_idx, q_idx]],
        wave_rest=ssp_data.wave,
        filter_data=filter_data,
        apply_igm=True,
        distance_dimming=True,
        input_units="lsun",
        cosmo=TNG_COSMOLOGY,
    )

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.6), dpi=300, sharey=True)
    y_vals_all = []

    for ax, idx, phot_row, title_label in [
        (axes[0], sf_idx, phot_two[0], f"Star-Forming Galaxy ({df['galaxy_id'][sf_idx]})"),
        (axes[1], q_idx, phot_two[1], f"Quiescent Galaxy ({df['galaxy_id'][q_idx]})"),
    ]:
        z_val = float(df["redshift"][idx])
        w_rest_um = ssp_data.wave / 1e4

        ax.plot(w_rest_um, spec_nodust[idx], color="#7f7f7f", ls="--", lw=1.2, label="Intrinsic Rest $L_\\lambda$ ($z=0$, no dust)")
        ax.plot(
            w_rest_um,
            spec_dust[idx],
            color="#1f77b4" if idx == sf_idx else "#d62728",
            lw=1.5,
            label="Dust-Attenuated Rest $L_\\lambda$ ($z=0$)",
        )

        w_obs, f_obs = redshift_flux(
            ssp_data.wave, spec_dust[idx], z=z_val, cosmo=TNG_COSMOLOGY, distance_dimming=False, input_units="lsun"
        )
        f_obs_igm = f_obs * madau_transmission(w_obs, z_val)
        ax.plot(w_obs / 1e4, f_obs_igm, color="#9467bd", lw=1.8, label="Observed-Frame (shifted by $1+z$, Madau IGM)")

        dl_cm = TNG_COSMOLOGY.luminosity_distance(z_val) * 3.08567758128e24
        four_pi_dl2 = 4.0 * np.pi * (dl_cm**2)
        phot_scaled = phot_row * (four_pi_dl2 * (1.0 + z_val) / 3.828e33)

        for p_um, f_val, fwhm_a, col, fname in zip(np.array(pivots) / 1e4, phot_scaled, fwhms, palette, filters_six):
            ax.errorbar(
                p_um,
                f_val,
                xerr=(fwhm_a / 1e4) / 2.0,
                fmt="o",
                color=col,
                ecolor=col,
                elinewidth=2.0,
                capsize=4,
                markersize=7,
                zorder=5,
                label=fname.replace("jwst_", "").upper(),
            )
            y_vals_all.append(float(f_val))

        mask_vis = (w_obs / 1e4 >= 0.08) & (w_obs / 1e4 <= 6.0)
        y_vals_all.extend([float(np.nanmax(spec_nodust[idx])), float(np.nanmin(phot_scaled))])
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(0.08, 6.0)
        ax.set_xlabel("Wavelength [$\\mu\\mathrm{m}$]", fontsize=11.5)
        ax.set_title(
            f"{title_label}\n$z = {z_val:.2f}$, $\\log M_* = {df['log_mstar'][idx]:.2f}$, $A_V = {df['av'][idx]:.2f}\\,\\mathrm{{mag}}$",
            fontsize=11,
        )
        ax.grid(True, which="both", ls=":", alpha=0.35)
        ax.legend(loc="lower left", ncol=2, frameon=True, fontsize=8)

    y_max = max(y_vals_all) * 3.0
    y_min = max(1e0, min(y_vals_all) * 0.05)
    axes[0].set_ylim(y_min, y_max)
    axes[0].set_ylabel("Luminosity Density $L_\\lambda$ [$L_\\odot / \\mathrm{\\AA}$]", fontsize=11.5)
    fig.suptitle("Figure 2: Galaxy SEDs & Synthetic JWST NIRCam Photometry Overlay", fontsize=13.5, fontweight="bold", y=0.98)
    fig.tight_layout()
    out = FIG_DIR / "fig2_sed_photometry_overlay.png"
    fig.savefig(out)
    plt.close(fig)
    print(f"[+] Saved {out} (ylim=[{y_min:.2e}, {y_max:.2e}])")


def make_fig3_memory_usage() -> None:
    process = psutil.Process()
    ages, mets, wave, ssp = build_toy_ssp(15, 4, 1200)
    ny = int((ages < YOUNG_AGE_YR).sum()) * len(mets)
    kd = attenuation_curve(wave, -0.7)
    kb = attenuation_curve(wave, -1.3)
    p_mat, _, _ = build_filter_projection_matrix(wave, "jwst_nircam")

    scales_n = [100_000, 250_000, 500_000, 1_000_000]
    measured_mb = []
    chunk_size = 20_000

    for total_g in scales_n:
        n_chunks = total_g // chunk_size
        peak_rss = 0.0
        for c in range(n_chunks):
            dummy = np.zeros((chunk_size, 6), dtype=np.float32)
            p = _gen_params(dummy, seed=c)
            sfh = sfh_from_params(p, ages, mets)
            spec = synth_block(sfh, p[:, 4], p[:, 5], ssp, kd, kb, ny, use_gpu=False)
            phot = spec @ p_mat
            rss_mb = process.memory_info().rss / (1024**2)
            if rss_mb > peak_rss:
                peak_rss = rss_mb
            del spec, sfh, p, phot
        measured_mb.append(round(peak_rss, 2))

    theoretical_gb = np.array([g * 4000 * 4 / (1024**3) for g in scales_n])
    fig, ax1 = plt.subplots(figsize=(7.2, 4.8), dpi=300)
    x = np.arange(len(scales_n))
    labels = ["100k", "250k", "500k", "1M"]

    ax1.plot(x, measured_mb, "o-", color="#9467bd", lw=2.5, markersize=8, label="Measured Single-Process Chunk RSS (MB)")
    ax1.set_ylabel("Sequential Process Chunk RSS (MB)", color="#9467bd")
    ax1.tick_params(axis="y", labelcolor="#9467bd")
    ax1.set_ylim(0, max(measured_mb) * 1.8)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_xlabel("Streamed Galaxy Catalog Size ($N_{\\mathrm{chunk}} = 20{,}000$)")
    ax1.grid(True, linestyle="--", alpha=0.4)

    ax2 = ax1.twinx()
    ax2.bar(x + 0.15, theoretical_gb, width=0.25, color="#ff7f0e", alpha=0.35, label="Unchunked Full Spectra Footprint (GB)")
    ax2.set_yscale("log")
    ax2.set_ylabel("Monolithic Spectra Volume (GB, log-scale)", color="#ff7f0e")
    ax2.tick_params(axis="y", labelcolor="#ff7f0e")

    l1, lb1 = ax1.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax1.legend(l1 + l2, lb1 + lb2, loc="upper left", frameon=True)
    plt.title("Figure 3: Single-Process Sequential Chunk RSS vs. Unchunked Footprint", pad=12)
    plt.tight_layout()
    out = FIG_DIR / "fig3_memory_usage.png"
    plt.savefig(out)
    plt.close(fig)
    print(f"[+] Saved {out} (RSS={measured_mb} MB)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fig3-only", action="store_true", help="Run only Figure 3 in an isolated process")
    args = parser.parse_args()
    if not args.fig3_only:
        make_fig2_sed_photometry_overlay()
    make_fig3_memory_usage()
