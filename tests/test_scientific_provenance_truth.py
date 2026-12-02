"""
tests.test_scientific_provenance_truth
======================================
Dedicated behavioral, adversarial, negative, and parity test suite for Issue #33.
Directly verifies:
1. Rejection of unmanifested, unverified, and fabricated simulation claims (fail-closed).
2. Detection and rejection of tampered cryptographic checksums.
3. Authentic verification of genuine IllustrisTNG-100 snapshot 99 cutout on disk.
4. Fail-closed non-promotion invariants across all transformation pipelines.
5. Typed SourceProvenance and ExecutionProvenance serialization roundtrips.
6. Photometry and 3D galaxy contracts enforce authoritative provenance without fabrication.
"""

from __future__ import annotations

import os
import pytest
import numpy as np

from specsynth.contracts.data_mode import (
    DataMode,
    ExecutionMode,
    ExecutionProvenance,
    SourceProvenance,
    VerificationStatus,
    compute_file_sha256,
    propagate_mode,
    validate_source_provenance_evidence,
    verify_simulation_asset,
    verify_simulation_cutout_manifest,
)
from specsynth.contracts.photometry import (
    PhotometryPointContract,
    SyntheticObservationContract,
)
from specsynth.contracts.galaxy3d import (
    CoordinateFrame,
    Galaxy3DContract,
    GeometrySource,
    ParticleBatchContract,
    ParticleType,
)


# Path to authentic IllustrisTNG cutout and manifest in repo
TNG_REAL_CUTOUT = os.path.join(
    os.path.dirname(__file__), "..", "sample_models", "3d", "tng100_subhalo_real.hdf5"
)
TNG_REAL_MANIFEST = os.path.join(
    os.path.dirname(__file__), "..", "sample_models", "3d", "tng100_subhalo_real_manifest.json"
)
EXPECTED_TNG_SHA256 = "8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31"


# ==============================================================================
# Negative & Adversarial Tests: Source Provenance Rejection
# ==============================================================================

def test_unmanifested_galaxy_cannot_be_simulation_derived():
    """AC-1 Negative: A galaxy without source manifest must not be classified as simulation_derived."""
    # Empty provenance dict
    with pytest.raises(ValueError, match="requires an authentic simulation name"):
        validate_source_provenance_evidence(DataMode.SIMULATION_DERIVED, {})

    # Mock source name claiming simulation_derived
    with pytest.raises(ValueError, match="requires an authentic simulation name"):
        validate_source_provenance_evidence(
            DataMode.SIMULATION_DERIVED,
            {"source_name": "Procedural Mock Bulge", "subhalo_id": 424601},
        )

    # Missing identifier
    with pytest.raises(ValueError, match="requires identifiable snapshot"):
        validate_source_provenance_evidence(
            DataMode.SIMULATION_DERIVED,
            {
                "source_name": "IllustrisTNG-100-1",
                "verification_status": VerificationStatus.VERIFIED,
                "content_sha256": EXPECTED_TNG_SHA256,
            },
        )


def test_fabricated_tng_identity_rejected():
    """AC-2 Negative: A fabricated TNG identity without authentic backing must fail verification."""
    # Fabricated cutout path that does not exist
    status, msg = verify_simulation_cutout_manifest(
        file_path="nonexistent_tng_cutout.hdf5",
        expected_sha256=EXPECTED_TNG_SHA256,
        expected_snapshot=99,
        expected_subhalo_id=424601,
    )
    assert status == VerificationStatus.INVALID
    assert "not found" in msg

    # Provenance with unknown / unverified status claiming simulation_derived must fail
    with pytest.raises(ValueError, match="unverified provenance status"):
        validate_source_provenance_evidence(
            DataMode.SIMULATION_DERIVED,
            {
                "source_name": "IllustrisTNG-100-1",
                "subhalo_id": 999999,
                "snapshot": 99,
                "verification_status": VerificationStatus.UNKNOWN,
            },
        )


