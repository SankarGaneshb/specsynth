"""
Automated Test Suite for Frozen P0 Baseline Architecture Verification (Issue #29 / P6).
========================================================================================
Validates:
1. Fixed immutable baseline SHA and Git tag resolution.
2. Current repository conformance to the frozen P0 architecture baseline.
3. Negative test: detection of unauthorized core modifications with feature reporting.
4. Negative test: fail-closed handling and actionable remediation on unreachable baseline.
5. Isolation of external adapter plugin code outside the core framework.
6. JSON serialization of machine-readable verification evidence report.
"""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from specsynth.governance import (
    FORWARD_BASELINE_SHA,
    HISTORICAL_ACCEPTED_IMPLEMENTATION_SHA,
    HISTORICAL_EVIDENCE_CHECKPOINT_SHA,
    P0_BASELINE_SHA,
    P0_BASELINE_TAG,
    ROADMAP_CORE_ALLOWLIST,
    BaselineVerificationResult,
    ForwardVerificationResult,
    ShallowHistoryError,
    verify_forward_baseline,
    verify_frozen_baseline,
)
from specsynth.governance.baseline_verifier import resolve_commit_sha

pytestmark = pytest.mark.critical


def test_baseline_sha_is_fixed_and_resolvable():
    """Verify the P0 baseline SHA is immutable, 40-chars, and resolvable in git history."""
    assert len(P0_BASELINE_SHA) == 40
    assert P0_BASELINE_SHA == "8e36648d7bad3959cdd8ed32c0232f0370fec461"

    repo_root = Path(__file__).resolve().parents[1]
    resolved = resolve_commit_sha(repo_root, P0_BASELINE_SHA)
    assert resolved == P0_BASELINE_SHA, f"Could not resolve P0 baseline SHA: {P0_BASELINE_SHA}"

    # Also verify tag resolution
    tag_resolved = resolve_commit_sha(repo_root, P0_BASELINE_TAG)
    assert tag_resolved == P0_BASELINE_SHA, f"Tag {P0_BASELINE_TAG} did not resolve to {P0_BASELINE_SHA}"


def test_current_repository_conforms_to_baseline():
    """Verify that current repository state is fully conformant to the P0 baseline."""
    repo_root = Path(__file__).resolve().parents[1]
    res = verify_frozen_baseline(repo_path=repo_root)

    assert res.status == "CONFORMANT"
    assert res.passed is True
    assert len(res.unauthorized_core_files) == 0
    assert len(res.modified_core_files) > 0
    assert len(res.external_plugin_files) > 0

    # Ensure every modified core file is tracked under an authorized milestone
    for item in res.modified_core_files:
        assert item["milestone"] in ("P0", "P1", "P2", "P3", "P4", "P5", "P6", "P0-P6", "P0,#15", "P0,#16", "P0,#18")
        assert "feature" in item


def test_negative_unauthorized_core_modification_detection():
    """
    Negative test: When an unallowlisted core modification is encountered,
    the verifier detects it, cataloges feature subsystem info, and records DRIFT_DETECTED.
    """
    repo_root = Path(__file__).resolve().parents[1]

    # Create restricted allowlist that intentionally excludes specsynth/core.py
    restricted_allowlist = {k: v for k, v in ROADMAP_CORE_ALLOWLIST.items() if k != "specsynth/core.py"}

    res = verify_frozen_baseline(repo_path=repo_root, allowlist=restricted_allowlist, strict=False)

    assert res.status == "DRIFT_DETECTED"
    assert res.passed is True  # Non-strict mode records drift without aborting per user instruction
    unauthorized_paths = [f["file_path"] for f in res.unauthorized_core_files]
    assert "specsynth/core.py" in unauthorized_paths

    # Verify diagnostic info is recorded
    core_entry = next(f for f in res.unauthorized_core_files if f["file_path"] == "specsynth/core.py")
    assert core_entry["milestone"] == "UNCLASSIFIED_DISCREPANCY"
    assert core_entry["issue"] == "UNAUTHORIZED"

    # Under strict mode, passed must be False
    res_strict = verify_frozen_baseline(repo_path=repo_root, allowlist=restricted_allowlist, strict=True)
    assert res_strict.passed is False


