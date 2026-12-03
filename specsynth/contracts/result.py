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

import base64
from collections.abc import Mapping
from dataclasses import InitVar, dataclass, field, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
import hashlib
import hmac
import json
import math
import os
import secrets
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


ALLOWED_APPROVAL_AUTH_MECHANISMS: frozenset[str] = frozenset({
    "oidc",
    "github_sso",
    "mtls",
    "bearer_token",
    "local_cli_interactive",
})


def _jcs_number_str(value: float) -> str:
    """Serialize float identically to ECMAScript Number.prototype.toString() / RFC 8785 JCS."""
    if not math.isfinite(value):
        raise ValueError("ScientificResultContract canonical JSON disallows NaN or Infinity")
    if value == 0.0:
        return "0"
    if value.is_integer() and abs(value) < 1e21:
        return str(int(value))

    sign = "-" if value < 0 else ""
    raw = repr(abs(value))
    if "e" not in raw and "E" not in raw:
        return sign + raw

    mantissa, exp_str = raw.lower().split("e", 1)
    exp = int(exp_str)
    digits = mantissa.replace(".", "")
    dot_pos = mantissa.index(".") if "." in mantissa else len(mantissa)
    dec_pos = dot_pos + exp  # digits represents integer * 10^(dec_pos - len(digits))

    if -6 < dec_pos <= 0:
        return sign + "0." + ("0" * (-dec_pos)) + digits
    if 0 < dec_pos < len(digits):
        return sign + digits[:dec_pos] + "." + digits[dec_pos:]
    if dec_pos >= len(digits) and dec_pos <= 21:
        return sign + digits + ("0" * (dec_pos - len(digits)))

    mant_fmt = digits[0] if len(digits) == 1 else f"{digits[0]}.{digits[1:]}"
    exp_sign = "+" if exp >= 0 else "-"
    return f"{sign}{mant_fmt}e{exp_sign}{abs(exp)}"


def _jcs_normalize(value: Any) -> Any:
    """Recursively unfreeze values and validate finiteness for JCS canonical serialization."""
    unfrozen = _unfreeze_value(value)
    if isinstance(unfrozen, bool):
        return unfrozen
    if isinstance(unfrozen, float):
        if not math.isfinite(unfrozen):
            raise ValueError("ScientificResultContract canonical JSON disallows NaN or Infinity")
        if unfrozen == 0.0:
            return 0
        if unfrozen.is_integer() and abs(unfrozen) < 1e21:
            return int(unfrozen)
        return unfrozen
    if isinstance(unfrozen, (list, tuple)):
        return [_jcs_normalize(v) for v in unfrozen]
    if isinstance(unfrozen, dict):
        return {str(k): _jcs_normalize(v) for k, v in unfrozen.items()}
    return unfrozen


def _jcs_serialize(value: Any) -> str:
    """RFC 8785 / ECMAScript-compatible canonical JSON serializer."""
    v = _unfreeze_value(value)
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return _jcs_number_str(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_jcs_serialize(item) for item in v) + "]"
    if isinstance(v, dict):
        items = sorted(v.items(), key=lambda kv: str(kv[0]))
        return "{" + ",".join(f"{json.dumps(str(k), ensure_ascii=False)}:{_jcs_serialize(val)}" for k, val in items) + "}"
    return json.dumps(str(v), ensure_ascii=False)


def _canonical_json(obj: Any) -> str:
    return _jcs_serialize(obj)