def test_tampered_checksum_fails_verification():
    """AC-3 Negative: A tampered checksum must fail verification and be rejected."""
    # 1. verify_simulation_cutout_manifest with tampered expected digest
    if os.path.exists(TNG_REAL_CUTOUT):
        tampered_hash = "0000000000000000000000000000000000000000000000000000000000000000"
        status, msg = verify_simulation_cutout_manifest(
            file_path=TNG_REAL_CUTOUT,
            expected_sha256=tampered_hash,
            expected_snapshot=99,
            expected_subhalo_id=424601,
        )
        assert status == VerificationStatus.INVALID
        assert "Checksum mismatch" in msg

    # 2. validate_source_provenance_evidence with mismatched content_sha256
    with pytest.raises(ValueError, match="Cryptographic checksum mismatch"):
        validate_source_provenance_evidence(
            DataMode.SIMULATION_DERIVED,
            {
                "source_name": "IllustrisTNG-100-1",
                "subhalo_id": 424601,
                "snapshot": 99,
                "verification_status": VerificationStatus.VERIFIED,
                "content_sha256": "bad_digest_12345",
                "expected_sha256": EXPECTED_TNG_SHA256,
            },
        )

    # 3. Explicit INVALID status must be rejected fail-closed
    with pytest.raises(ValueError, match="failed verification"):
        validate_source_provenance_evidence(
            DataMode.SIMULATION_DERIVED,
            {
                "source_name": "IllustrisTNG-100-1",
                "subhalo_id": 424601,
                "snapshot": 99,
                "verification_status": VerificationStatus.INVALID,
                "content_sha256": EXPECTED_TNG_SHA256,
            },
        )


def test_rule_1_source_provenance_cannot_be_self_certified():
    """Rule 1 / WP2: SourceProvenance cannot be constructed with status=VERIFIED via public constructor, even with matching digest and manifest."""
    # Attempting to self-certify with verification_status='verified' without manifest_path
    with pytest.raises(ValueError, match="Rule 1 Violation"):
        SourceProvenance(
            data_mode=DataMode.SIMULATION_DERIVED,
            source_name="IllustrisTNG-100-1",
            source_id=424601,
            verification_status=VerificationStatus.VERIFIED,
            content_sha256=EXPECTED_TNG_SHA256,
        )

    # Attempting to self-certify WITH a valid on-disk manifest_path AND matching content_sha256
    # MUST STILL FAIL because public constructor cannot bypass operative byte verification
    with pytest.raises(ValueError, match="Rule 1 Violation.*from_verified_asset"):
        SourceProvenance(
            data_mode=DataMode.SIMULATION_DERIVED,
            source_name="IllustrisTNG-100-1",
            source_id=424601,
            verification_status=VerificationStatus.VERIFIED,
            content_sha256=EXPECTED_TNG_SHA256,
            manifest_path=TNG_REAL_MANIFEST,
        )

    # F-01: Forged _attestation_tag is rejected
    with pytest.raises(ValueError, match="Rule 1 Violation"):
        SourceProvenance(
            data_mode=DataMode.SIMULATION_DERIVED,
            source_name="IllustrisTNG-100-1",
            source_id=424601,
            verification_status=VerificationStatus.VERIFIED,
            content_sha256=EXPECTED_TNG_SHA256,
            manifest_path=TNG_REAL_MANIFEST,
            asset_path=TNG_REAL_CUTOUT,
            _attestation_tag="0" * 64,
        )

    # F-01: No importable module-level token or signing secret
    import specsynth.contracts.data_mode as dm
    assert not hasattr(dm, "_OPERATIVE_VERIFICATION_TOKEN")
    assert not hasattr(dm, "_secret")
    assert not hasattr(dm, "_sign")

    # F-01 / F-01-A: Post-construction mutation (top-level, nested, and caller-owned) cannot mutate
    from dataclasses import FrozenInstanceError
    caller_tags = ["unverified", "cutout"]
    caller_parent = {
        "details": {"review_status": "pending"},
        "tags": caller_tags,
        "flags": {"initial"},
    }
    declared_src = SourceProvenance.declare_unverified(
        data_mode=DataMode.CACHED_REFERENCE,
        source_name="IllustrisTNG-100-1",
        source_id=424601,
        snapshot=99,
        parent_provenance=caller_parent,
    )
    # Mutating original caller-owned nested objects after construction does not affect SourceProvenance
    caller_parent["details"]["review_status"] = "mutated_by_caller"
    caller_tags.append("mutated_by_caller")
    assert declared_src.parent_provenance["details"]["review_status"] == "pending"
    assert declared_src.parent_provenance["tags"] == ("unverified", "cutout")

    with pytest.raises(FrozenInstanceError):
        declared_src.verification_status = VerificationStatus.VERIFIED  # type: ignore[misc]
    with pytest.raises(TypeError):
        declared_src.checksums["hdf5_sha256"] = EXPECTED_TNG_SHA256  # type: ignore[index]
    with pytest.raises(TypeError):
        declared_src.parent_provenance["details"]["review_status"] = "changed"  # type: ignore[index]
    with pytest.raises(AttributeError):
        declared_src.parent_provenance["tags"].append("mutated")  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        declared_src.parent_provenance["flags"].add("mutated")  # type: ignore[attr-defined]
    assert declared_src.parent_provenance["details"]["review_status"] == "pending"
    assert declared_src.is_verified is False

    # F-01-A: Unsupported mutable values (e.g. bytearray) are rejected at construction
    with pytest.raises(TypeError, match="Unsupported provenance metadata value type"):
        SourceProvenance.declare_unverified(
            data_mode=DataMode.CACHED_REFERENCE,
            source_name="IllustrisTNG-100-1",
            parent_provenance={"metadata": {"payload": bytearray(b"original")}},
        )


