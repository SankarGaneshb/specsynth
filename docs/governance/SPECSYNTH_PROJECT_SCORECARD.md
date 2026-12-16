# Specsynth Project Scorecard

**Snapshot date:** 2026-11-28  
**Repository:** [SankarGaneshb/specsynth](https://github.com/SankarGaneshb/specsynth)  
**Reviewed implementation baseline:** `899c70573ed9e6d361e78cf68c878fc10c21c00f` (remediation); current `main` evidence-record commit: `a5649c54fc1493cefb38f084c823bd85b8c6031e`  
**Status:** Initial qualitative baseline — not a certification or a percentage-complete claim.

> Specsynth is the scientific framework. PerandamΨ is its integrated interactive research environment, not a separate product. The PerandamΨ Cosmic Galaxy Challenge is a separate programme and is not included in this scorecard.

## 1. Why this scorecard exists

This scorecard reports project progress without confusing implementation with scientific trust. Every dimension has two independent assessments:

1. **Delivery status:** how much of the agreed capability is present.
2. **Evidence maturity:** what has actually been demonstrated, and how strong that evidence is.

A passing software test does not by itself establish astrophysical validity. A provenance manifest does not by itself establish that the underlying scientific data or interpretation is correct. No overall weighted score is published: a high aggregate could conceal a critical scientific weakness.

## 2. Delivery status vocabulary

| Status | Meaning |
|---|---|
| Not started | No material implementation identified |
| Designed | Requirements or design exist; implementation not demonstrated |
| In progress | Some implementation exists; agreed scope is incomplete |
| Implemented | Capability exists in code or the product; this does not imply adequate testing |
| Tested | Relevant automated/integration tests have been demonstrated for the stated scope |
| Validated | Results have been compared with suitable independent scientific evidence for a clearly bounded claim |
| Independently reviewed | A qualified reviewer outside the implementation team has examined the specified evidence |
| Blocked | Progress depends on an external decision, access, asset or unresolved prerequisite |
| Unknown | Evidence is insufficient to assign a reliable status |

Statuses are not interchangeable. In particular, **Implemented**, **Tested**, **Validated** and **Independently reviewed** must never be used as synonyms.

## 3. Evidence maturity levels

| Level | Name | Minimum evidence |
|---|---|---|
| E0 | Not assessed | No relevant evidence collected |
| E1 | Specified | Requirement, scientific claim, acceptance criteria and limitations documented |
| E2 | Implemented | Identifiable implementation exists at a recorded commit |
| E3 | Behaviourally tested | Relevant tests exercise the behaviour; results, failures and skips are recorded against the exact commit |
| E4 | Independently validated | A suitable independent reference, dataset, method or qualified external review supports the bounded claim |

E4 is claim-specific. A numerical comparison may validate one equation or parameter domain, not an entire scientific engine. External review is recorded separately from automated test status.

## 4. Initial dimension scorecard

This is a cautious qualitative baseline based on the repository evidence and review available on 2026-11-28. It is not a claim that every file, workflow or scientific output has been independently re-executed. Where the evidence is incomplete, the status is deliberately conservative.

| # | Dimension | Delivery status | Evidence maturity | Achievements identified | Pending / next evidence |
|---:|---|---|---|---|---|
| 1 | Architecture, scope and contracts | Implemented | E2–E3 | Frozen north-star and architecture governance exist; adapter-first integration boundary is defined. | Keep code, roadmap and reviewer documentation aligned; verify conformance continuously. |
| 2 | Core scientific engine and Python API | Implemented | E2–E3 | Core synthesis and scientific APIs are present with automated tests. | Build a claim-to-reference validation matrix covering supported domains, assumptions and numerical tolerances. |
| 3 | Cosmology and physical calculations | Implemented | E3 for bounded claims | Automated checks cover selected cosmology and physical invariants. | Expand independent reference comparisons and parameter/domain coverage; document exclusions. |
| 4 | Stellar population and spectral synthesis | In progress | E2–E3 | SSP/spectral synthesis pathways and adapter interfaces exist. | Demonstrate against independently maintained scientific engines and suitable reference spectra, including uncertainty and configuration matching. |
| 5 | External engine integration | In progress | E2 | Adapter/conformance examples and an external-plugin demonstration exist. | Complete an end-to-end integration with an independently maintained engine without modifying the Specsynth core. |
| 6 | 3D galaxy modelling and source assets | In progress | E2–E3; authenticity not certified here | 3D contracts, rendering path and source-asset verification code are present. | Independently verify the actual asset bytes, trusted manifest, embedded metadata, data access terms and scientific interpretation. |
| 7 | Cosmic-time and galaxy evolution | In progress | E2–E3 | Evolution/merger-tree workflows and structural checks exist. | Validate source lineage, physical assumptions, mass accounting and derived quantities against independent references; document tolerances and limitations. |
| 8 | Source provenance and execution provenance | In progress | E3 for tested software controls; E2 for trust architecture; no E4 | `899c705` adds a registry-based manifest resolver, actual-byte SHA-256 checks, required identity fields, a guarded `SourceProvenance` constructor, negative tests and a commit-linked benchmark. | Trust registry remains mutable/exported; Node accepts a caller-supplied registry override; the verification token is a module-level Python object, not a robust trust boundary; manifest authenticity is not anchored to a separately trusted digest/signature/release; keep G1 open. |
| 9 | Reproducibility and lineage | In progress | E2 | Provenance structures and reproducibility-oriented workflows are present. | Demonstrate clean-environment reproduction from immutable inputs through parameters, software versions, outputs and exports. |
| 10 | Python MCP interoperability | Implemented | E2–E3 | Python MCP server and canonical tool contracts exist. | Verify actual transport-level behaviour, error semantics, schema compatibility and reproducibility for supported workflows. |
| 11 | Node.js MCP and cross-runtime parity | In progress | E3 for selected handler/verification fixtures; E2 for full interface parity | `899c705` adds Python/Node checks for registered vs unregistered manifests, missing assets and selected verification outcomes. | Remove production registry override; prove registry immutability/authority; test full HDF5 metadata parity (not just HDF5 magic in Node); expand negative/malformed/missing-metadata fixtures and transport/API/export parity. |
| 12 | PerandamΨ integrated research environment | Implemented | E3 for selected lifecycle behaviour; E2 for provenance display correctness | `899c705` adds a mounted JSDOM/React lifecycle test for rapid input changes, superseded requests and backend failure/malformed/network fallback. Fingerprint guards are present. | `ProvenanceModal.tsx` still synthesises fallback source/execution provenance, defaults absent source mode to `cached_reference`, derives `verified_authentic` from a status field, invents backend URL/timestamp/latency presentation, and hardcodes descriptive claims/coordinate frame. Render only the selected record's validated payload; show unavailable fields as unavailable. |
| 13 | Documentation and reviewer readiness | In progress | E1–E2 | Governance and reviewer-readiness documentation exist. | Reconcile claims and evidence to the exact reviewed commit; label reported, reproduced, skipped and independently validated results distinctly. |
| 14 | Independent scientific review | Not started / not established | E0–E1 | Review questions and a claim-to-evidence approach have been identified. | Obtain qualified external review of a small, well-defined set of scientific workflows and publish scope, findings and limitations. |

**Interpretation:** The project has a substantial software foundation and working product components. Its overall scientific-readiness claim remains unestablished until the critical provenance, numerical-validation, reproducibility and independent-review evidence is complete.

## 5. Scientific trust release gates

These gates are release controls, not an averaged score. A release cannot claim scientific readiness while a required gate is open.

| Gate | Requirement | Evidence required | Initial status |
|---|---|---|---|
| G1 — Data authenticity | Inputs are correctly identified and their provenance claims are justified. | Trusted source manifests, byte-level integrity checks where applicable, metadata validation, licensing/access records and explicit unknown states. | Open — byte hashing and a registry are implemented, but the registry is mutable/exported and Node exposes a registry override; manifest authority is not independently anchored; HDF5 metadata checks can be skipped/incomplete. |
| G2 — Scientific correctness | Bounded calculations agree with accepted independent methods/data within documented tolerances. | Reference comparisons, dimensional/unit checks, physical invariants, domain limits, uncertainty and failure analysis. | Partial — selected tests exist; comprehensive independent validation is not established. |
| G3 — Reproducibility | A reviewer can reproduce a result from recorded inputs and configuration. | Immutable input identity, parameters, code/dependency versions, execution record, deterministic or characterised stochastic behaviour, and repeat-run comparison. | Partial — end-to-end evidence still required. |
| G4 — Interface integrity | UI, Python, Node MCP, API and exports report the same result semantics and provenance. | Behavioural, browser E2E, transport and cross-runtime parity tests, including failure and stale-response cases. | Open — a real React lifecycle test and selected Python/Node verification parity fixtures are now reported for `899c705`; modal provenance synthesis and broader API/export/transport parity remain unresolved. |
| G5 — Independent review | Qualified people outside the implementation team review bounded scientific claims. | Reviewer identity/qualification, scope, evidence package, findings and resolution record. | Not established. |
| G6 — Release readiness | All release claims are supported and limitations are visible. | G1–G5 disposition, known-issues register, reproducible test report, versioned documentation and sign-off. | Not ready to claim scientific validation. |

## 6. Operational metrics to report each snapshot

Report counts with their denominator and scope. Never report a percentage if the denominator is unknown or unstable.

### Delivery
- Requirements completed / total approved requirements, by milestone and priority.
- Issues open, closed and blocked, grouped by P0/P1/P2 and milestone.
- Acceptance criteria evidenced / total acceptance criteria, by issue.
- Capabilities implemented / planned, only where the inventory is controlled and non-duplicative.

### Engineering quality
- CI runs for the exact commit: passed, failed, cancelled and skipped.
- Test counts by unit, integration, browser E2E, transport and parity category.
- Coverage metrics only with the measured scope and tool/configuration stated.
- Regressions, open defects and time-to-resolution.

### Scientific trust
- Source records by verification state: verified, declared, unknown and invalid.
- Scientific claims with E0–E4 evidence, grouped by domain and supported parameter range.
- Independent reference comparisons completed / planned, with tolerance and reference identity.
- Reproducibility workflows passed / attempted, including clean-environment reruns.
- Open scientific limitations, unresolved assumptions and known failure modes.

### Interoperability and research environment
- Canonical MCP tools tested in Python and Node / total canonical tools.
- Complete parity fixtures passed / total fixtures, including invalid and missing-data cases.
- UI result paths tested / total interactive scientific result paths.
- Export formats preserving provenance / total supported export formats.

### Independent assurance
- Claims reviewed by an external qualified reviewer / claims selected for review.
- Findings open, resolved and accepted with documented rationale.
- Release gates passed / required gates, with no averaging across gates.

## 7. Rules for calculating and publishing percentages

1. Establish a version-controlled inventory of requirements before calculating implementation completion.
2. Count each requirement once; define whether partial completion is allowed and how it is evidenced.
3. Publish implementation completion separately from evidence maturity.
4. Do not assign E4 from unit tests, source-code inspection, a self-authored report or a provenance label alone.
5. Show skipped tests separately; never count them as passed.
6. Bind every test report and scorecard snapshot to a commit SHA, workflow run and environment.
7. Preserve historical snapshots so progress and regressions are visible.
8. Do not calculate one overall weighted score or allow high engineering completion to compensate for an open scientific trust gate.
9. Mark unavailable metrics as **Not measured**, not zero and not complete.
10. Record who reviewed each scientific claim and the exact scope of the conclusion.

## 8. Update cadence and ownership

- **On every significant merge:** refresh commit-linked engineering evidence and affected acceptance criteria.
- **At each milestone review:** reconcile all 14 dimensions, open blockers and trust gates.
- **At release candidates:** perform a full G1–G6 review and freeze the evidence package.
- **Ownership:** engineering metrics may be generated automatically; scientific validation states require a named reviewer and traceable evidence.
- **Change history:** append dated snapshots or link immutable CI-generated reports; do not silently rewrite historical results.

## 9. Immediate priorities for the next baseline

1. Resolve the open scientific provenance and truthful execution review in [Issue #33](https://github.com/SankarGaneshb/specsynth/issues/33).
2. Reconcile the reviewer-readiness document to the exact reviewed commit and downgrade any claim whose evidence does not meet its stated verification definition.
3. Create a controlled requirements/claim inventory for the 14 dimensions so future completion ratios have defensible denominators.
4. Define a small independent scientific validation suite: one spectral-synthesis workflow, one cosmology/physical calculation, one 3D source-data workflow and one evolution workflow.
5. Arrange an external astrophysicist review of that bounded evidence package.


## 10. Review update — 2026-11-28 (Issue #33)

**Reviewed implementation commit:** [`899c70573ed9e6d361e78cf68c878fc10c21c00f`](https://github.com/SankarGaneshb/specsynth/commit/899c70573ed9e6d361e78cf68c878fc10c21c00f)  
**Evidence-record commit:** [`a5649c54fc1493cefb38f084c823bd85b8c6031e`](https://github.com/SankarGaneshb/specsynth/commit/a5649c54fc1493cefb38f084c823bd85b8c6031e)  
**Evidence files:** `benchmark_scientific_provenance_truth.json` and `baseline_verification_report.json` now name `899c705` as the tested commit. The benchmark records 7/7 software criteria as passing, including a React lifecycle test; the baseline report records P0 conformance. These are project-generated engineering reports, not independent scientific validation. The combined commit status query returned no status entries, and the available commit-workflow lookup is PR-run-filtered; therefore this review does not claim that all CI workflows were independently confirmed for this SHA.

### Improvements accepted in this review

- Registry-based manifest resolution rejects arbitrary/co-located manifests under the default path.
- Python and Node hash actual asset bytes and require simulation name, snapshot and subhalo identity fields.
- The normal public `SourceProvenance` constructor rejects a caller-supplied `VERIFIED` status.
- Python/Node verification tests cover selected trusted/untrusted manifest and missing/tampered asset cases.
- A mounted React component lifecycle test now exercises rapid input changes, superseded responses and backend failure/malformed/network fallback paths.
- The evidence reports now identify the implementation commit rather than the earlier parent baseline.

### Remaining findings — keep G1 and G4 open

1. **Trust registry is not yet an immutable trust anchor (P1).** Python exports the mutable `TRUSTED_MANIFEST_REGISTRY` from `specsynth.contracts`; callers can mutate it. Node exports the registry and `verifySimulationAsset(filePath, manifestPath, registryOverride)` accepts a caller-provided registry override. A caller able to supply/register a manifest can therefore redefine what the verifier calls trusted. The Python `_OPERATIVE_VERIFICATION_TOKEN` is also a module-level object reachable by importing the module; it is a useful API guard, not a security boundary. Remove production override paths, make registry configuration controlled and immutable, and prevent untrusted runtime input from altering verification authority.
2. **Manifest authenticity is not independently anchored (P1).** The registry maps names to repository-local manifest paths, but this review did not find a separately pinned manifest digest, signed provenance statement, trusted release identity or equivalent mechanism that protects the manifest itself from alteration alongside the asset. A checksum proves that bytes match the manifest; it does not prove that the manifest's scientific assertions are authentic. Establish and document the trust root and threat model.
3. **HDF5 inspection is not uniformly fail-closed (P1).** Python catches `ImportError` from `h5py` and continues, so a file can be marked verified after byte checksum without required embedded metadata/dataset inspection. It also only compares selected Header attributes when present. Node checks the HDF5 magic header but does not parse HDF5 Header attributes/datasets; linked WebGL metadata is checked only if the file happens to exist, with absence silently ignored. Required inspection must either run and validate all required metadata in both runtimes or return UNKNOWN/INVALID; missing required metadata/dependencies must never be promoted to VERIFIED.
4. **PerandamΨ provenance modal still manufactures display values (P1).** Current `ProvenanceModal.tsx` constructs fallback source provenance, defaults missing data mode to `cached_reference`, infers `verified_authentic` from a status string, synthesises execution provenance and a timestamp, emits a backend URL based on connectivity, uses a synthetic '<1' latency for browser execution, and includes hardcoded descriptive/cosmology/coordinate-frame claims. Replace this with rendering of the selected result's validated source and execution payload only. Unknown or absent values must remain explicitly unavailable; connectivity must not create execution evidence.
5. **Verification evidence needs stronger behavioural coverage (P2).** The 7/7 benchmark is authored by the project and includes code-level assertions; it is useful regression evidence but not an independent audit. The Python/Node parity tests cover a small set of cases and do not yet establish equivalent full HDF5 metadata validation, tampered/altered trust-root handling, all malformed manifests, missing dependencies, or API/export/transport parity. Publish test command, environment, full output, skips and exact SHA for each run; do not interpret this report as E4.

### Updated disposition

- Issue #33: **Open — P1 remediation in progress**.
- Dimension 8: **In progress; E3 only for selected software controls**.
- Dimension 11: **In progress; selected cross-runtime verification parity tested**.
- Dimension 12: **Implemented; selected lifecycle behaviour tested; provenance display correctness remains incomplete**.
- G1 Data authenticity: **Open**.
- G4 Interface integrity: **Open**.
- G2 scientific correctness, G3 reproducibility and G5 independent review are not advanced by these software remediation tests.

### Next implementation order

1. Close the trust-root/registry mutability issue and define manifest authority.
2. Make HDF5 metadata inspection mandatory and equivalent in Python and Node, with fail-closed dependency behaviour.
3. Remove all synthesized provenance from `ProvenanceModal` and bind its display to the selected validated payload.
4. Expand adversarial and cross-runtime tests, then attach exact-commit CI and test evidence.

---

## 11. Snapshot disclaimer

This document is a project-management and evidence-governance instrument. Its qualitative statuses are an initial reviewer assessment, not an exhaustive audit, scientific certification, endorsement of every repository claim or guarantee of correctness. Update each row only when new, traceable evidence supports the change.


## 12. Review update — 2026-11-30

**Review type:** source-level review of selected current `main` files and open issue inventory. This update is not a full repository audit and no tests or CI were executed as part of the review.

**Reviewed source snapshots:**
- `specsynth/contracts/data_mode.py` — blob `3c5a0d34794fc52e54bbef65bb619401b892413f`
- `specsynth/contracts/__init__.py` — blob `1dca07f6acea896594ec30071561653c69e3c5c7`
- `perandam-psi/mcp_server.mjs` — blob `79e18a04860550ad86faa33e8fb0ca80327e2868`
- `perandam-psi/src/components/ProvenanceModal.tsx` — blob `9751c6650f596a5d85e05cb7cd47c731a6bc8e60`

### Revised evidence assessment

| Dimension / gate | 2026-11-30 assessment | Change from 2026-11-28 |
|---|---|---|
| 8 — Source and execution provenance | In progress; E2 implementation inspected, E3 only for previously reported selected tests; no E4. G1 remains OPEN. | Additional source-level defects confirmed: provenance-promoting `DataMode.from_str` aliases (`real`, `tng`, `snapshot`, etc.), mutable/exported Python registry, caller-overridable Node registry, and legacy cutout helper's hardcoded TNG-100-1 / snapshot 99 / subhalo 424601 success message without checking those expected values against the verified manifest. |
| 11 — Node.js MCP and cross-runtime parity | In progress; selected fixtures only; full HDF5/interface parity not established. | Confirmed Node checks HDF5 magic bytes only, exports the trust registry, and accepts `registryOverride`; linked WebGL metadata absence can be silently skipped. |
| 12 — PerandamΨ integrated research environment | Implemented with selected lifecycle tests; provenance display correctness remains E2/incomplete. G4 remains OPEN. | Reconfirmed modal fallback synthesis, cached-reference default, verification inference from a status string, synthetic execution timestamp/endpoint/latency and hardcoded descriptions. |
| G1 — Data authenticity | **OPEN** | Mutable trust configuration, unanchored manifest authenticity, HDF5 fail-open/incomplete inspection and identity-promoting aliases remain. |
| G4 — Interface integrity | **OPEN** | Provenance modal still manufactures facts; end-to-end API/MCP/UI/export parity remains unproven. |
| G2 — Scientific correctness | No change; comprehensive independent validation not established. | Provenance remediation findings do not constitute scientific validation. |
| G3 — Reproducibility | No change; clean-environment end-to-end reproduction not established. | No new reproduction evidence reviewed. |
| G5 — Independent review | Not established. | This review is not qualified external astrophysical validation. |
| G6 — Release readiness | Not ready to claim scientific validation. | G1 and G4 remain open; no gate is waived by implementation progress. |

### New tracking relationship

- [Issue #33](https://github.com/SankarGaneshb/specsynth/issues/33) remains the implementation-remediation item for the concrete trust, verification, UI and parity defects.
- [Issue #35](https://github.com/SankarGaneshb/specsynth/issues/35) defines the complementary canonical Scientific Result Contract and evidence model. It is a new design work item identified after checking the existing open issue inventory. It does not replace or close #33.
- Existing roadmap and governance items #14, #15, #18, #19 and #22 remain the architectural, scientific-engine, MCP, integrated research-environment and independent-review authorities. No duplicate issue was created for work already covered there.

### Review limitations

This assessment inspected only the source files and issue records listed above. It did not inspect every contract, adapter, API route, export path, workflow or consumer; did not execute tests or CI; and does not establish scientific validity. Treat this as a focused delta review, not a complete certification.


## 13. Issue #33 work-package governance — 2026-11-30

Issue #33 is now the concise parent governance issue. The detailed implementation scope is split into the following open P1/MUST work packages:

- [#36 — Immutable authenticated manifest trust root](https://github.com/SankarGaneshb/specsynth/issues/36)
- [#37 — Fail-closed Python/Node source-asset verification](https://github.com/SankarGaneshb/specsynth/issues/37)
- [#38 — Provenance semantics and identity claims](https://github.com/SankarGaneshb/specsynth/issues/38)
- [#39 — Evidence-only PerandamΨ provenance and execution display](https://github.com/SankarGaneshb/specsynth/issues/39)
- [#40 — API/MCP/UI/export provenance parity](https://github.com/SankarGaneshb/specsynth/issues/40)
- [#35 — Canonical Scientific Result Contract and evidence model](https://github.com/SankarGaneshb/specsynth/issues/35)

**Coordination rule:** #35 defines the canonical result-level semantics; #36 establishes trust authority; #37 and #38 implement source verification and non-promoting semantics; #39 applies truthful semantics in the integrated PerandamΨ UI; #40 validates end-to-end parity. #33 coordinates the overall objective and independent acceptance. Child issues are not considered complete merely because the parent is updated.

No delivery or scientific-validation status is advanced by issue reorganisation. All gates remain evidence-based.

---

## 14. Review update — 2026-12-03 (Issues #33, #35–#42)

**Reference commits:**
- `9c4012f` / `b329a27`: Canonical `ScientificResultContract` and fail-closed provenance across Python/Node MCP, bridge, and PerandamΨ UI (Refs #33, #35–#41).
- `2583e7a` (+ ancestry hardening): Separation of forward-development baseline (`FORWARD_BASELINE_SHA = b329a27`) from historical P0 audit (`8e36648`), with `--require-base-ancestor` main-branch enforcement (Refs #42).

**CI & external review evidence (CI Run #142 on `2583e7a`):**
- Python 3.10, 3.11, 3.12, 3.13: `351 passed, 5 skipped, 0 failed`.
- PerandamΨ frontend unit, build, and Playwright E2E/LoAF gates: `PASS` (FCP 404 ms, LCP 404 ms, CLS 0.0202, Max LoAF 128 ms, Main-thread blocking 30 ms).
- Forward baseline verifier: `FORWARD_VERIFIED` (2 governance core files changed relative to `b329a27`).
- External review disposition: **PASS — Major governance objective achieved**, with one hardening recommendation (explicit main-branch Git ancestry check), implemented and regression-tested.

### Updated gate & dimension posture

| Gate / Dimension | 2026-12-03 posture | Evidence & remaining work |
|---|---|---|
| **G1 — Data authenticity** | **Software controls implemented & tested (E3); independent manifest-authority sign-off pending** | Immutable trust root, fail-closed HDF5 verification, and non-promoting semantics (`#36`–`#38`) are implemented and tested in CI Run #142. |
| **G4 — Interface integrity** | **Software controls implemented & tested (E3)** | Canonical `ScientificResultContract` (`#35`), evidence-only `ProvenanceModal.tsx` (`#39`), and Python/Node MCP/API/export parity (`#40`) are implemented and passing CI. |
| **G2 — Scientific correctness** | **Partial (E3 for bounded checks; E4 pending)** | Requires the 4-workflow claim-to-reference validation matrix (see [`docs/governance/claim_validation_matrix.md`](claim_validation_matrix.md)). |
| **G3 — Reproducibility** | **Partial** | Requires clean-environment end-to-end reproduction record from immutable inputs through exports. |
| **G5 — Independent review** | **Not established** | External engineering/governance review of CI Run #142 passed; independent astrophysical domain review of the bounded 4-workflow package remains next. |
| **G6 — Release readiness** | **Not ready to claim E4 scientific validation** | Software engineering & governance gates are green; scientific validation (G2/G3) and external domain review (G5) remain open. |

---

## 15. Review update — 2026-12-16 (Issues #47–#51)

**Reference commits:**
- `af3bb81`: Enforced FSPS provenance gate (`specsynth/cli.py`, `specsynth/adapters/fsps.py`) and filter manifest metadata (`#47`).
- `c8cefdc`: Analytical proxy labeling in PerandamΨ Navbar (`#48`, `#49`).
- `168e3b8`: `TNG-DISC-01` validation, JWST feasibility & WATA/MSATA/visibility audit, SFH cosmic-age consistency (`specsynth/sfh.py`, `specsynth/core.py`), independent CSV/trapezoid photometry reference, executable Python/JS parity test (`tests/test_tng_disc_01_validation.py`), and `PL-008` in `PARKING_LOT.md` (`#50`).
- Issue `#51` (`REPRO-01` / `REV-01` preparation): Added `scripts/generate_repro_packet.py`, Docker/WSL2 `python-fsps` cross-validation runner (`scripts/run_fsps_validation.ps1`, `scripts/docker/Dockerfile.fsps`, `docs/governance/fsps_docker_wsl_guide.md`), and sanitized external review dossier (`docs/governance/external_review_package.md`).

### Updated gate & dimension posture

| Gate / Dimension | 2026-12-16 posture | Evidence & remaining work |
|---|---|---|
| **G1 — Data authenticity** | **Software controls tested (E3); independent sign-off pending** | `3D-01` and `PHYS-02` SHA-256/header controls verified; packaged in `external_review_package.md` for independent sign-off. |
| **G2 — Scientific correctness** | **Partial (E3 expanded; E4 pending)** | Independent photometry & Python/JS parity (`#50`) and SFH cosmic-age guards added. Live `python-fsps` (`SPS-01`) ready via Docker/WSL2 (`scripts/run_fsps_validation.ps1`); external `E4` sign-off pending. |
| **G3 — Reproducibility** | **Automated packet ready (`REPRO-01`); clean-env archive generated** | `scripts/generate_repro_packet.py` binds commit SHA, runtime versions, immutable input SHA-256s, test counts (separating skips), and `FORWARD_VERIFIED` baseline output into `docs/governance/repro_packet_latest.json`. |
| **G4 — Interface integrity** | **Software controls tested (E3)** | Executable Python/JS photometry parity (`|Δm| < 0.02 mag`) added in `tests/test_tng_disc_01_validation.py` alongside `test_mcp_parity.py` and `perandam-psi` E2E/LoAF gates. |
| **G5 — Independent review** | **Ready for HIL external astrophysicist review** | Sanitized dossier (`docs/governance/external_review_package.md`) prepared with sign-off template for qualified external domain review. |
| **G6 — Release readiness** | **Not ready to claim E4 until G5 external sign-off** | `reviewer_readiness_assessment.md` and Scorecard reconciled; awaiting HIL external review and live Docker/WSL2 `python-fsps` execution. |
