# PerandamΨ User Personas & Step-by-Step Workflows

**Perandam Space Intelligence Ψ (`PerandamΨ`)** serves five core user personas—from first-time astronomy students to AI-assisted research workflows. This guide identifies each ideal user and provides a step-by-step playbook for using the right parts of the tool.

---

## Quick Comparison Matrix

| Persona | Primary Goal | Recommended Mode | Key Views & Tools |
| :--- | :--- | :--- | :--- |
| **1. Students & Beginners** | Learn galaxy colors, redshift, dust, and SEDs intuitively | Standalone Browser Mode | `Guide`, `2D Sky`, `3D Stage`, `Galaxy Inspector` sliders |
| **2. Observational Astronomers** | Evaluate JWST NIRCam detectability, outliers, and observing feasibility | Standalone or Live Engine | `Discovery` mode, `Photometry` tab, `Proposal Generator` |
| **3. Simulation & SPS Researchers** | Inspect 3D galaxy evolution, verify provenance, and reproduce runs | Live Engine Mode (`:8000`) | `3D Lightcone`, `Cosmic Time Scrubber`, `Evolution` & `Code` tabs, `Provenance` |
| **4. Catalog QA & Pipeline Engineers** | Audit physical invariants and quarantine numerical anomalies | Live Engine Mode (`:8000`) + CLI | `Catalog Sentry` audit modal, `QC Anomaly` filter, `specsynth sentry` |
| **5. AI Agents & Workflow Developers** | Automate galaxy inspection, 3D queries, and QA over MCP | MCP Server (Python / Node) | `specsynth.mcp.server`, `perandam-psi/mcp_server.mjs` |

---

## 1. Students & Astrophysics Beginners

**Who they are:** High school/undergraduate students, educators, or curious newcomers with zero prior astrophysics or coding background.

### Step-by-Step Workflow
1. **Launch in Standalone Mode** (no Python setup needed):
   ```powershell
   cd perandam-psi
   npm install
   npm run dev
   ```
   Open the local URL shown in your terminal (usually `http://localhost:5173`).
2. **Open the Built-in Guide:** Click **`Guide`** in the top navigation bar.
   - Use the **Cosmic Scale (`Aa`)** icon selector in the top-right of the Guide modal (Star / Spiral Galaxy / JWST Hex) to set a comfortable reading size.
   - Read Section 1 (why blue, gold, and red galaxies look different) and Section 2 (the 4 key numbers: $\log M_*$, $z$, $\psi(t)$, $A_V$).
3. **Explore the Deep Field:**
   - Start in **`2D Sky`** and pan/scroll to zoom around the field.
   - Switch **Color Field** in the top bar between `JWST RGB Composite`, `Redshift (z)`, `Specific SFR (Bimodality)`, and `Stellar Mass (log M*)`.
4. **Run the Two Guided Slider Experiments:**
   - Click any bright dot to open the **Galaxy Inspector** drawer on the right.
   - **Time Machine Experiment:** Drag the **Redshift ($z$)** slider toward `7.0` and watch the spectrum shift into the infrared relative to the JWST filter bands.
   - **Smog Test Experiment:** Drag the **Dust ($A_V$)** slider up to `2.5` and watch the UV/blue side of the SED curve drop while the infrared side stays protected.
5. **Compare Against Our Milky Way:**
   - Click **`3D Stage`** in the top bar (or launch it from inside the Galaxy Inspector) to compare the selected galaxy in 3D side-by-side with a Milky Way benchmark.

---

## 2. Observational Astronomers & JWST Proposal Planners

**Who they are:** Extragalactic observers planning JWST/HST/Roman/Euclid proposals, checking signal-to-noise ($S/N$), or hunting high-redshift / dusty galaxy candidates.

### Step-by-Step Workflow
1. **Select a Reference Survey Dataset:**
   - In the top bar **Dataset** selector, toggle between **`GOODS-S Deep Mock (508)`** and **`TNG-100 Calibration (100)`**.
2. **Activate Frontier Discovery Mining:**
   - Click the **`Discovery`** button in the top bar to highlight statistical outliers in 6D NIRCam feature space.
   - Use **`Jump to Galaxy`** → **`Frontier Discoveries & Extrema`** to jump straight to high-$\sigma$ candidates.
3. **Inspect Synthetic JWST NIRCam Photometry:**
   - Open the **`Photometry` (`phot`)** tab in the Galaxy Inspector to review flux densities ($\mu\mathrm{Jy}$), AB magnitudes with 10 ks ETC noise errors ($\pm \sigma_m$), and detection flags (`Secure >= 5σ`, `Marginal 3–5σ`, `Upper Limit < 3σ`) across `F090W`–`F444W`.
4. **Check Color-Redshift Diagnostics:**
   - Switch to the **`Color-Color` (`color-color`)** tab and adjust $z$ or $A_V$ to watch the live target reticle move along evolutionary tracks ($z \in [0.2, 8.5]$).
   - Open the **`Discovery` (`discovery`)** tab on outlier galaxies to view Mahalanobis distance ($D_M$), $\chi^2_6$, $p$-value, and literature context.