def _build_approval_authority():
    """
    Closure-scoped operative approval & authentication authority (F-02).

    Prevents ordinary callers from self-asserting ApprovalContext identity strings or
    constructing RemediationProposal instances with approval_status='approved'/'rejected'
    outside the authenticated approval boundary.
    """
    _secret = secrets.token_bytes(32)

    def _sign_auth(
        actor_id: str,
        auth_mechanism: str,
        session_id: str,
        issued_at_utc: str,
        token_sha256: str,
    ) -> str:
        msg = (
            f"auth|{actor_id}|{auth_mechanism}|{session_id}|{issued_at_utc}|{token_sha256.lower()}"
        ).encode("utf-8")
        return hmac.new(_secret, msg, hashlib.sha256).hexdigest()

    def _verify_auth(
        actor_id: Optional[str],
        auth_mechanism: Optional[str],
        session_id: Optional[str],
        issued_at_utc: Optional[str],
        token_sha256: Optional[str],
        tag: Optional[str],
    ) -> bool:
        if not actor_id or not auth_mechanism or not session_id or not issued_at_utc or not token_sha256 or not tag:
            return False
        expected = _sign_auth(actor_id, auth_mechanism, session_id, issued_at_utc, token_sha256)
        return hmac.compare_digest(expected, str(tag))

    def _sign_decision(
        bound_result_id: str,
        bound_result_contract_sha256: str,
        bound_core_state_sha256: str,
        proposal_id: str,
        target_finding_code: str,
        proposed_config_changes: Mapping[str, Any],
        approval_status: str,
        approved_by: str,
        auth_mechanism: str,
        approval_id: str,
        approval_session_id: str,
        approved_at_utc: str,
    ) -> str:
        changes_canonical = _canonical_json(proposed_config_changes)
        msg = (
            f"decision|{bound_result_id}|{bound_result_contract_sha256.lower()}|"
            f"{bound_core_state_sha256.lower()}|{proposal_id}|"
            f"{target_finding_code}|{changes_canonical}|{approval_status}|"
            f"{approved_by}|{auth_mechanism}|{approval_id}|{approval_session_id}|{approved_at_utc}"
        ).encode("utf-8")
        return hmac.new(_secret, msg, hashlib.sha256).hexdigest()

    def _verify_decision(
        bound_result_id: Optional[str],
        bound_result_contract_sha256: Optional[str],
        bound_core_state_sha256: Optional[str],
        proposal_id: Optional[str],
        target_finding_code: Optional[str],
        proposed_config_changes: Mapping[str, Any],
        approval_status: Optional[str],
        approved_by: Optional[str],
        auth_mechanism: Optional[str],
        approval_id: Optional[str],
        approval_session_id: Optional[str],
        approved_at_utc: Optional[str],
        tag: Optional[str],
    ) -> bool:
        if (
            not bound_result_id
            or not bound_result_contract_sha256
            or not bound_core_state_sha256
            or not proposal_id
            or not target_finding_code
            or approval_status not in ("approved", "rejected")
            or not approved_by
            or not auth_mechanism
            or not approval_id
            or not approval_session_id
            or not approved_at_utc
            or not tag
        ):
            return False
        expected = _sign_decision(
            bound_result_id=bound_result_id,
            bound_result_contract_sha256=bound_result_contract_sha256,
            bound_core_state_sha256=bound_core_state_sha256,
            proposal_id=proposal_id,
            target_finding_code=target_finding_code,
            proposed_config_changes=proposed_config_changes,
            approval_status=approval_status,
            approved_by=approved_by,
            auth_mechanism=auth_mechanism,
            approval_id=approval_id,
            approval_session_id=approval_session_id,
            approved_at_utc=approved_at_utc,
        )
        return hmac.compare_digest(expected, str(tag))

    def _construct_auth_context(
        cls,
        *,
        actor_id: str,
        auth_mechanism: str,
        rationale: str,
        session_id: str,
        issued_at_utc: str,
        token_sha256: str,
    ) -> ApprovalContext:
        tag = _sign_auth(actor_id, auth_mechanism, session_id, issued_at_utc, token_sha256)
        return cls(
            actor_id=actor_id,
            auth_mechanism=auth_mechanism,
            rationale=rationale,
            session_id=session_id,
            issued_at_utc=issued_at_utc,
            token_sha256=token_sha256,
            _auth_attestation_tag=tag,
        )

    def _construct_decided_proposal(
        proposal: RemediationProposal,
        *,
        approval_status: str,
        approval_context: ApprovalContext,
        bound_result_id: str,
        bound_result_contract_sha256: str,
        bound_core_state_sha256: str,
    ) -> RemediationProposal:
        approval_id = f"apr_{secrets.token_hex(12)}"
        approved_at_utc = datetime.now(timezone.utc).isoformat()
        tag = _sign_decision(
            bound_result_id=bound_result_id,
            bound_result_contract_sha256=bound_result_contract_sha256,
            bound_core_state_sha256=bound_core_state_sha256,
            proposal_id=proposal.proposal_id,
            target_finding_code=proposal.target_finding_code,
            proposed_config_changes=proposal.proposed_config_changes,
            approval_status=approval_status,
            approved_by=approval_context.actor_id,
            auth_mechanism=approval_context.auth_mechanism,
            approval_id=approval_id,
            approval_session_id=approval_context.session_id,
            approved_at_utc=approved_at_utc,
        )
        return RemediationProposal(
            proposal_id=proposal.proposal_id,
            target_finding_code=proposal.target_finding_code,
            description=proposal.description,
            proposed_config_changes=_unfreeze_value(proposal.proposed_config_changes),
            scientific_consequences=proposal.scientific_consequences,
            approval_status=approval_status,
            approved_by=approval_context.actor_id,
            auth_mechanism=approval_context.auth_mechanism,
            approval_rationale=approval_context.rationale,
            approved_at_utc=approved_at_utc,
            approval_id=approval_id,
            approval_session_id=approval_context.session_id,
            bound_result_id=bound_result_id,
            bound_result_contract_sha256=bound_result_contract_sha256,
            bound_core_state_sha256=bound_core_state_sha256,
            reproduced_result_sha256=proposal.reproduced_result_sha256,
            _approval_attestation_tag=tag,
        )

    return _verify_auth, _verify_decision, _construct_auth_context, _construct_decided_proposal


