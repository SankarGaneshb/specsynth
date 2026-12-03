"""
Standard JSON-RPC 2.0 Model Context Protocol (MCP) Server for SpecSynth.
Enables AI agents (Claude, Cursor, Antigravity) to query and drive SPS simulations.

Dual-mode architecture:
- High-level FastMCP server with M8ven Trust Index safety annotations when `mcp` is installed.
- Zero-dependency stdio JSON-RPC 2.0 fallback server (_run_fallback_jsonrpc).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, TextIO

import numpy as np

from specsynth.contracts.data_mode import (
    DataMode,
    ExecutionMode,
    ExecutionProvenance,
    ScientificValidationStatus,
    SourceIdentityRecord,
    SourceProvenance,
    VerificationStatus,
    compute_file_sha256,
    resolve_source_identity,
    verify_simulation_asset,
)
from specsynth.contracts.result import (
    ReproducibilityRecord,
    ResultUncertainty,
    ScientificResultContract,
)
from specsynth.contracts.mcp import (
    CANONICAL_MCP_TOOLS,
    LEGACY_TOOL_ALIASES,
    get_all_canonical_tools,
    get_canonical_tool_schema,
    resolve_tool_name,
)
from specsynth.cosmology import FlatLambdaCDM
from specsynth.filters import FILTER_SETS, STANDARD_FILTER_SPECS, get_filter
from specsynth.tools import (
    tool_clean_catalog,
    tool_get_system_info,
    tool_inspect_anomaly,
    tool_inspect_galaxy,
    tool_run_sentry_audit,
)

logger = logging.getLogger("specsynth.mcp")
REPO_ROOT = Path(__file__).resolve().parents[2]

# Standard M8ven Safety Risk Annotations
MCP_TOOL_ANNOTATIONS: Dict[str, Dict[str, bool]] = {
    t.name: t.annotations for t in CANONICAL_MCP_TOOLS.values()
}
# Maintain legacy annotations map
for leg, can in LEGACY_TOOL_ALIASES.items():
    if can in MCP_TOOL_ANNOTATIONS:
        MCP_TOOL_ANNOTATIONS[leg] = MCP_TOOL_ANNOTATIONS[can]


class SpecsynthMCPServer:
    """Standard Model Context Protocol (MCP) Server implementing JSON-RPC 2.0 over stdio."""

    def __init__(self) -> None:
        self.server_info = {
            "name": "specsynth-mcp",
            "version": "1.0.0",
            "description": "Perandam Space Intelligence: SpecSynth SPS & Scientific Sentry MCP Server",
        }
        self.tools = self._register_tools()

    def _register_tools(self) -> Dict[str, Dict[str, Any]]:
        # Map canonical tool names to their member handlers
        handlers = {
            "specsynth_list_filters": self._tool_list_filters,
            "specsynth_inspect_galaxy": self._tool_inspect_galaxy,
            "specsynth_calculate_cosmology": self._tool_calculate_cosmology,
            "specsynth_get_3d_galaxy": self._tool_get_3d_galaxy,
            "specsynth_get_evolution_track": self._tool_get_evolution_track,
            "specsynth_run_sentry_audit": self._tool_run_sentry_audit,
            "specsynth_remediate_catalog": self._tool_remediate_catalog,
            "specsynth_query_hypotheses": self._tool_query_hypotheses,
            "specsynth_check_bridge_status": self._tool_check_bridge_status,
            "specsynth_get_system_info": self._tool_get_system_info,
        }

        registered: Dict[str, Dict[str, Any]] = {}

        # 1. Register all canonical tools
        for name, contract in CANONICAL_MCP_TOOLS.items():
            handler = handlers.get(name)
            if handler:
                registered[name] = {
                    "name": name,
                    "description": contract.description,
                    "inputSchema": contract.input_schema,
                    "outputSchema": contract.output_schema,
                    "annotations": contract.annotations,
                    "handler": handler,
                }

        # 2. Register legacy aliases for backward compatibility (sps_* and psi_*)
        for legacy_name, canonical_name in LEGACY_TOOL_ALIASES.items():
            if canonical_name in registered and legacy_name not in registered:
                canon = registered[canonical_name]
                # Special handler for sps_load_tng_demo
                h = self._tool_load_tng_demo if legacy_name == "sps_load_tng_demo" else canon["handler"]
                registered[legacy_name] = {
                    "name": legacy_name,
                    "description": canon["description"],
                    "inputSchema": canon["inputSchema"],
                    "outputSchema": canon["outputSchema"],
                    "annotations": canon["annotations"],
                    "handler": h,
                }

        return registered

    # Tool Handlers
    def _tool_list_filters(self, args: Dict[str, Any]) -> Dict[str, Any]:
        inst = args.get("instrument")
        if inst and inst in FILTER_SETS:
            filter_details = []
            for f_name in FILTER_SETS[inst]:
                spec = STANDARD_FILTER_SPECS.get(f_name)
                center = spec[0] if spec else None
                fwhm = spec[1] if spec else None
                filter_details.append({
                    "name": f_name,
                    "center_wavelength": center,
                    "fwhm": fwhm,
                })
            return {
                "filter_set": inst,
                "filters": filter_details,
            }
        
        # Return all filter sets
        out = {}
        for set_name, f_list in FILTER_SETS.items():
            filter_details = []
            for f_name in f_list:
                spec = STANDARD_FILTER_SPECS.get(f_name)
                center = spec[0] if spec else None
                filter_details.append({
                    "name": f_name,
                    "center_wavelength": center,
                })
            out[set_name] = filter_details
        return {"available_filter_sets": out}

    def _forward_model_sed_and_photometry(
        self,
        sed_rest: list[dict[str, float]],
        base_z: float,
        target_z: float,
        base_av: float,
        target_av: float,
        filter_names: list[str] | None = None,
    ) -> tuple[list[dict[str, float]], dict[str, float], dict[str, float]]:
        """
        In-flight forward modeling of SED and broadband filter photometry.
        Applies Charlot & Fall (2000) dust attenuation, FlatLambdaCDM cosmological
        distance dimming, and Madau (1995) IGM attenuation.
        """
        from specsynth.igm import madau_transmission

        delta_av = float(target_av - base_av)
        z = max(0.01, float(target_z))
        z_p1 = 1.0 + z

        cosmo = FlatLambdaCDM(H0=67.74, Om0=0.3089)
        dl_mpc = float(cosmo.luminosity_distance(z))
        dl_cm = dl_mpc * 3.08567758128e24
        dimming = 3.828e33 / (4.0 * np.pi * dl_cm * dl_cm * z_p1)

        w_rest = np.array([pt["wave"] for pt in sed_rest], dtype=np.float64)
        l_rest = np.array([pt["flux"] for pt in sed_rest], dtype=np.float64)

        # 1. Charlot & Fall dust attenuation
        if abs(delta_av) > 1e-4:
            delta_tau = (delta_av / 1.086) * ((w_rest / 5500.0) ** (-0.7))
            t_dust = np.exp(-delta_tau)
        else:
            t_dust = np.ones_like(w_rest)

        l_rest_mod = np.maximum(1e-12, l_rest * t_dust)
        w_obs = w_rest * z_p1

        # 2. Madau IGM transmission & distance dimming
        t_igm = madau_transmission(w_obs, z)
        f_obs = l_rest_mod * dimming * t_igm

        # 3. Filter bandpass integration
        if not filter_names:
            filter_names = ["jwst_f090w", "jwst_f150w", "jwst_f200w", "jwst_f277w", "jwst_f356w", "jwst_f444w"]

        c_ang_s = 2.99792458e18
        fluxes_cgs: dict[str, float] = {}
        mags: dict[str, float] = {}

        for fname in filter_names:
            try:
                flt = get_filter(fname)
                flt_t = np.interp(w_obs, flt.wave, flt.transmission, left=0.0, right=0.0)
                norm = np.trapezoid(flt.transmission * flt.wave, flt.wave)
                if norm > 0:
                    f_lam = float(np.trapezoid(f_obs * flt_t * w_obs, w_obs) / norm)
                else:
                    f_lam = 0.0
                fluxes_cgs[fname] = f_lam
                pivot_attr = getattr(flt, "pivot_wavelength", 20000.0)
                pivot = float(pivot_attr() if callable(pivot_attr) else pivot_attr)
                f_nu = f_lam * (pivot ** 2) / c_ang_s
                m_ab = -2.5 * np.log10(f_nu) - 48.60 if f_nu > 0 else 99.0
                mags[fname] = round(float(m_ab), 3)
            except Exception:
                pass

        sed_obs = [{"wave": round(float(w), 1), "flux": float(f)} for w, f in zip(w_obs, f_obs)]
        return sed_obs, fluxes_cgs, mags

    def _resolve_zarr_base(self, explicit_base: Optional[str]) -> tuple[Optional[Path], Optional[str]]:
        """
        Resolve a synthesized Zarr store directory strictly without mock fallback.
        - If explicit_base is provided, require <explicit_base>/galaxies.zarr directly.
        - Otherwise check SPECSYNTH_BASE -> ./run -> ./demo_run for an active Zarr store.
        """
        if explicit_base is not None and str(explicit_base).strip():
            candidate = Path(str(explicit_base)).expanduser()
            if not candidate.is_absolute():
                candidate = (REPO_ROOT / candidate).resolve()
            if (candidate / "galaxies.zarr").exists():
                return candidate, None
            return None, (
                f"Zarr store not found at '{explicit_base}' (missing galaxies.zarr). "
                "Generate one with specsynth make-ssp / make-sfh / synth or pass an existing --base."
            )

        candidates: list[Path] = []
        env_base = os.environ.get("SPECSYNTH_BASE")
        if env_base and env_base.strip():
            p = Path(env_base.strip()).expanduser()
            candidates.append(p if p.is_absolute() else (REPO_ROOT / p))
        candidates.extend([REPO_ROOT / "run", REPO_ROOT / "demo_run"])

        for cand in candidates:
            if (cand / "galaxies.zarr").exists():
                return cand.resolve(), None
        return None, (
            "No synthesized Zarr store found (checked SPECSYNTH_BASE, ./run, ./demo_run). "
            "Run specsynth make-ssp -> make-sfh -> synth first."
        )

    @staticmethod
    def _seal_contract(
        *,
        result_id: str,
        quantity_name: str,
        physical_units: str,
        source_provenance: SourceProvenance,
        execution_provenance: ExecutionProvenance,
        payload: dict[str, Any],
        methods_config: Optional[dict[str, Any]] = None,
        coordinate_frame: Optional[str] = None,
        cosmology: Optional[dict[str, float]] = None,
        validation_notes: Optional[str] = None,
    ) -> dict[str, Any]:
        """Construct and serialize an immutable canonical ScientificResultContract envelope."""
        contract = ScientificResultContract(
            result_id=result_id,
            quantity_name=quantity_name,
            physical_units=physical_units,
            coordinate_frame=coordinate_frame,
            cosmology=cosmology,
            source_provenance=source_provenance,
            execution_provenance=execution_provenance,
            methods_config=methods_config or {},
            payload=payload,
            uncertainty=ResultUncertainty(status="not_estimated"),
            scientific_validation=source_provenance.scientific_validation,
            validation_notes=validation_notes,
            reproducibility=ReproducibilityRecord(package_version="1.0.0"),
        )
        return contract.to_dict()

    def _inspect_zarr_record(
        self,
        zarr_base: Path,
        galaxy_idx: int,
        *,
        is_dynamic: bool,
        endpoint: Optional[str],
    ) -> dict[str, Any]:
        """Inspect a synthesized Zarr catalog galaxy and seal it in ScientificResultContract."""
        if is_dynamic:
            return {
                "error": (
                    "Cannot compute dynamic forward model: base Zarr record contains pre-contracted "
                    "outputs without a rest-frame 'sed' array. Run `specsynth synth` for new parameters."
                )
            }
        details = tool_inspect_galaxy(base=str(zarr_base), galaxy_idx=galaxy_idx)
        if details.get("output_type") == "not_found":
            return {"error": f"No synthesized spectra or photometry found in Zarr store '{zarr_base}'."}

        attrs_redshift: Optional[float] = details.get("redshift")
        ssp_model: Optional[str] = None
        ssp_desc: Optional[str] = None
        igm_applied: Optional[bool] = None
        try:
            import zarr
            spec_dir = zarr_base / "spectra.zarr"
            if spec_dir.exists():
                g_out = zarr.open_group(str(spec_dir), mode="r")
                if attrs_redshift is None and "redshift" in g_out.attrs:
                    attrs_redshift = float(g_out.attrs["redshift"])
                if "igm" in g_out.attrs:
                    igm_applied = bool(g_out.attrs["igm"])
            ssp_dir = zarr_base / "ssp.zarr"
            if ssp_dir.exists():
                g_ssp = zarr.open_group(str(ssp_dir), mode="r")
                ssp_model = g_ssp.attrs.get("model")
                ssp_desc = g_ssp.attrs.get("description")
        except Exception:
            pass

        dmode = DataMode.ANALYTICAL_MOCK if str(ssp_model).lower() == "toy" else DataMode.CACHED_REFERENCE
        source_prov = SourceProvenance.declare_unverified(
            data_mode=dmode,
            source_name=f"specsynth_zarr:{zarr_base.name}",
            source_id=galaxy_idx,
            redshift=attrs_redshift,
        )
        exec_prov = ExecutionProvenance(
            execution_mode=ExecutionMode.PRECOMPUTED_CACHED,
            engine="SpecSynth Zarr Store",
            endpoint=endpoint,
            input_fingerprint=f"zarr:{zarr_base.name}:idx={galaxy_idx}",
            parameters_applied={},
        )
        payload = {
            **details,
            "galaxy_id": f"zarr_idx_{galaxy_idx}",
            "redshift": attrs_redshift,
            "igm_applied": igm_applied,
            "ssp_model": ssp_model,
            "ssp_description": ssp_desc,
            "base_dir": str(zarr_base.name),
        }
        return self._seal_contract(
            result_id=f"inspect:zarr:{zarr_base.name}:{galaxy_idx}",
            quantity_name="zarr_galaxy_record",
            physical_units="M_sun; nJy / flux_units",
            source_provenance=source_prov,
            execution_provenance=exec_prov,
            payload=payload,
            methods_config={"base_dir": str(zarr_base.name), "galaxy_idx": galaxy_idx, "igm": igm_applied},
        )

    def _tool_inspect_galaxy(self, args: Dict[str, Any]) -> Dict[str, Any]:
        explicit_base = args.get("base")
        endpoint = args.get("_endpoint")
        galaxy_id = args.get("galaxy_id")
        galaxy_idx_arg = args.get("galaxy_idx")

        has_z_override = "redshift" in args
        has_av_override = "dust_av" in args
        is_dynamic = has_z_override or has_av_override

        # 1. Explicit Zarr inspection (--base supplied or integer galaxy_idx)
        if explicit_base is not None or galaxy_idx_arg is not None or isinstance(galaxy_id, int):
            idx = int(galaxy_idx_arg if galaxy_idx_arg is not None else (galaxy_id if isinstance(galaxy_id, int) else 0))
            zarr_base, zarr_err = self._resolve_zarr_base(explicit_base)
            if zarr_base is None:
                return {"error": zarr_err}
            return self._inspect_zarr_record(zarr_base, idx, is_dynamic=is_dynamic, endpoint=endpoint)

        if galaxy_id is None:
            return {"error": "specsynth_inspect_galaxy requires 'galaxy_id' or ('base' + 'galaxy_idx')."}

        gid_str = str(galaxy_id).strip()

        # 2. Authentic TNG-100 3D cutout specimen (reads real manifest only; fails closed on missing SED override)
        if gid_str.lower() in ("tng100_subhalo_real", "tng100_subhalo_424601", "tng_424601", "424601"):
            m_path = REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real_manifest.json"
            cutout_path = REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real.hdf5"
            if not m_path.exists() or not cutout_path.exists():
                return {"error": "Authentic TNG cutout or manifest missing on disk."}
            try:
                m_data = json.loads(m_path.read_text(encoding="utf-8"))
                source_prov = SourceProvenance.from_verified_asset(
                    str(cutout_path),
                    str(m_path),
                    data_mode=DataMode.SIMULATION_DERIVED,
                )
            except Exception as exc:
                return {"error": f"Failed operative verification for '{gid_str}': {exc}"}

            if is_dynamic:
                return {
                    "error": (
                        "Cannot compute dynamic forward model: rest-frame 'sed' array is not present in "
                        f"record '{gid_str}' (this is a 3D morphology cutout model where a rest-frame SED array does not apply)."
                    )
                }

            sim_meta = m_data.get("simulation") or {}
            cosmo_meta = sim_meta.get("cosmology")
            resolved_cosmo = (
                {
                    "H0": float(cosmo_meta["h"]) * 100.0 if "h" in cosmo_meta else float(cosmo_meta.get("H0", 0.0)),
                    "Om0": float(cosmo_meta["omega_m"]),
                    "Ol0": float(cosmo_meta["omega_lambda"]),
                }
                if isinstance(cosmo_meta, dict) and "omega_m" in cosmo_meta and "omega_lambda" in cosmo_meta
                else None
            )
            exec_prov = ExecutionProvenance(
                execution_mode=ExecutionMode.PRECOMPUTED_CACHED,
                engine="SpecSynth Verified Asset Manifest Reader",
                endpoint=endpoint,
                input_fingerprint=f"{m_data.get('galaxy_id', gid_str)}:verified",
                parameters_applied={},
            )
            total_mass = m_data.get("total_stellar_mass_msun")
            payload = {
                "galaxy_id": m_data.get("galaxy_id", gid_str),
                "redshift": m_data.get("redshift"),
                "physical_properties": {
                    "total_stellar_mass_msun": total_mass,
                    "log_mstar": round(float(np.log10(total_mass)), 4) if total_mass else None,
                    "half_mass_radius_kpc": m_data.get("half_mass_radius_kpc"),
                    "sfr": None,
                    "av": None,
                    "tau_diffuse": None,
                    "tau_birth": None,
                },
                "photometry": {},
                "fluxes_cgs": {},
                "sed": [],
                "sed_available": False,
                "particle_counts": m_data.get("particle_counts"),
            }
            return self._seal_contract(
                result_id=f"inspect:{payload['galaxy_id']}",
                quantity_name="simulation_cutout_record",
                physical_units="M_sun; kpc",
                source_provenance=source_prov,
                execution_provenance=exec_prov,
                payload=payload,
                methods_config={"manifest": m_path.name, "sed_available": False},
                coordinate_frame=m_data.get("coordinate_frame"),
                cosmology=resolved_cosmo,
                validation_notes="Verified cutout byte checksum and manifest metadata; spectral photometry not stored in 3D cutout.",
            )

        # 3. Search calibrated/bundled catalogs (respect explicit dataset parameter—no silent cross-dataset switch)
        requested_ds = args.get("dataset")
        if requested_ds == "tng_100":
            catalog_candidates = ("tng_100_calibration.json",)
        elif requested_ds == "goods_s_mock":
            catalog_candidates = ("tng_goods_s_mock_508.json",)
        else:
            catalog_candidates = ("tng_100_calibration.json", "tng_goods_s_mock_508.json")

        for cat_name in catalog_candidates:
            cat_path = REPO_ROOT / "perandam-psi" / "src" / "data" / cat_name
            if not cat_path.exists():
                continue
            try:
                data = json.loads(cat_path.read_text(encoding="utf-8"))
            except Exception as exc:
                logger.warning("Error reading %s: %s", cat_name, exc)
                continue

            galaxies = data.get("galaxies", [])
            found = None
            if gid_str.isdigit() and int(gid_str) < len(galaxies):
                found = galaxies[int(gid_str)]
            if not found:
                for g in galaxies:
                    if str(g.get("id", "")).lower() == gid_str.lower():
                        found = g
                        break
            if not found:
                continue

            base_z = float(found.get("redshift", 0.0))
            base_av = float(found.get("av", 0.0))
            z_val = float(args["redshift"]) if has_z_override else base_z
            av_val = float(args["dust_av"]) if has_av_override else base_av

            if is_dynamic:
                if not found.get("sed"):
                    return {
                        "error": (
                            f"Cannot compute dynamic forward model for '{found.get('id', gid_str)}': "
                            "rest-frame 'sed' array is not present in record."
                        )
                    }
                sed_obs, fluxes_cgs, mags = self._forward_model_sed_and_photometry(
                    found["sed"], base_z, z_val, base_av, av_val
                )
                exec_mode = ExecutionMode.LIVE_BACKEND
                exec_engine = "SpecSynth Python Engine (BLAS/GEMM)"
                applied_params: dict[str, Any] = {"redshift": z_val, "dust_av": av_val}
            else:
                sed_obs = found.get("sed", [])
                fluxes_cgs = found.get("fluxes", {})
                mags = found.get("mags", {})
                exec_mode = ExecutionMode.PRECOMPUTED_CACHED
                exec_engine = "Precomputed Reference Catalog Store"
                applied_params = {}

            raw_dmode = found.get("data_mode")
            if str(raw_dmode or "").strip().lower() == "live_computation":
                raw_dmode = "unknown_unverified"
            try:
                parsed_dmode = DataMode.from_str(raw_dmode or DataMode.CACHED_REFERENCE.value)
            except ValueError:
                parsed_dmode = DataMode.UNKNOWN_UNVERIFIED
            # Rule 2 fail-closed: unverified catalog items cannot claim simulation_derived
            if parsed_dmode == DataMode.SIMULATION_DERIVED:
                parsed_dmode = DataMode.CACHED_REFERENCE

            declared_sim = (
                (found.get("provenance") or {}).get("simulation")
                or data.get("title")
                or cat_name
            )
            source_prov = SourceProvenance.declare_unverified(
                data_mode=parsed_dmode,
                source_name=str(declared_sim),
                source_id=found.get("subhalo_id"),
                snapshot=found.get("snapshot"),
                redshift=z_val,
            )
            exec_prov = ExecutionProvenance(
                execution_mode=exec_mode,
                engine=exec_engine,
                endpoint=endpoint,
                input_fingerprint=f"{found.get('id', gid_str)}:z={z_val:.4f}:av={av_val:.4f}",
                parameters_applied=applied_params,
            )
            payload = {
                "galaxy_id": found.get("id", gid_str),
                "redshift": z_val,
                "physical_properties": {
                    "log_mstar": found.get("log_mstar"),
                    "sfr": found.get("sfr"),
                    "av": av_val,
                    "tau_diffuse": found.get("tau_diffuse"),
                    "tau_birth": found.get("tau_birth"),
                },
                "photometry": mags,
                "fluxes_cgs": fluxes_cgs,
                "sed": sed_obs,
                "sed_available": bool(sed_obs),
                "sentry_status": found.get("sentry_status"),
            }
            return self._seal_contract(
                result_id=f"inspect:{payload['galaxy_id']}",
                quantity_name="galaxy_sed_and_photometry",
                physical_units="erg s^-1 cm^-2 A^-1; AB mag",
                source_provenance=source_prov,
                execution_provenance=exec_prov,
                payload=payload,
                methods_config={"catalog_file": cat_name, "is_dynamic_override": is_dynamic, **applied_params},
            )

        return {"error": f"Galaxy '{gid_str}' not found in requested dataset or catalog."}

    def _tool_calculate_cosmology(self, args: Dict[str, Any]) -> Dict[str, Any]:
        try:
            z = float(args.get("redshift", 0.0))
        except (ValueError, TypeError):
            return {"error": "Invalid redshift: must be a numeric value"}
        if z < 0.0:
            return {"error": "Redshift z must be >= 0.0"}

        h0 = float(args.get("h0") or args.get("H0") or 67.74)
        om0 = float(args.get("om0") or args.get("omega_m") or 0.3089)
        cosmo = FlatLambdaCDM(H0=h0, Om0=om0)

        dc = float(cosmo.comoving_distance(z))
        dl = float(cosmo.luminosity_distance(z))
        da = float(dc / (1.0 + z)) if z > 0.0 else 0.0
        dist_mod = float(5.0 * np.log10(dl * 1e6) - 5.0) if dl > 0.0 else 0.0
        t_lookback = float(cosmo.lookback_time_gyr(z))
        t_cosmic = float(cosmo.cosmic_time_gyr(z))

        return {
            "redshift": z,
            "h0": h0,
            "om0": om0,
            "luminosity_distance_mpc": round(dl, 2),
            "comoving_distance_mpc": round(dc, 2),
            "angular_diameter_distance_mpc": round(da, 2),
            "distance_modulus": round(dist_mod, 3),
            "lookback_time_gyr": round(t_lookback, 3),
            "cosmic_age_gyr": round(t_cosmic, 3),
        }

    def _tool_get_3d_galaxy(self, args: Dict[str, Any]) -> Dict[str, Any]:
        galaxy_id = args.get("galaxy_id")
        if not galaxy_id or not str(galaxy_id).strip():
            return {"error": "specsynth_get_3d_galaxy requires a non-empty 'galaxy_id'."}
        galaxy_id = str(galaxy_id).strip()
        coord_frame = str(args.get("coordinate_frame", "physical_rest"))
        max_particles = int(args.get("max_particles", 5000))
        endpoint = args.get("_endpoint")

        # 1. Check sample_models/3d/ manifests
        sample_dir = REPO_ROOT / "sample_models" / "3d"
        manifest_p = sample_dir / f"{galaxy_id}_manifest.json"
        if not manifest_p.exists():
            if galaxy_id.lower() in ("tng100_subhalo_real", "tng100_subhalo_424601", "tng_424601", "424601"):
                manifest_p = sample_dir / "tng100_subhalo_real_manifest.json"
            elif galaxy_id.lower() in ("mock", "mock_procedural_specimen", "procedural"):
                manifest_p = sample_dir / "mock_procedural_specimen_manifest.json"

        if manifest_p.exists():
            try:
                data = json.loads(manifest_p.read_text(encoding="utf-8"))
            except Exception as exc:
                return {"error": f"Malformed 3D manifest '{manifest_p.name}': {exc}"}

            linked_asset = (data.get("linked_files") or {}).get("hdf5_snapshot")
            asset_path = (REPO_ROOT / linked_asset) if linked_asset else manifest_p.with_suffix(".hdf5")

            # Operative asset verification through immutable trust root
            is_verified = False
            source_prov: Optional[SourceProvenance] = None
            try:
                source_prov = SourceProvenance.from_verified_asset(
                    str(asset_path),
                    str(manifest_p),
                    data_mode=DataMode.SIMULATION_DERIVED,
                )
                is_verified = True
            except Exception as exc:
                raw_dmode = data.get("data_mode")
                if raw_dmode == "simulation_derived":
                    raw_dmode = DataMode.UNKNOWN_UNVERIFIED.value
                try:
                    fallback_dmode = DataMode.from_str(raw_dmode or DataMode.ANALYTICAL_MOCK.value)
                except ValueError:
                    fallback_dmode = DataMode.UNKNOWN_UNVERIFIED
                declared_sim = (
                    (data.get("simulation") or {}).get("name")
                    or (data.get("simulation_metadata") or {}).get("simulation")
                    or (data.get("provenance") or {}).get("simulation")
                    or manifest_p.stem
                )
                declared_snap = (
                    (data.get("simulation") or {}).get("snapshot")
                    or (data.get("simulation_metadata") or {}).get("snapshot")
                )
                declared_sub = (
                    (data.get("simulation") or {}).get("subhalo_id")
                    or (data.get("simulation_metadata") or {}).get("subhalo_id")
                )
                v_status_enum, _, _ = verify_simulation_asset(str(asset_path), str(manifest_p))
                source_prov = SourceProvenance(
                    data_mode=fallback_dmode,
                    source_name=str(declared_sim),
                    source_id=declared_sub,
                    snapshot=declared_snap,
                    redshift=data.get("redshift"),
                    verification_status=(
                        VerificationStatus.INVALID
                        if v_status_enum == VerificationStatus.INVALID and asset_path.exists()
                        else VerificationStatus.DECLARED
                    ),
                    parent_provenance={"verification_note": str(exc)},
                )

            geom_src = data.get("geometry_source") or (
                "simulation_derived" if is_verified else "procedural_illustrative"
            )
            exec_prov = ExecutionProvenance(
                execution_mode=ExecutionMode.PRECOMPUTED_CACHED,
                engine="SpecSynth 3D Asset Store",
                endpoint=endpoint,
                input_fingerprint=f"galaxy3d:{galaxy_id}:{coord_frame}",
                parameters_applied={"coordinate_frame": coord_frame, "max_particles": max_particles},
            )
            payload = {
                "galaxy_id": data.get("galaxy_id", galaxy_id),
                "geometry_source": geom_src,
                "coordinate_frame": coord_frame,
                "center_of_mass_kpc": data.get("center_of_mass_kpc"),
                "half_mass_radius_kpc": data.get("half_mass_radius_kpc"),
                "total_stellar_mass_msun": data.get("total_stellar_mass_msun"),
                "particle_counts": data.get("particle_counts"),
                "simulation_metadata": data.get("simulation_metadata"),
                "total_particles": data.get("total_particles"),
                "status": "LOADED_FROM_SNAPSHOT" if is_verified else "LOADED_UNVERIFIED",
            }
            return self._seal_contract(
                result_id=f"galaxy3d:{payload['galaxy_id']}:{coord_frame}",
                quantity_name="galaxy_3d_morphology",
                physical_units="kpc; M_sun",
                coordinate_frame=coord_frame,
                source_provenance=source_prov,
                execution_provenance=exec_prov,
                payload=payload,
                methods_config={"manifest": manifest_p.name, "coordinate_frame": coord_frame},
            )

        # 2. Check Perandam reference catalogs (explicit entries only)
        for cat_name in ("tng_100_calibration.json", "tng_goods_s_mock_508.json"):
            cat_path = REPO_ROOT / "perandam-psi" / "src" / "data" / cat_name
            if not cat_path.exists():
                continue
            try:
                cat_data = json.loads(cat_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            for g in cat_data.get("galaxies", []):
                if str(g.get("id", "")).lower() == galaxy_id.lower():
                    g3d = g.get("galaxy3d") or {}
                    geom_src = g3d.get("geometry_source") or "procedural_illustrative"
                    declared_sim = (g.get("provenance") or {}).get("simulation") or cat_data.get("title") or cat_name
                    source_prov = SourceProvenance.declare_unverified(
                        data_mode=DataMode.ANALYTICAL_MOCK,
                        source_name=str(declared_sim),
                        source_id=g.get("subhalo_id"),
                        snapshot=g.get("snapshot"),
                        redshift=g.get("redshift"),
                    )
                    exec_prov = ExecutionProvenance(
                        execution_mode=ExecutionMode.PRECOMPUTED_CACHED,
                        engine="Perandam Reference Catalog Store",
                        endpoint=endpoint,
                        input_fingerprint=f"galaxy3d:{g['id']}:{coord_frame}",
                        parameters_applied={"coordinate_frame": coord_frame},
                    )
                    log_mstar = g.get("log_mstar")
                    payload = {
                        "galaxy_id": g["id"],
                        "geometry_source": geom_src,
                        "coordinate_frame": coord_frame,
                        "center_of_mass_kpc": g3d.get("center_of_mass_kpc"),
                        "half_mass_radius_kpc": g3d.get("half_mass_radius_kpc"),
                        "total_stellar_mass_msun": (10 ** log_mstar) if log_mstar is not None else None,
                        "components": g3d.get("components"),
                        "status": "LOADED_FROM_CATALOG",
                    }
                    return self._seal_contract(
                        result_id=f"galaxy3d:{g['id']}:{coord_frame}",
                        quantity_name="galaxy_3d_morphology",
                        physical_units="kpc; M_sun",
                        coordinate_frame=coord_frame,
                        source_provenance=source_prov,
                        execution_provenance=exec_prov,
                        payload=payload,
                        methods_config={"catalog_file": cat_name, "coordinate_frame": coord_frame},
                    )

        return {"error": f"3D galaxy model '{galaxy_id}' not found in verified manifests or catalogs."}

    def _tool_get_evolution_track(self, args: Dict[str, Any]) -> Dict[str, Any]:
        galaxy_id = args.get("galaxy_id")
        if not galaxy_id or not str(galaxy_id).strip():
            return {"error": "specsynth_get_evolution_track requires a non-empty 'galaxy_id'."}
        galaxy_id = str(galaxy_id).strip()
        endpoint = args.get("_endpoint")
        data_mode = args.get("data_mode")
        if str(data_mode or "").strip().lower() == "live_computation":
            return {
                "error": (
                    "F-04 Error: 'live_computation' is an execution mode, not a valid DataMode source classification. "
                    "Use ExecutionMode.LIVE_BACKEND instead."
                )
            }

        is_sim_request = (
            data_mode == "simulation_derived"
            or "subhalo" in galaxy_id.lower()
            or "sublink" in galaxy_id.lower()
            or galaxy_id in ("424601", "tng100_subhalo_424601", "TNG-SUBLINK-424601")
        )

        # 1. Verified on-disk SubLink merger tree
        if is_sim_request and data_mode != "illustrative_demo":
            sublink_manifest = REPO_ROOT / "sample_models" / "evolution" / "tng100_subhalo_424601_sublink_manifest.json"
            sublink_tree = REPO_ROOT / "sample_models" / "evolution" / "tng100_subhalo_424601_sublink_tree.json"
            if not sublink_tree.exists() or not sublink_manifest.exists():
                if data_mode == "simulation_derived":
                    return {"error": "Cannot assert simulation_derived evolution track: verified SubLink asset/manifest missing."}
            else:
                try:
                    source_prov = SourceProvenance.from_verified_asset(
                        str(sublink_tree),
                        str(sublink_manifest),
                        data_mode=DataMode.SIMULATION_DERIVED,
                    )
                    from specsynth.evolution import build_tng_sublink_track
                    track = build_tng_sublink_track(subhalo_id=int(source_prov.source_id or 424601))
                    track_dict = track.to_dict()
                    exec_prov = ExecutionProvenance(
                        execution_mode=ExecutionMode.PRECOMPUTED_CACHED,
                        engine="SpecSynth SubLink Merger Tree Provider",
                        endpoint=endpoint,
                        input_fingerprint=f"evolution:{track_dict.get('galaxy_id', galaxy_id)}",
                        parameters_applied={},
                    )
                    return self._seal_contract(
                        result_id=f"evolution:{track_dict.get('galaxy_id', galaxy_id)}",
                        quantity_name="galaxy_evolution_track",
                        physical_units="M_sun; M_sun/yr; kpc; Gyr",
                        source_provenance=source_prov,
                        execution_provenance=exec_prov,
                        payload=track_dict,
                        methods_config={"manifest": sublink_manifest.name, "tree_type": "SubLink"},
                    )
                except Exception as exc:
                    if data_mode == "simulation_derived":
                        return {"error": f"Failed operative SubLink verification: {exc}"}

        # 2. Bundled tracks in perandam-psi/src/data/evolution_tracks.json (fail closed to declared mock/demo)
        tracks_file = REPO_ROOT / "perandam-psi" / "src" / "data" / "evolution_tracks.json"
        if tracks_file.exists():
            try:
                manifest = json.loads(tracks_file.read_text(encoding="utf-8"))
                tracks = manifest.get("tracks", {})
                for tid, trk in tracks.items():
                    if tid.lower() == galaxy_id.lower() or str(trk.get("galaxy_id", "")).lower() == galaxy_id.lower():
                        req_mode = str(data_mode or "").strip().lower()
                        mode = DataMode.ILLUSTRATIVE_DEMO if req_mode == "illustrative_demo" else DataMode.ANALYTICAL_MOCK
                        src_name = "Illustrative Evolution Model" if mode == DataMode.ILLUSTRATIVE_DEMO else "Synthetic Evolution Suite"
                        source_prov = SourceProvenance.declare_unverified(
                            data_mode=mode,
                            source_name=src_name,
                            source_id=trk.get("subhalo_id"),
                        )
                        exec_prov = ExecutionProvenance(
                            execution_mode=ExecutionMode.PRECOMPUTED_CACHED,
                            engine="Perandam Evolution Store",
                            endpoint=endpoint,
                            input_fingerprint=f"evolution:{trk.get('galaxy_id', galaxy_id)}",
                            parameters_applied={},
                        )
                        payload = dict(trk)
                        return self._seal_contract(
                            result_id=f"evolution:{payload.get('galaxy_id', galaxy_id)}",
                            quantity_name="galaxy_evolution_track",
                            physical_units="M_sun; M_sun/yr; kpc; Gyr",
                            source_provenance=source_prov,
                            execution_provenance=exec_prov,
                            payload=payload,
                            methods_config={"catalog_file": tracks_file.name},
                        )
            except Exception as exc:
                logger.warning("Error reading evolution tracks file: %s", exc)

        return {"error": f"Evolutionary track '{galaxy_id}' not found."}

    def _tool_query_hypotheses(self, args: Dict[str, Any]) -> Dict[str, Any]:
        min_sigma = float(args.get("min_sigma", 2.0))
        limit = int(args.get("limit", 5))

        cat_path = REPO_ROOT / "perandam-psi" / "src" / "data" / "tng_goods_s_mock_508.json"
        if cat_path.exists():
            try:
                with open(cat_path, "r", encoding="utf-8") as f:
                    cat = json.load(f)
                candidates = []
                for g in cat.get("galaxies", []):
                    prof = g.get("discovery_profile")
                    if prof and prof.get("rarity_sigma", 0) >= min_sigma:
                        candidates.append({
                            "galaxy_id": g.get("id"),
                            "redshift": g.get("redshift"),
                            "log_mstar": g.get("log_mstar"),
                            "profile": prof,
                        })
                        if len(candidates) >= limit:
                            break
                return {
                    "total_discovered": len(candidates),
                    "candidates": candidates,
                }
            except Exception as exc:
                return {"error": f"Failed to query hypotheses: {str(exc)}"}

        return {"error": f"Discovery catalog not found: {cat_path}"}

    def _tool_check_bridge_status(self, args: Dict[str, Any]) -> Dict[str, Any]:
        host = args.get("host", "http://127.0.0.1:8000")
        try:
            from urllib.parse import urlparse
            import urllib.request
            parsed = urlparse(host)
            if parsed.hostname not in ("localhost", "127.0.0.1", "::1", "[::1]"):
                return {"error": f"Restricted host '{parsed.hostname}'. Bridge check is restricted to local loopback."}
            req = urllib.request.Request(f"{host}/api/health", headers={"User-Agent": "specsynth-mcp"})
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return {"status": "ONLINE", "details": data}
        except Exception as exc:
            return {"status": "OFFLINE", "message": str(exc)}

    def _tool_run_sentry_audit(self, args: Dict[str, Any]) -> Dict[str, Any]:
        explicit_base = args.get("base")
        endpoint = args.get("_endpoint")
        size = int(args.get("sample_size", 10000))
        zarr_base, zarr_err = self._resolve_zarr_base(explicit_base)
        if zarr_base is None:
            return {"error": zarr_err}

        try:
            report = tool_run_sentry_audit(base=str(zarr_base), sample_size=size)
        except Exception as exc:
            return {"error": f"Sentry audit failed on Zarr store '{zarr_base}': {exc}"}

        ssp_model: Optional[str] = None
        try:
            import zarr
            ssp_dir = zarr_base / "ssp.zarr"
            if ssp_dir.exists():
                g_ssp = zarr.open_group(str(ssp_dir), mode="r")
                ssp_model = g_ssp.attrs.get("model")
        except Exception:
            pass

        dmode = DataMode.ANALYTICAL_MOCK if str(ssp_model).lower() == "toy" else DataMode.CACHED_REFERENCE
        source_prov = SourceProvenance.declare_unverified(
            data_mode=dmode,
            source_name=f"specsynth_zarr:{zarr_base.name}",
        )
        exec_prov = ExecutionProvenance(
            execution_mode=ExecutionMode.LIVE_BACKEND,
            engine="SpecSynth Scientific Sentry Engine",
            endpoint=endpoint,
            input_fingerprint=f"audit:{zarr_base.name}:n={size}",
            parameters_applied={"sample_size": size, "base_dir": zarr_base.name},
        )
        payload = {
            **report,
            "base_dir": zarr_base.name,
        }
        return self._seal_contract(
            result_id=f"sentry_audit:{zarr_base.name}",
            quantity_name="sentry_qa_audit_report",
            physical_units="count; percent",
            source_provenance=source_prov,
            execution_provenance=exec_prov,
            payload=payload,
            methods_config={"base_dir": zarr_base.name, "sample_size": size, "ssp_model": ssp_model},
        )

    def _tool_remediate_catalog(self, args: Dict[str, Any]) -> Dict[str, Any]:
        if not args.get("confirm_destructive"):
            return {
                "error": "Destructive operation aborted: 'confirm_destructive': true is required to execute catalog remediation."
            }
        base = args.get("base") or str(REPO_ROOT / "run")
        out_csv = args.get("output_csv", "clean_catalog.csv")
        return tool_clean_catalog(base=base, output_path=out_csv)

    def _tool_get_system_info(self, args: Dict[str, Any]) -> Dict[str, Any]:
        info = tool_get_system_info()
        if isinstance(info, dict):
            if "cpu_count_logical" in info and "cpu_threads" not in info:
                info["cpu_threads"] = info["cpu_count_logical"]
            if "total_ram_gb" in info and "ram_total_gb" not in info:
                info["ram_total_gb"] = info["total_ram_gb"]
        return info

    def _tool_load_tng_demo(self, args: Dict[str, Any]) -> Dict[str, Any]:
        tng_path = REPO_ROOT / "data" / "examples" / "tng_sample" / "sample_catalog.parquet"
        if not tng_path.exists():
            tng_path = Path("data/examples/tng_sample/sample_catalog.parquet")
        if not tng_path.exists():
            return {"error": f"TNG sample catalog not found at {tng_path}"}
        
        try:
            import pyarrow.parquet as pq
            table = pq.read_table(str(tng_path))
            n_total = table.num_rows
            limit = min(int(args.get("limit", 5)), 50)
            
            sample_data = []
            cols = table.column_names
            pydict = table.slice(0, limit).to_pydict()
            for i in range(min(limit, n_total)):
                row = {c: pydict[c][i] for c in cols if not isinstance(pydict[c][i], (list, tuple)) or len(pydict[c][i]) < 10}
                sample_data.append(row)

            manifest_path = REPO_ROOT / "paper" / "benchmark_manifest_tng_jwst.json"
            if not manifest_path.exists():
                manifest_path = Path("paper/benchmark_manifest_tng_jwst.json")
            validation_status = "VERIFIED_FSPS_NIRCAM" if manifest_path.exists() else "AVAILABLE"

            return {
                "dataset": "IllustrisTNG -> JWST NIRCam Scientific Validation Sample",
                "total_galaxies": n_total,
                "columns": cols,
                "validation_status": validation_status,
                "sample_galaxies": sample_data,
            }
        except Exception as e:
            return {"error": f"Failed to read TNG sample: {str(e)}"}

    # JSON-RPC Dispatcher
    def handle_request(self, req: Dict[str, Any]) -> Dict[str, Any]:
        msg_id = req.get("id")
        method = req.get("method")
        params = req.get("params", {})

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": self.server_info,
                    "capabilities": {"tools": {}},
                },
            }

        elif method == "notifications/initialized":
            return {}  # Notifications don't require response

        elif method == "tools/list":
            tools_list = [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "inputSchema": t["inputSchema"],
                    "annotations": t.get("annotations", {}),
                }
                for t in self.tools.values()
            ]
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": tools_list}}

        elif method == "tools/call":
            raw_name = params.get("name")
            resolved_name = resolve_tool_name(raw_name) if raw_name else None
            name = raw_name if raw_name in self.tools else resolved_name
            args = params.get("arguments", {})
            if not name or name not in self.tools:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {raw_name}"},
                }

            try:
                res = self.tools[name]["handler"](args)
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2, default=str)}]
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32000, "message": str(exc)},
                }

        else:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method '{method}' not found"},
            }

    def run_stdio(self, stdin: Optional[TextIO] = None, stdout: Optional[TextIO] = None) -> None:
        """Run the MCP server listening on stdin, responding to stdout."""
        in_stream = stdin if stdin is not None else sys.stdin
        out_stream = stdout if stdout is not None else sys.stdout

        for line in in_stream:
            line = line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
                resp = self.handle_request(req)
                if resp:
                    out_stream.write(json.dumps(resp) + "\n")
                    out_stream.flush()
            except json.JSONDecodeError:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Parse error"},
                }
                out_stream.write(json.dumps(err_resp) + "\n")
                out_stream.flush()


def _run_fallback_jsonrpc(stdin: Optional[TextIO] = None, stdout: Optional[TextIO] = None) -> None:
    """Lightweight zero-dependency JSON-RPC stdio fallback loop."""
    server = SpecsynthMCPServer()
    server.run_stdio(stdin=stdin, stdout=stdout)


def create_fastmcp_server():
    """Create and configure a FastMCP server instance with M8ven safety annotations."""
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    mcp = FastMCP("specsynth-mcp")
    server = SpecsynthMCPServer()

    for name, tool_info in server.tools.items():
        ann = tool_info.get("annotations", {})
        annotations = ToolAnnotations(
            readOnlyHint=ann.get("readOnlyHint", True),
            destructiveHint=ann.get("destructiveHint", False),
            idempotentHint=ann.get("idempotentHint", True),
            openWorldHint=ann.get("openWorldHint", False),
        )

        handler = tool_info["handler"]

        def _make_tool_fn(h=handler):
            def tool_fn(**kwargs):
                res = h(kwargs)
                return json.dumps(res, indent=2, default=str)
            return tool_fn

        fn = _make_tool_fn()
        fn.__name__ = name
        fn.__doc__ = tool_info["description"]
        mcp.tool(name=name, description=tool_info["description"], annotations=annotations)(fn)

    return mcp


def run_mcp_server(mode: str = "auto", stdin: Optional[TextIO] = None, stdout: Optional[TextIO] = None) -> None:
    """
    Launch SpecSynth MCP Server in FastMCP or zero-dependency fallback mode.
    
    Modes:
      - 'auto': Attempts FastMCP; falls back to _run_fallback_jsonrpc() if mcp is unavailable.
      - 'fastmcp': Requires FastMCP library.
      - 'fallback': Direct zero-dependency stdio JSON-RPC.
    """
    if mode in ("auto", "fastmcp"):
        try:
            mcp = create_fastmcp_server()
            mcp.run()
            return
        except (ImportError, Exception) as exc:
            if mode == "fastmcp":
                raise
            logger.debug("FastMCP unavailable (%s), running zero-dependency fallback", exc)

    _run_fallback_jsonrpc(stdin=stdin, stdout=stdout)


def main() -> None:
    run_mcp_server(mode="auto")


if __name__ == "__main__":
    main()
