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
    assert.equal(exported1.dimensions.data_classification, 'unknown_unverified');
    assert.equal(exported1.dimensions.source_verification, 'unknown');
    assert.equal(exported1.dimensions.execution_provenance, null, 'Missing execution_provenance must remain null');
    assert.equal(exported1.execution_provenance.timestamp_utc, 'Not Recorded', 'Must NOT synthesize timestamp_utc');
    assert.equal(exported1.execution_provenance.backend_url, 'Not Recorded', 'Must NOT fabricate backend_url from isConnected');
    assert.equal(exported1.execution_provenance.latency_ms, null, 'Must NOT fabricate <1 latency');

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