def test_wp1_untrusted_and_colocated_manifests_rejected(tmp_path):
    """WP1: Unregistered manifests and co-located arbitrary manifests must be rejected."""
    import json
    import hashlib

    fake_asset = tmp_path / "custom_sim.hdf5"
    fake_bytes = b"not_a_real_tng_cutout_file"
    fake_asset.write_bytes(fake_bytes)
    fake_sha = hashlib.sha256(fake_bytes).hexdigest()

    # Co-located manifest next to arbitrary asset (even with valid SHA-256 and identity)
    colocated_manifest = tmp_path / "custom_sim_manifest.json"
    colocated_manifest.write_text(
        json.dumps({
            "simulation": {"name": "IllustrisTNG-100-1", "snapshot": 99, "subhalo_id": 424601},
            "checksums": {"hdf5_sha256": fake_sha},
        }),
        encoding="utf-8",
    )

    # 1. Calling verify_simulation_asset without explicit manifest must NOT use co-located manifest
    status1, msg1, _ = verify_simulation_asset(str(fake_asset))
    assert status1 == VerificationStatus.INVALID
    assert "TRUSTED_MANIFEST_REGISTRY" in msg1

    # 2. Calling verify_simulation_asset WITH explicit unregistered manifest must reject it
    status2, msg2, _ = verify_simulation_asset(str(fake_asset), str(colocated_manifest))
    assert status2 == VerificationStatus.INVALID
    assert "Untrusted manifest rejected" in msg2


def test_wp3_missing_identity_fields_rejected(tmp_path, monkeypatch):
    """WP3: Manifest missing simulation.name, snapshot, or subhalo_id must fail verification (no defaults)."""
    import json
    import hashlib
    from pathlib import Path
    import specsynth.contracts.data_mode as dm

    asset = tmp_path / "tng_test_asset.json"
    payload = {"simulation": "IllustrisTNG-100-1", "subhalo_id": 424601, "main_branch": [{"snap_num": 99}]}
    raw = json.dumps(payload).encode("utf-8")
    asset.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()

    for missing_field in ("name", "snapshot", "subhalo_id"):
        sim_block = {"name": "IllustrisTNG-100-1", "snapshot": 99, "subhalo_id": 424601}
        del sim_block[missing_field]
        m_path = tmp_path / f"missing_{missing_field}_manifest.json"
        m_bytes = json.dumps({"simulation": sim_block, "checksums": {"sha256": sha}}).encode("utf-8")
        m_path.write_bytes(m_bytes)
        m_sha = hashlib.sha256(m_bytes).hexdigest()
        entry = dm.TrustedManifestEntry(manifest_path=Path(m_path), manifest_sha256=m_sha)
        monkeypatch.setattr(dm, "_trusted_manifest_map", lambda p=m_path, e=entry: {p.resolve(): e})
        status, msg, _ = verify_simulation_asset(str(asset), str(m_path))
        assert status == VerificationStatus.INVALID
        assert f"simulation.{missing_field}" in msg


