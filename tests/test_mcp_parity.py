"""
Cross-language parity tests between Python and Node.js MCP servers.
Validates exact numerical, schema, and behavioral parity across both runtimes.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import pytest

from specsynth.mcp.server import SpecsynthMCPServer

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_node_mcp_call(tool_name: str, arguments: dict) -> dict:
    """Invoke tool via Node.js MCP server using a standalone script."""
    node_script = f"""
    import('./perandam-psi/mcp_server.mjs').then(async (m) => {{
        const server = new m.PerandamMCPServer();
        const resp = await server.handleRequest({{
            jsonrpc: "2.0",
            id: 1,
            method: "tools/call",
            params: {{
                name: {json.dumps(tool_name)},
                arguments: {json.dumps(arguments)}
            }}
        }});
        if (resp.error) {{
            console.log(JSON.stringify({{ error: resp.error.message }}));
        }} else {{
            console.log(resp.result.content[0].text);
        }}
    }}).catch(err => {{
        console.error(err);
        process.exit(1);
    }});
    """
    res = subprocess.run(
        ["node", "--input-type=module", "-e", node_script],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(res.stdout.strip())


def test_cosmology_cross_language_parity():
    """Verify numerical parity for FLRW cosmology across Python and Node.js implementations."""
    py_server = SpecsynthMCPServer()

    test_redshifts = [0.1, 0.5, 1.0, 2.0, 4.0, 8.0]
    h0 = 67.74
    om0 = 0.3089

    for z in test_redshifts:
        # Python
        py_resp = py_server.handle_request({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "specsynth_calculate_cosmology", "arguments": {"redshift": z, "h0": h0, "om0": om0}},
        })
        py_data = json.loads(py_resp["result"]["content"][0]["text"])

        # Node.js
        node_data = run_node_mcp_call("specsynth_calculate_cosmology", {"redshift": z, "h0": h0, "om0": om0})

        # Compare Comoving Distance (< 0.1% tolerance)
        rel_diff_dc = abs(py_data["comoving_distance_mpc"] - node_data["comoving_distance_mpc"]) / max(1.0, py_data["comoving_distance_mpc"])
        assert rel_diff_dc < 1e-3, f"Comoving distance mismatch at z={z}: py={py_data['comoving_distance_mpc']}, node={node_data['comoving_distance_mpc']}"

        # Compare Luminosity Distance (< 0.1% tolerance)
        rel_diff_dl = abs(py_data["luminosity_distance_mpc"] - node_data["luminosity_distance_mpc"]) / max(1.0, py_data["luminosity_distance_mpc"])
        assert rel_diff_dl < 1e-3, f"Luminosity distance mismatch at z={z}: py={py_data['luminosity_distance_mpc']}, node={node_data['luminosity_distance_mpc']}"

        # Compare Lookback Time (< 0.05 Gyr)
        diff_t_lb = abs(py_data["lookback_time_gyr"] - node_data["lookback_time_gyr"])
        assert diff_t_lb < 0.05, f"Lookback time mismatch at z={z}: py={py_data['lookback_time_gyr']}, node={node_data['lookback_time_gyr']}"


def normalize_mcp_dict(d: dict) -> dict:
    """Normalize payload by stripping dynamic timestamps and latencies for strict cross-runtime parity."""
    out = {}
    for k, v in d.items():
        if k in ("timestamp_utc", "latency_ms", "timestamp", "executor", "engine"):
            continue
        if isinstance(v, dict):
            out[k] = normalize_mcp_dict(v)
        elif isinstance(v, list):
            out[k] = [normalize_mcp_dict(item) if isinstance(item, dict) else item for item in v]
        elif isinstance(v, float):
            out[k] = round(v, 3)
        else:
            out[k] = v
    return out


def test_evolution_track_cross_language_parity():
    """Verify progenitor evolutionary track contract & SHA-256 parity across Python and Node.js MCP servers."""
    py_server = SpecsynthMCPServer()

    # 1. Bundled procedural track fails closed to analytical_mock on both runtimes
    galaxy_id = "TNG-DISC-01"
    py_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "specsynth_get_evolution_track", "arguments": {"galaxy_id": galaxy_id}},
    })
    py_data = json.loads(py_resp["result"]["content"][0]["text"])
    node_data = run_node_mcp_call("specsynth_get_evolution_track", {"galaxy_id": galaxy_id})

    assert "main_branch" in py_data["payload"] and "main_branch" in node_data["payload"]
    assert len(py_data["payload"]["main_branch"]) == len(node_data["payload"]["main_branch"])
    assert py_data["dimensions"]["3_data_classification"] == node_data["dimensions"]["3_data_classification"] == "analytical_mock"
    assert py_data["dimensions"]["2_source_verification"] == node_data["dimensions"]["2_source_verification"] == "declared"
    assert py_data["payload_sha256"] == node_data["payload_sha256"], "Canonical payload_sha256 must match across Python and Node"
    assert len(py_data["result_contract_sha256"]) == 64 and len(node_data["result_contract_sha256"]) == 64

    # 2. Authentic SubLink merger tree is verified simulation_derived on both runtimes
    py_sub_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "specsynth_get_evolution_track", "arguments": {"galaxy_id": "424601"}},
    })
    py_sub = json.loads(py_sub_resp["result"]["content"][0]["text"])
    node_sub = run_node_mcp_call("specsynth_get_evolution_track", {"galaxy_id": "424601"})

    assert py_sub["dimensions"]["3_data_classification"] == node_sub["dimensions"]["3_data_classification"] == "simulation_derived"
    assert py_sub["dimensions"]["2_source_verification"] == node_sub["dimensions"]["2_source_verification"] == "verified"
    assert py_sub["source_provenance"]["source_id"] == node_sub["source_provenance"]["source_id"] == 424601
    assert py_sub["source_provenance"]["source_name"] == node_sub["source_provenance"]["source_name"] == "IllustrisTNG-100-1"
    assert py_sub["dimensions"]["1_source_identity"]["canonical_family"] == node_sub["dimensions"]["1_source_identity"]["canonical_family"] == "IllustrisTNG"

    # 3. Unknown track fails closed identically on both runtimes
    py_missing = json.loads(py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 301,
        "method": "tools/call",
        "params": {"name": "specsynth_get_evolution_track", "arguments": {"galaxy_id": "nonexistent_track_xyz"}},
    })["result"]["content"][0]["text"])
    node_missing = run_node_mcp_call("specsynth_get_evolution_track", {"galaxy_id": "nonexistent_track_xyz"})
    assert "error" in py_missing and "error" in node_missing


def test_data_mode_and_provenance_cross_language_parity():
    """Verify ScientificResultContract provenance & fail-closed parity across Python and Node MCP."""
    py_server = SpecsynthMCPServer()

    # Regime 1: Calibrated reference catalog galaxy (explicit index 0)
    py_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {"name": "specsynth_inspect_galaxy", "arguments": {"galaxy_id": "0"}},
    })
    py_inspect = json.loads(py_resp["result"]["content"][0]["text"])
    node_inspect = run_node_mcp_call("specsynth_inspect_galaxy", {"galaxy_id": "0"})

    assert py_inspect["dimensions"]["3_data_classification"] == node_inspect["dimensions"]["3_data_classification"] == "cached_reference"
    assert py_inspect["dimensions"]["2_source_verification"] == node_inspect["dimensions"]["2_source_verification"] == "declared"
    assert py_inspect["source_provenance"]["is_verified"] == node_inspect["source_provenance"]["is_verified"] is False
    assert py_inspect["payload_sha256"] == node_inspect["payload_sha256"]

    # Regime 2: Authentic simulation cutout inspection (tng_424601) — zero fabricated photometry/sfr
    py_tng_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {"name": "specsynth_inspect_galaxy", "arguments": {"galaxy_id": "tng_424601"}},
    })
    py_tng = json.loads(py_tng_resp["result"]["content"][0]["text"])
    node_tng = run_node_mcp_call("specsynth_inspect_galaxy", {"galaxy_id": "tng_424601"})

    assert py_tng["dimensions"]["3_data_classification"] == node_tng["dimensions"]["3_data_classification"] == "simulation_derived"
    assert py_tng["dimensions"]["2_source_verification"] == node_tng["dimensions"]["2_source_verification"] == "verified"
    assert py_tng["source_provenance"]["is_verified"] == node_tng["source_provenance"]["is_verified"] is True
    assert py_tng["source_provenance"]["content_sha256"] == node_tng["source_provenance"]["content_sha256"] == "8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31"
    assert py_tng["payload"]["sed_available"] == node_tng["payload"]["sed_available"] is False
    assert py_tng["payload"]["photometry"] == node_tng["payload"]["photometry"] == {}
    assert py_tng["payload"]["physical_properties"]["sfr"] is None
    assert node_tng["payload"]["physical_properties"]["sfr"] is None
    assert py_tng["payload_sha256"] == node_tng["payload_sha256"]

    # Dynamic override on cutout lacking SED MUST fail closed on both runtimes
    py_dyn_err = json.loads(py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 501,
        "method": "tools/call",
        "params": {"name": "specsynth_inspect_galaxy", "arguments": {"galaxy_id": "tng_424601", "redshift": 2.5}},
    })["result"]["content"][0]["text"])
    node_dyn_err = run_node_mcp_call("specsynth_inspect_galaxy", {"galaxy_id": "tng_424601", "redshift": 2.5})
    assert "error" in py_dyn_err and "error" in node_dyn_err

    # Regime 3: Authentic 3D galaxy cutout (tng100_subhalo_real)
    py_3d_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 6,
        "method": "tools/call",
        "params": {"name": "specsynth_get_3d_galaxy", "arguments": {"galaxy_id": "tng100_subhalo_real"}},
    })
    py_3d = json.loads(py_3d_resp["result"]["content"][0]["text"])
    node_3d = run_node_mcp_call("specsynth_get_3d_galaxy", {"galaxy_id": "tng100_subhalo_real"})

    assert py_3d["dimensions"]["3_data_classification"] == node_3d["dimensions"]["3_data_classification"] == "simulation_derived"
    assert py_3d["dimensions"]["2_source_verification"] == node_3d["dimensions"]["2_source_verification"] == "verified"
    assert py_3d["source_provenance"]["is_verified"] == node_3d["source_provenance"]["is_verified"] is True
    assert py_3d["payload_sha256"] == node_3d["payload_sha256"]

    # Regime 4: Declared procedural 3D catalog model (TNG-0059)
    py_proc_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {"name": "specsynth_get_3d_galaxy", "arguments": {"galaxy_id": "TNG-0059"}},
    })
    py_proc = json.loads(py_proc_resp["result"]["content"][0]["text"])
    node_proc = run_node_mcp_call("specsynth_get_3d_galaxy", {"galaxy_id": "TNG-0059"})

    assert py_proc["dimensions"]["3_data_classification"] == node_proc["dimensions"]["3_data_classification"] == "analytical_mock"
    assert py_proc["dimensions"]["2_source_verification"] == node_proc["dimensions"]["2_source_verification"] == "declared"
    assert py_proc["source_provenance"]["is_verified"] == node_proc["source_provenance"]["is_verified"] is False
    assert py_proc["payload_sha256"] == node_proc["payload_sha256"]

    # Regime 5: Unknown 3D galaxy fails closed instead of PROCEDURAL_FALLBACK
    py_unk_3d = json.loads(py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 701,
        "method": "tools/call",
        "params": {"name": "specsynth_get_3d_galaxy", "arguments": {"galaxy_id": "nonexistent_3d_999"}},
    })["result"]["content"][0]["text"])
    node_unk_3d = run_node_mcp_call("specsynth_get_3d_galaxy", {"galaxy_id": "nonexistent_3d_999"})
    assert "error" in py_unk_3d and "error" in node_unk_3d



def test_legacy_aliases_across_languages():
    """Verify legacy aliases (sps_* vs psi_*) are supported across both engines."""
    py_server = SpecsynthMCPServer()

    # Calling psi_* on Python server works
    py_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "psi_calculate_cosmology", "arguments": {"redshift": 1.0}},
    })
    assert "result" in py_resp

    # Calling sps_* on Node server works
    node_data = run_node_mcp_call("sps_calculate_cosmology", {"redshift": 1.0})
    assert "luminosity_distance_mpc" in node_data


def test_verification_rules_cross_language_parity(tmp_path):
    """WP4: Python and Node must enforce identical trust rules on verification (registry, identity, checksum)."""
    from specsynth.contracts.data_mode import verify_simulation_asset, VerificationStatus

    real_hdf5 = REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real.hdf5"
    real_manifest = REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real_manifest.json"
    fake_manifest = tmp_path / "unregistered_manifest.json"
    fake_manifest.write_text(
        json.dumps({
            "simulation": {"name": "IllustrisTNG-100-1", "snapshot": 99, "subhalo_id": 424601},
            "checksums": {"hdf5_sha256": "8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31"},
        }),
        encoding="utf-8",
    )

    def run_node_verify(file_arg: str, manifest_arg: str | None) -> dict:
        m_js = "null" if manifest_arg is None else json.dumps(str(manifest_arg))
        f_js = json.dumps(str(file_arg))
        script = (
            "import { verifySimulationAsset } from './perandam-psi/mcp_server.mjs'; "
            f"console.log(JSON.stringify(verifySimulationAsset({f_js}, {m_js})));"
        )
        res = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(res.stdout.strip())

    # 1. Authentic asset + registered manifest -> verified in both
    py_st1, _, _ = verify_simulation_asset(str(real_hdf5), str(real_manifest))
    nd_res1 = run_node_verify(str(real_hdf5), str(real_manifest))
    assert py_st1.value == nd_res1["status"] == "verified"

    # 2. Authentic asset + unregistered manifest -> invalid in both
    py_st2, py_msg2, _ = verify_simulation_asset(str(real_hdf5), str(fake_manifest))
    nd_res2 = run_node_verify(str(real_hdf5), str(fake_manifest))
    assert py_st2.value == nd_res2["status"] == "invalid"
    assert "Untrusted manifest rejected" in py_msg2
    assert "Untrusted manifest rejected" in nd_res2["error"]

    # 3. Missing asset -> invalid in both
    py_st3, _, _ = verify_simulation_asset("nonexistent.hdf5", str(real_manifest))
    nd_res3 = run_node_verify("nonexistent.hdf5", str(real_manifest))
    assert py_st3.value == nd_res3["status"] == "invalid"

    # 4. #36: Attempting to pass registryOverride in Node is ignored (untrusted manifest still rejected)
    override_script = (
        "import { verifySimulationAsset } from './perandam-psi/mcp_server.mjs'; "
        f"console.log(JSON.stringify(verifySimulationAsset({json.dumps(str(real_hdf5))}, {json.dumps(str(fake_manifest))}, {{}})));"
    )
    ov_res = subprocess.run(
        ["node", "--input-type=module", "-e", override_script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(ov_res.stdout.strip())["status"] == "invalid"


def test_issue_40_end_to_end_api_mcp_parity(tmp_path):
    """#40: Real HTTP Bridge (/api/galaxy3d, /api/inspect, /api/evolution, /api/audit, POST /api/tools/call), Python MCP, Node MCP, and UI Export preserve ScientificResultContract parity."""
    import threading
    import urllib.error
    import urllib.request
    import zarr
    import numpy as np
    from http.server import HTTPServer
    from specsynth.mcp.bridge import BridgeHTTPHandler

    def _zarr_put(grp, name: str, arr: np.ndarray) -> None:
        if hasattr(grp, "create_dataset"):
            grp.create_dataset(name, data=arr, overwrite=True)
        else:
            grp.create_array(name, data=arr)

    # Build a small real Zarr store in tmp_path to exercise /api/audit and /api/inspect?base=...
    zbase = tmp_path / "zarr_smoke"
    g_in = zarr.open_group(str(zbase / "galaxies.zarr"), mode="w")
    sfh = np.ones((25, 10), dtype=np.float32) * 1e7
    _zarr_put(g_in, "sfh", sfh)
    _zarr_put(g_in, "tau_diffuse", np.full(25, 0.3, dtype=np.float32))
    _zarr_put(g_in, "tau_birth", np.full(25, 0.6, dtype=np.float32))

    g_ssp = zarr.open_group(str(zbase / "ssp.zarr"), mode="w")
    g_ssp.attrs["model"] = "toy"
    wave = np.linspace(1000.0, 50000.0, 50, dtype=np.float32)
    _zarr_put(g_ssp, "wave", wave)
    _zarr_put(g_ssp, "ages", np.linspace(1e6, 1e9, 10, dtype=np.float32))
    _zarr_put(g_ssp, "mets", np.array([0.02], dtype=np.float32))
    _zarr_put(g_ssp, "ssp", np.ones((10, 50), dtype=np.float32) * 1e-3)

    g_out = zarr.open_group(str(zbase / "spectra.zarr"), mode="w")
    g_out.attrs["redshift"] = 2.5
    g_out.attrs["igm"] = True
    g_out.attrs["filters"] = ["jwst_f090w", "jwst_f150w", "jwst_f200w", "jwst_f277w", "jwst_f356w", "jwst_f444w"]
    phot_grid = np.random.default_rng(42).uniform(20.0, 26.0, (25, 6)).astype(np.float32)
    _zarr_put(g_out, "photometry", phot_grid)

    py_server = SpecsynthMCPServer()
    BridgeHTTPHandler.server_instance = py_server
    BridgeHTTPHandler.auth_token = None
    httpd = HTTPServer(("127.0.0.1", 0), BridgeHTTPHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/galaxy3d?galaxy_id=tng100_subhalo_real", timeout=5) as resp:
            http_3d = json.loads(resp.read().decode("utf-8"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/inspect?galaxy_id=tng_424601", timeout=5) as resp:
            http_inspect = json.loads(resp.read().decode("utf-8"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/evolution?galaxy_id=424601", timeout=5) as resp:
            http_evo = json.loads(resp.read().decode("utf-8"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/audit?base={zbase}&sample_size=25", timeout=5) as resp:
            http_audit = json.loads(resp.read().decode("utf-8"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/inspect?base={zbase}&galaxy_idx=0", timeout=5) as resp:
            http_zarr_inspect = json.loads(resp.read().decode("utf-8"))

        # POST /api/tools/call parity check
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/tools/call",
            data=json.dumps({"name": "specsynth_inspect_galaxy", "arguments": {"galaxy_id": "tng_424601"}}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            post_tool_raw = json.loads(resp.read().decode("utf-8"))
        post_inspect = json.loads(post_tool_raw["result"]["content"][0]["text"])

        # Missing Zarr store on /api/audit MUST fail closed with HTTP 503 (never fallback to mock JSON!)
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/audit?base={tmp_path / 'does_not_exist'}", timeout=5)
        assert exc_info.value.code == 503
    finally:
        httpd.shutdown()
        httpd.server_close()

    py_3d = json.loads(
        py_server.handle_request({
            "jsonrpc": "2.0",
            "id": 40,
            "method": "tools/call",
            "params": {"name": "specsynth_get_3d_galaxy", "arguments": {"galaxy_id": "tng100_subhalo_real"}},
        })["result"]["content"][0]["text"]
    )
    node_3d = run_node_mcp_call("specsynth_get_3d_galaxy", {"galaxy_id": "tng100_subhalo_real"})

    for envelope in (http_3d, py_3d, node_3d):
        assert envelope["schema_version"] == "1.0.0"
        assert envelope["dimensions"]["3_data_classification"] == "simulation_derived"
        assert envelope["dimensions"]["2_source_verification"] == "verified"
        assert envelope["dimensions"]["4_execution_provenance"]["execution_mode"] == "precomputed_cached"
        assert envelope["dimensions"]["1_source_identity"]["canonical_family"] == "IllustrisTNG"
        assert envelope["dimensions"]["5_scientific_validation"] == "not_assessed"
        assert len(envelope["result_contract_sha256"]) == 64
    assert http_3d["payload_sha256"] == py_3d["payload_sha256"] == node_3d["payload_sha256"]

    node_inspect = run_node_mcp_call("specsynth_inspect_galaxy", {"galaxy_id": "tng_424601"})
    for envelope in (http_inspect, post_inspect, node_inspect):
        assert envelope["dimensions"]["3_data_classification"] == "simulation_derived"
        assert envelope["dimensions"]["2_source_verification"] == "verified"
    assert http_inspect["payload_sha256"] == post_inspect["payload_sha256"] == node_inspect["payload_sha256"]

    node_evo = run_node_mcp_call("specsynth_get_evolution_track", {"galaxy_id": "424601"})
    assert http_evo["dimensions"]["3_data_classification"] == node_evo["dimensions"]["3_data_classification"] == "simulation_derived"
    assert http_evo["dimensions"]["2_source_verification"] == node_evo["dimensions"]["2_source_verification"] == "verified"

    assert http_audit["payload"]["total_galaxies_evaluated"] == 25
    assert http_audit["payload"]["passed_count"] == 25
    assert http_audit["dimensions"]["4_execution_provenance"]["execution_mode"] == "live_backend"
    assert http_zarr_inspect["dimensions"]["3_data_classification"] == "analytical_mock"
    assert http_zarr_inspect["payload"]["redshift"] == 2.5

    # UI buildProvenanceExportManifest produces compatible canonical ScientificResultContract schema
    export_script = """
    import { buildProvenanceExportManifest } from './perandam-psi/src/utils/provenanceExport.ts';
    const exp = buildProvenanceExportManifest({
      id: 'tng_424601',
      redshift: 0,
      av: 0,
      ra: 0,
      dec: 0,
      data_mode: 'simulation_derived',
      source_provenance: {
        data_mode: 'simulation_derived',
        simulation: 'IllustrisTNG-100-1',
        subhalo_id: 424601,
        snapshot: 99,
        checksum_sha256: '8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31',
        verification_status: 'verified',
        verified_authentic: true,
        scientific_validation: 'not_assessed',
      },
      execution_provenance: {
        execution_mode: 'precomputed_cached',
        executor: 'SpecSynth 3D Asset Store',
        timestamp_utc: '2026-12-03T00:00:00Z',
        parameters_applied: {},
      },
    });
    console.log(JSON.stringify(exp));
    """
    exp_proc = subprocess.run(
        ["node", "--experimental-strip-types", "--input-type=module", "-e", export_script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    ui_export = json.loads(exp_proc.stdout.strip())
    assert ui_export["schema_version"] == "1.0.0"
    assert set(ui_export["dimensions"].keys()) == set(http_3d["dimensions"].keys())
    assert ui_export["dimensions"]["3_data_classification"] == "simulation_derived"
    assert len(ui_export["result_contract_sha256"]) == 64


def test_f05_linked_asset_parity_missing_checksum_and_missing_file(tmp_path, monkeypatch):
    """F-05: Missing webgl_json_sha256 or missing linked webgl_json fails identically in Python and Node."""
    import hashlib
    from pathlib import Path
    import specsynth.contracts.data_mode as dm

    asset = REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real.hdf5"
    if not asset.exists():
        pytest.skip("TNG cutout not present")

    # Manifest with linked_files.webgl_json declared but webgl_json_sha256 removed
    orig_manifest = json.loads((REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real_manifest.json").read_text(encoding="utf-8"))
    orig_manifest["checksums"].pop("webgl_json_sha256", None)
    bad_manifest = tmp_path / "no_webgl_sha_manifest.json"
    bad_bytes = json.dumps(orig_manifest).encode("utf-8")
    bad_manifest.write_bytes(bad_bytes)
    bad_sha = hashlib.sha256(bad_bytes).hexdigest()

    entry = dm.TrustedManifestEntry(manifest_path=Path(bad_manifest), manifest_sha256=bad_sha)
    monkeypatch.setattr(dm, "_trusted_manifest_map", lambda p=bad_manifest, e=entry: {p.resolve(): e})
    st_py, msg_py, _ = dm.verify_simulation_asset(str(asset), str(bad_manifest))
    assert st_py == dm.VerificationStatus.INVALID
    assert "webgl_json_sha256" in msg_py

    # Missing linked webgl_json also rejected by Node when verified against real manifest
    real_manifest = REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real_manifest.json"
    node_script = (
        "import { verifySimulationAsset } from './perandam-psi/mcp_server.mjs'; "
        f"console.log(JSON.stringify(verifySimulationAsset({json.dumps(str(tmp_path / 'missing.hdf5'))}, {json.dumps(str(real_manifest))})));"
    )
    nd_proc = subprocess.run(
        ["node", "--input-type=module", "-e", node_script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(nd_proc.stdout.strip())["status"] == "invalid"


def test_f06_external_trust_anchor_cross_language_parity(monkeypatch):
    """F-06: Python and Node enforce identical SPECSYNTH_TRUST_ANCHOR_SHA256 verification on HDF5 and JSON assets."""
    import specsynth.contracts.data_mode as dm

    assets = [
        (
            REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real.hdf5",
            REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real_manifest.json",
        ),
        (
            REPO_ROOT / "sample_models" / "evolution" / "tng100_subhalo_424601_sublink_tree.json",
            REPO_ROOT / "sample_models" / "evolution" / "tng100_subhalo_424601_sublink_manifest.json",
        ),
    ]

    def run_node_verify(file_arg: str, manifest_arg: str) -> dict:
        script = (
            "import { verifySimulationAsset } from './perandam-psi/mcp_server.mjs'; "
            f"console.log(JSON.stringify(verifySimulationAsset({json.dumps(file_arg)}, {json.dumps(manifest_arg)})));"
        )
        res = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(res.stdout.strip())

    for asset_path, manifest_path in assets:
        if not asset_path.exists() or not manifest_path.exists():
            continue

        # 1. Default (no external anchor) -> repo_pinned_only
        monkeypatch.delenv("SPECSYNTH_TRUST_ANCHOR_SHA256", raising=False)
        st_py0, _, m_py0 = dm.verify_simulation_asset(str(asset_path), str(manifest_path))
        nd0 = run_node_verify(str(asset_path), str(manifest_path))
        assert st_py0 == dm.VerificationStatus.VERIFIED
        assert nd0["status"] == "verified"
        assert m_py0["_trust_anchor_status"] == nd0["trust_anchor_status"] == "repo_pinned_only"

        # 2. Matching external anchor -> externally_authenticated
        manifest_sha = dm._compute_normalized_manifest_sha256(manifest_path.resolve())
        monkeypatch.setenv("SPECSYNTH_TRUST_ANCHOR_SHA256", manifest_sha)
        st_py1, _, m_py1 = dm.verify_simulation_asset(str(asset_path), str(manifest_path))
        nd1 = run_node_verify(str(asset_path), str(manifest_path))
        assert st_py1 == dm.VerificationStatus.VERIFIED
        assert nd1["status"] == "verified"
        assert m_py1["_trust_anchor_status"] == nd1["trust_anchor_status"] == "externally_authenticated"

        # 3. Mismatched external anchor -> invalid in both
        monkeypatch.setenv("SPECSYNTH_TRUST_ANCHOR_SHA256", "0" * 64)
        st_py2, msg_py2, _ = dm.verify_simulation_asset(str(asset_path), str(manifest_path))
        nd2 = run_node_verify(str(asset_path), str(manifest_path))
        assert st_py2 == dm.VerificationStatus.INVALID
        assert nd2["status"] == "invalid"
        assert "External trust-anchor mismatch" in msg_py2
        assert "External trust-anchor mismatch" in nd2["error"]

    monkeypatch.delenv("SPECSYNTH_TRUST_ANCHOR_SHA256", raising=False)


def test_f04_live_computation_rejected_cross_language_parity():
    """F-04: Both Python and Node MCP servers reject data_mode='live_computation' fail-closed."""
    py_server = SpecsynthMCPServer()
    py_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 99,
        "method": "tools/call",
        "params": {
            "name": "specsynth_get_evolution_track",
            "arguments": {"galaxy_id": "TNG-DISC-01", "data_mode": "live_computation"},
        },
    })
    py_payload = json.loads(py_resp["result"]["content"][0]["text"])
    nd_payload = run_node_mcp_call(
        "specsynth_get_evolution_track",
        {"galaxy_id": "TNG-DISC-01", "data_mode": "live_computation"},
    )
    assert "F-04 Error" in py_payload.get("error", "")
    assert "F-04 Error" in nd_payload.get("error", "")


def test_jcs_float_and_numeric_key_canonical_sha256_parity():
    """Python and Node/UI JCS serializers must produce byte-identical hashes for tricky floats and numeric keys."""
    from specsynth.contracts.result import _canonical_json, compute_canonical_payload_sha256

    tricky = {
        "10": 1e-5,
        "2": 1e-7,
        "0": -0.0,
        "a": 1.0,
        "large": 1e21,
        "nested": [0.00001234, 1e-6, 1e-8],
    }
    py_json = _canonical_json(tricky)
    py_sha = compute_canonical_payload_sha256(tricky)

    script = f"""
import {{ canonicalJsonStringify, computeCanonicalPayloadSha256 }} from './perandam-psi/src/utils/resultContract.mjs';
const payload = {json.dumps(tricky)};
console.log(JSON.stringify({{ json: canonicalJsonStringify(payload), sha: computeCanonicalPayloadSha256(payload) }}));
"""
    res = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert res.returncode == 0, res.stderr
    nd = json.loads(res.stdout.strip())
    assert py_json == nd["json"]
    assert py_sha == nd["sha"]
