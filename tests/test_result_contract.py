"""
tests.test_result_contract
==========================
Comprehensive tests for Issue #35 (Canonical Scientific Result Contract &
Researcher Diagnostics / Guided Remediation) and Issue #38 (5-Dimension Model
tested with both IllustrisTNG TNG100-1 and non-TNG EAGLE simulations).
"""

from __future__ import annotations

import pytest

from specsynth.contracts import (
    DataMode,
    DiagnosticCategory,
    DiagnosticFinding,
    ExecutionMode,
    ExecutionProvenance,
    RemediationProposal,
    ReproducibilityRecord,
    ResultUncertainty,
    ScientificResultContract,
    ScientificValidationStatus,
    SourceProvenance,
    VerificationStatus,
    resolve_source_identity,
)


def test_five_dimension_source_identity_tng_and_non_tng():
    """#38: Recognising TNG100-1 or EAGLE attaches docs/citations without promoting verification."""
    # 1. Unverified TNG100-1 preserves IllustrisTNG / TNG100-1 identity + docs
    src_tng = SourceProvenance.declare_unverified(
        data_mode=DataMode.CACHED_REFERENCE,
        source_name="tng100",
        source_id=424601,
        snapshot=99,
    )
    assert src_tng.verification_status == VerificationStatus.DECLARED
    assert src_tng.is_verified is False
    assert src_tng.source_identity is not None
    assert src_tng.source_identity.canonical_family == "IllustrisTNG"
    assert src_tng.source_identity.canonical_suite == "TNG100-1"
    assert "tng-project.org" in (src_tng.source_identity.documentation_url or "")

    # 2. Non-TNG simulation (EAGLE) preserves EAGLE / RefL0100N1504 identity + docs
    src_eagle = SourceProvenance.declare_unverified(
        data_mode=DataMode.ANALYTICAL_MOCK,
        source_name="EAGLE",
        source_id=12345,
        snapshot=28,
    )
    assert src_eagle.verification_status == VerificationStatus.DECLARED
    assert src_eagle.is_verified is False
    assert src_eagle.source_identity is not None
    assert src_eagle.source_identity.canonical_family == "EAGLE"
    assert src_eagle.source_identity.canonical_suite == "RefL0100N1504"
    assert "icc.dur.ac.uk" in (src_eagle.source_identity.documentation_url or "")

    # 3. Identity conflict between declared and file-derived names is flagged
    conflict_rec = resolve_source_identity(
        declared_name="TNG100-1",
        snapshot=99,
        subhalo_id=424601,
        file_derived_name="EAGLE",
        file_derived_snapshot=28,
    )
    assert conflict_rec.identity_conflict is True
    assert "Source mismatch" in (conflict_rec.conflict_details or "")
    assert "Snapshot mismatch" in (conflict_rec.conflict_details or "")


def test_scientific_result_contract_and_guided_remediation():
    """#35: ScientificResultContract preserves unusual results & requires explicit approval to reproduce."""
    src = SourceProvenance.declare_unverified(
        data_mode=DataMode.CACHED_REFERENCE,
        source_name="EAGLE",
        source_id=9876,
        snapshot=28,
    )
    exe = ExecutionProvenance(
        execution_mode=ExecutionMode.LIVE_BACKEND,
        engine="SpecSynth Python GEMM",
        parameters_applied={"redshift": 2.5, "metallicity_z": 0.06},
    )
    unusual = DiagnosticFinding(
        category=DiagnosticCategory.UNUSUAL_SCIENTIFIC_RESULT,
        code="HIGH_Z_BALMER_BREAK",
        summary="Strong Balmer break detected at z=8.2",
        what_happened="Rest-frame 4000A break amplitude exceeds 99th percentile of mock prior.",
        where="SpecSynth SED Photometry Stage",
        why_it_matters="May indicate an early quenched massive galaxy or dust-obscured AGN.",
        supporting_evidence={"d4000": 1.85, "redshift": 8.2},
    )
    grid_err = DiagnosticFinding(
        category=DiagnosticCategory.GENUINE_ERROR,
        code="METALLICITY_OUT_OF_RANGE",
        summary="Requested metallicity Z=0.06 exceeds FSPS v3.2 grid ceiling (Z_max=0.03)",
        what_happened="Selected FSPS grid covers Z=[0.0002, 0.03]; model requested Z=0.06.",
        where="specsynth.adapters.fsps",
        why_it_matters="Silent extrapolation would produce unphysical stellar mass-to-light ratios.",
        supporting_evidence={"requested_z": 0.06, "grid_max_z": 0.03},
        documentation_url="https://dfm.io/python-fsps/current/",
        troubleshooting_steps=("Select BPASS v2.2 grid (Z_max=0.04)", "Clamp model prior within Z<=0.03"),
    )
    proposal = RemediationProposal(
        proposal_id="prop_z_01",
        target_finding_code="METALLICITY_OUT_OF_RANGE",
        description="Switch SSP adapter to BPASS v2.2 high-Z grid",
        proposed_config_changes={"ssp_model": "bpass_v2.2", "metallicity_z": 0.04},
        scientific_consequences="Includes binary stellar evolution; shifts UV slope by ~0.08 mag.",
    )

    res = ScientificResultContract(
        result_id="res_eagle_001",
        quantity_name="broadband_photometry_ab",
        physical_units="AB mag",
        source_provenance=src,
        execution_provenance=exe,
        payload={"jwst_f200w": 24.5, "jwst_f444w": 23.1},
        methods_config={"ssp_model": "fsps_v3.2", "metallicity_z": 0.06},
        uncertainty=ResultUncertainty(status="not_estimated"),
        reproducibility=ReproducibilityRecord(package_version="1.0.0", git_sha="test_sha", seed=42),
        diagnostics=[unusual, grid_err],
        remediation_proposals=[proposal],
    )

    # Unusual scientific result is automatically flagged as discovery candidate, NOT an error
    assert unusual.is_discovery_candidate is True
    assert res.output_sha256 is not None
    serialized = res.to_dict()
    assert serialized["dimensions"]["1_source_identity"]["canonical_family"] == "EAGLE"
    assert serialized["dimensions"]["2_source_verification"] == "declared"
    assert serialized["dimensions"]["5_scientific_validation"] == "not_assessed"
    assert serialized["uncertainty"]["status"] == "not_estimated"

    # Guided remediation requires approval & preserves original result SHA-256 + history
    reproduced = res.approve_and_reproduce(
        proposal_id="prop_z_01",
        new_payload={"jwst_f200w": 24.42, "jwst_f444w": 23.05},
        new_execution_provenance=exe,
        researcher_id="dr_sankar",
    )
    assert proposal.approval_status == "approved"
    assert proposal.approved_by == "dr_sankar"
    assert reproduced.reproducibility.parent_result_sha256 == res.output_sha256
    assert len(reproduced.reproducibility.remediation_history) == 1
    assert reproduced.reproducibility.remediation_history[0]["parent_output_sha256"] == res.output_sha256
    assert reproduced.methods_config["ssp_model"] == "bpass_v2.2"