def test_source_metadata_mismatch_rejected(tmp_path, monkeypatch):
    """Source metadata cross-check: Manifest claiming different subhalo_id than source JSON must fail."""
    import json
    import hashlib
    from pathlib import Path
    import specsynth.contracts.data_mode as dm

    asset = tmp_path / "mismatched_sublink.json"
    raw = json.dumps({"simulation": "IllustrisTNG-100-1", "subhalo_id": 111111}).encode("utf-8")
    asset.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()

    m_path = tmp_path / "mismatch_manifest.json"
    m_bytes = json.dumps({
        "simulation": {"name": "IllustrisTNG-100-1", "snapshot": 99, "subhalo_id": 424601},
        "checksums": {"sha256": sha},
    }).encode("utf-8")
    m_path.write_bytes(m_bytes)
    m_sha = hashlib.sha256(m_bytes).hexdigest()
    entry = dm.TrustedManifestEntry(manifest_path=Path(m_path), manifest_sha256=m_sha)
    monkeypatch.setattr(dm, "_trusted_manifest_map", lambda p=m_path, e=entry: {p.resolve(): e})
    status, msg, _ = verify_simulation_asset(str(asset), str(m_path))
    assert status == VerificationStatus.INVALID
    assert "Source metadata mismatch" in msg


def test_issue_36_37_38_hardening(monkeypatch):
    """Verify #36 immutable trust root, #37 fail-closed HDF5/cutout checks, and #38 non-promoting aliases."""
    import builtins
    import specsynth.contracts.data_mode as dm
    from types import MappingProxyType

    # #36: TRUSTED_MANIFEST_REGISTRY is immutable
    assert isinstance(dm.TRUSTED_MANIFEST_REGISTRY, MappingProxyType)
    with pytest.raises(TypeError):
        dm.TRUSTED_MANIFEST_REGISTRY["injected"] = None  # type: ignore[index]

    # #38: Identity-promoting aliases rejected by DataMode.from_str
    for alias in ("tng", "real", "snapshot", "simulation", "tng100", "tng100-1", "live", "gemm"):
        with pytest.raises(ValueError, match="Identity-promoting aliases are disallowed"):
            DataMode.from_str(alias)

    # #37: verify_simulation_cutout_manifest validates expected_snapshot & expected_subhalo_id
    if os.path.exists(TNG_REAL_CUTOUT):
        st_snap, msg_snap = verify_simulation_cutout_manifest(TNG_REAL_CUTOUT, expected_snapshot=50)
        assert st_snap == VerificationStatus.INVALID
        assert "Snapshot mismatch" in msg_snap

        st_sub, msg_sub = verify_simulation_cutout_manifest(TNG_REAL_CUTOUT, expected_subhalo_id=999999)
        assert st_sub == VerificationStatus.INVALID
        assert "Subhalo mismatch" in msg_sub

        # #37: If h5py is unavailable, HDF5 verification fails closed to UNKNOWN (never VERIFIED)
        real_import = builtins.__import__

        def block_h5py(name, *args, **kwargs):
            if name == "h5py":
                raise ImportError("blocked h5py for fail-closed test")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", block_h5py)
        st_noh5, msg_noh5, _ = verify_simulation_asset(TNG_REAL_CUTOUT, TNG_REAL_MANIFEST)
        assert st_noh5 == VerificationStatus.UNKNOWN
        assert "h5py is unavailable" in msg_noh5


def test_findings_f04_to_f09_hardening(tmp_path, monkeypatch):
    """Verify F-04 (source/exec separation), F-05 (linked assets), F-06 (trust anchor), F-08 (deep-frozen catalog), F-09 (no TNG defaults)."""
    import inspect
    import specsynth.contracts.data_mode as dm

    # F-04: DataMode.LIVE_COMPUTATION is removed and rejected fail-closed; classify_source_data_mode returns source modes only
    assert dm.classify_source_data_mode(is_simulation=False, is_cached_catalog=False, is_procedural_mock=False) == DataMode.ILLUSTRATIVE_DEMO
    assert not hasattr(DataMode, "LIVE_COMPUTATION")
    with pytest.raises(ValueError, match="F-04 Error.*live_computation"):
        DataMode.from_str("live_computation")

    # F-06: Trust anchor reports repo_pinned_only by default and externally_authenticated when env anchor matches
    if os.path.exists(TNG_REAL_CUTOUT):
        st, _, mdata = verify_simulation_asset(TNG_REAL_CUTOUT, TNG_REAL_MANIFEST)
        assert st == VerificationStatus.VERIFIED
        assert mdata["_trust_anchor_status"] == "repo_pinned_only"

        manifest_sha = dm._compute_normalized_manifest_sha256(dm.Path(TNG_REAL_MANIFEST).resolve())
        monkeypatch.setenv("SPECSYNTH_TRUST_ANCHOR_SHA256", manifest_sha)
        st_ext, _, mdata_ext = verify_simulation_asset(TNG_REAL_CUTOUT, TNG_REAL_MANIFEST)
        assert st_ext == VerificationStatus.VERIFIED
        assert mdata_ext["_trust_anchor_status"] == "externally_authenticated"

        monkeypatch.setenv("SPECSYNTH_TRUST_ANCHOR_SHA256", "0" * 64)
        st_bad, msg_bad, _ = verify_simulation_asset(TNG_REAL_CUTOUT, TNG_REAL_MANIFEST)
        assert st_bad == VerificationStatus.INVALID
        assert "External trust-anchor mismatch" in msg_bad
        monkeypatch.delenv("SPECSYNTH_TRUST_ANCHOR_SHA256", raising=False)

    # F-08: Nested dicts inside SOURCE_IDENTITY_CATALOG are immutable
    with pytest.raises(TypeError):
        dm.SOURCE_IDENTITY_CATALOG["illustristng_tng100_1"]["canonical_family"] = "Tampered"  # type: ignore[index]

    # F-09: verify_simulation_cutout_manifest has no TNG-specific snapshot=99 / subhalo_id=424601 defaults
    sig = inspect.signature(verify_simulation_cutout_manifest)
    assert sig.parameters["expected_snapshot"].default is None
    assert sig.parameters["expected_subhalo_id"].default is None


