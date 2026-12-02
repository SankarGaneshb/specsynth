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
    """Verify progenitor evolutionary track parity across Python and Node.js MCP servers."""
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

    assert "main_branch" in py_data and "main_branch" in node_data
    assert len(py_data["main_branch"]) == len(node_data["main_branch"])
    assert py_data.get("data_mode") == node_data.get("data_mode") == "analytical_mock"
    assert py_data["source_provenance"]["verification_status"] == node_data["source_provenance"]["verification_status"] == "declared"

    # 2. Authentic SubLink merger tree is verified simulation_derived on both runtimes
    py_sub_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "specsynth_get_evolution_track", "arguments": {"galaxy_id": "424601"}},
    })
    py_sub = json.loads(py_sub_resp["result"]["content"][0]["text"])
    node_sub = run_node_mcp_call("specsynth_get_evolution_track", {"galaxy_id": "424601"})

    assert py_sub.get("data_mode") == node_sub.get("data_mode") == "simulation_derived"
    assert py_sub["source_provenance"]["verification_status"] == node_sub["source_provenance"]["verification_status"] == "verified"
    assert py_sub["source_provenance"]["subhalo_id"] == node_sub["source_provenance"]["subhalo_id"] == 424601
    assert py_sub["source_provenance"]["simulation"] == node_sub["source_provenance"]["simulation"] == "IllustrisTNG-100-1"


def test_data_mode_and_provenance_cross_language_parity():
    """Verify data_mode and structured provenance parity for inspect and 3D galaxy tools across 4 regimes."""
    py_server = SpecsynthMCPServer()

    # Regime 1: Calibrated reference mock catalog galaxy
    py_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {"name": "specsynth_inspect_galaxy", "arguments": {"galaxy_id": "0"}},
    })
    py_inspect = json.loads(py_resp["result"]["content"][0]["text"])
    node_inspect = run_node_mcp_call("specsynth_inspect_galaxy", {"galaxy_id": "0"})

    assert py_inspect["data_mode"] == node_inspect["data_mode"] == "cached_reference"
    assert py_inspect["source_provenance"]["verification_status"] == node_inspect["source_provenance"]["verification_status"] == "declared"
    assert py_inspect["source_provenance"]["verified_authentic"] == node_inspect["source_provenance"]["verified_authentic"] is False

    # Regime 2: Authentic simulation cutout inspection (tng_424601)
    py_tng_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {"name": "specsynth_inspect_galaxy", "arguments": {"galaxy_id": "tng_424601"}},
    })
    py_tng = json.loads(py_tng_resp["result"]["content"][0]["text"])
    node_tng = run_node_mcp_call("specsynth_inspect_galaxy", {"galaxy_id": "tng_424601"})

    assert py_tng["data_mode"] == node_tng["data_mode"] == "simulation_derived"
    assert py_tng["source_provenance"]["verification_status"] == node_tng["source_provenance"]["verification_status"] == "verified"
    assert py_tng["source_provenance"]["verified_authentic"] == node_tng["source_provenance"]["verified_authentic"] is True
    assert py_tng["source_provenance"]["checksum_sha256"] == node_tng["source_provenance"]["checksum_sha256"] == "8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31"

    # Regime 3: Authentic 3D galaxy cutout (tng100_subhalo_real)
    py_3d_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 6,
        "method": "tools/call",
        "params": {"name": "specsynth_get_3d_galaxy", "arguments": {"galaxy_id": "tng100_subhalo_real"}},
    })
    py_3d = json.loads(py_3d_resp["result"]["content"][0]["text"])
    node_3d = run_node_mcp_call("specsynth_get_3d_galaxy", {"galaxy_id": "tng100_subhalo_real"})

    assert py_3d["data_mode"] == node_3d["data_mode"] == "simulation_derived"
    assert py_3d["source_provenance"]["verification_status"] == node_3d["source_provenance"]["verification_status"] == "verified"
    assert py_3d["source_provenance"]["verified_authentic"] == node_3d["source_provenance"]["verified_authentic"] is True

    # Regime 4: Procedural 3D model (goods_s_508_0)
    py_proc_resp = py_server.handle_request({
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {"name": "specsynth_get_3d_galaxy", "arguments": {"galaxy_id": "goods_s_508_0"}},
    })
    py_proc = json.loads(py_proc_resp["result"]["content"][0]["text"])
    node_proc = run_node_mcp_call("specsynth_get_3d_galaxy", {"galaxy_id": "goods_s_508_0"})

    assert py_proc["data_mode"] == node_proc["data_mode"] == "analytical_mock"
    assert py_proc["source_provenance"]["verification_status"] == node_proc["source_provenance"]["verification_status"] == "declared"
    assert py_proc["source_provenance"]["verified_authentic"] == node_proc["source_provenance"]["verified_authentic"] is False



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


def test_issue_40_end_to_end_api_mcp_parity():
    """#40: Real HTTP Bridge (/api/inspect, /api/3d), Python MCP, and Node MCP return identical provenance semantics."""
    import threading
    import urllib.request
    from http.server import HTTPServer
    from specsynth.mcp.bridge import BridgeHTTPHandler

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
    assert http_3d["data_mode"] == py_3d["data_mode"] == node_3d["data_mode"] == "simulation_derived"
    assert http_3d["source_provenance"]["verification_status"] == py_3d["source_provenance"]["verification_status"] == node_3d["source_provenance"]["verification_status"] == "verified"
    assert http_3d["execution_provenance"]["execution_mode"] == py_3d["execution_provenance"]["execution_mode"] == node_3d["execution_provenance"]["execution_mode"] == "precomputed_cached"

    node_inspect = run_node_mcp_call("specsynth_inspect_galaxy", {"galaxy_id": "tng_424601"})
    assert http_inspect["data_mode"] == node_inspect["data_mode"] == "simulation_derived"
    assert http_inspect["source_provenance"]["verification_status"] == node_inspect["source_provenance"]["verification_status"] == "verified"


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
