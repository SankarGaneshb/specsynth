/**
 * Canonical ScientificResultContract builder & verifier for PerandamΨ (Browser & Node.js).
 * Mirrors specsynth/contracts/result.py (Issue #35 / #38 / #40) without Node-only builtins
 * so both mcp_server.mjs and PerandamΨ UI exports share identical contract semantics.
 */

export const VALID_DATA_MODES = new Set([
  'simulation_derived',
  'cached_reference',
  'analytical_mock',
  'illustrative_demo',
  'observational',
  'unknown_unverified',
]);

export const VALID_VERIFICATION_STATUSES = new Set([
  'unknown',
  'declared',
  'verified',
  'invalid',
]);

export const VALID_EXECUTION_MODES = new Set([
  'live_backend',
  'client_browser',
  'precomputed_cached',
]);

export const VALID_SCIENTIFIC_VALIDATION = new Set([
  'not_assessed',
  'tested',
  'independently_validated',
]);

const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

/**
 * Pure-JS FIPS 180-4 SHA-256 over UTF-8 text (browser + Node safe, zero dependencies).
 */
export function sha256HexSync(input) {
  const bytes = new TextEncoder().encode(String(input));
  const bitLen = bytes.length * 8;
  const paddedLen = Math.ceil((bytes.length + 9) / 64) * 64;
  const buf = new Uint8Array(paddedLen);
  buf.set(bytes);
  buf[bytes.length] = 0x80;
  const view = new DataView(buf.buffer);
  view.setUint32(paddedLen - 8, Math.floor(bitLen / 0x100000000), false);
  view.setUint32(paddedLen - 4, bitLen >>> 0, false);

  const h = new Uint32Array([
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
  ]);
  const w = new Uint32Array(64);

  for (let offset = 0; offset < paddedLen; offset += 64) {
    for (let i = 0; i < 16; i += 1) {
      w[i] = view.getUint32(offset + i * 4, false);
    }
    for (let i = 16; i < 64; i += 1) {
      const s0 = ((w[i - 15] >>> 7) | (w[i - 15] << 25)) ^ ((w[i - 15] >>> 18) | (w[i - 15] << 14)) ^ (w[i - 15] >>> 3);
      const s1 = ((w[i - 2] >>> 17) | (w[i - 2] << 15)) ^ ((w[i - 2] >>> 19) | (w[i - 2] << 13)) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }

    let [a, b, c, d, e, f, g, hh] = h;
    for (let i = 0; i < 64; i += 1) {
      const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
      const ch = (e & f) ^ (~e & g);
      const temp1 = (hh + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
      const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;

      hh = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }

    h[0] = (h[0] + a) >>> 0;
    h[1] = (h[1] + b) >>> 0;
    h[2] = (h[2] + c) >>> 0;
    h[3] = (h[3] + d) >>> 0;
    h[4] = (h[4] + e) >>> 0;
    h[5] = (h[5] + f) >>> 0;
    h[6] = (h[6] + g) >>> 0;
    h[7] = (h[7] + hh) >>> 0;
  }

  return Array.from(h, (x) => x.toString(16).padStart(8, '0')).join('');
}

function jcsStringify(value) {
  if (value === null || value === undefined) {
    return 'null';
  }
  if (typeof value === 'boolean') {
    return value ? 'true' : 'false';
  }
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) {
      throw new Error('ScientificResultContract canonical JSON disallows NaN or Infinity');
    }
    return Object.is(value, -0) ? '0' : String(value);
  }
  if (typeof value === 'string') {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item) => (item === undefined ? 'null' : jcsStringify(item))).join(',')}]`;
  }
  if (typeof value === 'object') {
    // Explicit code-unit sort avoids V8 reordering numeric-looking keys ("0", "2", "10") before non-numeric keys
    const keys = Object.keys(value)
      .filter((k) => value[k] !== undefined)
      .sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
    return `{${keys.map((k) => `${JSON.stringify(k)}:${jcsStringify(value[k])}`).join(',')}}`;
  }
  return JSON.stringify(String(value));
}

function normalizeCanonicalValue(value) {
  if (value === null || typeof value === 'boolean' || typeof value === 'string') {
    return value;
  }
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) {
      throw new Error('ScientificResultContract canonical JSON disallows NaN or Infinity');
    }
    return Object.is(value, -0) ? 0 : value;
  }
  if (Array.isArray(value)) {
    return value.map((item) => normalizeCanonicalValue(item));
  }
  if (typeof value === 'object') {
    const out = {};
    const keys = Object.keys(value).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
    for (const key of keys) {
      if (value[key] !== undefined) {
        out[key] = normalizeCanonicalValue(value[key]);
      }
    }
    return out;
  }
  return String(value);
}

/**
 * Deterministic RFC 8785 / JCS canonical JSON string matching Python _jcs_serialize().
 */
export function canonicalJsonStringify(value) {
  return jcsStringify(value);
}

export function computeCanonicalPayloadSha256(payload) {
  return sha256HexSync(canonicalJsonStringify(payload ?? {}));
}

export function computeResultContractSha256(contractEnvelope) {
  return sha256HexSync(canonicalJsonStringify(contractEnvelope));
}

export function normalizeVerificationStatus(raw) {
  if (typeof raw !== 'string') return 'unknown';
  const s = raw.trim().toLowerCase();
  return VALID_VERIFICATION_STATUSES.has(s) ? s : 'unknown';
}

export function normalizeScientificValidation(raw) {
  if (typeof raw !== 'string') return 'not_assessed';
  const s = raw.trim().toLowerCase();
  return VALID_SCIENTIFIC_VALIDATION.has(s) ? s : 'not_assessed';
}

/**
 * Build a complete canonical ScientificResultContract dictionary matching
 * specsynth.contracts.result.ScientificResultContract.to_dict().
 *
 * Enforces:
 * - F-04: 'live_computation' is rejected as a DataMode
 * - Rule 2: 'simulation_derived' fails closed unless verified + verified_authentic + SHA-256 digest
 * - F-10: consistent scientific_validation between source_provenance and validation_evidence
 */
export function buildScientificResultContract({
  result_id,
  quantity_name,
  physical_units,
  coordinate_frame = null,
  cosmology = null,
  source_provenance,
  execution_provenance = null,
  methods_config = {},
  payload = {},
  uncertainty = null,
  scientific_validation = null,
  validation_notes = null,
  reproducibility = null,
  diagnostics = [],
  remediation_proposals = [],
  schema_version = '1.0.0',
}) {
  if (!result_id || !quantity_name || !physical_units) {
    throw new Error('ScientificResultContract requires result_id, quantity_name, and physical_units');
  }
  if (!source_provenance || typeof source_provenance !== 'object') {
    throw new Error('ScientificResultContract requires structured source_provenance');
  }

  const rawMode = String(source_provenance.data_mode ?? 'unknown_unverified').trim().toLowerCase();
  if (rawMode === 'live_computation') {
    throw new Error("F-04 Error: 'live_computation' is an ExecutionMode, not a valid DataMode.");
  }

  const verificationStatus = normalizeVerificationStatus(source_provenance.verification_status);
  const contentSha = source_provenance.content_sha256 || source_provenance.checksum_sha256 || null;
  const hasChecksum = typeof contentSha === 'string' && contentSha.trim().length > 0;
  const isVerified = Boolean(
    verificationStatus === 'verified' &&
      (source_provenance.is_verified === true || source_provenance.verified_authentic === true) &&
      hasChecksum
  );

  let dataMode = VALID_DATA_MODES.has(rawMode) ? rawMode : 'unknown_unverified';
  if (dataMode === 'simulation_derived' && !isVerified) {
    throw new Error(
      "ScientificResultContract fail-closed invariant: data_classification 'simulation_derived' requires verified source_provenance with cryptographic content_sha256."
    );
  }

  const sciVal = normalizeScientificValidation(
    scientific_validation ?? source_provenance.scientific_validation ?? 'not_assessed'
  );
  if (
    scientific_validation &&
    source_provenance.scientific_validation &&
    sciVal !== normalizeScientificValidation(source_provenance.scientific_validation)
  ) {
    throw new Error(
      `F-10 Consistency Violation: scientific_validation '${sciVal}' contradicts source_provenance '${source_provenance.scientific_validation}'.`
    );
  }

  const sourceName =
    source_provenance.source_name ||
    source_provenance.simulation ||
    'Not Declared in Record';
  const sourceId = source_provenance.source_id ?? source_provenance.subhalo_id ?? null;

  const rawIdentity = source_provenance.source_identity;
  const sourceIdentity = rawIdentity && typeof rawIdentity === 'object'
    ? {
        canonical_family: rawIdentity.canonical_family ?? sourceName,
        canonical_suite: rawIdentity.canonical_suite ?? null,
        snapshot: rawIdentity.snapshot ?? source_provenance.snapshot ?? null,
        subhalo_id: rawIdentity.subhalo_id ?? sourceId,
        declared_identity: rawIdentity.declared_identity ?? sourceName,
        file_derived_identity: rawIdentity.file_derived_identity ?? null,
        identity_conflict: Boolean(rawIdentity.identity_conflict),
        conflict_details: rawIdentity.conflict_details ?? null,
        documentation_url: rawIdentity.documentation_url ?? null,
        citation: rawIdentity.citation ?? null,
        release_notes_url: rawIdentity.release_notes_url ?? null,
        troubleshooting_url: rawIdentity.troubleshooting_url ?? null,
      }
    : null;

  const normalizedSourceProv = {
    version: source_provenance.version || '1.0.0',
    data_mode: dataMode,
    source_name: sourceName,
    source_id: sourceId,
    snapshot: source_provenance.snapshot ?? null,
    redshift: source_provenance.redshift ?? null,
    cosmology: source_provenance.cosmology ?? null,
    checksums: source_provenance.checksums ?? {},
    verification_status: verificationStatus,
    verification_state:
      verificationStatus === 'verified'
        ? 'VERIFIED_AGAINST_MANIFEST'
        : verificationStatus === 'invalid'
        ? 'TAMPERED_INVALID'
        : verificationStatus === 'declared'
        ? 'DECLARED_UNVERIFIED'
        : 'UNAVAILABLE',
    content_sha256: contentSha,
    expected_sha256: source_provenance.expected_sha256 ?? null,
    manifest_path: source_provenance.manifest_path ?? null,
    asset_path: source_provenance.asset_path ?? null,
    parent_provenance: source_provenance.parent_provenance ?? null,
    source_identity: sourceIdentity,
    scientific_validation: sciVal,
    is_verified: isVerified,
  };

  let normalizedExecProv = null;
  if (execution_provenance !== null && execution_provenance !== undefined) {
    if (typeof execution_provenance !== 'object' || Array.isArray(execution_provenance)) {
      throw new Error('ScientificResultContract requires execution_provenance to be an object or null');
    }
    const emRaw = String(execution_provenance.execution_mode ?? '').trim().toLowerCase();
    if (!VALID_EXECUTION_MODES.has(emRaw)) {
      throw new Error(
        `ScientificResultContract invalid execution_mode '${execution_provenance.execution_mode ?? ''}'`
      );
    }
    normalizedExecProv = {
      execution_mode: emRaw,
      engine: execution_provenance.engine || execution_provenance.executor || 'Not Recorded',
      engine_version: execution_provenance.engine_version || '1.0.0',
      endpoint: execution_provenance.endpoint ?? execution_provenance.backend_url ?? null,
      request_id: execution_provenance.request_id ?? null,
      input_fingerprint: execution_provenance.input_fingerprint ?? null,
      parameters_applied: execution_provenance.parameters_applied ?? {},
      latency_ms: execution_provenance.latency_ms ?? null,
      timestamp_utc: execution_provenance.timestamp_utc ?? null,
      version: execution_provenance.version || '1.0.0',
    };
  }

  const normUncertainty = {
    status: uncertainty?.status === 'propagated' ? 'propagated' : 'not_estimated',
    values: uncertainty?.values || {},
    method: uncertainty?.method ?? null,
  };

  const normReproducibility = {
    package_version: reproducibility?.package_version || '1.0.0',
    git_sha: reproducibility?.git_sha ?? null,
    python_version: reproducibility?.python_version ?? null,
    seed: reproducibility?.seed ?? null,
    deterministic: reproducibility?.deterministic !== false,
    parent_result_sha256: reproducibility?.parent_result_sha256 ?? null,
    remediation_history: Array.isArray(reproducibility?.remediation_history)
      ? reproducibility.remediation_history
      : [],
  };

  const normalizedPayload = normalizeCanonicalValue(payload ?? {});
  const payloadSha256 = computeCanonicalPayloadSha256(normalizedPayload);

  const coreEnvelope = {
    schema_version,
    result_id,
    scientific_meaning: {
      quantity_name,
      physical_units,
      coordinate_frame,
      cosmology,
    },
    source_provenance: normalizedSourceProv,
    execution_provenance: normalizedExecProv,
    methods_config: normalizeCanonicalValue(methods_config ?? {}),
    payload_sha256: payloadSha256,
    uncertainty: normUncertainty,
    scientific_validation: sciVal,
    validation_notes,
    reproducibility: normReproducibility,
    diagnostics: Array.isArray(diagnostics) ? diagnostics : [],
  };

  const resultContractSha256 = computeResultContractSha256({
    ...coreEnvelope,
    remediation_proposals: Array.isArray(remediation_proposals) ? remediation_proposals : [],
  });

  return {
    schema_version,
    result_id,
    scientific_meaning: coreEnvelope.scientific_meaning,
    dimensions: {
      '1_source_identity': sourceIdentity,
      '2_source_verification': verificationStatus,
      '3_data_classification': dataMode,
      '4_execution_provenance': normalizedExecProv,
      '5_scientific_validation': sciVal,
    },
    source_provenance: normalizedSourceProv,
    execution_provenance: normalizedExecProv,
    methods_config: coreEnvelope.methods_config,
    payload: normalizedPayload,
    payload_sha256: payloadSha256,
    output_sha256: payloadSha256,
    result_contract_sha256: resultContractSha256,
    uncertainty: normUncertainty,
    validation_evidence: {
      status: sciVal,
      notes: validation_notes,
    },
    reproducibility: normReproducibility,
    diagnostics: coreEnvelope.diagnostics,
    remediation_proposals: Array.isArray(remediation_proposals) ? remediation_proposals : [],
  };
}
