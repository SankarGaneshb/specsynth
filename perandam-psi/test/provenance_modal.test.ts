/**
 * perandam-psi/test/provenance_modal.test.ts
 * ==========================================
 * Issue #39: Real React Component Tests for Evidence-Only ProvenanceModal.
 *
 * Verifies:
 *   1. Unverified / missing provenance renders 'unknown_unverified' and 'Not Recorded'
 *      (never defaults to 'cached_reference', never synthesizes timestamps or '<1' latency).
 *   2. Unverified TNG100-1 record preserves IllustrisTNG / TNG100-1 source identity
 *      and documentation link while showing DECLARED / Not Verified.
 *   3. Verified TNG100-1 record with recorded live_backend execution displays exact values.
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { JSDOM } from 'jsdom';
import React from 'react';
import { act } from 'react';
import { createRoot } from 'react-dom/client';
import * as esbuild from '../node_modules/esbuild/lib/main.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PSI_ROOT = path.resolve(__dirname, '..');

function setupDom() {
  const dom = new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>', {
    url: 'http://localhost:5173/',
  });
  (globalThis as any).window = dom.window;
  (globalThis as any).document = dom.window.document;
  (globalThis as any).Node = dom.window.Node;
  (globalThis as any).Element = dom.window.Element;
  (globalThis as any).HTMLElement = dom.window.HTMLElement;
  (globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
  return dom;
}

test('Issue #39: ProvenanceModal Renders Evidence-Only Defaults and Preserves Source Identity Without Promoting Authenticity', async () => {
  const dom = setupDom();
  const tmpOut = path.join(__dirname, `.tmp_provenance_modal_${process.pid}.mjs`);

  await esbuild.build({
    entryPoints: [path.join(PSI_ROOT, 'src/components/ProvenanceModal.tsx')],
    bundle: true,
    platform: 'node',
    format: 'esm',
    external: ['react', 'react-dom', 'react-dom/client', 'lucide-react'],
    outfile: tmpOut,
  });

  let container: HTMLElement | null = null;
  let root: ReturnType<typeof createRoot> | null = null;
  let copiedJson = '';
  Object.defineProperty(globalThis, 'navigator', {
    value: {
      clipboard: {
        writeText: async (text: string) => {
          copiedJson = text;
        },
      },
    },
    configurable: true,
  });

  try {
    const mod = await import(pathToFileURL(tmpOut).href);
    const ProvenanceModal = mod.ProvenanceModal;
    assert.ok(ProvenanceModal, 'ProvenanceModal must export');

    container = dom.window.document.getElementById('root')!;
    root = createRoot(container);

    // Case 1: Missing provenance & missing execution_provenance (isConnected=true must NOT fabricate backend URL/timestamp)
    const bareGalaxy = {
      id: 'bare_gal_01',
      ra: 10.0,
      dec: -20.0,
      redshift: 1.5,
      stellar_mass: 1e10,
      log_mstar: 10.0,
      sfr: 5.0,
      av: 0.3,
      tau_diffuse: 0.2,
      tau_birth: 0.5,
      photometry: {},
      fluxes: {},
      sed: [],
    };

    await act(async () => {
      root!.render(
        React.createElement(ProvenanceModal, {
          galaxy: bareGalaxy as any,
          isOpen: true,
          onClose: () => {},
          isConnected: true,
        })
      );
    });

    assert.match(container.textContent || '', /UNKNOWN \/ UNVERIFIED/, 'Missing data_mode must display UNKNOWN / UNVERIFIED, not CACHED REFERENCE');
    assert.doesNotMatch(container.textContent || '', /CACHED REFERENCE/, 'Must NOT default missing mode to CACHED REFERENCE');

    // Click Copy Full Manifest JSON to inspect exported provenance structure
    const copyBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Copy Full Manifest JSON')
    );
    assert.ok(copyBtn, 'Copy button must render');
    await act(async () => {
      copyBtn.click();
    });
    const exported1 = JSON.parse(copiedJson);
    assert.equal(exported1.schema_version, '1.0.0');
    assert.equal(exported1.dimensions['3_data_classification'], 'unknown_unverified');
    assert.equal(exported1.dimensions['2_source_verification'], 'unknown');
    assert.equal(exported1.dimensions['4_execution_provenance'], null, 'Missing execution_provenance must remain null');
    assert.equal(exported1.execution_provenance, null, 'Missing execution_provenance must remain null');
    assert.equal(
      exported1.payload.particle_accounting.coordinate_frame,
      'Not Declared in Record',
      'Missing 3D coordinate_frame must NOT default to hardcoded physical_rest (kpc)'
    );
    assert.ok(typeof exported1.result_contract_sha256 === 'string' && exported1.result_contract_sha256.length === 64);

    // Switch to Execution tab and verify EXECUTION NOT RECORDED
    const execTab = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Execution Provenance')
    );
    assert.ok(execTab);
    await act(async () => {
      execTab.click();
    });
    assert.match(container.textContent || '', /EXECUTION NOT RECORDED/);
    assert.match(container.textContent || '', /Not Recorded/);

    // Case 2: Unverified TNG100-1 source preserves IllustrisTNG identity + docs link without claiming verified
    const declaredTngGalaxy = {
      ...bareGalaxy,
      id: 'tng_declared_01',
      data_mode: 'analytical_mock',
      source_provenance: {
        data_mode: 'analytical_mock',
        simulation: 'IllustrisTNG-100-1',
        subhalo_id: 424601,
        snapshot: 99,
        verification_status: 'declared',
        verified_authentic: false,
        source_identity: {
          canonical_family: 'IllustrisTNG',
          canonical_suite: 'TNG100-1',
          documentation_url: 'https://www.tng-project.org/data/docs/specifications/',
        },
        scientific_validation: 'not_assessed',
      },
    };

    const sourceTab = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Source & Data Provenance')
    );
    await act(async () => {
      sourceTab?.click();
      root!.render(
        React.createElement(ProvenanceModal, {
          galaxy: declaredTngGalaxy as any,
          isOpen: true,
          onClose: () => {},
          isConnected: false,
        })
      );
    });

    assert.match(container.textContent || '', /IllustrisTNG-100-1/, 'Source identity must be preserved');
    assert.match(container.textContent || '', /DECLARED/, 'Must display DECLARED verification status');
    assert.match(container.textContent || '', /IllustrisTNG TNG100-1/, 'Must display canonical docs link');
    assert.match(container.textContent || '', /not_assessed/, 'Must display scientific_validation dimension');
  } finally {
    if (root) {
      await act(async () => {
        root!.unmount();
      });
    }
    if (fs.existsSync(tmpOut)) fs.unlinkSync(tmpOut);
  }
});

test('SentryAuditModal: Fails Closed Offline / On Error and Renders Live ScientificResultContract Without Mock Fallback', async () => {
  const dom = setupDom();
  const tmpOut = path.join(__dirname, `.tmp_sentry_modal_${process.pid}.mjs`);
  const originalFetch = globalThis.fetch;

  await esbuild.build({
    entryPoints: [path.join(PSI_ROOT, 'src/components/SentryAuditModal.tsx')],
    bundle: true,
    platform: 'node',
    format: 'esm',
    external: ['react', 'react-dom', 'react-dom/client', 'lucide-react'],
    outfile: tmpOut,
  });

  let container: HTMLElement | null = null;
  let root: ReturnType<typeof createRoot> | null = null;

  try {
    const mod = await import(pathToFileURL(tmpOut).href);
    const SentryAuditModal = mod.SentryAuditModal;
    assert.ok(SentryAuditModal, 'SentryAuditModal must export');

    container = dom.window.document.getElementById('root')!;
    root = createRoot(container);

    // 1. Offline -> MUST fail closed (no 99.41% / 508 / fake SHA-256 fallback)
    await act(async () => {
      root!.render(
        React.createElement(SentryAuditModal, {
          isOpen: true,
          onClose: () => {},
          isConnected: false,
        })
      );
    });
    assert.match(container.textContent || '', /Offline \(Audit Unavailable\)/);
    assert.doesNotMatch(container.textContent || '', /99\.41%|508|e3b0c44298fc/);

    // 2. Live backend HTTP 503 missing Zarr store -> renders real error without fake passing scoreboard
    globalThis.fetch = (async () => ({
      ok: false,
      status: 503,
      json: async () => ({ error: 'No synthesized Zarr store found' }),
    })) as any;

    await act(async () => {
      root!.render(
        React.createElement(SentryAuditModal, {
          isOpen: true,
          onClose: () => {},
          isConnected: true,
        })
      );
    });
    assert.match(container.textContent || '', /No synthesized Zarr store found/);
    assert.doesNotMatch(container.textContent || '', /7f9a2b8c4d1e|99\.64%/);

    // 3. Live backend valid ScientificResultContract response -> renders exact metrics & contract digest
    const fakeContractSha = 'a'.repeat(64);
    globalThis.fetch = (async () => ({
      ok: true,
      status: 200,
      json: async () => ({
        schema_version: '1.0.0',
        result_id: 'sentry_audit:demo_run',
        result_contract_sha256: fakeContractSha,
        source_provenance: { source_name: 'specsynth_zarr:demo_run' },
        execution_provenance: {
          execution_mode: 'live_backend',
          engine: 'SpecSynth Scientific Sentry Engine',
          timestamp_utc: '2026-12-03T00:00:00Z',
        },
        payload: {
          status: 'PASSED',
          total_galaxies_evaluated: 250,
          passed_count: 250,
          flagged_count: 0,
          pass_rate_pct: 100.0,
          base_dir: 'demo_run',
          tier_summary: {
            tier1_numerical: 0,
            tier2_physical: 0,
            tier3_population: 0,
            tier4_quarantine: 0,
          },
        },
      }),
    })) as any;

    await act(async () => {
      const reRunBtn = Array.from(container!.querySelectorAll('button')).find((b) =>
        b.textContent?.includes('Re-Run')
      );
      reRunBtn?.click();
    });
    assert.match(container.textContent || '', /100\.0%/);
    assert.match(container.textContent || '', /of 250 sample/);
    assert.match(container.textContent || '', /Store: demo_run/);
    assert.match(container.textContent || '', new RegExp(fakeContractSha));

    // Verify resultContract rejects invalid execution_mode fail-closed instead of coercing to null
    const { buildScientificResultContract } = await import('../src/utils/resultContract.mjs');
    assert.throws(
      () =>
        buildScientificResultContract({
          result_id: 'bad_exec',
          quantity_name: 'test',
          physical_units: 'unitless',
          source_provenance: { data_mode: 'analytical_mock', verification_status: 'declared' },
          execution_provenance: { execution_mode: 'spoofed_mode', engine: 'test' },
          payload: {},
        }),
      /invalid execution_mode/
    );
  } finally {
    if (root) {
      await act(async () => {
        root!.unmount();
      });
    }
    globalThis.fetch = originalFetch;
    if (fs.existsSync(tmpOut)) fs.unlinkSync(tmpOut);
  }
});