def test_rule_1_operative_factory_verification():
    """Rule 1: Verified state emerges only from an active operation against the on-disk asset."""
    if not os.path.exists(TNG_REAL_CUTOUT):
        pytest.skip(f"TNG cutout asset not found at {TNG_REAL_CUTOUT}")

    # Operative verification produces verified SourceProvenance
    src = SourceProvenance.from_verified_asset(
        file_path=TNG_REAL_CUTOUT,
        manifest_path=TNG_REAL_MANIFEST,
    )
    assert src.is_verified is True
    assert src.verification_status == VerificationStatus.VERIFIED
    assert src.content_sha256 == EXPECTED_TNG_SHA256
    assert src.source_name == "IllustrisTNG-100-1"
    assert src.source_id == 424601


def test_rule_2_declared_status_rejected_for_simulation_derived():
    """Rule 2: Scientific claims must fail closed; simulation_derived rejects DECLARED status."""
    with pytest.raises(ValueError, match="Rule 2 Violation.*verification_status='verified'"):
        validate_source_provenance_evidence(
            DataMode.SIMULATION_DERIVED,
            {
                "source_name": "IllustrisTNG-100-1",
                "subhalo_id": 424601,
                "snapshot": 99,
                "verification_status": VerificationStatus.DECLARED,
                "content_sha256": EXPECTED_TNG_SHA256,
            },
        )

    # Missing checksum is also strictly rejected for simulation_derived
    with pytest.raises(ValueError, match="Rule 2 Violation.*cryptographic checksum"):
        validate_source_provenance_evidence(
            DataMode.SIMULATION_DERIVED,
            {
                "source_name": "IllustrisTNG-100-1",
                "subhalo_id": 424601,
                "snapshot": 99,
                "verification_status": VerificationStatus.VERIFIED,
            },
        )


def test_authentic_tng100_cutout_verified():
    """Positive: The genuine IllustrisTNG-100 snapshot 99 cutout on disk passes cryptographic verification."""
    if not os.path.exists(TNG_REAL_CUTOUT):
        pytest.skip(f"TNG cutout asset not found at {TNG_REAL_CUTOUT}")

    # Compute actual digest from disk bytes
    computed_sha = compute_file_sha256(TNG_REAL_CUTOUT)
    assert computed_sha == EXPECTED_TNG_SHA256

    status, msg = verify_simulation_cutout_manifest(
        file_path=TNG_REAL_CUTOUT,
        expected_sha256=EXPECTED_TNG_SHA256,
        expected_snapshot=99,
        expected_subhalo_id=424601,
    )
    assert status == VerificationStatus.VERIFIED
    assert "Cryptographic SHA-256 verified" in msg


# ==============================================================================
# Non-Promotion Invariants
# ==============================================================================