def test_negative_shallow_history_failure():
    """
    Negative test: An unresolvable baseline SHA (e.g. shallow clone)
    triggers a hard fail-closed response with actionable git remediation.
    """
    repo_root = Path(__file__).resolve().parents[1]
    fake_sha = "0000000000000000000000000000000000000000"

    res = verify_frozen_baseline(repo_path=repo_root, baseline_sha=fake_sha, strict=False)

    assert res.status == "SHALLOW_HISTORY_ERROR"
    assert res.passed is False
    assert "git fetch origin" in res.diagnostic_summary or "unshallow" in res.diagnostic_summary

    # Strict mode raises ShallowHistoryError
    with pytest.raises(ShallowHistoryError, match="not found in local git history"):
        verify_frozen_baseline(repo_path=repo_root, baseline_sha=fake_sha, strict=True)


def test_external_plugin_isolation():
    """Verify all external plugin files in examples/ are isolated from core."""
    repo_root = Path(__file__).resolve().parents[1]
    res = verify_frozen_baseline(repo_path=repo_root)

    # Ensure external adapter files are identified in external_plugin_files
    expected_plugin_files = [
        "examples/external_engine_plugin/fsps_external_adapter.py",
        "examples/external_engine_plugin/pyproject.toml",
        "examples/external_engine_plugin/run_genuine_external_workflow.py",
    ]
    for ep in expected_plugin_files:
        assert ep in res.external_plugin_files, f"Expected {ep} in external_plugin_files"


def test_report_json_serialization():
    """Verify verification report payload serializes cleanly to JSON."""
    repo_root = Path(__file__).resolve().parents[1]
    res = verify_frozen_baseline(repo_path=repo_root)

    report_dict = res.to_dict()
    json_str = json.dumps(report_dict, indent=2)
    reloaded = json.loads(json_str)

    assert reloaded["baseline_sha"] == P0_BASELINE_SHA
    assert reloaded["status"] == "CONFORMANT"
    assert isinstance(reloaded["modified_core_files"], list)
    assert isinstance(reloaded["external_plugin_files"], list)


def test_working_tree_uncommitted_core_change_detected(monkeypatch):
    """Uncommitted working-tree edits or untracked files under specsynth/ must be audited against the allowlist."""
    import specsynth.governance.baseline_verifier as bv

    orig_run = bv._run_git_cmd

    def fake_run_git(args, cwd):
        if args[:2] == ["status", "--porcelain"]:
            return (0, "?? specsynth/unapproved_dirty_module.py\n M specsynth/core.py\n", "")
        return orig_run(args, cwd)

    monkeypatch.setattr(bv, "_run_git_cmd", fake_run_git)
    repo_root = Path(__file__).resolve().parents[1]
    res = bv.verify_frozen_baseline(repo_path=repo_root, strict=True)
    assert res.status == "DRIFT_DETECTED"
    assert res.passed is False
    unauthorized_paths = [f["file_path"] for f in res.unauthorized_core_files]
    assert "specsynth/unapproved_dirty_module.py" in unauthorized_paths


def test_forward_baseline_constants_and_historical_separation():
    """Issue #42: Historical, evidence, and forward-development baseline SHAs are distinct and resolvable."""
    assert HISTORICAL_ACCEPTED_IMPLEMENTATION_SHA == "eee0f15e88ecc0f2842c8852878a27504535bb24"
    assert HISTORICAL_EVIDENCE_CHECKPOINT_SHA == "0e78bee74ca53bc08311577a30325baba2d88b35"
    assert FORWARD_BASELINE_SHA == "b329a274492ae32daa7d4a2d57daffc438d80631"
    assert len({P0_BASELINE_SHA, HISTORICAL_ACCEPTED_IMPLEMENTATION_SHA, HISTORICAL_EVIDENCE_CHECKPOINT_SHA, FORWARD_BASELINE_SHA}) == 4

    repo_root = Path(__file__).resolve().parents[1]
    for sha in (
        P0_BASELINE_SHA,
        HISTORICAL_ACCEPTED_IMPLEMENTATION_SHA,
        HISTORICAL_EVIDENCE_CHECKPOINT_SHA,
        FORWARD_BASELINE_SHA,
    ):
        assert resolve_commit_sha(repo_root, sha) == sha


