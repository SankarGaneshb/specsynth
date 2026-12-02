"""
specsynth.contracts.data_mode
=============================
Canonical DataMode, ExecutionMode, and Structured Provenance Specifications (v1.2.0).

Strictly decouples two orthogonal dimensions:
1. Source / Data Provenance: Where input data originated and what it physically represents
   (simulation_derived, cached_reference, analytical_mock, illustrative_demo, unknown_unverified).
2. Execution Provenance: Where and how the active result was computed
   (live_backend, client_browser, precomputed_cached).

Enforces non-promotion, authentic manifest checking, and truth-in-labeling invariants fail-closed.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import InitVar, asdict, dataclass, field, fields
from datetime import datetime, timezone
from enum import Enum
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
from types import MappingProxyType
from typing import Any, Optional, Union


class VerificationStatus(str, Enum):
    """
    Authoritative verification status of data provenance.
    Requires auditable proof against trusted manifests or cryptographic checksums.
    """
    UNKNOWN = "unknown"        # Unverified / no manifest available / incomplete evidence
    DECLARED = "declared"      # Caller asserted metadata without independent validation
    VERIFIED = "verified"      # Independently verified against immutable trusted manifest & source metadata
    INVALID = "invalid"        # Failed validation, tampered checksum, or conflicting identity

    @classmethod
    def from_str(cls, val: str | VerificationStatus) -> VerificationStatus:
        """Parse canonical verification status strings fail-closed (no loose promotion aliases)."""
        if isinstance(val, cls):
            return val
        s = str(val).strip().lower()
        for member in cls:
            if member.value == s:
                return member
        if s in ("none", ""):
            return cls.UNKNOWN
        raise ValueError(
            f"Invalid verification_status '{val}'. Must be one of: {[m.value for m in cls]}"
        )


class ScientificValidationStatus(str, Enum):
    """Dimension 5: Independent scientific validation status (separate from software tests)."""
    NOT_ASSESSED = "not_assessed"
    TESTED = "tested"
    INDEPENDENTLY_VALIDATED = "independently_validated"

    @classmethod
    def from_str(cls, val: str | ScientificValidationStatus) -> ScientificValidationStatus:
        if isinstance(val, cls):
            return val
        s = str(val).strip().lower()
        for member in cls:
            if member.value == s:
                return member
        raise ValueError(
            f"Invalid scientific_validation '{val}'. Must be one of: {[m.value for m in cls]}"
        )


class DataMode(str, Enum):
    """Canonical data provenance / classification modes (Dimension 3)."""
    SIMULATION_DERIVED = "simulation_derived"
    CACHED_REFERENCE = "cached_reference"
    ANALYTICAL_MOCK = "analytical_mock"
    ILLUSTRATIVE_DEMO = "illustrative_demo"
    OBSERVATIONAL = "observational"
    UNKNOWN_UNVERIFIED = "unknown_unverified"

    @classmethod
    def from_str(cls, val: str | DataMode) -> DataMode:
        """
        Parse canonical DataMode string fail-closed.
        Issue #38: Identity-promoting aliases ('tng', 'real', 'snapshot', 'simulation',
        'live', 'gemm', etc.) are strictly rejected so recognising a source name
        never promotes data into SIMULATION_DERIVED.
        F-04: Deprecated 'live_computation' is explicitly rejected in favor of ExecutionMode.LIVE_BACKEND.
        """
        if isinstance(val, cls):
            return val
        s = str(val).strip().lower()
        if s == "live_computation":
            raise ValueError(
                "F-04 Error: 'live_computation' is an execution mode, not a valid DataMode source classification. "
                "Use ExecutionMode.LIVE_BACKEND for execution_provenance and an authentic source classification "
                f"for DataMode: {[m.value for m in cls]}"
            )
        for member in cls:
            if member.value == s:
                return member
        if s in ("unknown", "unverified", "none", ""):
            return cls.UNKNOWN_UNVERIFIED
        raise ValueError(
            f"Invalid data_mode '{val}'. Identity-promoting aliases are disallowed; "
            f"must be one of: {[m.value for m in cls]}"
        )

    def is_empirical_science(self) -> bool:
        """True if this mode represents genuine empirical simulation data (F-04: excludes execution modes)."""
        return self == DataMode.SIMULATION_DERIVED

    def is_mock_or_demo(self) -> bool:
        """True if this data represents an analytical mock or illustrative demo."""
        return self in (DataMode.ANALYTICAL_MOCK, DataMode.ILLUSTRATIVE_DEMO, DataMode.UNKNOWN_UNVERIFIED)

    def is_verified_scientific(self) -> bool:
        """True if this data mode represents an authorized, verified scientific source (F-04: excludes execution modes)."""
        return self in (DataMode.SIMULATION_DERIVED, DataMode.CACHED_REFERENCE)


class ExecutionMode(str, Enum):
    """Canonical computation execution modes."""
    LIVE_BACKEND = "live_backend"           # Live Python GEMM contraction (:8000)
    CLIENT_BROWSER = "client_browser"       # In-browser client JavaScript forward model
    PRECOMPUTED_CACHED = "precomputed_cached"  # Stored reference snapshot on disk or memory

    @classmethod
    def from_str(cls, val: str | ExecutionMode) -> ExecutionMode:
        if isinstance(val, cls):
            return val
        s = str(val).strip().lower()
        for member in cls:
            if member.value == s:
                return member
        if s in ("backend", "live", "gemm", "server"):
            return cls.LIVE_BACKEND
        if s in ("client", "browser", "js", "client_side", "frontend"):
            return cls.CLIENT_BROWSER
        if s in ("cache", "cached", "precomputed", "disk", "static"):
            return cls.PRECOMPUTED_CACHED
        raise ValueError(
            f"Invalid execution_mode '{val}'. Must be one of: {[m.value for m in cls]}"
        )


REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class TrustedManifestEntry:
    """Immutable trust-root entry pinning a manifest path and its expected normalized SHA-256."""
    manifest_path: Path
    manifest_sha256: str


_TNG_3D_MANIFEST_ENTRY = TrustedManifestEntry(
    manifest_path=REPO_ROOT / "sample_models" / "3d" / "tng100_subhalo_real_manifest.json",
    manifest_sha256="76a00d1c10f0d35a841f65ede2577df4417efd117166b16a9882fed69c6eebe6",
)
_TNG_SUBLINK_MANIFEST_ENTRY = TrustedManifestEntry(
    manifest_path=REPO_ROOT / "sample_models" / "evolution" / "tng100_subhalo_424601_sublink_manifest.json",
    manifest_sha256="abe75c0d3c40f26a76dbb72bf086d27deff3ad7a93a0ff0959fa62c2901b31c4",
)

# Issue #36: Immutable trust root (MappingProxyType prevents runtime mutation)
TRUSTED_MANIFEST_REGISTRY: MappingProxyType[str, TrustedManifestEntry] = MappingProxyType({
    "tng100_subhalo_real": _TNG_3D_MANIFEST_ENTRY,
    "tng100_subhalo_424601": _TNG_3D_MANIFEST_ENTRY,
    "tng_424601": _TNG_3D_MANIFEST_ENTRY,
    "424601": _TNG_3D_MANIFEST_ENTRY,
    "tng100_subhalo_424601_sublink": _TNG_SUBLINK_MANIFEST_ENTRY,
    "tng100_subhalo_424601_sublink_tree": _TNG_SUBLINK_MANIFEST_ENTRY,
})


@dataclass(frozen=True)
class SourceIdentityRecord:
    """
    Issue #38: Typed Source Identity & Reference Record (Dimension 1).
    Recognises canonical simulation/catalog identity and attaches authoritative
    documentation, citations, release notes, and troubleshooting links — WITHOUT
    promoting verification_status or data_mode.
    Preserves both user-declared and file-derived identities and flags conflicts.
    """
    canonical_family: str
    canonical_suite: Optional[str] = None
    snapshot: Optional[Union[str, int]] = None
    subhalo_id: Optional[Union[str, int]] = None
    declared_identity: Optional[str] = None
    file_derived_identity: Optional[str] = None
    identity_conflict: bool = False
    conflict_details: Optional[str] = None
    documentation_url: Optional[str] = None
    citation: Optional[str] = None
    release_notes_url: Optional[str] = None
    troubleshooting_url: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


SOURCE_IDENTITY_CATALOG: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType({
    "illustristng_tng100_1": MappingProxyType({
        "canonical_family": "IllustrisTNG",
        "canonical_suite": "TNG100-1",
        "aliases": ("illustristng", "illustristng-100-1", "tng100-1", "tng100", "tng-100", "tng_100", "tng"),
        "documentation_url": "https://www.tng-project.org/data/docs/specifications/",
        "citation": "Nelson et al. (2019), Computational Astrophysics and Cosmology, 6, 2",
        "release_notes_url": "https://www.tng-project.org/data/docs/background/",
        "troubleshooting_url": "https://www.tng-project.org/data/docs/faq/",
    }),
    "illustristng_tng300_1": MappingProxyType({
        "canonical_family": "IllustrisTNG",
        "canonical_suite": "TNG300-1",
        "aliases": ("illustristng-300-1", "tng300-1", "tng300"),
        "documentation_url": "https://www.tng-project.org/data/docs/specifications/",
        "citation": "Nelson et al. (2019), Computational Astrophysics and Cosmology, 6, 2",
        "release_notes_url": "https://www.tng-project.org/data/docs/background/",
        "troubleshooting_url": "https://www.tng-project.org/data/docs/faq/",
    }),
    "eagle_refl0100n1504": MappingProxyType({
        "canonical_family": "EAGLE",
        "canonical_suite": "RefL0100N1504",
        "aliases": ("eagle", "eagle-ref", "refl0100n1504", "eagle_refl0100n1504"),
        "documentation_url": "https://icc.dur.ac.uk/Eagle/database.php",
        "citation": "Schaye et al. (2015), MNRAS, 446, 521; McAlpine et al. (2016), Astronomy and Computing, 15, 72",
        "release_notes_url": "https://icc.dur.ac.uk/Eagle/database.php",
        "troubleshooting_url": "https://icc.dur.ac.uk/Eagle/faq.php",
    }),
    "fire2_m12": MappingProxyType({
        "canonical_family": "FIRE-2",
        "canonical_suite": "Latte / m12",
        "aliases": ("fire", "fire2", "fire-2", "m12i"),
        "documentation_url": "https://fire.northwestern.edu/data/",
        "citation": "Wetzel et al. (2023), ApJS, 265, 44",
        "release_notes_url": "https://fire.northwestern.edu/data/",
        "troubleshooting_url": "https://fire.northwestern.edu/data/",
    }),
})


def _match_canonical_source(name: Optional[str]) -> Optional[dict[str, Any]]:
    if not name or not isinstance(name, str):
        return None
    norm = name.strip().lower()
    for entry in SOURCE_IDENTITY_CATALOG.values():
        if norm == entry["canonical_family"].lower() or norm == entry["canonical_suite"].lower():
            return entry
        if norm in entry["aliases"] or any(alias in norm for alias in entry["aliases"] if len(alias) >= 4):
            return entry
    return None


def resolve_source_identity(
    declared_name: Optional[str],
    snapshot: Optional[Union[str, int]] = None,
    subhalo_id: Optional[Union[str, int]] = None,
    file_derived_name: Optional[str] = None,
    file_derived_snapshot: Optional[Union[str, int]] = None,
    file_derived_subhalo_id: Optional[Union[str, int]] = None,
) -> SourceIdentityRecord:
    """
    Resolve a canonical SourceIdentityRecord from declared and/or file-derived names.
    Preserves both identities and detects conflicts explicitly without promoting authenticity.
    """
    dec_entry = _match_canonical_source(declared_name)
    file_entry = _match_canonical_source(file_derived_name)

    conflicts: list[str] = []
    if dec_entry and file_entry:
        if (
            dec_entry["canonical_family"] != file_entry["canonical_family"]
            or dec_entry["canonical_suite"] != file_entry["canonical_suite"]
        ):
            conflicts.append(
                f"Source mismatch: declared '{declared_name}' ({dec_entry['canonical_suite']}) "
                f"!= file-derived '{file_derived_name}' ({file_entry['canonical_suite']})"
            )
    elif declared_name and file_derived_name and declared_name.strip().lower() != file_derived_name.strip().lower():
        conflicts.append(f"Source mismatch: declared '{declared_name}' != file-derived '{file_derived_name}'")

    if snapshot is not None and file_derived_snapshot is not None and str(snapshot) != str(file_derived_snapshot):
        conflicts.append(f"Snapshot mismatch: declared {snapshot} != file-derived {file_derived_snapshot}")
    if subhalo_id is not None and file_derived_subhalo_id is not None and str(subhalo_id) != str(file_derived_subhalo_id):
        conflicts.append(f"Subhalo mismatch: declared {subhalo_id} != file-derived {file_derived_subhalo_id}")

    chosen = file_entry or dec_entry
    if chosen:
        return SourceIdentityRecord(
            canonical_family=chosen["canonical_family"],
            canonical_suite=chosen["canonical_suite"],
            snapshot=file_derived_snapshot if file_derived_snapshot is not None else snapshot,
            subhalo_id=file_derived_subhalo_id if file_derived_subhalo_id is not None else subhalo_id,
            declared_identity=declared_name,
            file_derived_identity=file_derived_name,
            identity_conflict=bool(conflicts),
            conflict_details="; ".join(conflicts) if conflicts else None,
            documentation_url=chosen["documentation_url"],
            citation=chosen["citation"],
            release_notes_url=chosen["release_notes_url"],
            troubleshooting_url=chosen["troubleshooting_url"],
        )

    return SourceIdentityRecord(
        canonical_family=declared_name or file_derived_name or "Unclassified Source",
        canonical_suite=None,
        snapshot=file_derived_snapshot if file_derived_snapshot is not None else snapshot,
        subhalo_id=file_derived_subhalo_id if file_derived_subhalo_id is not None else subhalo_id,
        declared_identity=declared_name,
        file_derived_identity=file_derived_name,
        identity_conflict=bool(conflicts),
        conflict_details="; ".join(conflicts) if conflicts else None,
    )

def _freeze_value(val: Any) -> Any:
    """
    Recursively freeze supported provenance metadata to immutable, JSON-compatible values.
    Rejects unsupported mutable or arbitrary Python objects (e.g., bytearray, custom objects)
    with TypeError so provenance metadata cannot harbor hidden mutable state.
    """
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, Mapping):
        frozen_items: dict[str, Any] = {}
        for k, v in val.items():
            if not isinstance(k, str):
                raise TypeError(f"Provenance metadata mapping keys must be str, got {type(k).__name__}")
            frozen_items[k] = _freeze_value(v)
        return MappingProxyType(frozen_items)
    if isinstance(val, (list, tuple)):
        return tuple(_freeze_value(v) for v in val)
    if isinstance(val, (set, frozenset)):
        return frozenset(_freeze_value(v) for v in val)
    raise TypeError(
        f"Unsupported provenance metadata value type '{type(val).__name__}'. "
        "Only JSON-compatible primitives (str, int, float, bool, None) and "
        "dict/list/tuple/set/frozenset containers are permitted."
    )


def _freeze_mapping(val: Optional[Mapping[str, Any]]) -> Optional[MappingProxyType]:
    if val is None:
        return None
    return _freeze_value(dict(val))


def _unfreeze_value(val: Any) -> Any:
    if isinstance(val, MappingProxyType):
        return {k: _unfreeze_value(v) for k, v in val.items()}
    if isinstance(val, dict):
        return {k: _unfreeze_value(v) for k, v in val.items()}
    if isinstance(val, (tuple, list)):
        return [_unfreeze_value(v) for v in val]
    if isinstance(val, (frozenset, set)):
        return [_unfreeze_value(v) for v in val]
    return val


def _build_verified_provenance_authority():
    """
    Closure-scoped operative attestation authority (F-01).

    Threat Model (F-01-B):
      - Defends against ordinary callers using the public API and accidental post-construction mutation.
      - Does NOT provide isolation against arbitrary code execution or hostile process-level attackers
        inside the trusted Python process (e.g., object.__setattr__ or private symbol inspection).
    """
    _secret = secrets.token_bytes(32)

    def _sign(asset_path: str, manifest_path: str, content_sha256: str) -> str:
        msg = (
            f"{os.path.abspath(asset_path)}|"
            f"{os.path.abspath(manifest_path)}|"
            f"{content_sha256.lower()}"
        ).encode("utf-8")
        return hmac.new(_secret, msg, hashlib.sha256).hexdigest()

    def _verify_tag(asset_path: Optional[str], manifest_path: Optional[str], content_sha256: Optional[str], tag: Optional[str]) -> bool:
        if not asset_path or not manifest_path or not content_sha256 or not tag:
            return False
        return hmac.compare_digest(_sign(asset_path, manifest_path, content_sha256), str(tag))

    def _construct_verified(
        cls,
        file_path: str,
        manifest_path: Optional[str] = None,
        data_mode: DataMode = DataMode.SIMULATION_DERIVED,
        parent_provenance: Optional[dict[str, Any]] = None,
    ) -> SourceProvenance:
        status, msg, manifest = verify_simulation_asset(file_path, manifest_path)
        if status != VerificationStatus.VERIFIED:
            raise ValueError(f"Operational verification failed for '{file_path}': {msg}")

        sim_info = manifest["simulation"]
        actual_sha = compute_file_sha256(file_path)
        checksums = manifest.get("checksums", {})
        m_path_str = str(manifest.get("_manifest_path") or manifest_path or "")
        tag = _sign(file_path, m_path_str, actual_sha)

        return cls(
            data_mode=data_mode,
            source_name=sim_info["name"],
            source_id=sim_info["subhalo_id"],
            snapshot=sim_info["snapshot"],
            redshift=manifest.get("redshift"),
            cosmology=sim_info.get("cosmology") or manifest.get("cosmology"),
            checksums=checksums,
            verification_status=VerificationStatus.VERIFIED,
            content_sha256=actual_sha,
            expected_sha256=checksums.get("hdf5_sha256") or checksums.get("tree_json_sha256") or actual_sha,
            manifest_path=m_path_str,
            asset_path=os.path.abspath(file_path),
            parent_provenance=parent_provenance,
            _attestation_tag=tag,
        )

    return _construct_verified, _verify_tag


_construct_verified_provenance, _verify_operative_attestation = _build_verified_provenance_authority()


@dataclass(frozen=True)
class SourceProvenance:
    """
    Immutable, structured specification of data origin and physical provenance (F-01).
    Guarantees evidence-based verification and disallows manufactured or post-hoc mutated metadata.

    Enforces Rule 1: Verification must be an operation, not a field.
    A caller cannot self-certify authenticity by passing verification_status='verified'
    to the public constructor or mutating fields (including nested mappings/lists/sets)
    after construction. Verified status is constructible ONLY via SourceProvenance.from_verified_asset().

    Threat Model:
      - Protects against ordinary callers using the public API and accidental mutation.
      - Does not guarantee protection against arbitrary code execution inside the same trusted Python process.
    """
    data_mode: DataMode
    source_name: str
    source_id: Optional[Union[str, int]] = None
    snapshot: Optional[Union[str, int]] = None
    redshift: Optional[float] = None
    cosmology: Optional[Mapping[str, float]] = None
    checksums: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    verification_status: VerificationStatus = VerificationStatus.UNKNOWN
    verification_state: str = "DECLARED_UNVERIFIED"
    content_sha256: Optional[str] = None
    expected_sha256: Optional[str] = None
    manifest_path: Optional[str] = None
    asset_path: Optional[str] = None
    parent_provenance: Optional[Mapping[str, Any]] = None
    source_identity: Optional[SourceIdentityRecord] = None
    scientific_validation: ScientificValidationStatus = ScientificValidationStatus.NOT_ASSESSED
    version: str = "1.0.0"
    _attestation_tag: InitVar[Optional[str]] = None
    _attested_operative: bool = field(default=False, init=False, repr=False)

    def __post_init__(self, _attestation_tag: Optional[str] = None) -> None:
        if isinstance(self.data_mode, str):
            object.__setattr__(self, "data_mode", DataMode.from_str(self.data_mode))
        if isinstance(self.verification_status, str):
            object.__setattr__(self, "verification_status", VerificationStatus.from_str(self.verification_status))
        if isinstance(self.scientific_validation, str):
            object.__setattr__(self, "scientific_validation", ScientificValidationStatus.from_str(self.scientific_validation))
        if isinstance(self.source_identity, dict):
            object.__setattr__(self, "source_identity", SourceIdentityRecord(**self.source_identity))
        if not self.source_name:
            raise ValueError("source_name must not be empty in SourceProvenance")

        # Freeze nested mappings to prevent post-construction mutation
        object.__setattr__(self, "cosmology", _freeze_mapping(self.cosmology))
        object.__setattr__(self, "checksums", _freeze_mapping(self.checksums or {}) or MappingProxyType({}))
        object.__setattr__(self, "parent_provenance", _freeze_mapping(self.parent_provenance))

        # Issue #38: Preserve canonical source identity + docs/citations without promoting authenticity
        if self.source_identity is None:
            object.__setattr__(
                self,
                "source_identity",
                resolve_source_identity(
                    declared_name=self.source_name,
                    snapshot=self.snapshot,
                    subhalo_id=self.source_id,
                ),
            )

        # Rule 1 / F-01 Enforcement: Verified state must be backed by closure-scoped operative HMAC attestation
        attested = False
        if self.verification_status == VerificationStatus.VERIFIED:
            attested = _verify_operative_attestation(
                self.asset_path,
                self.manifest_path,
                self.content_sha256,
                _attestation_tag,
            )
            if not attested:
                raise ValueError(
                    "Rule 1 Violation: SourceProvenance cannot be directly constructed with "
                    "verification_status='verified'. Verified state requires an unforgeable "
                    "operative verification attestation from SourceProvenance.from_verified_asset()."
                )
        object.__setattr__(self, "_attested_operative", attested)

        # Keep verification_state in sync for backward compatibility
        if self.verification_status == VerificationStatus.VERIFIED:
            object.__setattr__(self, "verification_state", "VERIFIED_AGAINST_MANIFEST")
        elif self.verification_status == VerificationStatus.INVALID:
            object.__setattr__(self, "verification_state", "TAMPERED_INVALID")
        elif self.verification_status == VerificationStatus.DECLARED:
            object.__setattr__(self, "verification_state", "DECLARED_UNVERIFIED")
        else:
            object.__setattr__(self, "verification_state", "UNAVAILABLE")

    @property
    def is_verified(self) -> bool:
        return (
            self.verification_status == VerificationStatus.VERIFIED
            and self._attested_operative
            and bool(self.content_sha256)
            and bool(self.manifest_path)
            and bool(self.asset_path)
        )

    def to_dict(self) -> dict[str, Any]:
        d = {
            f.name: _unfreeze_value(getattr(self, f.name))
            for f in fields(self)
            if f.name != "_attested_operative"
        }
        d["data_mode"] = self.data_mode.value
        d["verification_status"] = self.verification_status.value
        d["scientific_validation"] = self.scientific_validation.value
        d["is_verified"] = self.is_verified
        if self.source_identity is not None:
            d["source_identity"] = self.source_identity.to_dict()
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SourceProvenance:
        """Deserialize from dict without permitting self-certified VERIFIED status."""
        allowed_fields = {
            "data_mode", "source_name", "source_id", "snapshot", "redshift",
            "cosmology", "checksums", "verification_status", "verification_state",
            "content_sha256", "expected_sha256", "manifest_path", "asset_path",
            "parent_provenance", "source_identity", "scientific_validation", "version",
        }
        filtered = {k: v for k, v in data.items() if k in allowed_fields}
        return cls(**filtered)

    @classmethod
    def from_verified_asset(
        cls,
        file_path: str,
        manifest_path: Optional[str] = None,
        data_mode: DataMode = DataMode.SIMULATION_DERIVED,
        parent_provenance: Optional[dict[str, Any]] = None,
    ) -> SourceProvenance:
        """
        Operative constructor: Validates actual asset file on disk against a trusted manifest.
        Enforces Rule 1 / F-01 (verification is an active operation with unforgeable attestation).
        """
        return _construct_verified_provenance(
            cls,
            file_path=file_path,
            manifest_path=manifest_path,
            data_mode=data_mode,
            parent_provenance=parent_provenance,
        )

    @classmethod
    def declare_unverified(
        cls,
        data_mode: DataMode | str,
        source_name: str,
        source_id: Optional[Union[str, int]] = None,
        snapshot: Optional[Union[str, int]] = None,
        redshift: Optional[float] = None,
        cosmology: Optional[dict[str, float]] = None,
        parent_provenance: Optional[dict[str, Any]] = None,
    ) -> SourceProvenance:
        """Construct declared / unverified provenance (Rule 2 fail-closed)."""
        mode = DataMode.from_str(data_mode)
        if mode == DataMode.SIMULATION_DERIVED:
            raise ValueError(
                "Rule 2 Violation: Cannot declare simulation_derived provenance without operative verification. "
                "Unverified simulation sources must be classified as analytical_mock or unknown_unverified."
            )
        return cls(
            data_mode=mode,
            source_name=source_name,
            source_id=source_id,
            snapshot=snapshot,
            redshift=redshift,
            cosmology=cosmology,
            verification_status=VerificationStatus.DECLARED,
            parent_provenance=parent_provenance,
        )


@dataclass(frozen=True)
class ExecutionProvenance:
    """
    Immutable, structured, versioned specification of compute environment, engine, and parameters.
    Binds results atomically to their computation environment (F-03).
    """
    execution_mode: ExecutionMode
    engine: str
    engine_version: str = "1.0.0"
    endpoint: Optional[str] = None
    request_id: Optional[str] = None
    input_fingerprint: Optional[str] = None
    parameters_applied: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    latency_ms: Optional[float] = None
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    version: str = "1.0.0"

    def __post_init__(self) -> None:
        if isinstance(self.execution_mode, str):
            object.__setattr__(self, "execution_mode", ExecutionMode.from_str(self.execution_mode))
        if not self.engine or not str(self.engine).strip():
            raise ValueError("engine must not be empty in ExecutionProvenance")
        object.__setattr__(
            self,
            "parameters_applied",
            _freeze_value(dict(self.parameters_applied or {})),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "execution_mode": self.execution_mode.value,
            "engine": self.engine,
            "engine_version": self.engine_version,
            "endpoint": self.endpoint,
            "request_id": self.request_id,
            "input_fingerprint": self.input_fingerprint,
            "parameters_applied": _unfreeze_value(self.parameters_applied),
            "latency_ms": self.latency_ms,
            "timestamp_utc": self.timestamp_utc,
            "version": self.version,
        }


def compute_file_sha256(file_path: str) -> str:
    """Compute cryptographic SHA-256 from actual file bytes on disk."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _compute_normalized_manifest_sha256(manifest_path: Path) -> str:
    """Compute SHA-256 over LF-normalized manifest bytes for cross-OS determinism."""
    raw = manifest_path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def _trusted_manifest_map() -> dict[Path, TrustedManifestEntry]:
    """Return resolved Path -> TrustedManifestEntry mapping from the immutable trust root."""
    return {entry.manifest_path.resolve(): entry for entry in TRUSTED_MANIFEST_REGISTRY.values()}


