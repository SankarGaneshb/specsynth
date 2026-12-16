# Step-by-Step Guide: Live `python-fsps` Cross-Validation (`SPS-01`) via Docker or WSL2

Because `python-fsps` compiles Fortran FSPS (`cconroy20/fsps`) with `gfortran`, it is most reliably executed on Linux (Docker Desktop on Windows or WSL2 Ubuntu) rather than native Windows Python 3.13.

---

## Option A — Docker Desktop (Recommended)

1. **Ensure Docker Desktop is running** on Windows.
2. **Run the automated helper script** from the repository root:
   ```powershell
   .\scripts\run_fsps_validation.ps1
   ```
   This builds `scripts/docker/Dockerfile.fsps` (clones `cconroy20/fsps`, sets `SPS_HOME=/opt/fsps`, installs `fsps` + `specsynth` dependencies) and runs:
   ```bash
   pytest tests/test_cross_validation.py -v
   ```
3. **Verify zero skips:** Confirm `test_live_fsps_hook_if_installed` reports `PASSED` (not `SKIPPED`) and `max_rel_spectral_error_vs_fsps < 1e-3`.
4. **Optional full-harness JSON manifest:**
   ```powershell
   docker run --rm -v "${PWD}:/workspace" specsynth-fsps-validator python scripts/cross_validate_sps.py
   ```

---

## Option B — WSL2 (Ubuntu)

1. **Install build dependencies inside WSL2:**
   ```bash
   sudo apt-get update && sudo apt-get install -y gfortran gcc g++ git python3-venv
   git clone --depth 1 https://github.com/cconroy20/fsps.git ~/fsps
   export SPS_HOME=~/fsps
   echo 'export SPS_HOME=~/fsps' >> ~/.bashrc
   ```
2. **Create a Python venv in WSL2 and install `fsps` + `specsynth` requirements:**
   ```bash
   python3 -m venv ~/.venv-fsps
   source ~/.venv-fsps/bin/activate
   pip install -r requirements.txt
   FFLAGS="-fPIC" pip install fsps
   ```
3. **Run the cross-validation suite:**
   ```bash
   pytest tests/test_cross_validation.py -v
   python scripts/cross_validate_sps.py
   ```
   Or invoke from Windows PowerShell via `.\scripts\run_fsps_validation.ps1 -UseWSL` (once `~/.venv-fsps` is activated in your WSL shell profile).
