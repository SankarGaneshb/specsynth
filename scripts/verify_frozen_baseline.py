#!/usr/bin/env python3
"""
CLI Runner for Frozen P0 Baseline Architecture Verification (GitHub Issue #29).
==============================================================================
Audits git change history against the immutable P0 architecture-freeze baseline commit
(8e36648) to prove that external adapters operate without unauthorized core modifications.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

# Ensure repository root is on sys.path
repo_root = Path(__file__).resolve().parents[1]
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from specsynth.governance import (
    FORWARD_BASELINE_SHA,
    P0_BASELINE_SHA,
    BaselineVerificationError,
    BaselineVerificationResult,
    ForwardVerificationResult,
    ShallowHistoryError,
    verify_forward_baseline,
    verify_frozen_baseline,
)


def _run_historical_mode(args: argparse.Namespace) -> int:
    target_repo = args.repo.resolve()
    print("=" * 80)
    print("  SPECSYNTH ARCHITECTURE FREEZE VERIFIER (HISTORICAL AUDIT MODE)")
    print(f"  Auditing Against Immutable P0 Baseline: {args.baseline[:12]}")
    print("  Pillar 1: Zero-Core-Modification Pluggability (Issue #29 / P6)")
    print("=" * 80)

    res: BaselineVerificationResult = verify_frozen_baseline(
        repo_path=target_repo,
        baseline_sha=args.baseline,
        strict=args.strict,
    )

    print(f"Tested Commit  : {res.tested_commit_sha[:12]} ({res.tested_branch})")
    print(f"Baseline Commit: {res.baseline_sha[:12]} ({'RESOLVED' if len(res.baseline_sha) == 40 else 'UNRESOLVED'})")
    print(f"Shallow Clone  : {'YES (Fail-closed history check)' if res.is_shallow_clone else 'NO (Full history available)'}")
    print("-" * 80)

    if res.status == "SHALLOW_HISTORY_ERROR":
        print(f"\n[FAIL] {res.diagnostic_summary}")
        return 1

    print(f"{'Core File Path':<35} {'Status':<6} {'Roadmap':<10} {'Feature Subsystem'}")
    print("-" * 80)
    for f in res.modified_core_files:
        print(f"{f['file_path']:<35} {f['change_type']:<6} {f['milestone']:<10} {f['feature'][:27]}")

    if res.unauthorized_core_files:
        print("-" * 80)
        print("UNAUTHORIZED CORE MODIFICATIONS DETECTED:")
        for uf in res.unauthorized_core_files:
            print(f"  [!] {uf['file_path']} (+{uf['lines_added']}/-{uf['lines_deleted']}) - Feature: {uf['feature']}")

    print("-" * 80)
    print(f"External Plugin Files Tracked : {len(res.external_plugin_files)} files in examples/external_engine_plugin/")
    print(f"Roadmap Core Files Modified   : {len(res.modified_core_files)} files (All roadmap-attributed)")
    print(f"Unauthorized Core Files       : {len(res.unauthorized_core_files)} files")
    print(f"Overall Compliance Status     : {res.status}")
    print("=" * 80)

    report_payload = res.to_dict()
    report_payload["mode"] = "historical"
    report_payload["evidence_lineage"] = {
        "tested_implementation_commit": res.tested_commit_sha,
        "baseline_commit": res.baseline_sha,
        "lineage_note": (
            "tested_commit_sha identifies the exact implementation commit audited against the frozen P0 baseline. "
            "If a subsequent chore(evidence) commit records updated report JSONs without altering source files, "
            "that evidence commit's parent is tested_commit_sha."
        ),
    }
    output_path = args.output.resolve()
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report_payload, f, indent=2)
    print(f"Machine-readable audit report written to: {output_path}")

    if args.strict and not res.passed:
        print("\nFAILED: Strict mode enabled and baseline deviations were detected.")
        return 1

    return 0


def _run_forward_mode(args: argparse.Namespace) -> int:
    target_repo = args.repo.resolve()
    base_ref = args.base or FORWARD_BASELINE_SHA
    print("=" * 80)
    print("  SPECSYNTH FORWARD-DEVELOPMENT BASELINE VERIFIER (Issue #42)")
    print(f"  Configured Forward Baseline : {FORWARD_BASELINE_SHA[:12]}")
    print(f"  Requested Base / Target     : {base_ref[:12] if len(base_ref) == 40 else base_ref} -> {args.target}")
    print("=" * 80)

    output_path = args.output.resolve()
    try:
        res: ForwardVerificationResult = verify_forward_baseline(
            repo_path=target_repo,
            base_ref=base_ref,
            target_ref=args.target,
            use_merge_base=not args.no_merge_base,
            require_base_ancestor=args.require_base_ancestor,
            strict=args.strict,
        )
    except BaselineVerificationError as exc:
        status = "SHALLOW_HISTORY_ERROR" if isinstance(exc, ShallowHistoryError) else "ANCESTRY_ERROR"
        failure_payload = {
            "mode": "forward",
            "configured_forward_baseline_sha": FORWARD_BASELINE_SHA,
            "requested_base_ref": base_ref,
            "target_ref": args.target,
            "status": status,
            "passed": False,
            "diagnostic_summary": str(exc),
        }
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(failure_payload, f, indent=2)
        print(f"\n[FAIL] {exc}")
        print(f"Machine-readable failure report written to: {output_path}")
        return 1

    print(f"Target Commit   : {res.target_commit_sha[:12]} ({res.tested_branch})")
    print(f"Comparison Base : {res.comparison_base_sha[:12]} (merge-base={'ON' if res.used_merge_base else 'OFF'})")
    print(f"Base Ancestor   : {'YES' if res.base_is_ancestor else 'NO'}")
    print(f"Shallow Clone   : {'YES (Fail-closed history check)' if res.is_shallow_clone else 'NO (Full history available)'}")
    print("-" * 80)
    print(f"Core Files Changed     : {len(res.changed_core_files)}")
    for f in res.changed_core_files:
        print(f"  [{f['change_type']}] {f['file_path']} (+{f['lines_added']}/-{f['lines_deleted']})")
    print(f"External Plugin Files  : {len(res.external_plugin_files)}")
    print(f"Other Files Changed    : {len(res.other_changed_files)}")
    print(f"Overall Status         : {res.status}")
    print("=" * 80)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(res.to_dict(), f, indent=2)
    print(f"Machine-readable forward verification report written to: {output_path}")

    if not res.passed:
        print(f"\n[FAIL] {res.diagnostic_summary}")
        return 1

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify codebase against historical P0 baseline (Issue #29) or forward baseline (Issue #42)"
    )
    parser.add_argument(
        "--mode",
        choices=("historical", "forward"),
        default="historical",
        help="Verification mode: 'historical' (audit against 8e36648) or 'forward' (PR/branch review against forward baseline)",
    )
    parser.add_argument(
        "--baseline",
        type=str,
        default=P0_BASELINE_SHA,
        help=f"Immutable historical baseline commit SHA for --mode historical (default: {P0_BASELINE_SHA[:7]})",
    )
    parser.add_argument(
        "--base",
        type=str,
        default=None,
        help=f"Base commit/branch for --mode forward (default: {FORWARD_BASELINE_SHA[:7]})",
    )
    parser.add_argument(
        "--target",
        type=str,
        default="HEAD",
        help="Target commit/ref for --mode forward (default: HEAD)",
    )
    parser.add_argument(
        "--no-merge-base",
        action="store_true",
        help="Compare directly against --base instead of git merge-base in --mode forward",
    )
    parser.add_argument(
        "--require-base-ancestor",
        action="store_true",
        help="Fail closed in --mode forward if --base is not an ancestor of --target (for main-branch verification)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("baseline_verification_report.json"),
        help="Path to export machine-readable JSON report",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=repo_root,
        help="Path to Git repository root (defaults to Specsynth repository root)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail with non-zero exit code if unauthorized core changes or unresolvable refs are detected",
    )
    args = parser.parse_args()

    if args.mode == "forward":
        return _run_forward_mode(args)
    return _run_historical_mode(args)


if __name__ == "__main__":
    sys.exit(main())
