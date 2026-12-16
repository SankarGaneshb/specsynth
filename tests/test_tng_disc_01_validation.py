"""
Scientific validation, independent photometry, and Python/JS parity tests
for Issue #50 (TNG-DISC-01 Little Red Dot candidate & JWST feasibility).
"""

from __future__ import annotations

import csv
import json
import math
import subprocess
from pathlib import Path

import numpy as np
import pytest

from specsynth.adapters.fsps import FSPSAdapter, find_default_fsps_grid
from specsynth.core import YOUNG_AGE_YR, attenuation_curve, sfh_from_params, synth_block
from specsynth.cosmology import L_SUN_ERG_S, TNG_COSMOLOGY, project_per_galaxy_photometry_chunk
from specsynth.filters import (
    C_AA_S,
    f_lambda_to_f_nu,
    flux_to_ab_mag,
    get_filter,
)
from specsynth.igm import madau_transmission

REPO_ROOT = Path(__file__).resolve().parents[1]
TARGET_RECORD_PATH = REPO_ROOT / "docs" / "science" / "tng_disc_01_target_record.json"
GOODS_S_MOCK_PATH = REPO_ROOT / "perandam-psi" / "src" / "data" / "tng_goods_s_mock_508.json"
GENUINE_FSPS_PATH = REPO_ROOT / "sample_models" / "fsps" / "fsps_genuine_chabrier_mist.spec"
FILTERS_DIR = REPO_ROOT / "specsynth" / "data" / "filters"
JWST_SIX_BANDS = [
    "jwst_f090w",
    "jwst_f150w",
    "jwst_f200w",
    "jwst_f277w",
    "jwst_f356w",
    "jwst_f444w",
]


