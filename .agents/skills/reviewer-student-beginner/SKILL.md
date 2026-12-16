---
name: reviewer-student-beginner
description: >-
  Domain-specific reviewer skill for Persona 1: Students & Astrophysics Beginners.
  Audits onboarding clarity, Standalone Browser Mode reliability, Guide modal
  accessibility, intuitive slider feedback (Redshift z, Dust Av), and truthful
  educational framing without misleading scientific claims.
---

# Domain Reviewer Skill — Persona 1: Students & Astrophysics Beginners

## Persona Mandate
Audit Specsynth & PerandamΨ from the perspective of a high-school/undergraduate student or newcomer with zero prior astrophysics or coding background running **Standalone Browser Mode**.

## Domain Audit Checklist
1. **Zero-Setup Standalone Entry:**
   - Verify `perandam-psi` launches and renders `2D Sky`, `3D Stage`, `Guide`, and `Galaxy Inspector` without requiring Python `:8000` or MCP servers.
   - Verify fallback/offline states fail cleanly with clear educational labels (no silent crashes or broken blank canvases).
2. **Guide Modal & Educational Clarity (`perandam-psi/src/components/GuideModal.tsx`, `Navbar.tsx`):**
   - Check Cosmic Scale (`Aa`) font selector, Section 1 (blue/gold/red galaxies) & Section 2 ($\log M_*$, $z$, $\psi(t)$, $A_V$) accuracy.
   - Verify analytical/mock datasets are clearly labeled (`ANALYTICAL PROXY` / `Illustrative synthetic scenario`) so students do not mistake mock galaxies for real JWST observations.
3. **Interactive Experiments (`GalaxyInspector.tsx`, `physics.ts`):**
   - **Time Machine ($z$ slider):** Increasing $z$ shifts rest-frame SED redward into NIRCam bands and dims flux monotonically via luminosity distance + Madau IGM.
   - **Smog Test ($A_V$ slider):** Increasing $A_V$ attenuates UV/blue flux more strongly than IR flux (`Charlot & Fall 2000`) without amplifying flux.
4. **3D Stage Comparator (`MilkyWayComparator3D.tsx`, `LightconeCanvas3D.tsx`):**
   - Verify WebGL/fallback rendering works reliably and units/scales are clearly explained.
5. **Performance, Bridge Resilience & Beginner MCP Access (`RP-10`):**
   - Verify browser LoAF/CLS budgets, clean fallback when Python `:8000` is offline, and clear beginner-accessible MCP/IDE entry points (`npm run mcp`, `mcp-ui`).

## Output Format
1. Rate all 10 common parameters (`RP-01`–`RP-10` from `docs/governance/perandam_review_rubric.md`) using `1–5` or `N/A`, with 1-line `file:line` evidence for each rating.
2. Report `P0` / `P1` / `P2` findings with `file:line`, observed evidence, and expected fix, plus a Persona Verdict (`PASS` / `CONCERNS` / `FAIL`).