def test_forward_mode_allows_legitimate_core_changes_while_historical_detects_drift(tmp_path):
    """Issue #42: Forward mode scopes to merge-base and accepts new core work; historical mode still audits vs frozen baseline."""
    import subprocess

    def git(*args: str) -> str:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(tmp_path),
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout.strip()

    git("init")
    git("config", "user.email", "ci@specsynth.org")
    git("config", "user.name", "Specsynth CI")

    (tmp_path / "specsynth").mkdir()
    (tmp_path / "specsynth" / "core.py").write_text("x = 1\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "historical p0")
    historical_sha = git("rev-parse", "HEAD")

    (tmp_path / "specsynth" / "accepted_forward.py").write_text("y = 2\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "accepted forward baseline")
    forward_sha = git("rev-parse", "HEAD")

    # New feature branch adds a new core module after forward_sha
    (tmp_path / "specsynth" / "new_feature.py").write_text("z = 3\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "feat: new core module")
    head_sha = git("rev-parse", "HEAD")

    fwd: ForwardVerificationResult = verify_forward_baseline(
        repo_path=tmp_path,
        base_ref=forward_sha,
        target_ref="HEAD",
        strict=True,
    )
    assert fwd.status == "FORWARD_VERIFIED"
    assert fwd.passed is True
    assert fwd.comparison_base_sha == forward_sha
    assert fwd.target_commit_sha == head_sha
    assert [f["file_path"] for f in fwd.changed_core_files] == ["specsynth/new_feature.py"]

    # Historical audit against historical_sha with strict=True still detects new_feature.py as unauthorized drift
    hist = verify_frozen_baseline(
        repo_path=tmp_path,
        baseline_sha=historical_sha,
        strict=True,
        allowlist={"specsynth/core.py": {"milestone": "P1", "issue": "#15", "feature": "Core"}},
    )
    assert hist.status == "DRIFT_DETECTED"
    assert hist.passed is False
    assert "specsynth/new_feature.py" in [f["file_path"] for f in hist.unauthorized_core_files]


def test_forward_mode_unresolvable_base_fails_closed():
    """Issue #42: Unresolvable forward base ref fails closed under strict and non-strict modes."""
    repo_root = Path(__file__).resolve().parents[1]
    fake_sha = "0" * 40

    res = verify_forward_baseline(repo_path=repo_root, base_ref=fake_sha, strict=False)
    assert res.status == "SHALLOW_HISTORY_ERROR"
    assert res.passed is False

    with pytest.raises(ShallowHistoryError, match="could not be resolved"):
        verify_forward_baseline(repo_path=repo_root, base_ref=fake_sha, strict=True)


def test_cli_forward_and_historical_modes(tmp_path):
    """Issue #42: CLI runner supports both --mode forward and --mode historical with strict JSON output."""
    import subprocess
    import sys

    repo_root = Path(__file__).resolve().parents[1]
    cli_path = repo_root / "scripts" / "verify_frozen_baseline.py"
    fwd_out = tmp_path / "forward_report.json"
    hist_out = tmp_path / "historical_report.json"

    subprocess.run(
        [sys.executable, str(cli_path), "--mode", "forward", "--strict", "--output", str(fwd_out)],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
        text=True,
    )
    fwd_data = json.loads(fwd_out.read_text(encoding="utf-8"))
    assert fwd_data["mode"] == "forward"
    assert fwd_data["status"] == "FORWARD_VERIFIED"
    assert fwd_data["passed"] is True
    assert fwd_data["base_is_ancestor"] is True
    assert fwd_data["configured_forward_baseline_sha"] == FORWARD_BASELINE_SHA
    assert fwd_data["historical_reference"]["p0_baseline_sha"] == P0_BASELINE_SHA

    subprocess.run(
        [sys.executable, str(cli_path), "--mode", "historical", "--strict", "--output", str(hist_out)],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
        text=True,
    )
    hist_data = json.loads(hist_out.read_text(encoding="utf-8"))
    assert hist_data["mode"] == "historical"
    assert hist_data["status"] == "CONFORMANT"
    assert hist_data["baseline_sha"] == P0_BASELINE_SHA


def test_forward_mode_diverged_baseline_fails_closed_when_ancestry_required(tmp_path):
    """Issue #42 review: Main-branch verification must fail closed if forward baseline is not an ancestor of target."""
    import subprocess
    import sys

    def git(*args: str) -> str:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(tmp_path),
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout.strip()

    git("init")
    git("config", "user.email", "ci@specsynth.org")
    git("config", "user.name", "Specsynth CI")

    (tmp_path / "specsynth").mkdir()
    (tmp_path / "specsynth" / "core.py").write_text("x = 1\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "common ancestor")
    common_sha = git("rev-parse", "HEAD")

    # Branch A: configured forward baseline
    git("checkout", "-b", "baseline-branch")
    (tmp_path / "specsynth" / "baseline_only.py").write_text("b = 1\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "forward baseline")
    forward_sha = git("rev-parse", "HEAD")

    # Branch B: diverged target branch sharing common_sha
    git("checkout", common_sha)
    git("checkout", "-b", "diverged-main")
    (tmp_path / "specsynth" / "main_only.py").write_text("m = 1\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "diverged main")
    diverged_sha = git("rev-parse", "HEAD")

    # PR-style merge-base mode (require_base_ancestor=False) still compares from common_sha
    pr_res = verify_forward_baseline(
        repo_path=tmp_path,
        base_ref=forward_sha,
        target_ref=diverged_sha,
        use_merge_base=True,
        require_base_ancestor=False,
        strict=True,
    )
    assert pr_res.status == "FORWARD_VERIFIED"
    assert pr_res.passed is True
    assert pr_res.base_is_ancestor is False
    assert pr_res.comparison_base_sha == common_sha

    # Main-branch ancestry check (require_base_ancestor=True) fails closed
    non_strict = verify_forward_baseline(
        repo_path=tmp_path,
        base_ref=forward_sha,
        target_ref=diverged_sha,
        use_merge_base=True,
        require_base_ancestor=True,
        strict=False,
    )
    assert non_strict.status == "ANCESTRY_ERROR"
    assert non_strict.passed is False
    assert non_strict.base_is_ancestor is False

    from specsynth.governance import BaselineVerificationError

    with pytest.raises(BaselineVerificationError, match="not an ancestor"):
        verify_forward_baseline(
            repo_path=tmp_path,
            base_ref=forward_sha,
            target_ref=diverged_sha,
            use_merge_base=True,
            require_base_ancestor=True,
            strict=True,
        )

    # CLI exits non-zero and writes failure JSON when --require-base-ancestor fails on diverged history
    repo_root = Path(__file__).resolve().parents[1]
    cli_path = repo_root / "scripts" / "verify_frozen_baseline.py"
    fail_out = tmp_path / "cli_ancestry_fail.json"
    fail_proc = subprocess.run(
        [
            sys.executable,
            str(cli_path),
            "--mode",
            "forward",
            "--repo",
            str(tmp_path),
            "--base",
            forward_sha,
            "--target",
            diverged_sha,
            "--require-base-ancestor",
            "--strict",
            "--output",
            str(fail_out),
        ],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    assert fail_proc.returncode != 0
    fail_data = json.loads(fail_out.read_text(encoding="utf-8"))
    assert fail_data["mode"] == "forward"
    assert fail_data["status"] == "ANCESTRY_ERROR"
    assert fail_data["passed"] is False

    # CLI exits zero when base is an ancestor of target
    ok_res = verify_forward_baseline(
        repo_path=tmp_path,
        base_ref=common_sha,
        target_ref=diverged_sha,
        use_merge_base=True,
        require_base_ancestor=True,
        strict=True,
    )
    assert ok_res.status == "FORWARD_VERIFIED"
    assert ok_res.passed is True
    assert ok_res.base_is_ancestor is True

    proc = subprocess.run(
        [
            sys.executable,
            str(cli_path),
            "--mode",
            "forward",
            "--base",
            FORWARD_BASELINE_SHA,
            "--target",
            "HEAD",
            "--require-base-ancestor",
            "--strict",
            "--output",
            str(tmp_path / "cli_ancestry.json"),
        ],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
