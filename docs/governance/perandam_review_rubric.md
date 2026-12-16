# PerandamΨ Standardized 10-Parameter Review Rubric (`RP-01`–`RP-10`)

This rubric defines **10 common review parameters** covering all PerandamΨ UI, physics, QA, provenance, and MCP features. Every persona reviewer (`reviewer-student-beginner`, `reviewer-observational-astronomer`, `reviewer-simulation-sps`, `reviewer-catalog-qa`, `reviewer-mcp-developer`) rates PerandamΨ on these exact parameters alongside `P0/P1/P2` findings.

---

## 1. Rating Scale & Non-Averaging Rule

Aligned with [`SPECSYNTH_PROJECT_SCORECARD.md`](SPECSYNTH_PROJECT_SCORECARD.md) §7:
- **1 — Broken / Fail-Open:** Crashes, silent mock promotion, or scientifically false output.
- **2 — Major Gaps (`P1`):** Misleading labels, unit mismatches, or incomplete error handling.
- **3 — Functional with Concerns (`P2`):** Works end-to-end but has UX, wording, or edge-case polish gaps.
- **4 — Verified & Solid (`E3`):** Behaviorally tested, fail-closed, accurate, and clear for the persona.
- **5 — Reference-Grade (`E4`):** Independently validated against external references with zero open concerns.
- **`N/A`:** Permitted **only** when a parameter is genuinely outside the persona's surface with a documented strong reason (e.g., a purely visual 2D HTML5 Canvas renderer with no MCP tool equivalent). Never use `N/A` to skip a real touchpoint (for instance, Students & Beginners can still use MCP/IDE integrations and experience `RP-10` browser performance).

> [!IMPORTANT]
> **No Weighted Average:** A high rating on one parameter never compensates for a `1` or `2` on another. Any parameter rated `<= 2` by any persona blocks release sign-off until resolved or explicitly waived.

## 1.5 Cross-Persona Evaluation Lenses

| Persona | Secondary Touchpoints Covered |
|---|---|
| **P1: Student & Beginner** | `RP-10` via Standalone responsiveness (LoAF/CLS budgets), bridge fallback, and beginner MCP/IDE setup clarity. |
| **P2: Observational Astronomer** | `RP-10` via browser responsiveness and MCP hypothesis/inspection tools (`psi_query_hypotheses`, `psi_inspect_galaxy`). |
| **P4: Catalog QA & Pipeline** | `RP-03` (3D QC anomaly markers), `RP-05` (`measure_d4000_break`/`measure_uv_slope` in `sentry.py`), `RP-07` (`PRISTINE` Sentry gating on Discovery candidates). |
| **P5: AI Agents & Workflow Dev** | `RP-01` (MCP onboarding docs), `RP-03` (`specsynth_get_3d_galaxy` & `mcp-ui`), `RP-05` (`inspect_galaxy` SED schema), `RP-06` (`inspect_galaxy` photometry schema). `RP-02` (2D HTML5 Sky Canvas pan/zoom) is `N/A` unless a 2D sky MCP tool is added. |

---

## 2. Common Review Parameters (`RP-01`–`RP-10`)

| ID | Parameter | PerandamΨ Features & Components Covered | Scorecard Gate |
|---|---|---|---|
| **RP-01** | **Onboarding, Navigation & Standalone UX** | `Navbar.tsx`, `GuideModal.tsx`, `CosmicFontScaleSelector.tsx`, `ErrorBoundary.tsx`, Standalone Mode (`GOODS-S Deep Mock`, `TNG-100 Calibration`, `MyGalaxy` custom records), `Jump to Galaxy` | G4, G6 |
| **RP-02** | **2D Sky Canvas & Multi-Band Visualization** | `SkyCanvas.tsx` (pan/zoom, JWST RGB composite, Redshift $z$, sSFR bimodality, $\log M_*$ color fields, Discovery & QC Anomaly reticles) | G4 |
| **RP-03** | **3D Lightcone, Cosmic Time & Milky Way Stage** | `LightconeCanvas3D.tsx`, `CosmicTimeScrubber.tsx`, `MilkyWayComparator3D.tsx` (WebGL rendering, fallback handling, $z \in [0, 8.5]$ scrubbing, 3D particle morphology) | G2, G4 |
| **RP-04** | **Interactive Forward Modeling & Slider Physics** | `GalaxyInspector.tsx` ($z$ and $A_V$ sliders, `physics.ts`: `FlatLambdaCDM`, Charlot & Fall 2000, Madau 1995 IGM), Abort/race-condition safety, Live `:8000` vs Browser execution | G2, G4 |
| **RP-05** | **SED & Color-Color Diagnostics** | `SedPlot.tsx` (rest $L_\lambda$ vs obs $F_\lambda$, spectral break markers: Lyman limit, Ly$\alpha$, Balmer, $D_n4000$, H$\alpha$), `ColorColorPlot.tsx` ($z \in [0.2, 8.5]$ evolutionary tracks) | G2 |
| **RP-06** | **Photometry, AB Zero-Point & Detection Limits** | `PhotometryBar.tsx` (`F090W`–`F444W` $\mu\mathrm{Jy}$ & AB mag, 10 ks ETC noise errors, `SECURE`/`MARGINAL`/`UPPER_LIMIT`, `SYNTHETIC MOCK` badges, Python/JS parity) | G2, G4 |
| **RP-07** | **Discovery Mining & JWST Observing Feasibility** | `DiscoveryHypothesisCard.tsx` (Mahalanobis $D_M$, $\chi^2_6$, $p$-value, literature hypotheses), `ProposalGeneratorModal.tsx` (mode wavelength coverage, WATA/MSATA, ecliptic visibility, AGN limitations) | G2, G5 |
| **RP-08** | **Evolution Tracks & 3D Simulation Lineage** | `SimulationEvolutionCard.tsx` (`Evolution` tab, SubLink MPB trajectories, mass-budget residuals, snapshot lineage) | G1, G2 |
| **RP-09** | **Provenance Truth, Export & Catalog Sentry QA** | `ProvenanceModal.tsx`, `provenanceExport.ts` (`DataMode`/`ExecutionMode` non-promotion), `SentryAuditModal.tsx` (4-tier QA audit, fail-closed offline/error), `Code` tab Python snippets | G1, G3, G4 |
| **RP-10** | **MCP Interoperability, Security & Performance** | `perandam-psi/mcp_server.mjs`, `mcpClient.ts`, `specsynth/mcp/bridge.py`, `specsynth/mcp/server.py` (parity, loopback-only binding, trust-anchor pinning, E2E/LoAF budgets) | G1, G4 |