5. **Generate an Observing Feasibility Sheet:**
   - Open the **JWST Observing Feasibility Planning Sheet** from the Galaxy Inspector to review target RA/Dec ($\alpha, \delta$), ecliptic coordinates ($\lambda, \beta$), GOODS-S annual visibility windows, and NIRSpec WATA acquisition star constraints.

---

## 3. Simulation & SPS Researchers (Independent Astrophysicists)

**Who they are:** Theorists and computational astrophysicists evaluating cosmological simulations (e.g., IllustrisTNG) or custom SSP/SFH models who need deterministic physics, cosmic-time evolution, and reproducible provenance.

### Step-by-Step Workflow
1. **Start Live Engine Mode** (connects the UI to the Python BLAS/GEMM backend):
   ```powershell
   # Terminal 1 (repo root)
   python -m specsynth.mcp.bridge --port 8000

   # Terminal 2 (perandam-psi)
   cd perandam-psi
   npm run dev
   ```
   Verify the top-right badge turns green and reads **`⚡ SpecSynth Engine`** (or visit `http://localhost:8000` directly for the compiled build).
2. **Explore 3D Cosmic Time & Progenitor Trajectories:**
   - Switch to **`3D Lightcone`** in the top bar.
   - Drag the **Cosmic Time Scrubber** across $z \in [0.0, 8.5]$ to inspect galaxy distribution and evolution across cosmic epochs.
3. **Inspect Simulation Evolution & Physical Invariants:**
   - Select a galaxy and open the **`Evolution` (`evolution`)** tab in the Galaxy Inspector to examine progenitor history across snapshots.
   - Toggle between rest-frame luminosity ($L_\lambda$) and observed-frame flux density ($F_\lambda$) on the **`SED` (`sed`)** tab, checking spectral break markers (Lyman Limit $912\,\text{\AA}$, Ly$\alpha$ $1216\,\text{\AA}$, Balmer Break $3646\,\text{\AA}$, $D_n4000$, H$\alpha$ $6563\,\text{\AA}$).
4. **Verify Scientific Provenance:**
   - Click the provenance badge inside the Galaxy Inspector to open the **Provenance Modal**, confirming whether the record is `SIMULATION-DERIVED` or `CACHED REFERENCE` / `ANALYTICAL MOCK`, along with execution metadata and exportable provenance manifests.
5. **Reproduce in Python:**
   - Open the **`Code` (`code`)** tab in the Galaxy Inspector to copy the exact reproducible `specsynth` snippet for local scripts or notebooks.

---

## 4. Catalog QA & Pipeline Engineers

**Who they are:** Engineers and survey scientists responsible for validating large synthetic catalogs against numerical and astrophysical invariants before downstream science or publication.

### Step-by-Step Workflow
1. **Monitor Catalog Health in the Top Bar:**
   - Check the **`Catalog Sentry: <pristine>/<total>`** pill in the top bar for an instant count of `PRISTINE` objects vs. quarantined `ANOMALY` records.
2. **Run a Live 4-Tier Scientific Sentry Audit:**
   - Ensure the Python bridge (`python -m specsynth.mcp.bridge --port 8000`) is running with an active Zarr store.
   - Click **`Catalog Sentry`** to open the **Scientific Sentry 4-Tier QA Audit** modal and inspect numerical/astrophysical validation results (non-negative fluxes, stellar population age limits, population variance, and NaN/Inf quarantine).
3. **Triage Quarantined Anomalies Visually:**
   - Open **`Jump to Galaxy`** → **`QC Failed Anomalies`** in the navbar to inspect flagged objects (highlighted with a red `QC Anomaly` badge in the Inspector and rose reticle on the sky canvas).
4. **Remediate via CLI:**
   - Run `specsynth sentry` or `specsynth clean-catalog` from the CLI to quarantine or purge failing records from the catalog.

---

## 5. AI Agents & Computational Workflow Developers

**Who they are:** Developers and researchers integrating PerandamΨ and `specsynth` into IDEs (Cursor, Claude Code, Antigravity) or automated pipelines via the **Model Context Protocol (MCP)**.

### Step-by-Step Workflow
1. **Choose the Runtime Server:**
   - **Python MCP Server** (high-performance GEMM & Zarr backend):
     ```powershell
     python -m specsynth.mcp.server
     ```
   - **Node.js MCP Server** (PerandamΨ stage & catalog server):
     ```powershell
     cd perandam-psi
     npm run mcp
     ```
2. **Connect Your MCP Client:**
   - Register either server in your IDE or MCP client configuration (see [MCP Agent Integration](mcp_agent_integration.md)).
3. **Invoke Canonical Tools Programmatically:**
   - `specsynth_inspect_galaxy` — retrieve physical parameters, SFH fractions, photometry, and SED.
   - `specsynth_get_3d_galaxy` — fetch 3D particle distributions and morphology.
   - `specsynth_get_evolution_track` — query progenitor tracks across redshift.
   - `specsynth_query_hypotheses` — mine high-$\sigma$ discovery profiles.
   - `specsynth_run_sentry_audit` / `specsynth_remediate_catalog` — execute 4-tier QA audits and remediation.
   - `specsynth_check_bridge_status` — verify live frontend-to-backend bridge connectivity.