def resolve_trusted_manifest(
    file_path: str,
    manifest_path: Optional[str] = None,
) -> tuple[Optional[Path], Optional[str]]:
    """
    Issue #36: Resolve a manifest strictly from the immutable TRUSTED_MANIFEST_REGISTRY
    and verify its pinned manifest SHA-256 digest on disk.
    """
    trusted_by_path = _trusted_manifest_map()

    if manifest_path:
        candidate = Path(manifest_path).resolve()
        if not candidate.exists():
            return None, f"Trusted manifest not found on disk: {manifest_path}"
        entry = trusted_by_path.get(candidate)
        if entry is None:
            return None, (
                f"Untrusted manifest rejected: '{manifest_path}' is not registered in "
                "TRUSTED_MANIFEST_REGISTRY."
            )
        actual_m_sha = _compute_normalized_manifest_sha256(candidate)
        if actual_m_sha.lower() != entry.manifest_sha256.lower():
            return None, (
                f"Untrusted manifest rejected: manifest '{candidate.name}' SHA-256 '{actual_m_sha}' "
                f"does not match pinned trust-root digest '{entry.manifest_sha256}'."
            )
        return candidate, None

    p = Path(file_path).resolve()
    stem = p.stem.lower()
    for key, entry in TRUSTED_MANIFEST_REGISTRY.items():
        if key == stem or (len(key) >= 6 and key in stem):
            resolved = entry.manifest_path.resolve()
            if not resolved.exists():
                return None, f"Registered manifest '{entry.manifest_path}' missing on disk."
            actual_m_sha = _compute_normalized_manifest_sha256(resolved)
            if actual_m_sha.lower() != entry.manifest_sha256.lower():
                return None, (
                    f"Untrusted manifest rejected: manifest '{resolved.name}' SHA-256 '{actual_m_sha}' "
                    f"does not match pinned trust-root digest '{entry.manifest_sha256}'."
                )
            return resolved, None

    return None, (
        f"Untrusted asset: no manifest registered in TRUSTED_MANIFEST_REGISTRY for '{file_path}'."
    )


