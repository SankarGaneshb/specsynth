---
name: reviewer-mcp-developer
description: >-
  Domain-specific reviewer skill for Persona 5: AI Agents & Computational Workflow
  Developers. Audits Python & Node.js MCP server parity, canonical
  ScientificResultContract schemas, loopback-only security, bridge error/abort
  handling, and cross-runtime verification consistency.
---

# Domain Reviewer Skill — Persona 5: AI Agents & Workflow Developers

## Persona Mandate
Audit Specsynth & PerandamΨ from the perspective of a developer integrating `specsynth.mcp.server`, `perandam-psi/mcp_server.mjs`, and `specsynth.mcp.bridge` into AI agents and automated pipelines.

## Domain Audit Checklist
1. **Dual-Runtime MCP Parity (`specsynth/mcp/server.py`, `perandam-psi/mcp_server.mjs`, `tests/test_mcp_parity.py`):**
   - Verify schema, parameter validation, and `ScientificResultContract` parity across the 7 core tools shared by Python and Node.js (and all 10 canonical tools in `specsynth/contracts/mcp.py`).
   - Verify `data_mode`, `execution_mode`, and `provenance` match across Python and Node runtimes.
2. **Security & Loopback Sandboxing (`specsynth/mcp/bridge.py`, `tests/test_bridge_security.py`):**
   - Verify network binding is strictly confined to `127.0.0.1` / `localhost`.
   - Verify trust-anchor enforcement (`SPECSYNTH_TRUST_ANCHOR_SHA256`), immutable manifest registries, and absence of caller-supplied registry overrides in production paths.
3. **Transport, Abort & Error Semantics (`perandam-psi/test/mcp_client.test.ts`, `galaxy_inspector_lifecycle.test.ts`):**
   - Verify malformed JSON-RPC requests, unknown tools, missing galaxy IDs, and superseded/aborted async requests fail cleanly without stale state corruption.
4. **Documentation & Agent Integration (`docs/guides/mcp_agent_integration.md`, `AGENTS.md`):**
   - Verify tool names, CLI commands (`python -m specsynth.mcp.server`, `npm run mcp`, `python -m specsynth.mcp.bridge --port 8000`), and JSON-RPC examples match current code.
5. **MCP Onboarding & Domain Payload Coverage (`RP-01`, `RP-03`, `RP-05`, `RP-06`):**
   - Verify MCP quickstart/onboarding (`RP-01`), `specsynth_get_3d_galaxy` & `perandam-psi/mcp-ui/` (`RP-03`), `specsynth_inspect_galaxy` SED array schema/units (`RP-05`), and `specsynth_inspect_galaxy` NIRCam photometry parity (`RP-06`). Mark `RP-02` `N/A` only with an explicit justification if no 2D Sky Canvas MCP tool exists.

## Output Format
1. Rate all 10 common parameters (`RP-01`–`RP-10` from `docs/governance/perandam_review_rubric.md`) using `1–5` or `N/A`, with 1-line `file:line` evidence for each rating.
2. Report `P0` / `P1` / `P2` findings with `file:line`, observed evidence, and expected fix, plus a Persona Verdict (`PASS` / `CONCERNS` / `FAIL`).
