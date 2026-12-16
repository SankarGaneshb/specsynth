"""
Generate a clean-environment reproducibility packet (REPRO-01) for Issue #51 / Gate G3.
Records exact commit SHA, runtime/package versions, immutable input SHA-256 digests,
bounded validation test outcomes (separating passed vs skipped), and baseline verification.
Outputs sanitized repo-relative JSON (no local filesystem paths or secrets).
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = REPO_ROOT / "docs" / "governance" / "repro_packet_latest.json"

IMMUTABLE_ASSETS = [
    "sample_models/3d/tng100_subhalo_real.hdf5",
    "sample_models/evolution/tng100_subhalo_424601_sublink_tree.json",
    "sample_models/fsps/fsps_genuine_chabrier_mist.spec",
    "specsynth/data/filters/filter_manifest.json",
    "docs/science/tng_disc_01_target_record.json",
]

VALIDATION_TESTS = [
    "tests/test_validation_external.py",
    "tests/test_simulation_3d.py",
    "tests/test_merger_tree_evolution.py",
    "tests/test_tng_disc_01_validation.py",
    "tests/test_external_engine_workflow.py",
    "tests/test_cross_validation.py",
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _pkg_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "not_installed"


def _run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    exe = shutil.which(cmd[0]) or cmd[0]
    return subprocess.run([exe, *cmd[1:]], cwd=REPO_ROOT, text=True, capture_output=True)


def _parse_pytest_summary(output: str) -> dict[str, int]:
    counts = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    for key in counts:
        m = re.search(rf"(\d+)\s+{key}", output)
        if m:
            counts[key] = int(m.group(1))
    return counts


def main() -> int:
    git_sha = _run_cmd(["git", "rev-parse", "HEAD"]).stdout.strip()
    git_branch = _run_cmd(["git", "branch", "--show-current"]).stdout.strip()
    node_ver = _run_cmd(["node", "--version"]).stdout.strip()

    asset_digests = {}
    for rel in IMMUTABLE_ASSETS:
        p = REPO_ROOT / rel
        asset_digests[rel] = _sha256_file(p) if p.is_file() else "MISSING"

    pytest_cmd = [sys.executable, "-m", "pytest", *VALIDATION_TESTS, "-q", "--tb=short"]
    pytest_res = _run_cmd(pytest_cmd)
    pytest_counts = _parse_pytest_summary(pytest_res.stdout + "\n" + pytest_res.stderr)

    js_res = _run_cmd(["npm", "--prefix", "perandam-psi", "test"])
    js_pass_m = re.search(r"#\s+pass\s+(\d+)", js_res.stdout)
    js_fail_m = re.search(r"#\s+fail\s+(\d+)", js_res.stdout)

    baseline_res = _run_cmd([
        sys.executable,
        "scripts/verify_frozen_baseline.py",
        "--mode",
        "forward",
        "--require-base-ancestor",
        "--strict",
    ])
    baseline_status = "FORWARD_VERIFIED" if baseline_res.returncode == 0 else "FAILED"

    packet = {
        "schema_version": "1.0.0",
        "repro_id": "REPRO-01",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git": {
            "commit_sha": git_sha,
            "branch": git_branch,
        },
        "environment": {
            "os": platform.system(),
            "python_version": platform.python_version(),
            "node_version": node_ver,
            "packages": {
                "numpy": _pkg_version("numpy"),
                "scipy": _pkg_version("scipy"),
                "astropy": _pkg_version("astropy"),
                "h5py": _pkg_version("h5py"),
                "zarr": _pkg_version("zarr"),
                "dask": _pkg_version("dask"),
                "pytest": _pkg_version("pytest"),
                "fsps": _pkg_version("fsps"),
            },
        },
        "immutable_input_sha256": asset_digests,
        "checks": {
            "bounded_python_validation": {
                "targets": VALIDATION_TESTS,
                "exit_code": pytest_res.returncode,
                "counts": pytest_counts,
            },
            "perandam_psi_js_tests": {
                "exit_code": js_res.returncode,
                "passed": int(js_pass_m.group(1)) if js_pass_m else 0,
                "failed": int(js_fail_m.group(1)) if js_fail_m else -1,
            },
            "forward_baseline_verifier": {
                "exit_code": baseline_res.returncode,
                "status": baseline_status,
            },
        },
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
    print(f"Reproducibility packet written to {OUTPUT_PATH.relative_to(REPO_ROOT)}")
    print(json.dumps(packet["checks"], indent=2))
    return 0 if (pytest_res.returncode == 0 and js_res.returncode == 0 and baseline_res.returncode == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