def verify_simulation_asset(
    file_path: str,
    manifest_path: Optional[str] = None,
) -> tuple[VerificationStatus, str, dict[str, Any]]:
    """
    Active operative verification of a simulation asset against a registered trusted manifest.
    Enforces:
      - WP1: Manifest must be registered in TRUSTED_MANIFEST_REGISTRY (no arbitrary or co-located manifests)
      - WP2 / Rule 1: Actual disk bytes hashed with SHA-256
      - WP3: Required identity fields (simulation.name, snapshot, subhalo_id) must be present (no defaults)
      - Source metadata cross-validation: HDF5 Header / JSON metadata must match manifest identity
    """
    if not os.path.exists(file_path):
        return (
            VerificationStatus.INVALID,
            f"Simulation asset file not found on disk at: {file_path}",
            {},
        )

    resolved_manifest_path, err_msg = resolve_trusted_manifest(file_path, manifest_path)
    if not resolved_manifest_path:
        return (
            VerificationStatus.INVALID,
            err_msg or f"Trusted manifest not found for asset: {file_path}",
            {},
        )

    try:
        with open(resolved_manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        return (
            VerificationStatus.INVALID,
            f"Failed to read trusted manifest at '{resolved_manifest_path}': {exc}",
            {},
        )

    # WP3: Validate required identity fields (never supply scientific defaults)
    sim = manifest_data.get("simulation")
    if not isinstance(sim, dict):
        return (
            VerificationStatus.INVALID,
            f"Trusted manifest '{resolved_manifest_path.name}' missing required 'simulation' metadata block.",
            manifest_data,
        )
    sim_name = sim.get("name")
    if not sim_name or not isinstance(sim_name, str) or not sim_name.strip() or sim_name.strip().lower() == "unknown":
        return (
            VerificationStatus.INVALID,
            f"Trusted manifest '{resolved_manifest_path.name}' missing required 'simulation.name' identity field.",
            manifest_data,
        )
    snap = sim.get("snapshot")
    if snap is None or (isinstance(snap, str) and not snap.strip()):
        return (
            VerificationStatus.INVALID,
            f"Trusted manifest '{resolved_manifest_path.name}' missing required 'simulation.snapshot' identity field.",
            manifest_data,
        )
    subhalo_id = sim.get("subhalo_id")
    if subhalo_id is None or (isinstance(subhalo_id, str) and not subhalo_id.strip()):
        return (
            VerificationStatus.INVALID,
            f"Trusted manifest '{resolved_manifest_path.name}' missing required 'simulation.subhalo_id' identity field.",
            manifest_data,
        )

    # Compute actual digest from disk bytes
    actual_sha = compute_file_sha256(file_path)

    # Check against manifest checksums
    checksums = manifest_data.get("checksums", {})
    expected_sha = (
        checksums.get("hdf5_sha256")
        or checksums.get("tree_json_sha256")
        or checksums.get("webgl_json_sha256")
        or checksums.get("sha256")
    )
    if not expected_sha:
        return (
            VerificationStatus.INVALID,
            f"Trusted manifest '{resolved_manifest_path.name}' lacks cryptographic checksum.",
            manifest_data,
        )

    if actual_sha.lower() != expected_sha.lower():
        return (
            VerificationStatus.INVALID,
            f"Checksum mismatch: computed SHA-256 '{actual_sha}' does not match trusted manifest checksum '{expected_sha}'",
            manifest_data,
        )

    # Inspect HDF5 metadata & validate claimed identity against mandatory source Header attrs (#37)
    if file_path.endswith(".hdf5") or file_path.endswith(".h5"):
        try:
            import h5py
        except ImportError:
            return (
                VerificationStatus.UNKNOWN,
                f"HDF5 verification incomplete: h5py is unavailable to inspect Header metadata on {file_path}",
                manifest_data,
            )
        try:
            with h5py.File(file_path, "r") as h5:
                if "Header" not in h5:
                    return (
                        VerificationStatus.INVALID,
                        f"HDF5 verification failed: mandatory 'Header' group missing in {file_path}",
                        manifest_data,
                    )
                hdr = h5["Header"].attrs
                for req_attr in ("Simulation", "Snapshot", "SubhaloID"):
                    if req_attr not in hdr:
                        return (
                            VerificationStatus.INVALID,
                            f"HDF5 verification failed: mandatory Header attribute '{req_attr}' missing in {file_path}",
                            manifest_data,
                        )
                h5_sim = hdr["Simulation"].decode() if isinstance(hdr["Simulation"], bytes) else str(hdr["Simulation"])
                h5_snap = int(hdr["Snapshot"])
                h5_subhalo = int(hdr["SubhaloID"])
                identity_rec = resolve_source_identity(
                    declared_name=sim_name,
                    snapshot=snap,
                    subhalo_id=subhalo_id,
                    file_derived_name=h5_sim,
                    file_derived_snapshot=h5_snap,
                    file_derived_subhalo_id=h5_subhalo,
                )
                if identity_rec.identity_conflict:
                    return (
                        VerificationStatus.INVALID,
                        f"Source metadata mismatch: {identity_rec.conflict_details}",
                        manifest_data,
                    )
                # Validate presence of standard particle datasets
                datasets_to_check = manifest_data.get("datasets_consumed", [
                    "PartType4/Coordinates",
                    "PartType0/Coordinates",
                ])
                for ds in datasets_to_check:
                    if ds not in h5:
                        return (
                            VerificationStatus.INVALID,
                            f"HDF5 dataset verification failed: expected dataset '{ds}' missing in {file_path}",
                            manifest_data,
                        )
                # F-07: Verify ALL declared particle counts (star, gas, dark_matter)
                expected_particles = manifest_data.get("particle_counts", {})
                particle_dataset_map = {
                    "gas": "PartType0/Coordinates",
                    "dark_matter": "PartType1/Coordinates",
                    "star": "PartType4/Coordinates",
                }
                for p_type, ds_name in particle_dataset_map.items():
                    if p_type in expected_particles:
                        if ds_name not in h5:
                            return (
                                VerificationStatus.INVALID,
                                f"HDF5 dataset verification failed: '{ds_name}' missing for declared '{p_type}' particle count",
                                manifest_data,
                            )
                        actual_cnt = len(h5[ds_name])
                        if actual_cnt != expected_particles[p_type]:
                            return (
                                VerificationStatus.INVALID,
                                f"Particle count mismatch: {ds_name} ({p_type}) has {actual_cnt} particles, manifest declares {expected_particles[p_type]}",
                                manifest_data,
                            )
        except Exception as exc:
            return (
                VerificationStatus.INVALID,
                f"HDF5 inspection error on {file_path}: {exc}",
                manifest_data,
            )

    # F-05: Mandatory linked-asset verification (identical to Node verifySimulationAsset)
    linked_files = manifest_data.get("linked_files", {})
    webgl_rel = linked_files.get("webgl_json") if isinstance(linked_files, dict) else None
    if webgl_rel:
        expected_webgl_sha = checksums.get("webgl_json_sha256")
        if not expected_webgl_sha:
            return (
                VerificationStatus.INVALID,
                f"Linked asset 'webgl_json' declared in '{resolved_manifest_path.name}' without mandatory 'webgl_json_sha256' checksum.",
                manifest_data,
            )
        webgl_path = (REPO_ROOT / webgl_rel).resolve()
        if not webgl_path.exists():
            return (
                VerificationStatus.INVALID,
                f"Linked WebGL JSON asset missing on disk: {webgl_rel}",
                manifest_data,
            )
        actual_webgl_sha = compute_file_sha256(str(webgl_path))
        if actual_webgl_sha.lower() != expected_webgl_sha.lower():
            return (
                VerificationStatus.INVALID,
                f"Linked WebGL JSON checksum mismatch: {actual_webgl_sha} != {expected_webgl_sha}",
                manifest_data,
            )
        try:
            with open(webgl_path, "r", encoding="utf-8") as wf:
                webgl_data = json.load(wf)
            w_subhalo = (webgl_data.get("provenance") or {}).get("subhalo_id")
            if w_subhalo is None or int(w_subhalo) != int(subhalo_id):
                return (
                    VerificationStatus.INVALID,
                    f"Source metadata mismatch: webgl_json subhalo_id {w_subhalo} != manifest {subhalo_id}",
                    manifest_data,
                )
        except (json.JSONDecodeError, OSError, ValueError) as exc:
            return (
                VerificationStatus.INVALID,
                f"Linked WebGL JSON inspection error on {webgl_rel}: {exc}",
                manifest_data,
            )

    # Inspect JSON source metadata (e.g. SubLink merger tree)
    elif file_path.endswith(".json"):
        try:
            with open(file_path, "r", encoding="utf-8") as jf:
                jdata = json.load(jf)
            if isinstance(jdata, dict):
                if "simulation" in jdata and isinstance(jdata["simulation"], str):
                    if jdata["simulation"].strip() != sim_name.strip():
                        return (
                            VerificationStatus.INVALID,
                            f"Source metadata mismatch: JSON simulation '{jdata['simulation']}' != manifest '{sim_name}'",
                            manifest_data,
                        )
                if "subhalo_id" in jdata and jdata["subhalo_id"] is not None:
                    if int(jdata["subhalo_id"]) != int(subhalo_id):
                        return (
                            VerificationStatus.INVALID,
                            f"Source metadata mismatch: JSON subhalo_id {jdata['subhalo_id']} != manifest {subhalo_id}",
                            manifest_data,
                        )
                if "main_branch" in jdata and isinstance(jdata["main_branch"], list) and jdata["main_branch"]:
                    z0 = jdata["main_branch"][0]
                    if "snap_num" in z0 and int(z0["snap_num"]) != int(snap):
                        return (
                            VerificationStatus.INVALID,
                            f"Source metadata mismatch: JSON main_branch[0].snap_num {z0['snap_num']} != manifest {snap}",
                            manifest_data,
                        )
        except (json.JSONDecodeError, OSError, ValueError) as exc:
            return (
                VerificationStatus.INVALID,
                f"JSON source metadata inspection error on {file_path}: {exc}",
                manifest_data,
            )

    # F-06: Evaluate independent out-of-band trust anchor if configured
    manifest_sha = _compute_normalized_manifest_sha256(resolved_manifest_path)
    anchor_status, anchor_detail = verify_external_trust_anchor(resolved_manifest_path, manifest_sha)
    if anchor_status == "anchor_mismatch":
        return (
            VerificationStatus.INVALID,
            f"External trust-anchor mismatch: {anchor_detail}",
            manifest_data,
        )

    # Store resolved path and trust-anchor status in return dict
    manifest_data["_manifest_path"] = str(resolved_manifest_path)
    manifest_data["_trust_anchor_status"] = anchor_status
    manifest_data["_trust_anchor_detail"] = anchor_detail

    return (
        VerificationStatus.VERIFIED,
        f"Cryptographic SHA-256 verified ({actual_sha}) matching trusted manifest '{resolved_manifest_path.name}' ({sim_name} Snap {snap} Subhalo {subhalo_id}) [trust_anchor={anchor_status}].",
        manifest_data,
    )


def verify_external_trust_anchor(
    manifest_path: Path,
    manifest_sha256: str,
) -> tuple[str, str]:
    """
    F-06: Verify an optional out-of-band trust anchor (environment-supplied SHA-256 allowlist
    via SPECSYNTH_TRUST_ANCHOR_SHA256). When no external anchor is configured, explicitly
    reports 'repo_pinned_only' rather than claiming independent external authentication.
    """
    ext_anchor = os.environ.get("SPECSYNTH_TRUST_ANCHOR_SHA256", "").strip()
    if not ext_anchor:
        return (
            "repo_pinned_only",
            "Manifest digest is pinned in repository code; no out-of-band external trust anchor configured.",
        )
    allowed = {tok.strip().lower() for tok in ext_anchor.split(",") if tok.strip()}
    if manifest_sha256.lower() in allowed:
        return (
            "externally_authenticated",
            f"Manifest SHA-256 '{manifest_sha256}' matched out-of-band SPECSYNTH_TRUST_ANCHOR_SHA256.",
        )
    return (
        "anchor_mismatch",
        f"Manifest '{manifest_path.name}' SHA-256 '{manifest_sha256}' not in SPECSYNTH_TRUST_ANCHOR_SHA256.",
    )


def verify_simulation_cutout_manifest(
    file_path: str,
    expected_sha256: Optional[str] = None,
    expected_snapshot: Optional[int] = None,
    expected_subhalo_id: Optional[int] = None,
) -> tuple[VerificationStatus, str]:
    """
    Independently verify actual simulation cutout file against trusted on-disk manifest.
    Enforces Rule 1, #37 & F-09: No TNG-specific default snapshot/subhalo assumptions.
    """
    status, msg, manifest = verify_simulation_asset(file_path)
    if status != VerificationStatus.VERIFIED:
        return status, msg

    sim = manifest["simulation"]
    m_sim_name = sim["name"]
    m_snap = int(sim["snapshot"])
    m_subhalo = int(sim["subhalo_id"])

    if expected_snapshot is not None and int(expected_snapshot) != m_snap:
        return (
            VerificationStatus.INVALID,
            f"Snapshot mismatch: expected snapshot {expected_snapshot} != verified manifest snapshot {m_snap}",
        )
    if expected_subhalo_id is not None and int(expected_subhalo_id) != m_subhalo:
        return (
            VerificationStatus.INVALID,
            f"Subhalo mismatch: expected subhalo_id {expected_subhalo_id} != verified manifest subhalo_id {m_subhalo}",
        )

    actual_sha = compute_file_sha256(file_path)
    if expected_sha256 and expected_sha256.lower() != actual_sha.lower():
        return (
            VerificationStatus.INVALID,
            f"Checksum mismatch: computed SHA-256 '{actual_sha}' does not match expected '{expected_sha256}'",
        )

    return (
        VerificationStatus.VERIFIED,
        f"Cryptographic SHA-256 verified ({actual_sha}) matching {m_sim_name} Snapshot {m_snap} Subhalo {m_subhalo}.",
    )


def propagate_mode(source_mode: DataMode | str, requested_mode: Optional[DataMode | str] = None) -> DataMode:
    """
    Propagate data mode from source to derived product fail-closed.
    Non-promotion invariant: A derived product cannot have higher scientific authority
    than its source. Specifically:
    - If source is ANALYTICAL_MOCK, ILLUSTRATIVE_DEMO, or UNKNOWN_UNVERIFIED,
      the derived product CANNOT be promoted to SIMULATION_DERIVED.
    """
    src = DataMode.from_str(source_mode)
    if requested_mode is None:
        return src
    req = DataMode.from_str(requested_mode)
    if src.is_mock_or_demo() and req.is_empirical_science():
        raise ValueError(
            f"Non-promotion invariant violation: Cannot promote mock/demo/unverified source ({src.value}) "
            f"to empirical scientific mode ({req.value})."
        )
    return req


def validate_source_provenance_evidence(data_mode: str | DataMode, provenance: Optional[dict[str, Any]]) -> None:
    """
    Enforce fail-closed truth-in-labeling evidence requirements:
    Claiming 'simulation_derived' requires auditable proof in provenance:
    - non-empty authentic simulation name (not mock or demo)
    - identifiable subhalo and snapshot
    - valid verification status (not INVALID or UNKNOWN)
    - matching cryptographic checksum where checksums are declared.
    """
    mode = DataMode.from_str(data_mode)
    if mode != DataMode.SIMULATION_DERIVED:
        return

    prov = provenance or {}
    source_name = (
        prov.get("source_name")
        or prov.get("simulation")
        or prov.get("simulation_name")
        or prov.get("source")
    )
    if not source_name or "mock" in str(source_name).lower():
        raise ValueError(
            f"Truth-in-labeling violation: Claimed data_mode 'simulation_derived' requires an authentic simulation name in provenance, got '{source_name}'"
        )

    # Check verification status: Rule 2 strictly requires VERIFIED status for simulation_derived
    v_status = prov.get("verification_status") or prov.get("verification_state")
    if v_status in (VerificationStatus.INVALID, "invalid", "TAMPERED_INVALID", "tampered"):
        raise ValueError(
            "Truth-in-labeling violation: Claimed data_mode 'simulation_derived' has failed verification (tampered or invalid provenance)."
        )
    if v_status in (VerificationStatus.UNKNOWN, "unknown", "UNAVAILABLE"):
        raise ValueError(
            "Truth-in-labeling violation: Claimed data_mode 'simulation_derived' has unverified provenance status."
        )
    if v_status in (VerificationStatus.DECLARED, "declared", "DECLARED_UNVERIFIED"):
        raise ValueError(
            "Rule 2 Violation: Claimed data_mode 'simulation_derived' strictly requires verification_status='verified'. "
            "Status 'declared' is insufficient for empirical simulation claims (must fail closed to analytical_mock or unknown_unverified)."
        )
    if v_status not in (VerificationStatus.VERIFIED, "verified", "VERIFIED_AGAINST_MANIFEST"):
        raise ValueError(
            f"Rule 2 Violation: Claimed data_mode 'simulation_derived' requires verified provenance, got '{v_status}'"
        )

    # Checksum is mandatory for simulation_derived
    content_sha = (
        prov.get("content_sha256")
        or prov.get("checksum_sha256")
        or prov.get("sha256")
        or (prov.get("checksums") or {}).get("hdf5_sha256")
        or (prov.get("checksums") or {}).get("sha256")
    )
    if not content_sha:
        raise ValueError(
            "Rule 2 Violation: Claimed data_mode 'simulation_derived' strictly requires cryptographic checksum evidence in provenance."
        )

    expected_sha = (
        prov.get("expected_sha256")
        or (prov.get("checksums") or {}).get("hdf5_sha256")
        or (prov.get("checksums") or {}).get("sha256")
    )
    if expected_sha and content_sha.lower() != expected_sha.lower():
        raise ValueError(
            f"Truth-in-labeling violation: Cryptographic checksum mismatch: content '{content_sha}' != expected '{expected_sha}'"
        )

    has_identifier = (
        prov.get("source_id") is not None
        or prov.get("subhalo_id") is not None
        or prov.get("snapshot") is not None
        or prov.get("snapshot_id") is not None
        or bool(prov.get("checksums"))
        or bool(prov.get("hdf5_sha256"))
        or bool(prov.get("manifest_hash"))
    )
    if not has_identifier:
        raise ValueError(
            "Truth-in-labeling violation: Claimed data_mode 'simulation_derived' requires identifiable snapshot, subhalo_id, or cryptographic checksum evidence in provenance."
        )


def classify_source_data_mode(
    is_simulation: bool = False,
    is_cached_catalog: bool = False,
    is_procedural_mock: bool = False,
) -> DataMode:
    """
    Classify source data mode based strictly on source origin (F-04).
    Execution mode (e.g. live backend) is independent and never alters source classification.
    """
    if is_simulation:
        return DataMode.SIMULATION_DERIVED
    if is_cached_catalog:
        return DataMode.CACHED_REFERENCE
    if is_procedural_mock:
        return DataMode.ANALYTICAL_MOCK
    return DataMode.ILLUSTRATIVE_DEMO

