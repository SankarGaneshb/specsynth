"""
specsynth.contracts.result
==========================
Canonical Scientific Result Contract & Researcher Diagnostics / Guided Remediation (Issue #35).

Unifies the five independent dimensions from Issue #38 inside an immutable, integrity-sealed
result contract (F-02, F-03, F-10):
  1. Source identity (SourceIdentityRecord)
  2. Source verification (VerificationStatus)
  3. Data classification (DataMode)
  4. Execution provenance (ExecutionProvenance)
  5. Scientific validation (ScientificValidationStatus)

Implements the 6-step Researcher Diagnostics and Guided Remediation workflow:
  Detect -> Explain -> Guide -> Review -> Approve -> Reproduce

F-02: Explicit approval (approve_proposal with ApprovalContext) is strictly separated from
      reproduction (reproduce_from_proposal), which rejects pending/rejected proposals.
F-03: Contract and nested payload/methods are recursively frozen via _freeze_value() and
      protected by both payload_sha256 and full result_contract_sha256.
F-10: ScientificValidationStatus is enforced consistent between SourceProvenance and Result.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import sys
from types import MappingProxyType
from typing import Any, Optional

from specsynth.contracts.data_mode import (
    DataMode,
    ExecutionProvenance,
    ScientificValidationStatus,
    SourceIdentityRecord,
    SourceProvenance,
    VerificationStatus,
    _freeze_value,
    _unfreeze_value,
)


class DiagnosticCategory(str, Enum):
    """
    Four-way diagnostic classification distinguishing genuine errors from
    discovery candidates and incomplete evidence.
    """
    GENUINE_ERROR = "genuine_error"
    WARNING_QUALITY_CONCERN = "warning_quality_concern"
    UNUSUAL_SCIENTIFIC_RESULT = "unusual_scientific_result"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"

    @classmethod
    def from_str(cls, val: str | DiagnosticCategory) -> DiagnosticCategory:
        if isinstance(val, cls):
            return val
        s = str(val).strip().lower()
        for member in cls:
            if member.value == s:
                return member
        raise ValueError(
            f"Invalid diagnostic_category '{val}'. Must be one of: {[m.value for m in cls]}"
        )


@dataclass(frozen=True)
class ApprovalContext:
    """F-02: Explicit, auditable approval authority context (no default actor)."""
    actor_id: str
    auth_mechanism: str
    rationale: str = ""

    def __post_init__(self) -> None:
        if not self.actor_id or not str(self.actor_id).strip():
            raise ValueError("ApprovalContext requires non-empty actor_id")
        if not self.auth_mechanism or not str(self.auth_mechanism).strip():
            raise ValueError("ApprovalContext requires non-empty auth_mechanism")

    def to_dict(self) -> dict[str, Any]:
        return {
            "actor_id": self.actor_id,
            "auth_mechanism": self.auth_mechanism,
            "rationale": self.rationale,
        }


@dataclass(frozen=True)
class DiagnosticFinding:
    """
    Immutable, evidence-backed diagnostic finding for researchers.
    Separates unusual scientific results (potential discoveries) from genuine errors.
    """
    category: DiagnosticCategory
    code: str
    summary: str
    what_happened: str
    where: str
    why_it_matters: str
    supporting_evidence: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    documentation_url: Optional[str] = None
    troubleshooting_steps: tuple[str, ...] = field(default_factory=tuple)
    is_discovery_candidate: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.category, str):
            object.__setattr__(self, "category", DiagnosticCategory.from_str(self.category))
        if self.category == DiagnosticCategory.UNUSUAL_SCIENTIFIC_RESULT and not self.is_discovery_candidate:
            object.__setattr__(self, "is_discovery_candidate", True)
        if not self.code or not self.summary:
            raise ValueError("DiagnosticFinding requires non-empty code and summary")
        object.__setattr__(self, "supporting_evidence", _freeze_value(dict(self.supporting_evidence or {})))
        object.__setattr__(self, "troubleshooting_steps", tuple(str(s) for s in self.troubleshooting_steps))

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category.value,
            "code": self.code,
            "summary": self.summary,
            "what_happened": self.what_happened,
            "where": self.where,
            "why_it_matters": self.why_it_matters,
            "supporting_evidence": _unfreeze_value(self.supporting_evidence),
            "documentation_url": self.documentation_url,
            "troubleshooting_steps": list(self.troubleshooting_steps),
            "is_discovery_candidate": self.is_discovery_candidate,
        }


@dataclass(frozen=True)
class RemediationProposal:
    """
    Immutable guided remediation option requiring explicit researcher approval
    via ApprovalContext before reproduction (F-02).
    """
    proposal_id: str
    target_finding_code: str
    description: str
    proposed_config_changes: Mapping[str, Any]
    scientific_consequences: str
    approval_status: str = "pending"  # "pending" | "approved" | "rejected"
    approved_by: Optional[str] = None
    auth_mechanism: Optional[str] = None
    approval_rationale: Optional[str] = None
    approved_at_utc: Optional[str] = None
    reproduced_result_sha256: Optional[str] = None

    def __post_init__(self) -> None:
        if self.approval_status not in ("pending", "approved", "rejected"):
            raise ValueError(
                f"Invalid approval_status '{self.approval_status}'. Must be pending, approved, or rejected."
            )
        object.__setattr__(
            self,
            "proposed_config_changes",
            _freeze_value(dict(self.proposed_config_changes or {})),
        )

    def with_approval(self, approval_context: ApprovalContext) -> RemediationProposal:
        """Return a new approved RemediationProposal bound to an explicit ApprovalContext."""
        if not isinstance(approval_context, ApprovalContext):
            raise TypeError("Approval requires an explicit ApprovalContext instance")
        return replace(
            self,
            approval_status="approved",
            approved_by=approval_context.actor_id,
            auth_mechanism=approval_context.auth_mechanism,
            approval_rationale=approval_context.rationale,
            approved_at_utc=datetime.now(timezone.utc).isoformat(),
        )

    def with_rejection(self, approval_context: ApprovalContext) -> RemediationProposal:
        if not isinstance(approval_context, ApprovalContext):
            raise TypeError("Rejection requires an explicit ApprovalContext instance")
        return replace(
            self,
            approval_status="rejected",
            approved_by=approval_context.actor_id,
            auth_mechanism=approval_context.auth_mechanism,
            approval_rationale=approval_context.rationale,
            approved_at_utc=datetime.now(timezone.utc).isoformat(),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "target_finding_code": self.target_finding_code,
            "description": self.description,
            "proposed_config_changes": _unfreeze_value(self.proposed_config_changes),
            "scientific_consequences": self.scientific_consequences,
            "approval_status": self.approval_status,
            "approved_by": self.approved_by,
            "auth_mechanism": self.auth_mechanism,
            "approval_rationale": self.approval_rationale,
            "approved_at_utc": self.approved_at_utc,
            "reproduced_result_sha256": self.reproduced_result_sha256,
        }


@dataclass(frozen=True)
class ResultUncertainty:
    """Immutable uncertainty representation — never fabricated when unestimated."""
    status: str = "not_estimated"  # "propagated" | "not_estimated"
    values: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    method: Optional[str] = None

    def __post_init__(self) -> None:
        if self.status not in ("propagated", "not_estimated"):
            raise ValueError("ResultUncertainty.status must be 'propagated' or 'not_estimated'")
        object.__setattr__(self, "values", _freeze_value(dict(self.values or {})))

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "values": _unfreeze_value(self.values),
            "method": self.method,
        }


@dataclass(frozen=True)
class ReproducibilityRecord:
    """Immutable environment and lineage metadata for reproducible execution."""
    package_version: str
    git_sha: Optional[str] = None
    python_version: str = field(default_factory=lambda: sys.version.split()[0])
    seed: Optional[int] = None
    deterministic: bool = True
    parent_result_sha256: Optional[str] = None
    remediation_history: tuple[Mapping[str, Any], ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        object.__setattr__(self, "remediation_history", _freeze_value(tuple(self.remediation_history or ())))

    def to_dict(self) -> dict[str, Any]:
        return {
            "package_version": self.package_version,
            "git_sha": self.git_sha,
            "python_version": self.python_version,
            "seed": self.seed,
            "deterministic": self.deterministic,
            "parent_result_sha256": self.parent_result_sha256,
            "remediation_history": _unfreeze_value(self.remediation_history),
        }


def compute_canonical_payload_sha256(payload: Mapping[str, Any]) -> str:
    """Compute deterministic SHA-256 over canonical JSON serialization of result payload."""
    canonical = json.dumps(_unfreeze_value(payload), sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_result_contract_sha256(contract_envelope: dict[str, Any]) -> str:
    """Compute deterministic SHA-256 over the full ScientificResultContract envelope (F-03)."""
    canonical = json.dumps(contract_envelope, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ScientificResultContract:
    """
    Immutable Canonical Scientific Result Contract (Issue #35, F-02, F-03, F-10)
    unifying all five provenance/validation dimensions from Issue #38 with
    Researcher Diagnostics and Guided Remediation.
    """
    result_id: str
    quantity_name: str
    physical_units: str
    source_provenance: SourceProvenance
    execution_provenance: ExecutionProvenance
    payload: Mapping[str, Any]
    methods_config: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    coordinate_frame: Optional[str] = None
    cosmology: Optional[Mapping[str, float]] = None
    uncertainty: ResultUncertainty = field(default_factory=ResultUncertainty)
    scientific_validation: Optional[ScientificValidationStatus] = None
    validation_notes: Optional[str] = None
    reproducibility: ReproducibilityRecord = field(
        default_factory=lambda: ReproducibilityRecord(package_version="1.0.0")
    )
    diagnostics: tuple[DiagnosticFinding, ...] = field(default_factory=tuple)
    remediation_proposals: tuple[RemediationProposal, ...] = field(default_factory=tuple)
    payload_sha256: Optional[str] = None
    result_contract_sha256: Optional[str] = None
    schema_version: str = "1.0.0"

    def __post_init__(self) -> None:
        if not self.result_id or not self.quantity_name or not self.physical_units:
            raise ValueError("ScientificResultContract requires result_id, quantity_name, and physical_units")

        # F-10: Enforce consistency between SourceProvenance and ScientificResultContract scientific_validation
        if self.scientific_validation is None:
            object.__setattr__(self, "scientific_validation", self.source_provenance.scientific_validation)
        else:
            sv = (
                ScientificValidationStatus.from_str(self.scientific_validation)
                if isinstance(self.scientific_validation, str)
                else self.scientific_validation
            )
            object.__setattr__(self, "scientific_validation", sv)
            if sv != self.source_provenance.scientific_validation:
                raise ValueError(
                    f"F-10 Consistency Violation: ScientificResultContract.scientific_validation "
                    f"('{sv.value}') contradicts SourceProvenance.scientific_validation "
                    f"('{self.source_provenance.scientific_validation.value}')."
                )

        # Fail-closed invariant for simulation_derived
        if self.source_provenance.data_mode == DataMode.SIMULATION_DERIVED:
            if not self.source_provenance.is_verified or not self.source_provenance.content_sha256:
                raise ValueError(
                    "ScientificResultContract fail-closed invariant: data_classification 'simulation_derived' "
                    "requires verified source_provenance with cryptographic content_sha256."
                )

        # F-03: Recursively freeze payload, methods_config, cosmology, diagnostics, proposals
        object.__setattr__(self, "payload", _freeze_value(dict(self.payload)))
        object.__setattr__(self, "methods_config", _freeze_value(dict(self.methods_config or {})))
        if self.cosmology is not None:
            object.__setattr__(self, "cosmology", _freeze_value(dict(self.cosmology)))
        object.__setattr__(self, "diagnostics", tuple(self.diagnostics or ()))
        object.__setattr__(self, "remediation_proposals", tuple(self.remediation_proposals or ()))

        # F-03: Compute & verify both payload_sha256 and full result_contract_sha256
        computed_payload_sha = compute_canonical_payload_sha256(self.payload)
        if self.payload_sha256 and self.payload_sha256.lower() != computed_payload_sha.lower():
            raise ValueError(
                f"Payload integrity mismatch: declared payload_sha256 '{self.payload_sha256}' != computed '{computed_payload_sha}'"
            )
        object.__setattr__(self, "payload_sha256", computed_payload_sha)

        contract_envelope = {
            "schema_version": self.schema_version,
            "result_id": self.result_id,
            "scientific_meaning": {
                "quantity_name": self.quantity_name,
                "physical_units": self.physical_units,
                "coordinate_frame": self.coordinate_frame,
                "cosmology": _unfreeze_value(self.cosmology),
            },
            "source_provenance": self.source_provenance.to_dict(),
            "execution_provenance": self.execution_provenance.to_dict(),
            "methods_config": _unfreeze_value(self.methods_config),
            "payload_sha256": computed_payload_sha,
            "uncertainty": self.uncertainty.to_dict(),
            "scientific_validation": self.scientific_validation.value,
            "reproducibility": self.reproducibility.to_dict(),
        }
        computed_contract_sha = compute_result_contract_sha256(contract_envelope)
        if self.result_contract_sha256 and self.result_contract_sha256.lower() != computed_contract_sha.lower():
            raise ValueError(
                f"Result-contract integrity mismatch: declared result_contract_sha256 "
                f"'{self.result_contract_sha256}' != computed '{computed_contract_sha}'"
            )
        object.__setattr__(self, "result_contract_sha256", computed_contract_sha)

    @property
    def output_sha256(self) -> str:
        """Backward-compatible alias for payload_sha256."""
        return self.payload_sha256 or ""

    @property
    def source_identity(self) -> Optional[SourceIdentityRecord]:
        return self.source_provenance.source_identity

    @property
    def source_verification(self) -> VerificationStatus:
        return self.source_provenance.verification_status

    @property
    def data_classification(self) -> DataMode:
        return self.source_provenance.data_mode

    def approve_proposal(
        self,
        proposal_id: str,
        approval_context: ApprovalContext,
    ) -> ScientificResultContract:
        """
        F-02 Step 5 (Approve): Explicitly approve a pending proposal using an auditable
        ApprovalContext. Returns a new immutable ScientificResultContract preserving history.
        """
        if not isinstance(approval_context, ApprovalContext):
            raise TypeError("approve_proposal requires an explicit ApprovalContext")
        found = False
        updated_proposals: list[RemediationProposal] = []
        for p in self.remediation_proposals:
            if p.proposal_id == proposal_id:
                found = True
                if p.approval_status == "rejected":
                    raise ValueError(f"Cannot approve rejected proposal '{proposal_id}'")
                updated_proposals.append(p.with_approval(approval_context))
            else:
                updated_proposals.append(p)
        if not found:
            raise ValueError(f"Remediation proposal '{proposal_id}' not found on result '{self.result_id}'")
        return replace(
            self,
            remediation_proposals=tuple(updated_proposals),
            result_contract_sha256=None,  # Recompute for updated proposal state
        )

    def reproduce_from_proposal(
        self,
        proposal_id: str,
        new_payload: dict[str, Any],
        new_execution_provenance: ExecutionProvenance,
        new_methods_config: Optional[dict[str, Any]] = None,
        new_result_id: Optional[str] = None,
    ) -> ScientificResultContract:
        """
        F-02 Step 6 (Reproduce): Create a new result from an ALREADY-APPROVED proposal.
        Strictly rejects pending or rejected proposals; preserves parent_result_sha256
        and full diagnostic history.
        """
        target = next((p for p in self.remediation_proposals if p.proposal_id == proposal_id), None)
        if target is None:
            raise ValueError(f"Remediation proposal '{proposal_id}' not found on result '{self.result_id}'")
        if target.approval_status != "approved":
            raise ValueError(
                f"F-02 Violation: Proposal '{proposal_id}' must be explicitly approved via "
                f"approve_proposal() before reproduction (current status='{target.approval_status}')."
            )

        merged_methods = dict(_unfreeze_value(self.methods_config))
        if new_methods_config:
            merged_methods.update(new_methods_config)
        else:
            merged_methods.update(_unfreeze_value(target.proposed_config_changes))

        history_entry = {
            "parent_result_id": self.result_id,
            "parent_payload_sha256": self.payload_sha256,
            "parent_result_contract_sha256": self.result_contract_sha256,
            "proposal_id": target.proposal_id,
            "approved_by": target.approved_by,
            "auth_mechanism": target.auth_mechanism,
            "approved_at_utc": target.approved_at_utc,
            "proposed_config_changes": _unfreeze_value(target.proposed_config_changes),
            "original_diagnostics": [d.to_dict() for d in self.diagnostics],
        }
        new_repro = ReproducibilityRecord(
            package_version=self.reproducibility.package_version,
            git_sha=self.reproducibility.git_sha,
            python_version=self.reproducibility.python_version,
            seed=self.reproducibility.seed,
            deterministic=self.reproducibility.deterministic,
            parent_result_sha256=self.result_contract_sha256,
            remediation_history=self.reproducibility.remediation_history + (history_entry,),
        )
        return ScientificResultContract(
            result_id=new_result_id or f"{self.result_id}_remediated_{target.proposal_id}",
            quantity_name=self.quantity_name,
            physical_units=self.physical_units,
            source_provenance=self.source_provenance,
            execution_provenance=new_execution_provenance,
            payload=new_payload,
            methods_config=merged_methods,
            coordinate_frame=self.coordinate_frame,
            cosmology=_unfreeze_value(self.cosmology),
            uncertainty=self.uncertainty,
            scientific_validation=self.scientific_validation,
            validation_notes=self.validation_notes,
            reproducibility=new_repro,
            diagnostics=(),
            remediation_proposals=(),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize with all 5 independent dimensions, dual integrity digests, and diagnostics."""
        return {
            "schema_version": self.schema_version,
            "result_id": self.result_id,
            "scientific_meaning": {
                "quantity_name": self.quantity_name,
                "physical_units": self.physical_units,
                "coordinate_frame": self.coordinate_frame,
                "cosmology": _unfreeze_value(self.cosmology),
            },
            "dimensions": {
                "1_source_identity": self.source_identity.to_dict() if self.source_identity else None,
                "2_source_verification": self.source_verification.value,
                "3_data_classification": self.data_classification.value,
                "4_execution_provenance": self.execution_provenance.to_dict(),
                "5_scientific_validation": self.scientific_validation.value,
            },
            "source_provenance": self.source_provenance.to_dict(),
            "execution_provenance": self.execution_provenance.to_dict(),
            "methods_config": _unfreeze_value(self.methods_config),
            "payload": _unfreeze_value(self.payload),
            "payload_sha256": self.payload_sha256,
            "output_sha256": self.payload_sha256,
            "result_contract_sha256": self.result_contract_sha256,
            "uncertainty": self.uncertainty.to_dict(),
            "validation_evidence": {
                "status": self.scientific_validation.value,
                "notes": self.validation_notes,
            },
            "reproducibility": self.reproducibility.to_dict(),
            "diagnostics": [d.to_dict() for d in self.diagnostics],
            "remediation_proposals": [p.to_dict() for p in self.remediation_proposals],
        }