(
    _verify_auth_attestation,
    _verify_proposal_decision_attestation,
    _construct_authenticated_approval_context,
    _construct_decided_proposal,
) = _build_approval_authority()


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
    """
    F-02: Authenticated, auditable approval authority context.
    Direct instantiation with caller-supplied strings is disallowed; construct only via
    ApprovalSessionVerifier.authenticate() or ApprovalContext.from_authenticated_token().
    """
    actor_id: str
    auth_mechanism: str
    rationale: str = ""
    session_id: str = ""
    issued_at_utc: str = ""
    token_sha256: str = ""
    _auth_attestation_tag: InitVar[Optional[str]] = None
    _authenticated: bool = field(default=False, init=False, repr=False)

    def __post_init__(self, _auth_attestation_tag: Optional[str] = None) -> None:
        if not self.actor_id or not str(self.actor_id).strip():
            raise ValueError("ApprovalContext requires non-empty actor_id")
        if not self.auth_mechanism or not str(self.auth_mechanism).strip():
            raise ValueError("ApprovalContext requires non-empty auth_mechanism")
        if self.auth_mechanism not in ALLOWED_APPROVAL_AUTH_MECHANISMS:
            raise ValueError(
                f"F-02 Violation: Unsupported auth_mechanism '{self.auth_mechanism}'. "
                f"Must be one of: {sorted(ALLOWED_APPROVAL_AUTH_MECHANISMS)}"
            )
        attested = _verify_auth_attestation(
            self.actor_id,
            self.auth_mechanism,
            self.session_id,
            self.issued_at_utc,
            self.token_sha256,
            _auth_attestation_tag,
        )
        if not attested:
            raise ValueError(
                "F-02 Violation: ApprovalContext cannot be directly constructed with "
                "caller-supplied identity strings. Authenticate via ApprovalSessionVerifier "
                "or ApprovalContext.from_authenticated_token()."
            )
        object.__setattr__(self, "_authenticated", True)

    @property
    def is_authenticated(self) -> bool:
        return (
            self._authenticated
            and bool(self.actor_id)
            and self.auth_mechanism in ALLOWED_APPROVAL_AUTH_MECHANISMS
            and bool(self.session_id)
            and bool(self.token_sha256)
        )

    @classmethod
    def from_authenticated_token(
        cls,
        token: str,
        rationale: str = "",
        secret_key: Optional[str | bytes] = None,
    ) -> ApprovalContext:
        """Verify an HMAC-signed approval session token using an out-of-band signing key."""
        resolved_key: str | bytes | None = secret_key
        if resolved_key is None:
            resolved_key = os.environ.get("SPECSYNTH_APPROVAL_HMAC_KEY", "").strip()
        if not resolved_key:
            raise ValueError(
                "F-02 Violation: No out-of-band approval signing key configured "
                "(provide secret_key or set SPECSYNTH_APPROVAL_HMAC_KEY)."
            )
        return ApprovalSessionVerifier(resolved_key).authenticate(token, rationale=rationale)

    def to_dict(self) -> dict[str, Any]:
        return {
            "actor_id": self.actor_id,
            "auth_mechanism": self.auth_mechanism,
            "rationale": self.rationale,
            "session_id": self.session_id,
            "issued_at_utc": self.issued_at_utc,
            "token_sha256": self.token_sha256,
            "authenticated": self.is_authenticated,
        }


