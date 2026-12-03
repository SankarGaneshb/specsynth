/**
 * perandam-psi/test/galaxy_inspector_lifecycle.test.ts
 * ====================================================
 * WP5: Real React Component Lifecycle & Controlled Async Tests for GalaxyInspector.
 *
 * Compiles the real GalaxyInspector.tsx component via esbuild, mounts it into JSDOM,
 * and exercises controlled asynchronous fetch responses including:
 *   1. Rapid input changes (sliderZ sweeps) and aborted requests
 *   2. Out-of-order / superseded responses (ensuring isRecalculating & state stay accurate)
 *   3. HTTP 500 backend failure -> clean client_browser fallback
 *   4. Malformed backend JSON payload -> clean client_browser fallback
 *   5. Network fetch rejection -> clean client_browser fallback
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { JSDOM } from 'jsdom';
import React from 'react';
import { act } from 'react';
import { createRoot } from 'react-dom/client';
import * as esbuild from '../node_modules/esbuild/lib/main.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PSI_ROOT = path.resolve(__dirname, '..');

function setupDomEnvironment() {
  const dom = new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>', {
    url: 'http://localhost:5173/',
  });
  (globalThis as any).window = dom.window;
  (globalThis as any).document = dom.window.document;
  (globalThis as any).Node = dom.window.Node;
  (globalThis as any).Element = dom.window.Element;
  (globalThis as any).HTMLElement = dom.window.HTMLElement;
  (globalThis as any).HTMLInputElement = dom.window.HTMLInputElement;
  (globalThis as any).Event = dom.window.Event;
  (globalThis as any).InputEvent = dom.window.InputEvent;
  (globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
  if (dom.window.HTMLCanvasElement) {
    dom.window.HTMLCanvasElement.prototype.getContext = (() => ({
      clearRect: () => {},
      fillRect: () => {},
      beginPath: () => {},
      moveTo: () => {},
      lineTo: () => {},
      stroke: () => {},
      fill: () => {},
      arc: () => {},
      fillText: () => {},
      measureText: () => ({ width: 10 }),
      save: () => {},
      restore: () => {},
      scale: () => {},
      translate: () => {},
      createLinearGradient: () => ({ addColorStop: () => {} }),
    })) as any;
  }
  return dom;
}

function setReactRangeValue(input: HTMLInputElement, value: number) {
  const nativeSetter = Object.getOwnPropertyDescriptor((globalThis as any).HTMLInputElement.prototype, 'value')?.set;
  nativeSetter?.call(input, String(value));
  input.dispatchEvent(new (globalThis as any).Event('input', { bubbles: true }));
  input.dispatchEvent(new (globalThis as any).Event('change', { bubbles: true }));
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

test('WP5: Real GalaxyInspector Component Handles Rapid Changes, Aborts, Out-of-Order Responses, and Failures', async () => {
  const dom = setupDomEnvironment();
  const tmpOut = path.join(__dirname, `.tmp_galaxy_inspector_${process.pid}.mjs`);

  await esbuild.build({
    entryPoints: [path.join(PSI_ROOT, 'src/components/GalaxyInspector.tsx')],
    bundle: true,
    platform: 'node',
    format: 'esm',
    external: ['react', 'react-dom', 'react-dom/client', 'lucide-react', 'three'],
    outfile: tmpOut,
  });

  const originalFetch = globalThis.fetch;
  let container: HTMLElement | null = null;
  let root: ReturnType<typeof createRoot> | null = null;

  try {
    const mod = await import(pathToFileURL(tmpOut).href);
    const GalaxyInspector = mod.GalaxyInspector;
    assert.ok(GalaxyInspector, 'GalaxyInspector component must export cleanly');

    interface PendingFetch {
      url: string;
      signal?: AbortSignal;
      aborted: boolean;
      resolve: (val: any) => void;
      reject: (err: any) => void;
    }
    const fetchCalls: PendingFetch[] = [];

    globalThis.fetch = ((url: string, init?: RequestInit) => {
      return new Promise((resolve, reject) => {
        const entry: PendingFetch = {
          url: String(url),
          signal: init?.signal,
          aborted: Boolean(init?.signal?.aborted),
          resolve,
          reject,
        };
        init?.signal?.addEventListener('abort', () => {
          entry.aborted = true;
        });
        fetchCalls.push(entry);
      });
    }) as any;

    const mockGalaxy = {
      id: 'tng_424601',
      subhalo_id: '424601',
      manifest_hash: '8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31',
      ra: 53.1225,
      dec: -27.8051,
      redshift: 1.0,
      av: 0.2,
      tau_diffuse: 0.2,
      tau_birth: 0.5,
      stellar_mass: 3e9,
      log_mstar: 9.48,
      sfr: 0.18,
      metallicity: 0.02,
      data_mode: 'simulation_derived',
      source_provenance: {
        data_mode: 'simulation_derived',
        simulation: 'IllustrisTNG-100-1',
        subhalo_id: 424601,
        verification_status: 'verified',
        verified_authentic: true,
      },
      photometry: { jwst_f090w: 24.8, jwst_f150w: 24.9, jwst_f200w: 25.1, jwst_f277w: 25.5, jwst_f356w: 26.0, jwst_f444w: 26.4 },
      fluxes: { jwst_f090w: 1e-30, jwst_f150w: 1e-30, jwst_f200w: 1e-30, jwst_f277w: 1e-30, jwst_f356w: 1e-30, jwst_f444w: 1e-30 },
      sed: [{ wave: 1000, flux: 1e-30 }, { wave: 5000, flux: 2e-30 }, { wave: 20000, flux: 1.5e-30 }],
    };

    const mockFilters = [
      { name: 'jwst_f090w', pivot_wavelength: 9020, wave: [8000, 9020, 10000], transmission: [0.1, 0.5, 0.1] },
      { name: 'jwst_f150w', pivot_wavelength: 15010, wave: [13500, 15010, 16500], transmission: [0.1, 0.5, 0.1] },
      { name: 'jwst_f200w', pivot_wavelength: 19890, wave: [18000, 19890, 22000], transmission: [0.1, 0.5, 0.1] },
      { name: 'jwst_f277w', pivot_wavelength: 27620, wave: [25000, 27620, 30000], transmission: [0.1, 0.5, 0.1] },
      { name: 'jwst_f356w', pivot_wavelength: 35680, wave: [32000, 35680, 39000], transmission: [0.1, 0.5, 0.1] },
      { name: 'jwst_f444w', pivot_wavelength: 44040, wave: [40000, 44040, 48000], transmission: [0.1, 0.5, 0.1] },
    ];

    container = dom.window.document.getElementById('root')!;
    root = createRoot(container);

    const renderWithZ = async (extZ: number | null) => {
      await act(async () => {
        root!.render(
          React.createElement(GalaxyInspector, {
            galaxy: mockGalaxy as any,
            allGalaxies: [mockGalaxy as any],
            filters: mockFilters as any,
            onClose: () => {},
            isConnected: true,
            externalZ: extZ,
          })
        );
      });
    };

    await renderWithZ(null);

    // Initially at baseline -> precomputed_cached
    assert.match(container.textContent || '', /precomputed_cached/);

    // 1. Rapid sweep: z = 2.0 -> wait past debounce -> z = 3.5 (aborts z=2.0)
    await renderWithZ(2.0);
    await act(async () => {
      await sleep(230);
    });
    assert.equal(fetchCalls.length, 1, 'First debounced fetch (z=2.0) must dispatch');
    assert.match(fetchCalls[0].url, /z=2/);
    assert.match(container.textContent || '', /SpecSynth Contraction\.\.\./, 'Recalculating indicator must show');

    // Move redshift again to z = 3.5 while req 1 is still in-flight
    await renderWithZ(3.5);
    assert.equal(fetchCalls[0].aborted, true, 'Cleanup must abort superseded request #1');

    // Out-of-order late arrival of request #1 (even if resolved instead of AbortError)
    await act(async () => {
      fetchCalls[0].resolve({
        ok: true,
        json: async () => ({
          payload: {
            fluxes_cgs: { jwst_f200w: 999 },
            photometry: { jwst_f200w: 19.0 },
          },
          execution_provenance: { execution_mode: 'live_backend', engine: 'StaleExecutor' },
        }),
      });
      await sleep(230);
    });

    // Request #2 (z=3.5) should now be in-flight, and stale Req #1 must NOT have set live_backend
    assert.equal(fetchCalls.length, 2, 'Second debounced fetch (z=3.5) must dispatch');
    assert.match(fetchCalls[1].url, /z=3\.5/);
    assert.doesNotMatch(container.textContent || '', /live_backend \(:8000\)/, 'Stale z=2.0 response must be discarded');
    assert.match(container.textContent || '', /SpecSynth Contraction\.\.\./, 'isRecalculating must remain active while Req #2 is in-flight');

    // Resolve Request #2 (z=3.5)
    await act(async () => {
      fetchCalls[1].resolve({
        ok: true,
        json: async () => ({
          payload: {
            fluxes_cgs: { jwst_f090w: 2e-30, jwst_f150w: 2e-30, jwst_f200w: 2e-30, jwst_f277w: 2e-30, jwst_f356w: 2e-30, jwst_f444w: 2e-30 },
            photometry: { jwst_f090w: 22.1, jwst_f150w: 22.2, jwst_f200w: 22.3, jwst_f277w: 22.4, jwst_f356w: 22.5, jwst_f444w: 22.6 },
          },
          execution_provenance: { execution_mode: 'live_backend', engine: 'SpecSynth Python Engine (BLAS/GEMM)' },
          methods_config: { is_dynamic_override: true },
        }),
      });
      await sleep(30);
    });
    assert.match(container.textContent || '', /live_backend \(:8000\)/, 'Matching active z=3.5 response must activate live_backend');
    assert.doesNotMatch(container.textContent || '', /SpecSynth Contraction\.\.\./, 'isRecalculating must clear once active request finishes');

    // 2. HTTP 500 error -> clean client_browser fallback
    await renderWithZ(4.0);
    await act(async () => {
      await sleep(230);
    });
    assert.equal(fetchCalls.length, 3);
    await act(async () => {
      fetchCalls[2].resolve({ ok: false, status: 500 });
      await sleep(30);
    });
    assert.match(container.textContent || '', /client_browser \(JS\)/, 'HTTP 500 must fall back to client_browser');

    // 3. Malformed payload (missing fluxes/photometry) -> clean client_browser fallback
    await renderWithZ(4.5);
    await act(async () => {
      await sleep(230);
    });
    assert.equal(fetchCalls.length, 4);
    await act(async () => {
      fetchCalls[3].resolve({ ok: true, json: async () => ({ status: 'ok' }) });
      await sleep(30);
    });
    assert.match(container.textContent || '', /client_browser \(JS\)/, 'Malformed payload must fall back to client_browser');

    // 4. Network rejection -> clean client_browser fallback
    await renderWithZ(5.0);
    await act(async () => {
      await sleep(230);
    });
    assert.equal(fetchCalls.length, 5);
    await act(async () => {
      fetchCalls[4].reject(new Error('ECONNREFUSED'));
      await sleep(30);
    });
    assert.match(container.textContent || '', /client_browser \(JS\)/, 'Network failure must fall back to client_browser');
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
