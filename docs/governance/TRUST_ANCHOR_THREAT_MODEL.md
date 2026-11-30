# Trust Anchor & Provenance Threat Model (F-01 / F-06)

## 1. Scope & Purpose

This document defines the exact security and integrity boundaries of Specsynth's provenance verification and trust-root architecture.

---

## 2. Trust Tiers

| Trust Tier | Status String | Mechanism | What It Defends Against | What It Does **Not** Defend Against |
|---|---|---|---|---|
| **Repo-Pinned Trust Root** | `repo_pinned_only` | `TRUSTED_MANIFEST_REGISTRY` (`MappingProxyType` in Python, `Object.freeze` in Node) pins canonical manifest paths and their normalized SHA-256 digests in code. | Accidental mismatch, tampered asset files on disk, tampered manifest JSON on disk, arbitrary co-located manifests, runtime registry mutation. | Compromise of the source repository or release process itself (where an attacker modifies both the manifest and the pinned digest in code). |
| **External Out-of-Band Trust Anchor** | `externally_authenticated` | `SPECSYNTH_TRUST_ANCHOR_SHA256` supplied out-of-band by the deployment/release environment. | Repository-level tampering of manifests or pinned code digests, provided the external anchor is controlled separately from the git repository. | Compromise of the deployment environment or arbitrary code execution inside the trusted Python/Node process. |

---

## 3. Process-Level Threat Model (`SourceProvenance` & `ScientificResultContract`)

- **Protected**:
  - Ordinary callers using the public API (`SourceProvenance(...)`, `ScientificResultContract(...)`).
  - Accidental post-construction mutation (via `@dataclass(frozen=True)`, recursive `_freeze_value()` converting nested dicts/lists/sets into `MappingProxyType`/`tuple`/`frozenset`, and rejecting unsupported mutable objects like `bytearray`).
  - Self-certification without operative verification (`verification_status=VERIFIED` requires a closure-scoped HMAC attestation minted only by `from_verified_asset()`).
- **Not Protected**:
  - Arbitrary code execution or hostile process-level attackers inside the same trusted Python/Node process (e.g., `object.__setattr__`, memory inspection, or monkeypatching loaded modules).
