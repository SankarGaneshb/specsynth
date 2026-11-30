"""
specsynth.contracts.result
==========================
Canonical Scientific Result Contract & Researcher Diagnostics / Guided Remediation (Issue #35).

Unifies the five independent dimensions from Issue #38 inside a single result contract:
  1. Source identity (SourceIdentityRecord)
  2. Source verification (VerificationStatus)
  3. Data classification (DataMode)
  4. Execution provenance (ExecutionProvenance)
  5. Scientific validation (ScientificValidationStatus)

Implements the 6-step Researcher Diagnostics and Guided Remediation workflow:
  Detect -> Explain -> Guide -> Review -> Approve -> Reproduce

Guiding principles:
  - "A scientific anomaly is an invitation to investigate, not an instruction to correct."
  - "Detect accurately. Explain transparently. Guide responsibly. Let the researcher decide. Preserve every original result."
  - Never silently extrapolate, substitute another grid, or relax a validation threshold.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import sys
from typing import Any, Optional

from specsynth.contracts.data_mode import (
    DataMode,
    ExecutionProvenance,
    ScientificValidationStatus,
    SourceIdentityRecord,
    SourceProvenance,
    VerificationStatus,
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
class DiagnosticFinding:
    """
    Transparent, evidence-backed diagnostic finding for researchers.
    Separates unusual scientific results (potential discoveries) from genuine errors.
    """
    category: DiagnosticCategory
    code: str
    summary: str
    what_happened: str
    where: str
    why_it_matters: str
    supporting_evidence: dict[str, Any] = field(default_factory=dict)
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

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["category"] = self.category.value
        d["troubleshooting_steps"] = list(self.troubleshooting_steps)
        return d


@dataclass
class RemediationProposal:
    """
    Guided remediation option requiring explicit researcher approval before reproduction.
    Specsynth never silently extrapolates, substitutes grids, or relaxes thresholds.
    """
    proposal_id: str
    target_finding_code: str
    description: str
    proposed_config_changes: dict[str, Any]
    scientific_consequences: str
    approval_status: str = "pending"  # "pending" | "approved" | "rejected"
    approved_by: Optional[str] = None
    approved_at_utc: Optional[str] = None
    reproduced_result_sha256: Optional[str] = None

    def __post_init__(self) -> None:
        if self.approval_status not in ("pending", "approved", "rejected"):
            raise ValueError(
                f"Invalid approval_status '{self.approval_status}'. Must be pending, approved, or rejected."
            )

    def approve(self, researcher_id: str = "researcher") -> None:
        self.approval_status = "approved"
        self.approved_by = researcher_id
        self.approved_at_utc = datetime.now(timezone.utc).isoformat()

    def reject(self, researcher_id: str = "researcher") -> None:
        self.approval_status = "rejected"
        self.approved_by = researcher_id
        self.approved_at_utc = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ResultUncertainty:
    """Explicit uncertainty representation — never fabricated when unestimated."""
    status: str = "not_estimated"  # "propagated" | "not_estimated"
    values: dict[str, Any] = field(default_factory=dict)
    method: Optional[str] = None

    def __post_init__(self) -> None:
        if self.status not in ("propagated", "not_estimated"):
            raise ValueError("ResultUncertainty.status must be 'propagated' or 'not_estimated'")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ReproducibilityRecord:
    """Immutable environment and lineage metadata for reproducible execution."""
    package_version: str
    git_sha: Optional[str] = None
    python_version: str = field(default_factory=lambda: sys.version.split()[0])
    seed: Optional[int] = None
    deterministic: bool = True
    parent_result_sha256: Optional[str] = None
    remediation_history: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["remediation_history"] = list(self.remediation_history)
        return d


def compute_canonical_payload_sha256(payload: dict[str, Any]) -> str:
    """Compute deterministic SHA-256 over canonical JSON serialization of result payload."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class ScientificResultContract:
    """
    Canonical Scientific Result Contract (Issue #35) unifying all five provenance/validation
    dimensions from Issue #38 with Researcher Diagnostics and Guided Remediation.
    """
    result_id: str
    quantity_name: str
    physical_units: str
    source_provenance: SourceProvenance
    execution_provenance: ExecutionProvenance
    payload: dict[str, Any]
    methods_config: dict[str, Any] = field(default_factory=dict)
    coordinate_frame: Optional[str] = None
    cosmology: Optional[dict[str, float]] = None
    uncertainty: ResultUncertainty = field(default_factory=ResultUncertainty)
    scientific_validation: ScientificValidationStatus = ScientificValidationStatus.NOT_ASSESSED
    validation_notes: Optional[str] = None
    reproducibility: ReproducibilityRecord = field(
        default_factory=lambda: ReproducibilityRecord(package_version="1.0.0")
    )
    diagnostics: list[DiagnosticFinding] = field(default_factory=list)
    remediation_proposals: list[RemediationProposal] = field(default_factory=list)
    output_sha256: Optional[str] = None
    schema_version: str = "1.0.0"

    def __post_init__(self) -> None:
        if not self.result_id or not self.quantity_name or not self.physical_units:
            raise ValueError("ScientificResultContract requires result_id, quantity_name, and physical_units")
        if isinstance(self.scientific_validation, str):
            self.scientific_validation = ScientificValidationStatus.from_str(self.scientific_validation)

        # Synchronize scientific_validation with source_provenance
        if self.source_provenance.data_mode == DataMode.SIMULATION_DERIVED:
            if not self.source_provenance.is_verified or not self.source_provenance.content_sha256:
                raise ValueError(
                    "ScientificResultContract fail-closed invariant: data_classification 'simulation_derived' "
                    "requires verified source_provenance with cryptographic content_sha256."
                )

        computed_sha = compute_canonical_payload_sha256(self.payload)
        if self.output_sha256 and self.output_sha256.lower() != computed_sha.lower():
            raise ValueError(
                f"Output integrity mismatch: declared output_sha256 '{self.output_sha256}' != computed '{computed_sha}'"
            )
        self.output_sha256 = computed_sha

    @property
    def source_identity(self) -> Optional[SourceIdentityRecord]:
        return self.source_provenance.source_identity

    @property
    def source_verification(self) -> VerificationStatus:
        return self.source_provenance.verification_status

    @property
    def data_classification(self) -> DataMode:
        return self.source_provenance.data_mode

    def approve_and_reproduce(
        self,
        proposal_id: str,
        new_payload: dict[str, Any],
        new_execution_provenance: ExecutionProvenance,
        new_methods_config: Optional[dict[str, Any]] = None,
        researcher_id: str = "researcher",
        new_result_id: Optional[str] = None,
    ) -> ScientificResultContract:
        """
        Step 5 & 6 (Approve -> Reproduce):
        Explicitly approves a guided remediation proposal and creates a NEW result
        preserving the original result SHA-256 and full diagnostic history.
        """
        target = next((p for p in self.remediation_proposals if p.proposal_id == proposal_id), None)
        if target is None:
            raise ValueError(f"Remediation proposal '{proposal_id}' not found on result '{self.result_id}'")
        if target.approval_status == "rejected":
            raise ValueError(f"Cannot reproduce rejected proposal '{proposal_id}'")
        if target.approval_status != "approved":
            target.approve(researcher_id=researcher_id)

        merged_methods = dict(self.methods_config)
        if new_methods_config:
            merged_methods.update(new_methods_config)
        else:
            merged_methods.update(target.proposed_config_changes)

        history_entry = {
            "parent_result_id": self.result_id,
            "parent_output_sha256": self.output_sha256,
            "proposal_id": target.proposal_id,
            "approved_by": target.approved_by,
            "approved_at_utc": target.approved_at_utc,
            "proposed_config_changes": target.proposed_config_changes,
            "original_diagnostics": [d.to_dict() for d in self.diagnostics],
        }
        new_repro = ReproducibilityRecord(
            package_version=self.reproducibility.package_version,
            git_sha=self.reproducibility.git_sha,
            python_version=self.reproducibility.python_version,
            seed=self.reproducibility.seed,
            deterministic=self.reproducibility.deterministic,
            parent_result_sha256=self.output_sha256,
            remediation_history=self.reproducibility.remediation_history + (history_entry,),
        )
        reproduced = ScientificResultContract(
            result_id=new_result_id or f"{self.result_id}_remediated_{target.proposal_id}",
            quantity_name=self.quantity_name,
            physical_units=self.physical_units,
            source_provenance=self.source_provenance,
            execution_provenance=new_execution_provenance,
            payload=new_payload,
            methods_config=merged_methods,
            coordinate_frame=self.coordinate_frame,
            cosmology=self.cosmology,
            uncertainty=self.uncertainty,
            scientific_validation=self.scientific_validation,
            validation_notes=self.validation_notes,
            reproducibility=new_repro,
            diagnostics=[],
            remediation_proposals=[],
        )
        target.reproduced_result_sha256 = reproduced.output_sha256
        return reproduced

    def to_dict(self) -> dict[str, Any]:
        """Serialize with all 5 independent dimensions and researcher diagnostics."""
        return {
            "schema_version": self.schema_version,
            "result_id": self.result_id,
            "scientific_meaning": {
                "quantity_name": self.quantity_name,
                "physical_units": self.physical_units,
                "coordinate_frame": self.coordinate_frame,
                "cosmology": self.cosmology,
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
            "methods_config": self.methods_config,
            "payload": self.payload,
            "output_sha256": self.output_sha256,
            "uncertainty": self.uncertainty.to_dict(),
            "validation_evidence": {
                "status": self.scientific_validation.value,
                "notes": self.validation_notes,
            },
            "reproducibility": self.reproducibility.to_dict(),
            "diagnostics": [d.to_dict() for d in self.diagnostics],
            "remediation_proposals": [p.to_dict() for p in self.remediation_proposals],
        }