class ApprovalSessionVerifier:
    """
    F-02: Trusted authentication boundary verifying out-of-band HMAC-SHA256 signed
    approval session tokens before issuing an authenticated ApprovalContext.
    """

    def __init__(
        self,
        signing_key: str | bytes,
        allowed_mechanisms: frozenset[str] = ALLOWED_APPROVAL_AUTH_MECHANISMS,
    ) -> None:
        key_bytes = signing_key.encode("utf-8") if isinstance(signing_key, str) else bytes(signing_key)
        if len(key_bytes) < 16:
            raise ValueError("ApprovalSessionVerifier requires a signing_key of at least 16 bytes")
        self._signing_key = key_bytes
        self._allowed_mechanisms = frozenset(allowed_mechanisms)

    def mint_token(
        self,
        actor_id: str,
        auth_mechanism: str,
        ttl_seconds: int = 900,
        session_id: Optional[str] = None,
    ) -> str:
        """Issue an HMAC-signed approval session token for an authenticated identity."""
        actor = str(actor_id).strip()
        mech = str(auth_mechanism).strip()
        if not actor:
            raise ValueError("actor_id must not be empty")
        if mech not in self._allowed_mechanisms:
            raise ValueError(f"Unsupported auth_mechanism '{mech}'")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        now = datetime.now(timezone.utc)
        payload = {
            "actor_id": actor,
            "auth_mechanism": mech,
            "session_id": session_id or f"sess_{secrets.token_hex(8)}",
            "issued_at_utc": now.isoformat(),
            "expires_at_utc": (now + timedelta(seconds=int(ttl_seconds))).isoformat(),
            "nonce": secrets.token_hex(8),
        }
        payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        payload_b64 = base64.urlsafe_b64encode(payload_bytes).decode("ascii")
        sig = hmac.new(self._signing_key, payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{payload_b64}.{sig}"

    def authenticate(self, token: str, rationale: str = "") -> ApprovalContext:
        """Verify HMAC signature, expiration, and claims; fail closed on any anomaly."""
        if not isinstance(token, str) or token.count(".") != 1:
            raise ValueError("F-02 Violation: Malformed approval session token")
        payload_b64, sig_hex = token.split(".", 1)
        expected_sig = hmac.new(self._signing_key, payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected_sig, sig_hex.strip().lower()):
            raise ValueError("F-02 Violation: Approval session token signature verification failed")

        try:
            raw_json = base64.urlsafe_b64decode(payload_b64.encode("ascii")).decode("utf-8")
            claims = json.loads(raw_json)
        except Exception as exc:
            raise ValueError(f"F-02 Violation: Invalid approval token payload: {exc}") from exc

        if not isinstance(claims, dict):
            raise ValueError("F-02 Violation: Approval token payload must be a JSON object")

        actor_id = str(claims.get("actor_id") or "").strip()
        auth_mechanism = str(claims.get("auth_mechanism") or "").strip()
        session_id = str(claims.get("session_id") or "").strip()
        nonce = str(claims.get("nonce") or "").strip()
        issued_raw = str(claims.get("issued_at_utc") or "").strip()
        expires_raw = str(claims.get("expires_at_utc") or "").strip()

        if not actor_id or not session_id or not nonce:
            raise ValueError("F-02 Violation: Approval token missing required identity/session claims")
        if auth_mechanism not in self._allowed_mechanisms:
            raise ValueError(f"F-02 Violation: Disallowed auth_mechanism '{auth_mechanism}' in token")

        try:
            issued_dt = datetime.fromisoformat(issued_raw)
            expires_dt = datetime.fromisoformat(expires_raw)
            if issued_dt.tzinfo is None or expires_dt.tzinfo is None:
                raise ValueError("Timestamps must include UTC timezone")
        except ValueError as exc:
            raise ValueError(f"F-02 Violation: Invalid approval token timestamps: {exc}") from exc

        now = datetime.now(timezone.utc)
        if now > expires_dt:
            raise ValueError("F-02 Violation: Approval session token has expired")
        if issued_dt > now + timedelta(seconds=30):
            raise ValueError("F-02 Violation: Approval token issued_at_utc is in the future")

        token_sha256 = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return _construct_authenticated_approval_context(
            ApprovalContext,
            actor_id=actor_id,
            auth_mechanism=auth_mechanism,
            rationale=str(rationale or ""),
            session_id=session_id,
            issued_at_utc=issued_raw,
            token_sha256=token_sha256,
        )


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
    Immutable guided remediation option requiring explicit authenticated researcher
    approval via ScientificResultContract.approve_proposal() before reproduction (F-02).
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
    approval_id: Optional[str] = None
    approval_session_id: Optional[str] = None
    bound_result_id: Optional[str] = None
    bound_result_contract_sha256: Optional[str] = None
    bound_core_state_sha256: Optional[str] = None
    reproduced_result_sha256: Optional[str] = None
    _approval_attestation_tag: InitVar[Optional[str]] = None
    _approval_attested: bool = field(default=False, init=False, repr=False)

    def __post_init__(self, _approval_attestation_tag: Optional[str] = None) -> None:
        if self.approval_status not in ("pending", "approved", "rejected"):
            raise ValueError(
                f"Invalid approval_status '{self.approval_status}'. Must be pending, approved, or rejected."
            )
        object.__setattr__(
            self,
            "proposed_config_changes",
            _freeze_value(dict(self.proposed_config_changes or {})),
        )
        if self.approval_status == "pending":
            forbidden_fields = (
                self.approved_by,
                self.auth_mechanism,
                self.approval_rationale,
                self.approved_at_utc,
                self.approval_id,
                self.approval_session_id,
                self.bound_result_id,
                self.bound_result_contract_sha256,
                self.bound_core_state_sha256,
                self.reproduced_result_sha256,
                _approval_attestation_tag,
            )
            if any(v is not None for v in forbidden_fields):
                raise ValueError(
                    "F-02 Violation: Pending RemediationProposal cannot carry pre-populated approval metadata."
                )
            object.__setattr__(self, "_approval_attested", False)
        else:
            attested = _verify_proposal_decision_attestation(
                bound_result_id=self.bound_result_id,
                bound_result_contract_sha256=self.bound_result_contract_sha256,
                bound_core_state_sha256=self.bound_core_state_sha256,
                proposal_id=self.proposal_id,
                target_finding_code=self.target_finding_code,
                proposed_config_changes=self.proposed_config_changes,
                approval_status=self.approval_status,
                approved_by=self.approved_by,
                auth_mechanism=self.auth_mechanism,
                approval_id=self.approval_id,
                approval_session_id=self.approval_session_id,
                approved_at_utc=self.approved_at_utc,
                tag=_approval_attestation_tag,
            )
            if not attested:
                raise ValueError(
                    "F-02 Violation: RemediationProposal cannot be directly constructed with "
                    f"approval_status='{self.approval_status}'. Approvals and rejections must emerge "
                    "from ScientificResultContract.approve_proposal() / reject_proposal()."
                )
            object.__setattr__(self, "_approval_attested", True)

    @property
    def is_approval_attested(self) -> bool:
        return (
            self._approval_attested
            and self.approval_status in ("approved", "rejected")
            and bool(self.approval_id)
            and bool(self.approved_by)
            and bool(self.auth_mechanism)
            and bool(self.approved_at_utc)
            and bool(self.bound_result_id)
            and bool(self.bound_result_contract_sha256)
            and bool(self.bound_core_state_sha256)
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
            "approval_id": self.approval_id,
            "approval_session_id": self.approval_session_id,
            "bound_result_id": self.bound_result_id,
            "bound_result_contract_sha256": self.bound_result_contract_sha256,
            "bound_core_state_sha256": self.bound_core_state_sha256,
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
    canonical = _canonical_json(payload)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_result_contract_sha256(contract_envelope: dict[str, Any]) -> str:
    """Compute deterministic SHA-256 over the full ScientificResultContract envelope (F-03)."""
    canonical = _canonical_json(contract_envelope)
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

    def _build_core_contract_envelope(self, payload_sha: str) -> dict[str, Any]:
        """Build the canonical non-proposal contract envelope sealed by core_state_sha256."""
        return {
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
            "payload_sha256": payload_sha,
            "uncertainty": self.uncertainty.to_dict(),
            "scientific_validation": self.scientific_validation.value,
            "validation_notes": self.validation_notes,
            "reproducibility": self.reproducibility.to_dict(),
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }

    def _compute_core_state_sha256(self) -> str:
        return compute_result_contract_sha256(self._build_core_contract_envelope(self.payload_sha256 or ""))

    def __post_init__(self) -> None:
        if not self.result_id or not self.quantity_name or not self.physical_units:
            raise ValueError("ScientificResultContract requires result_id, quantity_name, and physical_units")
        if not isinstance(self.source_provenance, SourceProvenance):
            raise TypeError("source_provenance must be a SourceProvenance instance")
        if not isinstance(self.execution_provenance, ExecutionProvenance):
            raise TypeError("execution_provenance must be an ExecutionProvenance instance")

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
        diagnostics_tuple = tuple(self.diagnostics or ())
        for diag in diagnostics_tuple:
            if not isinstance(diag, DiagnosticFinding):
                raise TypeError(f"diagnostics elements must be DiagnosticFinding, got {type(diag).__name__}")
        object.__setattr__(self, "diagnostics", diagnostics_tuple)

        # F-03: Compute & verify payload_sha256 and core_state_sha256 before validating bound proposals
        computed_payload_sha = compute_canonical_payload_sha256(self.payload)
        if self.payload_sha256 and self.payload_sha256.lower() != computed_payload_sha.lower():
            raise ValueError(
                f"Payload integrity mismatch: declared payload_sha256 '{self.payload_sha256}' != computed '{computed_payload_sha}'"
            )
        object.__setattr__(self, "payload_sha256", computed_payload_sha)

        core_envelope = self._build_core_contract_envelope(computed_payload_sha)
        computed_core_sha = compute_result_contract_sha256(core_envelope)

        proposals_tuple = tuple(self.remediation_proposals or ())
        for prop in proposals_tuple:
            if not isinstance(prop, RemediationProposal):
                raise TypeError(f"remediation_proposals elements must be RemediationProposal, got {type(prop).__name__}")
            if prop.approval_status in ("approved", "rejected"):
                if (
                    not prop.is_approval_attested
                    or prop.bound_result_id != self.result_id
                    or prop.bound_core_state_sha256 != computed_core_sha
                ):
                    raise ValueError(
                        f"F-02 Violation: Proposal '{prop.proposal_id}' carries unattested or "
                        f"mismatched contract binding (bound_result_id='{prop.bound_result_id}' vs '{self.result_id}')."
                    )
        object.__setattr__(self, "remediation_proposals", proposals_tuple)

        contract_envelope = {
            **core_envelope,
            "remediation_proposals": [p.to_dict() for p in self.remediation_proposals],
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
        F-02 Step 5 (Approve): Explicitly approve a pending proposal using an authenticated
        ApprovalContext. Returns a new immutable ScientificResultContract preserving history
        and recomputing result_contract_sha256.
        """
        if not isinstance(approval_context, ApprovalContext) or not approval_context.is_authenticated:
            raise TypeError("approve_proposal requires an authenticated ApprovalContext")
        core_state_sha = self._compute_core_state_sha256()
        found = False
        updated_proposals: list[RemediationProposal] = []
        for p in self.remediation_proposals:
            if p.proposal_id == proposal_id:
                found = True
                if p.approval_status != "pending":
                    raise ValueError(
                        f"Cannot approve proposal '{proposal_id}' with status '{p.approval_status}'"
                    )
                updated_proposals.append(
                    _construct_decided_proposal(
                        p,
                        approval_status="approved",
                        approval_context=approval_context,
                        bound_result_id=self.result_id,
                        bound_result_contract_sha256=self.result_contract_sha256 or "",
                        bound_core_state_sha256=core_state_sha,
                    )
                )
            else:
                updated_proposals.append(p)
        if not found:
            raise ValueError(f"Remediation proposal '{proposal_id}' not found on result '{self.result_id}'")
        return replace(
            self,
            remediation_proposals=tuple(updated_proposals),
            result_contract_sha256=None,  # Recompute for updated proposal state
        )

    def reject_proposal(
        self,
        proposal_id: str,
        approval_context: ApprovalContext,
    ) -> ScientificResultContract:
        """
        F-02 Step 5 (Reject): Explicitly reject a pending proposal using an authenticated
        ApprovalContext. Returns a new immutable ScientificResultContract preserving history.
        """
        if not isinstance(approval_context, ApprovalContext) or not approval_context.is_authenticated:
            raise TypeError("reject_proposal requires an authenticated ApprovalContext")
        core_state_sha = self._compute_core_state_sha256()
        found = False
        updated_proposals: list[RemediationProposal] = []
        for p in self.remediation_proposals:
            if p.proposal_id == proposal_id:
                found = True
                if p.approval_status != "pending":
                    raise ValueError(
                        f"Cannot reject proposal '{proposal_id}' with status '{p.approval_status}'"
                    )
                updated_proposals.append(
                    _construct_decided_proposal(
                        p,
                        approval_status="rejected",
                        approval_context=approval_context,
                        bound_result_id=self.result_id,
                        bound_result_contract_sha256=self.result_contract_sha256 or "",
                        bound_core_state_sha256=core_state_sha,
                    )
                )
            else:
                updated_proposals.append(p)
        if not found:
            raise ValueError(f"Remediation proposal '{proposal_id}' not found on result '{self.result_id}'")
        return replace(
            self,
            remediation_proposals=tuple(updated_proposals),
            result_contract_sha256=None,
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
        F-02 Step 6 (Reproduce): Create a new result from an ALREADY-APPROVED, attested proposal.
        Strictly rejects pending, rejected, or unattested proposals; preserves parent_result_sha256
        and full diagnostic/approval history.
        """
        target = next((p for p in self.remediation_proposals if p.proposal_id == proposal_id), None)
        if target is None:
            raise ValueError(f"Remediation proposal '{proposal_id}' not found on result '{self.result_id}'")
        if target.approval_status != "approved":
            raise ValueError(
                f"F-02 Violation: Proposal '{proposal_id}' must be explicitly approved via "
                f"approve_proposal() before reproduction (current status='{target.approval_status}')."
            )
        core_state_sha = self._compute_core_state_sha256()
        if (
            not target.is_approval_attested
            or target.bound_result_id != self.result_id
            or target.bound_core_state_sha256 != core_state_sha
        ):
            raise ValueError(
                f"F-02 Violation: Proposal '{proposal_id}' lacks valid operative approval attestation "
                f"bound to result '{self.result_id}'."
            )

        approved_changes = _unfreeze_value(target.proposed_config_changes)
        merged_methods = dict(_unfreeze_value(self.methods_config))
        merged_methods.update(approved_changes)
        if new_methods_config:
            for key, val in new_methods_config.items():
                if key in approved_changes and approved_changes[key] != val:
                    raise ValueError(
                        f"F-02 Violation: new_methods_config cannot override approved remediation key '{key}'."
                    )
                merged_methods[key] = val

        history_entry = {
            "parent_result_id": self.result_id,
            "parent_payload_sha256": self.payload_sha256,
            "parent_result_contract_sha256": self.result_contract_sha256,
            "bound_pre_approval_contract_sha256": target.bound_result_contract_sha256,
            "proposal_id": target.proposal_id,
            "approval_id": target.approval_id,
            "approval_session_id": target.approval_session_id,
            "approved_by": target.approved_by,
            "auth_mechanism": target.auth_mechanism,
            "approval_rationale": target.approval_rationale,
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