def test_non_promotion_invariants_fail_closed():
    """Verify that lower-tier sources cannot be upgraded to empirical modes."""
    # analytical_mock cannot become simulation_derived
    with pytest.raises(ValueError, match="Non-promotion invariant violation"):
        propagate_mode(DataMode.ANALYTICAL_MOCK, DataMode.SIMULATION_DERIVED)

    # illustrative_demo cannot become simulation_derived
    with pytest.raises(ValueError, match="Non-promotion invariant violation"):
        propagate_mode(DataMode.ILLUSTRATIVE_DEMO, DataMode.SIMULATION_DERIVED)

    # unknown_unverified cannot become simulation_derived
    with pytest.raises(ValueError, match="Non-promotion invariant violation"):
        propagate_mode(DataMode.UNKNOWN_UNVERIFIED, DataMode.SIMULATION_DERIVED)

    # Legitimate non-upgrading propagation works
    assert propagate_mode(DataMode.SIMULATION_DERIVED, DataMode.CACHED_REFERENCE) == DataMode.CACHED_REFERENCE
    assert propagate_mode(DataMode.ANALYTICAL_MOCK, DataMode.ANALYTICAL_MOCK) == DataMode.ANALYTICAL_MOCK


# ==============================================================================
# Typed Contract Propagation & Serialization
# ==============================================================================

def test_typed_source_and_execution_provenance_roundtrip():
    """Verify typed dataclass serialization, property evaluation, and field fidelity via operative factory."""
    if not os.path.exists(TNG_REAL_CUTOUT):
        pytest.skip(f"TNG cutout asset not found at {TNG_REAL_CUTOUT}")

    src = SourceProvenance.from_verified_asset(
        file_path=TNG_REAL_CUTOUT,
        manifest_path=TNG_REAL_MANIFEST,
        data_mode=DataMode.SIMULATION_DERIVED,
    )
    assert src.is_verified is True
    assert src.verification_state == "VERIFIED_AGAINST_MANIFEST"

    d = src.to_dict()
    assert d["data_mode"] == "simulation_derived"
    assert d["verification_status"] == "verified"
    assert d["is_verified"] is True
    assert d["content_sha256"] == EXPECTED_TNG_SHA256

    exec_prov = ExecutionProvenance(
        execution_mode=ExecutionMode.LIVE_BACKEND,
        engine="SpecSynth Python GEMM (:8000)",
        endpoint="http://127.0.0.1:8000/api/inspect",
        request_id="req_tng_424601_z2.0",
        input_fingerprint="tng_424601:z=2.0000:av=0.5000",
        parameters_applied={"redshift": 2.0, "dust_av": 0.5},
        latency_ms=14.2,
    )
    ed = exec_prov.to_dict()
    assert ed["execution_mode"] == "live_backend"
    assert ed["request_id"] == "req_tng_424601_z2.0"
    assert ed["input_fingerprint"] == "tng_424601:z=2.0000:av=0.5000"
    assert ed["latency_ms"] == 14.2


def test_synthetic_observation_contract_provenance_enforcement():
    """Verify SyntheticObservationContract enforces typed provenance and fail-closed validation."""
    phot = [
        PhotometryPointContract(
            filter_name="jwst_f200w",
            pivot_wavelength_angstrom=19890.0,
            flux_density_ujy=12.5,
            ab_magnitude=21.15,
        )
    ]

    src = SourceProvenance(
        data_mode=DataMode.CACHED_REFERENCE,
        source_name="GOODS-S Calibrated Reference Mock",
        verification_status=VerificationStatus.DECLARED,
    )
    exec_prov = ExecutionProvenance(
        execution_mode=ExecutionMode.PRECOMPUTED_CACHED,
        engine="SpecSynth Reference Cache",
    )

    obs = SyntheticObservationContract(
        galaxy_id="test_gal_01",
        redshift=1.5,
        cosmology={"h0": 67.74, "om0": 0.3089},
        dust_model="charlot_fall_2000",
        igm_model="madau_1995",
        ssp_model="fsps_v3.2",
        photometry=phot,
        sed_wave_angstrom=np.linspace(1000, 10000, 50),
        sed_flux_obs_cgs=np.ones(50, dtype=np.float32) * 1e-18,
        source_provenance=src,
        execution_provenance=exec_prov,
    )

    assert obs.data_mode == "cached_reference"
    assert obs.source_provenance.verification_status == VerificationStatus.DECLARED

    summary = obs.to_dict()
    assert summary["data_mode"] == "cached_reference"
    assert summary["source_provenance"]["source_name"] == "GOODS-S Calibrated Reference Mock"
    assert summary["execution_provenance"]["execution_mode"] == "precomputed_cached"