def _independent_photon_band_ab_mag(
    wave_obs_a: np.ndarray,
    f_lambda_obs: np.ndarray,
    filter_csv_path: Path,
) -> float:
    """
    Independent first-principles photon-counting AB magnitude calculation
    using raw CSV filter tables and numpy.trapezoid (no specsynth.filters/cosmology calls).
    """
    fw_list: list[float] = []
    ft_list: list[float] = []
    with open(filter_csv_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or row[0].strip().startswith("#"):
                continue
            try:
                fw_list.append(float(row[0]))
                ft_list.append(float(row[1]))
            except ValueError:
                continue

    fw = np.asarray(fw_list, dtype=np.float64)
    ft = np.clip(np.asarray(ft_list, dtype=np.float64), 0.0, None)

    # Photon-counting pivot wavelength: sqrt(int(T * lam dlam) / int(T / lam dlam))
    piv_num = np.trapezoid(ft * fw, fw)
    piv_den = np.trapezoid(ft / np.maximum(fw, 1e-10), fw)
    lam_piv = math.sqrt(piv_num / piv_den)

    # Photon-counting bandpass flux density: int(F_lam * T * lam dlam) / int(T * lam dlam)
    t_on_spec = np.interp(wave_obs_a, fw, ft, left=0.0, right=0.0)
    num = np.trapezoid(f_lambda_obs * t_on_spec * wave_obs_a, wave_obs_a)
    den = np.trapezoid(ft * fw, fw)
    f_band_lam = num / den

    f_nu = f_band_lam * (lam_piv ** 2) / C_AA_S
    return -2.5 * math.log10(max(f_nu, 1e-35)) - 48.60


def test_tng_disc_01_target_record_and_redshift_resolution():
    """Verify authoritative target record matches dataset and resolves cosmic-age limits."""
    assert TARGET_RECORD_PATH.is_file()
    record = json.loads(TARGET_RECORD_PATH.read_text(encoding="utf-8"))
    assert record["target_id"] == "TNG-DISC-01"
    assert record["redshift"]["authoritative_z"] == pytest.approx(6.85, abs=1e-6)
    assert record["redshift"]["review_discrepancy_z"] == pytest.approx(7.20, abs=1e-6)

    if GOODS_S_MOCK_PATH.is_file():
        mock_data = json.loads(GOODS_S_MOCK_PATH.read_text(encoding="utf-8"))
        gal = next(g for g in mock_data["galaxies"] if g["id"] == "TNG-DISC-01")
        assert gal["redshift"] == pytest.approx(6.85, abs=1e-6)
        assert gal["ra"] == pytest.approx(53.169, abs=1e-6)
        assert gal["dec"] == pytest.approx(-27.801, abs=1e-6)

    # Cosmic age at z=6.85 (~0.7866 Gyr) and z=7.2 (~0.7369 Gyr) under Planck 2015
    t_685 = TNG_COSMOLOGY.cosmic_time_gyr(6.85)
    t_720 = TNG_COSMOLOGY.cosmic_time_gyr(7.20)
    assert 0.77 < t_685 < 0.80
    assert 0.72 < t_720 < 0.75

    # H-alpha wavelength check: covered at z=6.85 (< 5.27 um), NOT covered at z=7.2 (> 5.27 um)
    ha_rest_a = 6562.8
    assert (ha_rest_a * (1.0 + 6.85) / 1e4) < 5.27
    assert (ha_rest_a * (1.0 + 7.20) / 1e4) > 5.27


def test_fsps_grid_provenance_and_sfh_cosmic_age_validation():
    """Validate FSPS grid dimensions, monotonicity, and SFH cosmic-age rejection."""
    assert GENUINE_FSPS_PATH.is_file(), "Bundled genuine FSPS grid must exist"
    ssp_data = FSPSAdapter(filepath=GENUINE_FSPS_PATH).load()

    assert ssp_data.ssp.ndim == 2
    assert ssp_data.ssp.shape == (len(ssp_data.ages) * len(ssp_data.mets), len(ssp_data.wave))
    assert np.all(np.isfinite(ssp_data.ssp))
    assert np.all(np.diff(ssp_data.wave) > 0)
    assert np.all(np.diff(ssp_data.ages) > 0)
    assert len(ssp_data.mets) >= 1

    # Catalogue t_onset = 1.0 Gyr at z=6.85 exceeds t_universe(6.85) ~ 0.787 Gyr -> must raise
    bad_params = np.array([[9.85, 1.0, 2.0, math.log10(0.0142)]], dtype=np.float32)
    with pytest.raises(ValueError, match="exceeds cosmic age"):
        sfh_from_params(bad_params, ssp_data.ages, ssp_data.mets, redshift=6.85, cosmo=TNG_COSMOLOGY)

    # Physically consistent t_onset = 0.70 Gyr <= t_universe(6.85) must succeed and conserve mass
    good_params = np.array([[9.85, 0.70, 2.0, math.log10(0.0142)]], dtype=np.float32)
    sfh = sfh_from_params(good_params, ssp_data.ages, ssp_data.mets, redshift=6.85, cosmo=TNG_COSMOLOGY)
    assert sfh.shape == (1, len(ssp_data.ages) * len(ssp_data.mets))
    assert np.all(np.isfinite(sfh))
    assert np.isclose(sfh.sum(), 10.0 ** 9.85, rtol=1e-4)

    # Non-ascending age grid must fail with actionable ValueError
    with pytest.raises(ValueError, match="strictly ascending"):
        sfh_from_params(good_params, ssp_data.ages[::-1], ssp_data.mets)


def test_dust_attenuation_and_young_block_invariants():
    """Validate Charlot & Fall (2000) dust law, A_V/tau conversion, ny block, and limiting cases."""
    ssp_data = FSPSAdapter(filepath=GENUINE_FSPS_PATH).load()
    ny = int((ssp_data.ages < YOUNG_AGE_YR).sum()) * len(ssp_data.mets)
    assert ny > 0 and ny < ssp_data.ssp.shape[0]

    kd = attenuation_curve(ssp_data.wave, -0.7)
    kb = attenuation_curve(ssp_data.wave, -1.3)
    assert np.isclose(attenuation_curve(np.array([5500.0]), -0.7)[0], 1.0, atol=1e-6)
    assert np.isclose(attenuation_curve(np.array([5500.0]), -1.3)[0], 1.0, atol=1e-6)

    params = np.array([[9.85, 0.70, 2.0, math.log10(0.0142)]], dtype=np.float32)
    sfh = sfh_from_params(params, ssp_data.ages, ssp_data.mets, redshift=6.85, cosmo=TNG_COSMOLOGY)

    # Zero dust -> exact unattenuated matrix product
    spec_nodust = synth_block(
        sfh,
        np.array([0.0], dtype=np.float32),
        np.array([0.0], dtype=np.float32),
        ssp_data.ssp,
        kd,
        kb,
        ny,
    )
    assert np.allclose(spec_nodust, sfh @ ssp_data.ssp, rtol=1e-5)

    # A_V = 1.0 mag -> tau_d = 1.0 / 1.0857362, tau_b = 0 -> attenuation at 5500 A is 10^-0.4
    tau_v_1mag = 1.0 / (2.5 / math.log(10.0))
    spec_av1 = synth_block(
        sfh,
        np.array([tau_v_1mag], dtype=np.float32),
        np.array([0.0], dtype=np.float32),
        ssp_data.ssp,
        kd,
        kb,
        ny,
    )
    ratio_5500 = np.interp(5500.0, ssp_data.wave, spec_av1[0] / spec_nodust[0])
    assert ratio_5500 == pytest.approx(10.0 ** (-0.4), rel=1e-3)

    # Incompatible dimensions must fail cleanly
    with pytest.raises(ValueError, match="Incompatible SFH/SSP"):
        synth_block(sfh[:, :-1], np.array([0.1]), np.array([0.1]), ssp_data.ssp, kd, kb, ny)


def test_independent_photometry_reference_and_ab_zeropoint():
    """Verify synthetic photometry against an independent CSV/trapezoid reference."""
    # 1. AB zero-point check: flat f_nu = 3631 Jy must yield m_AB = 0.000 mag in all 6 bands
    wave_obs = np.linspace(5000.0, 55000.0, 10000)
    f_nu_3631jy = 3631.0e-23  # erg/s/cm^2/Hz
    f_lam_flat = f_nu_3631jy * C_AA_S / (wave_obs ** 2)

    for fname in JWST_SIX_BANDS:
        m_indep = _independent_photon_band_ab_mag(wave_obs, f_lam_flat, FILTERS_DIR / f"{fname}.csv")
        assert abs(m_indep) < 0.005, f"AB zero-point failed for {fname}: {m_indep}"

    # 2. TNG-DISC-01 forward model at z=6.85 vs independent reference integration
    ssp_data = FSPSAdapter(filepath=GENUINE_FSPS_PATH).load()
    ny = int((ssp_data.ages < YOUNG_AGE_YR).sum()) * len(ssp_data.mets)
    kd = attenuation_curve(ssp_data.wave, -0.7)
    kb = attenuation_curve(ssp_data.wave, -1.3)
    params = np.array([[9.85, 0.70, 2.0, math.log10(0.0142)]], dtype=np.float32)
    sfh = sfh_from_params(params, ssp_data.ages, ssp_data.mets, redshift=6.85, cosmo=TNG_COSMOLOGY)
    spec_rest = synth_block(
        sfh,
        np.array([0.23], dtype=np.float32),
        np.array([0.46], dtype=np.float32),
        ssp_data.ssp,
        kd,
        kb,
        ny,
    )

    z_val = 6.85
    filter_data = []
    pivots = []
    for fname in JWST_SIX_BANDS:
        flt = get_filter(fname)
        norm = float(np.trapezoid(flt.transmission * flt.wave, flt.wave))
        filter_data.append((fname, flt.wave, flt.transmission, norm))
        pivots.append(flt.pivot_wavelength)

    phot_specsynth = project_per_galaxy_photometry_chunk(
        spec_rest,
        np.array([z_val], dtype=np.float64),
        ssp_data.wave,
        filter_data,
        apply_igm=True,
        distance_dimming=True,
        input_units="lsun",
        cosmo=TNG_COSMOLOGY,
    )[0]

    # Independent observed-frame spectrum
    dl_cm = float(TNG_COSMOLOGY.luminosity_distance_cm(z_val))
    w_obs = ssp_data.wave * (1.0 + z_val)
    f_obs = (
        spec_rest[0].astype(np.float64)
        * L_SUN_ERG_S
        / (4.0 * math.pi * (dl_cm ** 2) * (1.0 + z_val))
        * madau_transmission(w_obs, z_val)
    )

    for idx, fname in enumerate(JWST_SIX_BANDS):
        m_ss = float(flux_to_ab_mag(f_lambda_to_f_nu(phot_specsynth[idx], pivots[idx])))
        m_ref = _independent_photon_band_ab_mag(w_obs, f_obs, FILTERS_DIR / f"{fname}.csv")
        assert abs(m_ss - m_ref) < 0.01, f"{fname}: specsynth={m_ss:.4f} vs ref={m_ref:.4f}"


def test_python_javascript_photometry_parity():
    """
    Executable cross-language parity test:
    Verifies |Delta m| < 0.02 mag between Python SpecSynth and Perandam-PSI TypeScript
    integrateBandpass/fLambdaToFNu/fluxToAbMag on identical frozen TNG-DISC-01 inputs.
    """
    ssp_data = FSPSAdapter(filepath=GENUINE_FSPS_PATH).load()
    ny = int((ssp_data.ages < YOUNG_AGE_YR).sum()) * len(ssp_data.mets)
    kd = attenuation_curve(ssp_data.wave, -0.7)
    kb = attenuation_curve(ssp_data.wave, -1.3)
    params = np.array([[9.85, 0.70, 2.0, math.log10(0.0142)]], dtype=np.float32)
    sfh = sfh_from_params(params, ssp_data.ages, ssp_data.mets, redshift=6.85, cosmo=TNG_COSMOLOGY)
    spec_rest = synth_block(
        sfh,
        np.array([0.23], dtype=np.float32),
        np.array([0.46], dtype=np.float32),
        ssp_data.ssp,
        kd,
        kb,
        ny,
    )

    z_val = 6.85
    filter_data = []
    pivots = []
    js_filters = []
    for fname in JWST_SIX_BANDS:
        flt = get_filter(fname)
        norm = float(np.trapezoid(flt.transmission * flt.wave, flt.wave))
        filter_data.append((fname, flt.wave, flt.transmission, norm))
        pivots.append(flt.pivot_wavelength)
        js_filters.append({
            "name": fname,
            "pivot_wavelength": float(flt.pivot_wavelength),
            "wave": flt.wave.tolist(),
            "transmission": flt.transmission.tolist(),
        })

    phot_py = project_per_galaxy_photometry_chunk(
        spec_rest,
        np.array([z_val], dtype=np.float64),
        ssp_data.wave,
        filter_data,
        apply_igm=True,
        distance_dimming=True,
        input_units="lsun",
        cosmo=TNG_COSMOLOGY,
    )[0]
    mags_py = {
        fname: float(flux_to_ab_mag(f_lambda_to_f_nu(phot_py[i], pivots[i])))
        for i, fname in enumerate(JWST_SIX_BANDS)
    }

    dl_cm = float(TNG_COSMOLOGY.luminosity_distance_cm(z_val))
    w_obs = (ssp_data.wave * (1.0 + z_val)).tolist()
    f_obs = (
        spec_rest[0].astype(np.float64)
        * L_SUN_ERG_S
        / (4.0 * math.pi * (dl_cm ** 2) * (1.0 + z_val))
        * madau_transmission(np.asarray(w_obs), z_val)
    ).tolist()

    payload = json.dumps({"waveObs": w_obs, "fObs": f_obs, "filters": js_filters})
    node_script = """
import { integrateBandpass, fLambdaToFNu, fluxToAbMag } from './perandam-psi/src/utils/physics.ts';
const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const input = JSON.parse(Buffer.concat(chunks).toString('utf8'));
const out = {};
for (const flt of input.filters) {
  const fLam = integrateBandpass(input.waveObs, input.fObs, flt.wave, flt.transmission);
  const fNu = fLambdaToFNu(fLam, flt.pivot_wavelength);
  out[flt.name] = fluxToAbMag(fNu);
}
process.stdout.write(JSON.stringify(out));
"""
    proc = subprocess.run(
        ["node", "--experimental-strip-types", "--input-type=module", "-e", node_script],
        input=payload,
        text=True,
        capture_output=True,
        cwd=REPO_ROOT,
        check=True,
    )
    mags_js = json.loads(proc.stdout)

    for fname in JWST_SIX_BANDS:
        delta_m = abs(mags_py[fname] - mags_js[fname])
        assert delta_m < 0.02, (
            f"Python/JS parity violated for {fname}: |{mags_py[fname]:.4f} - {mags_js[fname]:.4f}| = {delta_m:.4f} >= 0.02"
        )
