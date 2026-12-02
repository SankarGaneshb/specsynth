/**
 * Unit tests for PerandamΨ E2E Release Gate evaluator (#41).
 * Proves that a deliberately broken mandatory functional check or performance
 * threshold fails the release gate rather than passing silently.
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { evaluateE2EGates, DEFAULT_PERF_BUDGETS } from './e2e_gates.mjs';

function makePassingInput() {
  return {
    brandCheck: { hasLogo: true, hasMark: true, engineStatus: 'Connected' },
    canvasCheck: { ok: true, width: 1600, height: 944 },
    datasetCheck: { currentDataset: 'goods_s_mock', nGalaxies: 509 },
    selectGalaxyRes: { ok: true, galaxyId: 'goods_s_0' },
    inspectorCheck: {
      isOpen: true,
      hasPhotometry: true,
      hasSed: true,
      hasColor: true,
      hasSnr: true,
      hasProvenanceBadge: true,
    },
    modalOpen: true,
    modalCheck: { isOpen: true, hasCoords: true, hasWata: true },
    switchDatasetRes: true,
    switchedCount: 101,
    perfMetrics: {
      ttfb: 4,
      domInteractive: 90,
      domComplete: 260,
      fcp: 540,
      lcp: 1800,
      cls: 0.04,
      totalLoaf: 4,
      maxLoafDuration: 189,
      maxBlocking: 18,
      avgLoafDuration: 117,
    },
  };
}

test('E2E Release Gate (#41): Passes when all Tier 1 functional & Tier 2 performance gates pass', () => {
  const res = evaluateE2EGates(makePassingInput(), DEFAULT_PERF_BUDGETS);
  assert.equal(res.passed, true);
  assert.equal(res.functionalPassed, true);
  assert.equal(res.performancePassed, true);
  assert.deepEqual(res.functionalFailures, []);
  assert.deepEqual(res.performanceFailures, []);
});

test('E2E Release Gate (#41): Fails closed when Engine Heartbeat is Unknown or Standalone', () => {
  const input = makePassingInput();
  input.brandCheck.engineStatus = 'Unknown';
  const res = evaluateE2EGates(input);
  assert.equal(res.passed, false);
  assert.equal(res.functionalPassed, false);
  assert.ok(res.functionalFailures.some((m) => m.includes('Engine Heartbeat')));
});

test('E2E Release Gate (#41): Fails closed when Provenance Badge or SED Plot is missing', () => {
  const input = makePassingInput();
  input.inspectorCheck.hasProvenanceBadge = false;
  input.inspectorCheck.hasSed = false;
  const res = evaluateE2EGates(input);
  assert.equal(res.passed, false);
  assert.equal(res.functionalPassed, false);
  assert.equal(res.functionalFailures.length, 2);
});

test('E2E Release Gate (#41): Fails closed when LCP, LoAF, or Blocking exceeds performance budget', () => {
  const input = makePassingInput();
  input.perfMetrics.lcp = 6936;
  input.perfMetrics.maxLoafDuration = 693;
  input.perfMetrics.maxBlocking = 437;
  const res = evaluateE2EGates(input);
  assert.equal(res.passed, false);
  assert.equal(res.performancePassed, false);
  assert.equal(res.performanceFailures.length, 3);
});

test('E2E Release Gate (#41): Fails closed when LoAF or Blocking metrics are missing or NaN', () => {
  const input = makePassingInput();
  (input.perfMetrics as any).maxLoafDuration = undefined;
  (input.perfMetrics as any).maxBlocking = Number.NaN;
  const res = evaluateE2EGates(input);
  assert.equal(res.passed, false);
  assert.equal(res.performancePassed, false);
  assert.equal(res.performanceFailures.length, 2);
});
