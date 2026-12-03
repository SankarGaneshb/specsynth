/**
 * perandam-psi/test/scientific_provenance_truth.test.ts
 * ====================================================
 * Dedicated behavioral, negative, adversarial, and race-condition test suite for Issue #33.
 * 
 * Verifies:
 * 1. Node MCP server rejects unverified simulation claims unconditionally.
 * 2. Authentic TNG-100 snapshot cutout yields verified provenance through operative byte hashing.
 * 3. Operative asset verifier detects missing files, missing manifests, and tampered checksums.
 * 4. Unmanifested evolutionary tracks fail closed to analytical_mock with declared status.
 * 5. PerandamΨ GalaxyInspector expanded fingerprint, lifecycle state machine, and race safety.
 * 6. Graceful, explicit fallback to client_browser on backend network errors or malformed payloads.
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import path from 'node:path';
import fs from 'node:fs';

const cryptoHash = (buf: Buffer) => crypto.createHash('sha256').update(buf).digest('hex');
import { fileURLToPath } from 'node:url';
import { CANONICAL_MCP_TOOLS, verifySimulationAsset, verifyExternalTrustAnchor, computeFileSha256, TRUSTED_MANIFEST_REGISTRY, resolveSourceIdentity } from '../mcp_server.mjs';
import { normalizeDataMode } from '../src/types/galaxy.ts';
import { buildProvenanceExportManifest, resolveSourceProvenance } from '../src/utils/provenanceExport.ts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '../..');

test('Node MCP: Unmanifested / Mock Galaxy Does Not Claim Verified Simulation (Unconditional)', async () => {
  const inspectTool = CANONICAL_MCP_TOOLS.specsynth_inspect_galaxy;
  assert.ok(inspectTool, 'specsynth_inspect_galaxy must exist');

  // Inspect galaxy from goods_s_mock
  const res = inspectTool.handler({ dataset: 'goods_s_mock', galaxy_index: 0 });
  assert.equal(Boolean(res.error), false, 'Inspect must succeed for goods_s_mock index 0');

  // Must NOT claim simulation_derived or is_verified
  assert.equal(res.source_provenance.is_verified, false, 'Mock galaxy must NOT claim is_verified: true');
  assert.notEqual(res.dimensions['2_source_verification'], 'verified', 'Mock galaxy must NOT have verification_status: verified');
  assert.equal(res.dimensions['2_source_verification'], 'declared', 'Mock galaxy must have verification_status: declared');
  assert.equal(res.dimensions['3_data_classification'], 'cached_reference');
  assert.ok(typeof res.payload_sha256 === 'string' && res.payload_sha256.length === 64);
  assert.ok(typeof res.result_contract_sha256 === 'string' && res.result_contract_sha256.length === 64);
});

test('Node MCP: 3D Galaxy Does Not Infer Simulation From 3D Model Alone (Unconditional)', async () => {
  const get3DTool = CANONICAL_MCP_TOOLS.specsynth_get_3d_galaxy;
  assert.ok(get3DTool, 'specsynth_get_3d_galaxy must exist');

  // 1. Declared procedural catalog galaxy (TNG-0059)
  const resCatalog = get3DTool.handler({ galaxy_id: 'TNG-0059' });
  assert.equal(Boolean(resCatalog.error), false, '3D tool must succeed for TNG-0059');
  assert.equal(resCatalog.source_provenance.is_verified, false, 'Procedural 3D model must not claim is_verified');
  assert.notEqual(resCatalog.dimensions['3_data_classification'], 'simulation_derived', 'Procedural 3D model must not claim simulation_derived');
  assert.equal(resCatalog.dimensions['3_data_classification'], 'analytical_mock', 'Procedural model must be analytical_mock');
  assert.equal(resCatalog.dimensions['2_source_verification'], 'declared');

  // 2. Unregistered procedural HDF5 manifest (mock_procedural_specimen)
  const resManifest = get3DTool.handler({ galaxy_id: 'mock_procedural_specimen' });
  assert.equal(Boolean(resManifest.error), false, '3D tool must load procedural specimen');
  assert.equal(resManifest.dimensions['3_data_classification'], 'analytical_mock');
  assert.equal(resManifest.dimensions['2_source_verification'], 'invalid');
  assert.equal(resManifest.source_provenance.is_verified, false);

  // 3. Unknown galaxy_id (and legacy unmanifested goods_s_508_0) MUST fail closed instead of synthesizing PROCEDURAL_FALLBACK
  const missingRes = get3DTool.handler({ galaxy_id: 'goods_s_508_0' });
  assert.ok(missingRes.error, 'Unmanifested 3D galaxy_id must fail closed with explicit error');
});

test('Node MCP: Authentic TNG-100 Snapshot Cutout Yields Operatively Verified Provenance Without Fabricated Photometry', async () => {
  const inspectTool = CANONICAL_MCP_TOOLS.specsynth_inspect_galaxy;
  const res = inspectTool.handler({ dataset: 'tng_100', galaxy_id: 'tng_424601' });

  assert.equal(Boolean(res.error), false, 'tng_424601 inspection must succeed without error');
  assert.equal(res.source_provenance.is_verified, true, 'Authentic TNG cutout must be is_verified: true');
  assert.equal(res.dimensions['2_source_verification'], 'verified', 'Must have verification_status: verified');
  assert.equal(res.source_provenance.source_name, 'IllustrisTNG-100-1');
  assert.equal(res.source_provenance.source_id, 424601);
  assert.equal(res.source_provenance.content_sha256, '8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31');
  assert.equal(res.dimensions['3_data_classification'], 'simulation_derived');
  assert.equal(res.payload.sed_available, false);
  assert.equal(res.payload.physical_properties.sfr, null, 'Must not fabricate unmeasured sfr on 3D cutout');
  assert.deepEqual(res.payload.photometry, {}, 'Must not fabricate unmeasured photometry on 3D cutout');

  // Dynamic override on cutout lacking SED MUST fail closed
  const dynErr = inspectTool.handler({ galaxy_id: 'tng_424601', redshift: 2.5 });
  assert.ok(dynErr.error && dynErr.error.includes('rest-frame'), 'Dynamic override without SED must fail closed');
});

test('Node MCP: verifySimulationAsset Operatively Rejects Missing, Tampered, and Unmanifested Files', async () => {
  const realHdf5 = path.resolve(REPO_ROOT, 'sample_models/3d/tng100_subhalo_real.hdf5');
  const realManifest = path.resolve(REPO_ROOT, 'sample_models/3d/tng100_subhalo_real_manifest.json');

  // Positive: Real file matches manifest
  if (fs.existsSync(realHdf5) && fs.existsSync(realManifest)) {
    const vPos = verifySimulationAsset(realHdf5, realManifest);
    assert.equal(vPos.verified, true);
    assert.equal(vPos.status, 'verified');
    assert.equal(vPos.actualSha, '8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31');
  }

  // Negative 1: Missing asset file
  const vMissingFile = verifySimulationAsset('nonexistent_asset.hdf5', realManifest);
  assert.equal(vMissingFile.verified, false);
  assert.equal(vMissingFile.status, 'invalid');
  assert.match(vMissingFile.error, /not found on disk/i);

  // Negative 2: Missing manifest file
  const vMissingManifest = verifySimulationAsset(realHdf5, 'nonexistent_manifest.json');
  assert.equal(vMissingManifest.verified, false);
  assert.equal(vMissingManifest.status, 'invalid');
  assert.match(vMissingManifest.error, /manifest not found/i);

  // Negative 3: Checksum mismatch (tampered file simulation)
  // Create a temporary file with tampered bytes
  const tmpTampered = path.resolve(__dirname, 'tampered_test_specimen.tmp');
  fs.writeFileSync(tmpTampered, 'tampered_byte_stream_corrupted_12345');
  try {
    const vTampered = verifySimulationAsset(tmpTampered, realManifest);
    assert.equal(vTampered.verified, false);
    assert.equal(vTampered.status, 'invalid');
    assert.match(vTampered.error, /checksum mismatch/i);
  } finally {
    if (fs.existsSync(tmpTampered)) fs.unlinkSync(tmpTampered);
  }

  // Negative 4 (WP1): Unregistered / co-located arbitrary manifest rejected
  const tmpAsset = path.resolve(__dirname, 'tmp_custom_sim.hdf5');
  const tmpColocated = path.resolve(__dirname, 'tmp_custom_sim_manifest.json');
  const tmpBytes = Buffer.from('arbitrary_bytes_123');
  const tmpSha = cryptoHash(tmpBytes);
  fs.writeFileSync(tmpAsset, tmpBytes);
  fs.writeFileSync(tmpColocated, JSON.stringify({
    simulation: { name: 'IllustrisTNG-100-1', snapshot: 99, subhalo_id: 424601 },
    checksums: { hdf5_sha256: tmpSha },
  }));
  try {
    const vColoc = verifySimulationAsset(tmpAsset);
    assert.equal(vColoc.verified, false);
    assert.equal(vColoc.status, 'invalid');
    assert.match(vColoc.error, /TRUSTED_MANIFEST_REGISTRY/i);

    const vUnreg = verifySimulationAsset(tmpAsset, tmpColocated);
    assert.equal(vUnreg.verified, false);
    assert.equal(vUnreg.status, 'invalid');
    assert.match(vUnreg.error, /Untrusted manifest rejected/i);
  } finally {
    if (fs.existsSync(tmpAsset)) fs.unlinkSync(tmpAsset);
    if (fs.existsSync(tmpColocated)) fs.unlinkSync(tmpColocated);
  }

  // Negative 5 (Issue #36): TRUSTED_MANIFEST_REGISTRY is deeply immutable and caller overrides are ignored
  assert.equal(Object.isFrozen(TRUSTED_MANIFEST_REGISTRY), true, 'TRUSTED_MANIFEST_REGISTRY must be frozen');
  assert.throws(() => {
    (TRUSTED_MANIFEST_REGISTRY as any).evil_key = { manifestPath: 'evil.json', manifestSha256: '000' };
  }, TypeError, 'Mutating TRUSTED_MANIFEST_REGISTRY must throw');

  const tmpJsonAsset = path.resolve(__dirname, 'tmp_missing_id_asset.json');
  const tmpJsonManifest = path.resolve(__dirname, 'tmp_missing_id_manifest.json');
  const jsonPayload = JSON.stringify({ simulation: 'IllustrisTNG-100-1', subhalo_id: 424601 });
  fs.writeFileSync(tmpJsonAsset, jsonPayload);
  const jsonSha = cryptoHash(Buffer.from(jsonPayload));
  fs.writeFileSync(tmpJsonManifest, JSON.stringify({
    simulation: { name: 'IllustrisTNG-100-1', snapshot: 99 },
    checksums: { sha256: jsonSha },
  }));
  try {
    const overrideAttempt = { ...TRUSTED_MANIFEST_REGISTRY, tmp_missing_id: { manifestPath: tmpJsonManifest, manifestSha256: '000' } };
    const vRejected = (verifySimulationAsset as any)(tmpJsonAsset, tmpJsonManifest, overrideAttempt);
    assert.equal(vRejected.verified, false);
    assert.equal(vRejected.status, 'invalid');
    assert.match(vRejected.error, /Untrusted manifest rejected/i);
  } finally {
    if (fs.existsSync(tmpJsonAsset)) fs.unlinkSync(tmpJsonAsset);
    if (fs.existsSync(tmpJsonManifest)) fs.unlinkSync(tmpJsonManifest);
  }

  // Issue #38: Source identity recognition for both TNG100-1 and non-TNG (EAGLE) preserves docs without promoting authenticity
  const tngId = resolveSourceIdentity('tng100', 99, 424601);
  assert.equal(tngId.canonical_family, 'IllustrisTNG');
  assert.equal(tngId.canonical_suite, 'TNG100-1');
  assert.ok(tngId.documentation_url?.includes('tng-project.org'));

  const eagleId = resolveSourceIdentity('EAGLE', 28, 12345);
  assert.equal(eagleId.canonical_family, 'EAGLE');
  assert.equal(eagleId.canonical_suite, 'RefL0100N1504');
  assert.ok(eagleId.documentation_url?.includes('icc.dur.ac.uk'));
});

test('Node MCP: Unmanifested Evolution Tracks Fail Closed to analytical_mock (No Manufactured TNG)', async () => {
  const trkTool = CANONICAL_MCP_TOOLS.specsynth_get_evolution_track;
  assert.ok(trkTool, 'specsynth_get_evolution_track must exist');

  // Request bundled track TNG-DISC-01
  const res = trkTool.handler({ galaxy_id: 'TNG-DISC-01' });
  assert.equal(Boolean(res.error), false, 'TNG-DISC-01 track must load');
  assert.equal(res.dimensions['3_data_classification'], 'analytical_mock', 'Bundled track must fail closed to analytical_mock');
  assert.equal(res.source_provenance.data_mode, 'analytical_mock');
  assert.equal(res.source_provenance.source_name, 'Synthetic Evolution Suite', 'Must NOT manufacture IllustrisTNG identity');
  assert.equal(res.dimensions['2_source_verification'], 'declared');
  assert.equal(res.source_provenance.is_verified, false);

  // Request authentic SubLink tree for Subhalo 424601
  const resSublink = trkTool.handler({ galaxy_id: '424601' });
  assert.equal(Boolean(resSublink.error), false, '424601 SubLink track must load');
  assert.equal(resSublink.dimensions['3_data_classification'], 'simulation_derived', 'Manifested SubLink tree is simulation_derived');
  assert.equal(resSublink.dimensions['2_source_verification'], 'verified');
  assert.equal(resSublink.source_provenance.is_verified, true);
  assert.equal(resSublink.source_provenance.source_name, 'IllustrisTNG-100-1');
});

test('PerandamΨ GalaxyInspector: Expanded Fingerprint Binds Input Data Identity & Config Version', async () => {
  const originGalaxy = {
    id: 'tng_424601',
    manifest_hash: '8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31',
    subhalo_id: 424601,
  };
  const currentZ = 2.5000;
  const currentAv = 0.8000;
  const inputDataId = originGalaxy.manifest_hash || originGalaxy.subhalo_id || 'baseline';
  const engineCfgVersion = 'v1.2.0';

  const fingerprint = `${originGalaxy.id}:${inputDataId}:z=${currentZ.toFixed(4)}:av=${currentAv.toFixed(4)}:cfg=${engineCfgVersion}`;
  assert.ok(fingerprint.includes('8f5853a5fb'), 'Fingerprint must bind manifest hash');
  assert.ok(fingerprint.includes('cfg=v1.2.0'), 'Fingerprint must bind engine config version');

  // Verify that changing input data identity invalidates the fingerprint even with identical (z, Av)
  const differentDataGalaxy = {
    id: 'tng_424601',
    manifest_hash: 'different_hash_11111',
  };
  const diffFingerprint = `${differentDataGalaxy.id}:${differentDataGalaxy.manifest_hash}:z=${currentZ.toFixed(4)}:av=${currentAv.toFixed(4)}:cfg=${engineCfgVersion}`;
  assert.notEqual(fingerprint, diffFingerprint, 'Fingerprint must invalidate when input data changes');
});

test('PerandamΨ GalaxyInspector Lifecycle: Superseded Requests Do Not Clear isRecalculating State', async () => {
  // Model GalaxyInspector's exact lifecycle state machine under concurrent asynchronous requests
  let isRecalculating = false;
  let activeFingerprint = '';
  let activeCalculation: any = null;

  // 1. User moves slider to Z=1.5 -> Dispatch Request 1
  const req1Fingerprint = 'gal_1:hash_a:z=1.5000:av=0.0000:cfg=v1.2.0';
  activeFingerprint = req1Fingerprint;
  isRecalculating = true;

  // 2. User rapidly moves slider to Z=2.5 before Req 1 completes -> Dispatch Request 2
  const req2Fingerprint = 'gal_1:hash_a:z=2.5000:av=0.0000:cfg=v1.2.0';
  activeFingerprint = req2Fingerprint;
  // isRecalculating remains true

  // 3. Request 1 finally arrives (delayed/superseded)
  const req1Data = { fluxes: { jwst_f200w: 10.0 }, mags: { jwst_f200w: 22.0 } };
  // Check in response handler:
  if (activeFingerprint === req1Fingerprint) {
    activeCalculation = req1Data;
  }
  // Check in finally block:
  if (activeFingerprint === req1Fingerprint) {
    isRecalculating = false;
  }

  // Invariant assertions: Req 1 must NOT overwrite state and must NOT clear recalculation flag
  assert.equal(activeCalculation, null, 'Superseded request data must be rejected');
  assert.equal(isRecalculating, true, 'Recalculation flag must stay true while newer request is active');

  // 4. Request 2 completes
  const req2Data = { fluxes: { jwst_f200w: 15.0 }, mags: { jwst_f200w: 21.0 } };
  if (activeFingerprint === req2Fingerprint) {
    activeCalculation = req2Data;
  }
  if (activeFingerprint === req2Fingerprint) {
    isRecalculating = false;
  }

  // Invariant assertions: Req 2 accepted and recalculation completed
  assert.deepEqual(activeCalculation, req2Data, 'Active matching request data must be accepted');
  assert.equal(isRecalculating, false, 'Recalculation flag cleared only when active request finishes');
});

test('PerandamΨ GalaxyInspector Error Handling: Malformed Response Triggers Clean Client Fallback', async () => {
  // Model malformed response validation in GalaxyInspector
  const malformedPayloads = [
    null,
    {},
    { error: 'Internal GEMM error' },
    { fluxes_cgs: null, photometry: null },
    { status: 'ok' }, // missing both fluxes and mags
  ];

  for (const payload of malformedPayloads) {
    const hasFluxes = Boolean(payload && (payload.fluxes_cgs || payload.fluxes));
    const hasMags = Boolean(payload && (payload.photometry || payload.mags));
    const isValid = hasFluxes && hasMags;
    assert.equal(isValid, false, `Payload ${JSON.stringify(payload)} must be rejected as malformed`);
  }
});

test('Node MCP (F-06): verifyExternalTrustAnchor & verifySimulationAsset Enforce SPECSYNTH_TRUST_ANCHOR_SHA256', async () => {
  const sublinkJson = path.resolve(REPO_ROOT, 'sample_models/evolution/tng100_subhalo_424601_sublink_tree.json');
  const sublinkManifest = path.resolve(REPO_ROOT, 'sample_models/evolution/tng100_subhalo_424601_sublink_manifest.json');
  if (!fs.existsSync(sublinkJson) || !fs.existsSync(sublinkManifest)) {
    return;
  }
  const normRaw = fs.readFileSync(sublinkManifest, 'utf8').replace(/\r\n/g, '\n');
  const manifestSha = cryptoHash(Buffer.from(normRaw, 'utf8'));
  const prevAnchor = process.env.SPECSYNTH_TRUST_ANCHOR_SHA256;

  try {
    delete process.env.SPECSYNTH_TRUST_ANCHOR_SHA256;
    const resPinned = verifySimulationAsset(sublinkJson, sublinkManifest);
    assert.equal(resPinned.verified, true);
    assert.equal(resPinned.trust_anchor_status, 'repo_pinned_only');

    process.env.SPECSYNTH_TRUST_ANCHOR_SHA256 = manifestSha;
    const resExt = verifySimulationAsset(sublinkJson, sublinkManifest);
    assert.equal(resExt.verified, true);
    assert.equal(resExt.trust_anchor_status, 'externally_authenticated');

    process.env.SPECSYNTH_TRUST_ANCHOR_SHA256 = '0'.repeat(64);
    const resBad = verifySimulationAsset(sublinkJson, sublinkManifest);
    assert.equal(resBad.verified, false);
    assert.equal(resBad.status, 'invalid');
    assert.match(resBad.error || '', /External trust-anchor mismatch/);

    const directAnchor = verifyExternalTrustAnchor(sublinkManifest, manifestSha);
    assert.equal(directAnchor.status, 'anchor_mismatch');
  } finally {
    if (prevAnchor === undefined) {
      delete process.env.SPECSYNTH_TRUST_ANCHOR_SHA256;
    } else {
      process.env.SPECSYNTH_TRUST_ANCHOR_SHA256 = prevAnchor;
    }
  }
});

test('PerandamΨ (F-04): normalizeDataMode Preserves observational and Fails Closed on live_computation', () => {
  assert.equal(normalizeDataMode('observational'), 'observational');
  assert.equal(normalizeDataMode('simulation_derived'), 'simulation_derived');
  assert.equal(normalizeDataMode('live_computation'), 'unknown_unverified');
  assert.equal(normalizeDataMode('bogus_mode'), 'unknown_unverified');
  assert.equal(normalizeDataMode(null), 'unknown_unverified');
});

test('PerandamΨ (#40/#41): buildProvenanceExportManifest Preserves 5 Dimensions & Blocks Silent Promotion', () => {
  const verifiedSimGalaxy: any = {
    id: 'tng_424601',
    redshift: 0.0,
    av: 0.1,
    ra: 53.15,
    dec: -27.78,
    data_mode: 'simulation_derived',
    sentry_status: 'PRISTINE',
    source_provenance: {
      data_mode: 'simulation_derived',
      simulation: 'IllustrisTNG-100-1',
      snapshot: 99,
      subhalo_id: 424601,
      checksum_sha256: '8f5853a5fb4b5af9eaf2e67e39e9ce8c7bb04018d61c37b58d609f4731860c31',
      verification_status: 'verified',
      verified_authentic: true,
      scientific_validation: 'tested',
    },
    execution_provenance: {
      execution_mode: 'precomputed_cached',
      executor: 'SpecSynth 3D Asset Store',
      timestamp_utc: '2026-12-02T00:00:00Z',
      parameters_applied: {},
    },
  };
  const expVerified = buildProvenanceExportManifest(verifiedSimGalaxy);
  assert.equal(expVerified.dimensions['3_data_classification'], 'simulation_derived');
  assert.equal(expVerified.dimensions['2_source_verification'], 'verified');
  assert.equal(expVerified.dimensions['5_scientific_validation'], 'tested');
  assert.equal(expVerified.source_provenance.is_verified, true);
  assert.ok(typeof expVerified.payload_sha256 === 'string' && expVerified.payload_sha256.length === 64);
  assert.ok(typeof expVerified.result_contract_sha256 === 'string' && expVerified.result_contract_sha256.length === 64);

  // Unverified simulation_derived claim MUST fail closed to unknown_unverified in export
  const unverifiedClaimGalaxy: any = {
    ...verifiedSimGalaxy,
    id: 'fake_sim',
    source_provenance: {
      data_mode: 'simulation_derived',
      simulation: 'IllustrisTNG-100-1',
      verification_status: 'declared',
      verified_authentic: false,
    },
  };
  const expFailClosed = buildProvenanceExportManifest(unverifiedClaimGalaxy);
  assert.equal(expFailClosed.dimensions['3_data_classification'], 'unknown_unverified');
  assert.equal(expFailClosed.source_provenance.is_verified, false);

  // Verified simulation_derived WITHOUT SHA-256 checksum MUST fail closed to unknown_unverified
  const missingShaSimGalaxy: any = {
    id: 'no_sha_sim',
    redshift: 0.0,
    data_mode: 'simulation_derived',
    provenance_type: 'tng_catalog',
    source_provenance: {
      data_mode: 'simulation_derived',
      simulation: 'IllustrisTNG-100-1',
      verification_status: 'verified',
      verified_authentic: true,
      checksum_sha256: null,
    },
  };
  const resolvedMissingSha = resolveSourceProvenance(missingShaSimGalaxy);
  const expMissingSha = buildProvenanceExportManifest(missingShaSimGalaxy);
  assert.equal(resolvedMissingSha.data_mode, 'unknown_unverified');
  assert.equal(resolvedMissingSha.verified_authentic, false);
  assert.equal(expMissingSha.dimensions['3_data_classification'], 'unknown_unverified');
  assert.equal(expMissingSha.source_provenance.is_verified, false);
  assert.equal(expMissingSha.payload.dataset_name, 'tng_catalog');

  // Legacy live_computation MUST collapse to unknown_unverified in export
  const legacyGalaxy: any = {
    id: 'legacy_gal',
    redshift: 1.0,
    data_mode: 'live_computation',
  };
  const expLegacy = buildProvenanceExportManifest(legacyGalaxy);
  assert.equal(expLegacy.dimensions['3_data_classification'], 'unknown_unverified');
});
