/**
 * Pure release-gate evaluator for PerandamΨ Headless E2E & Performance checks (#41).
 * Separates checks into:
 *   1. Mandatory Functional Gates (connectivity, canvas, inspector, provenance, modal, dataset switch)
 *   2. Mandatory Performance Gates (FCP, LCP, CLS, max LoAF duration, max blocking time)
 *   3. Diagnostic Metrics (reported without gating CI pass/fail)
 */

export const DEFAULT_PERF_BUDGETS = Object.freeze({
  maxFcpMs: 1800,
  maxLcpMs: 2500,
  maxCls: 0.1,
  maxLoafDurationMs: 350,
  maxBlockingMs: 200,
});

export function evaluateE2EGates(input, budgets = DEFAULT_PERF_BUDGETS) {
  const functionalFailures = [];
  const performanceFailures = [];

  const brand = input?.brandCheck || {};
  const canvas = input?.canvasCheck || {};
  const dataset = input?.datasetCheck || {};
  const selectRes = input?.selectGalaxyRes || {};
  const inspector = input?.inspectorCheck || {};
  const modalOpen = Boolean(input?.modalOpen);
  const modal = input?.modalCheck || {};
  const switchRes = Boolean(input?.switchDatasetRes);
  const switchedCount = Number(input?.switchedCount || 0);
  const perf = input?.perfMetrics || {};

  // Tier 1: Mandatory Functional Gates
  if (!brand.hasLogo) functionalFailures.push('Header branding missing PerandamΨ');
  if (brand.engineStatus !== 'Connected') {
    functionalFailures.push(`Engine Heartbeat not connected (status=${brand.engineStatus || 'Unknown'})`);
  }
  if (!canvas.ok) functionalFailures.push(`SkyCanvas viewport invalid (${canvas.reason || 'too small'})`);
  if (!(Number(dataset.nGalaxies) >= 500)) {
    functionalFailures.push(`Initial dataset did not load >= 500 galaxies (got ${dataset.nGalaxies ?? 0})`);
  }
  if (!selectRes.ok) {
    functionalFailures.push(`Galaxy selection failed (${selectRes.reason || 'unknown'})`);
  }
  if (!inspector.isOpen) functionalFailures.push('Galaxy Inspector drawer did not open');
  if (!inspector.hasPhotometry) functionalFailures.push('PhotometryBar missing NIRCam bands');
  if (!inspector.hasSnr) functionalFailures.push('PhotometryBar missing S/N flags');
  if (!inspector.hasSed) functionalFailures.push('SED Spectrum Plot missing');
  if (!inspector.hasColor) functionalFailures.push('Color-Color diagnostic track missing');
  if (!inspector.hasProvenanceBadge) functionalFailures.push('Provenance badge missing in Galaxy Inspector');
  if (!modalOpen || !modal.isOpen || !modal.hasCoords || !modal.hasWata) {
    functionalFailures.push('JWST Observing Feasibility Modal checks incomplete');
  }
  if (!switchRes || switchedCount < 100) {
    functionalFailures.push(`Dataset switch to TNG-100 failed (count=${switchedCount})`);
  }

  // Tier 2: Mandatory Performance Gates
  if (!(perf.fcp > 0 && perf.fcp < budgets.maxFcpMs)) {
    performanceFailures.push(`FCP ${perf.fcp} ms failed target (< ${budgets.maxFcpMs} ms)`);
  }
  if (!(perf.lcp > 0 && perf.lcp < budgets.maxLcpMs)) {
    performanceFailures.push(`LCP ${perf.lcp} ms failed target (< ${budgets.maxLcpMs} ms)`);
  }
  if (!(typeof perf.cls === 'number' && perf.cls < budgets.maxCls)) {
    performanceFailures.push(`CLS ${perf.cls} failed target (< ${budgets.maxCls})`);
  }
  if (!Number.isFinite(perf.maxLoafDuration)) {
    performanceFailures.push(`Max LoAF duration missing or non-finite (${perf.maxLoafDuration})`);
  } else if (perf.maxLoafDuration > budgets.maxLoafDurationMs) {
    performanceFailures.push(
      `Max LoAF duration ${perf.maxLoafDuration} ms exceeded budget (<= ${budgets.maxLoafDurationMs} ms)`
    );
  }
  if (!Number.isFinite(perf.maxBlocking)) {
    performanceFailures.push(`Max main-thread blocking missing or non-finite (${perf.maxBlocking})`);
  } else if (perf.maxBlocking > budgets.maxBlockingMs) {
    performanceFailures.push(
      `Max main-thread blocking ${perf.maxBlocking} ms exceeded budget (<= ${budgets.maxBlockingMs} ms)`
    );
  }

  return {
    passed: functionalFailures.length === 0 && performanceFailures.length === 0,
    functionalPassed: functionalFailures.length === 0,
    performancePassed: performanceFailures.length === 0,
    functionalFailures,
    performanceFailures,
    diagnostics: {
      ttfbMs: perf.ttfb ?? null,
      domInteractiveMs: perf.domInteractive ?? null,
      domCompleteMs: perf.domComplete ?? null,
      totalLoafFrames: perf.totalLoaf ?? null,
      avgLoafDurationMs: perf.avgLoafDuration ?? null,
    },
  };
}
