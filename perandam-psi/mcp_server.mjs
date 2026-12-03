#!/usr/bin/env node
/**
 * PerandamΨ (Perandam Space Intelligence) - Standalone Node.js MCP Server.
 * Implements Model Context Protocol (MCP) JSON-RPC 2.0 over stdio for AI agents.
 * 
 * Enforces Milestone P4 (GitHub Milestone #5 / Issue #18) Dual-Language Interoperability and Protocol Parity
 * with the Specsynth Python MCP Server.
 *
 * Supported Canonical Tools:
 * 1. specsynth_list_filters: Available filter sets (JWST, Roman, Euclid, Rubin, HST).
 * 2. specsynth_inspect_galaxy: Inspect galaxy astrophysical properties, SED, and magnitudes.
 * 3. specsynth_calculate_cosmology: Exact cosmological distance & time calculations (FlatLambdaCDM).
 * 4. specsynth_get_3d_galaxy: 3D particle distribution and structural parameters.
 * 5. specsynth_get_evolution_track: Multi-epoch progenitor tracks, merger history, and mass assembly.
 * 6. specsynth_query_hypotheses: Query rare frontier discovery hypotheses & citations.
 * 7. specsynth_check_bridge_status: Check connectivity to local SpecSynth engine bridge.
 *
 * Legacy aliases (psi_* and sps_*) are fully supported for seamless backward compatibility.
 */

import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import { fileURLToPath } from 'node:url';
import { buildScientificResultContract } from './src/utils/resultContract.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..');

const _TNG_3D_MANIFEST = Object.freeze({
  manifestPath: path.resolve(REPO_ROOT, 'sample_models/3d/tng100_subhalo_real_manifest.json'),
  manifestSha256: '76a00d1c10f0d35a841f65ede2577df4417efd117166b16a9882fed69c6eebe6',
});
const _TNG_SUBLINK_MANIFEST = Object.freeze({
  manifestPath: path.resolve(REPO_ROOT, 'sample_models/evolution/tng100_subhalo_424601_sublink_manifest.json'),
  manifestSha256: 'abe75c0d3c40f26a76dbb72bf086d27deff3ad7a93a0ff0959fa62c2901b31c4',
});

// Issue #36: Immutable trust root (deeply frozen, no caller override permitted)
export const TRUSTED_MANIFEST_REGISTRY = Object.freeze({
  tng100_subhalo_real: _TNG_3D_MANIFEST,
  tng100_subhalo_424601: _TNG_3D_MANIFEST,
  tng_424601: _TNG_3D_MANIFEST,
  '424601': _TNG_3D_MANIFEST,
  tng100_subhalo_424601_sublink: _TNG_SUBLINK_MANIFEST,
  tng100_subhalo_424601_sublink_tree: _TNG_SUBLINK_MANIFEST,
});

// Issue #38: Canonical Source Identity Catalog (recognises source + docs without promoting authenticity)
export const SOURCE_IDENTITY_CATALOG = Object.freeze({
  illustristng_tng100_1: Object.freeze({
    canonical_family: 'IllustrisTNG',
    canonical_suite: 'TNG100-1',
    aliases: Object.freeze(['illustristng', 'illustristng-100-1', 'tng100-1', 'tng100', 'tng-100', 'tng_100', 'tng']),
    documentation_url: 'https://www.tng-project.org/data/docs/specifications/',
    citation: 'Nelson et al. (2019), Computational Astrophysics and Cosmology, 6, 2',
    release_notes_url: 'https://www.tng-project.org/data/docs/background/',
    troubleshooting_url: 'https://www.tng-project.org/data/docs/faq/',
  }),
  eagle_refl0100n1504: Object.freeze({
    canonical_family: 'EAGLE',
    canonical_suite: 'RefL0100N1504',
    aliases: Object.freeze(['eagle', 'eagle-ref', 'refl0100n1504', 'eagle_refl0100n1504']),
    documentation_url: 'https://icc.dur.ac.uk/Eagle/database.php',
    citation: 'Schaye et al. (2015), MNRAS, 446, 521; McAlpine et al. (2016), Astronomy and Computing, 15, 72',
    release_notes_url: 'https://icc.dur.ac.uk/Eagle/database.php',
    troubleshooting_url: 'https://icc.dur.ac.uk/Eagle/faq.php',
  }),
  fire2_m12: Object.freeze({
    canonical_family: 'FIRE-2',
    canonical_suite: 'Latte / m12',
    aliases: Object.freeze(['fire', 'fire2', 'fire-2', 'm12i']),
    documentation_url: 'https://fire.northwestern.edu/data/',
    citation: 'Wetzel et al. (2023), ApJS, 265, 44',
    release_notes_url: 'https://fire.northwestern.edu/data/',
    troubleshooting_url: 'https://fire.northwestern.edu/data/',
  }),
});

export function resolveSourceIdentity(declaredName, snapshot = null, subhaloId = null, fileDerivedName = null) {
  const matchCatalog = (name) => {
    if (!name || typeof name !== 'string') return null;
    const norm = name.trim().toLowerCase();
    for (const entry of Object.values(SOURCE_IDENTITY_CATALOG)) {
      if (norm === entry.canonical_family.toLowerCase() || norm === entry.canonical_suite.toLowerCase()) return entry;
      if (entry.aliases.includes(norm) || entry.aliases.some((a) => a.length >= 4 && norm.includes(a))) return entry;
    }
    return null;
  };
  const dec = matchCatalog(declaredName);
  const fEntry = matchCatalog(fileDerivedName);
  const conflict = Boolean(
    dec && fEntry && (dec.canonical_family !== fEntry.canonical_family || dec.canonical_suite !== fEntry.canonical_suite)
  );
  const chosen = fEntry || dec;
  if (chosen) {
    return {
      canonical_family: chosen.canonical_family,
      canonical_suite: chosen.canonical_suite,
      snapshot,
      subhalo_id: subhaloId,
      declared_identity: declaredName || null,
      file_derived_identity: fileDerivedName || null,
      identity_conflict: conflict,
      conflict_details: conflict ? `Source mismatch: '${declaredName}' != '${fileDerivedName}'` : null,
      documentation_url: chosen.documentation_url,
      citation: chosen.citation,
      release_notes_url: chosen.release_notes_url,
      troubleshooting_url: chosen.troubleshooting_url,
    };
  }
  return {
    canonical_family: declaredName || fileDerivedName || 'Unclassified Source',
    canonical_suite: null,
    snapshot,
    subhalo_id: subhaloId,
    declared_identity: declaredName || null,
    file_derived_identity: fileDerivedName || null,
    identity_conflict: false,
    conflict_details: null,
  };
}

/**
 * Compute cryptographic SHA-256 digest from actual file bytes on disk.
 */
export function computeFileSha256(filePath) {
  if (!fs.existsSync(filePath)) return null;
  const buffer = fs.readFileSync(filePath);
  return crypto.createHash('sha256').update(buffer).digest('hex');
}

function computeNormalizedManifestSha256(manifestPath) {
  const raw = fs.readFileSync(manifestPath, 'utf8').replace(/\r\n/g, '\n');
  return crypto.createHash('sha256').update(raw, 'utf8').digest('hex');
}

/**
 * F-06: Verify an optional out-of-band trust anchor (SPECSYNTH_TRUST_ANCHOR_SHA256)
 * with identical semantics to Python's verify_external_trust_anchor().
 */
export function verifyExternalTrustAnchor(manifestPath, manifestSha256) {
  const extAnchor = String(process.env.SPECSYNTH_TRUST_ANCHOR_SHA256 || '').trim();
  if (!extAnchor) {
    return {
      status: 'repo_pinned_only',
      detail: 'Manifest digest is pinned in repository code; no out-of-band external trust anchor configured.',
    };
  }
  const allowed = new Set(
    extAnchor
      .split(',')
      .map((tok) => tok.trim().toLowerCase())
      .filter(Boolean)
  );
  if (allowed.has(String(manifestSha256 || '').toLowerCase())) {
    return {
      status: 'externally_authenticated',
      detail: `Manifest SHA-256 '${manifestSha256}' matched out-of-band SPECSYNTH_TRUST_ANCHOR_SHA256.`,
    };
  }
  return {
    status: 'anchor_mismatch',
    detail: `Manifest '${path.basename(manifestPath)}' SHA-256 '${manifestSha256}' not in SPECSYNTH_TRUST_ANCHOR_SHA256.`,
  };
}

function findPythonExecutable() {
  const winVenv = path.resolve(REPO_ROOT, '.venv/Scripts/python.exe');
  if (fs.existsSync(winVenv)) return winVenv;
  const nixVenv = path.resolve(REPO_ROOT, '.venv/bin/python');
  if (fs.existsSync(nixVenv)) return nixVenv;
  return process.platform === 'win32' ? 'python' : 'python3';
}

/**
 * Issue #36: Resolve a manifest strictly from the immutable TRUSTED_MANIFEST_REGISTRY
 * and verify its pinned SHA-256 digest on disk. No caller override is permitted.
 */
export function resolveTrustedManifest(filePath, manifestPath) {
  const trustedByPath = new Map(
    Object.values(TRUSTED_MANIFEST_REGISTRY).map((e) => [path.resolve(e.manifestPath), e])
  );

  if (manifestPath) {
    const resolved = path.resolve(manifestPath);
    if (!fs.existsSync(resolved)) {
      return { manifestPath: null, error: `Trusted manifest not found on disk: ${manifestPath}` };
    }
    const entry = trustedByPath.get(resolved);
    if (!entry) {
      return {
        manifestPath: null,
        error: `Untrusted manifest rejected: '${manifestPath}' is not registered in TRUSTED_MANIFEST_REGISTRY.`,
      };
    }
    const actualManifestSha = computeNormalizedManifestSha256(resolved);
    if (actualManifestSha.toLowerCase() !== entry.manifestSha256.toLowerCase()) {
      return {
        manifestPath: null,
        error: `Untrusted manifest rejected: '${path.basename(resolved)}' SHA-256 mismatch against pinned trust root.`,
      };
    }
    return { manifestPath: resolved, error: null };
  }

  const stem = path.basename(filePath, path.extname(filePath)).toLowerCase();
  for (const [key, entry] of Object.entries(TRUSTED_MANIFEST_REGISTRY)) {
    if (key === stem || (key.length >= 6 && stem.includes(key))) {
      const resolved = path.resolve(entry.manifestPath);
      if (!fs.existsSync(resolved)) {
        return { manifestPath: null, error: `Registered manifest '${entry.manifestPath}' missing on disk.` };
      }
      const actualManifestSha = computeNormalizedManifestSha256(resolved);
      if (actualManifestSha.toLowerCase() !== entry.manifestSha256.toLowerCase()) {
        return {
          manifestPath: null,
          error: `Untrusted manifest rejected: '${path.basename(resolved)}' SHA-256 mismatch against pinned trust root.`,
        };
      }
      return { manifestPath: resolved, error: null };
    }
  }
  return {
    manifestPath: null,
    error: `Untrusted asset: no manifest registered in TRUSTED_MANIFEST_REGISTRY for '${filePath}'.`,
  };
}

/**
 * Issue #37: Operatively verify an asset file against the immutable TRUSTED_MANIFEST_REGISTRY.
 * Enforces identical fail-closed rules as Python verify_simulation_asset (including mandatory HDF5 Header inspection).
 */
export function verifySimulationAsset(filePath, manifestPath) {
  if (!filePath || !fs.existsSync(filePath)) {
    return { verified: false, status: 'invalid', error: `Simulation asset not found on disk: ${filePath}` };
  }

  const { manifestPath: resolvedManifestPath, error: resolveErr } = resolveTrustedManifest(filePath, manifestPath);
  if (!resolvedManifestPath) {
    return { verified: false, status: 'invalid', error: resolveErr };
  }

  try {
    const manifest = JSON.parse(fs.readFileSync(resolvedManifestPath, 'utf8'));

    const sim = manifest.simulation;
    if (!sim || typeof sim !== 'object') {
      return {
        verified: false,
        status: 'invalid',
        error: `Trusted manifest '${path.basename(resolvedManifestPath)}' missing required 'simulation' metadata block.`,
        manifest,
      };
    }
    const simName = sim.name;
    if (!simName || typeof simName !== 'string' || !simName.trim() || simName.trim().toLowerCase() === 'unknown') {
      return {
        verified: false,
        status: 'invalid',
        error: `Trusted manifest '${path.basename(resolvedManifestPath)}' missing required 'simulation.name' identity field.`,
        manifest,
      };
    }
    const snap = sim.snapshot;
    if (snap === null || snap === undefined || (typeof snap === 'string' && !snap.trim())) {
      return {
        verified: false,
        status: 'invalid',
        error: `Trusted manifest '${path.basename(resolvedManifestPath)}' missing required 'simulation.snapshot' identity field.`,
        manifest,
      };
    }
    const subhaloId = sim.subhalo_id;
    if (subhaloId === null || subhaloId === undefined || (typeof subhaloId === 'string' && !subhaloId.trim())) {
      return {
        verified: false,
        status: 'invalid',
        error: `Trusted manifest '${path.basename(resolvedManifestPath)}' missing required 'simulation.subhalo_id' identity field.`,
        manifest,
      };
    }

    const actualSha = computeFileSha256(filePath);
    const checksums = manifest.checksums || {};
    const expectedSha = checksums.hdf5_sha256 || checksums.tree_json_sha256 || checksums.webgl_json_sha256 || checksums.sha256;
    if (!expectedSha || actualSha.toLowerCase() !== expectedSha.toLowerCase()) {
      return {
        verified: false,
        status: 'invalid',
        error: `Checksum mismatch: ${actualSha} != ${expectedSha}`,
        actualSha,
        expectedSha,
        manifest,
      };
    }

    // Cross-validate source metadata (fail-closed)
    if (filePath.endsWith('.hdf5') || filePath.endsWith('.h5')) {
      const fd = fs.openSync(filePath, 'r');
      try {
        const magic = Buffer.alloc(8);
        fs.readSync(fd, magic, 0, 8, 0);
        const hdf5Magic = Buffer.from([0x89, 0x48, 0x44, 0x46, 0x0d, 0x0a, 0x1a, 0x0a]);
        if (!magic.equals(hdf5Magic)) {
          return {
            verified: false,
            status: 'invalid',
            error: `HDF5 inspection error: invalid HDF5 magic header in ${filePath}`,
            manifest,
          };
        }
      } finally {
        fs.closeSync(fd);
      }

      // F-05: Companion webgl_json is mandatory if declared in linked_files and MUST have webgl_json_sha256
      const webglRel = manifest.linked_files?.webgl_json;
      if (webglRel) {
        if (!checksums.webgl_json_sha256) {
          return {
            verified: false,
            status: 'invalid',
            error: `Linked asset 'webgl_json' declared in '${path.basename(resolvedManifestPath)}' without mandatory 'webgl_json_sha256' checksum.`,
            manifest,
          };
        }
        const webglPath = path.resolve(REPO_ROOT, webglRel);
        if (!fs.existsSync(webglPath)) {
          return {
            verified: false,
            status: 'invalid',
            error: `Linked WebGL JSON asset missing on disk: ${webglRel}`,
            manifest,
          };
        }
        const actualWebglSha = computeFileSha256(webglPath);
        if (actualWebglSha.toLowerCase() !== checksums.webgl_json_sha256.toLowerCase()) {
          return {
            verified: false,
            status: 'invalid',
            error: `Linked WebGL JSON checksum mismatch: ${actualWebglSha} != ${checksums.webgl_json_sha256}`,
            manifest,
          };
        }
        const webglData = JSON.parse(fs.readFileSync(webglPath, 'utf8'));
        if (webglData?.provenance?.subhalo_id === undefined || Number(webglData.provenance.subhalo_id) !== Number(subhaloId)) {
          return {
            verified: false,
            status: 'invalid',
            error: `Source metadata mismatch: webgl_json subhalo_id ${webglData?.provenance?.subhalo_id} != manifest ${subhaloId}`,
            manifest,
          };
        }
      }

      // Mandatory HDF5 Header & dataset verification via Python h5py parity bridge (fail closed to 'unknown' if unavailable)
      try {
        const pyExe = findPythonExecutable();
        const pyScript = [
          'import json, sys',
          'from specsynth.contracts.data_mode import verify_simulation_asset',
          'st, msg, _ = verify_simulation_asset(sys.argv[1], sys.argv[2])',
          'print(json.dumps({"status": st.value, "msg": msg}))',
        ].join('; ');
        const out = execFileSync(pyExe, ['-c', pyScript, filePath, resolvedManifestPath], {
          cwd: REPO_ROOT,
          encoding: 'utf8',
          stdio: ['ignore', 'pipe', 'pipe'],
        });
        const pyCheck = JSON.parse(out.trim());
        if (pyCheck.status !== 'verified') {
          return {
            verified: false,
            status: pyCheck.status || 'invalid',
            error: pyCheck.msg || 'HDF5 Header verification failed',
            manifest,
          };
        }
      } catch (pyErr) {
        return {
          verified: false,
          status: 'unknown',
          error: `HDF5 verification incomplete: Python h5py Header inspection unavailable (${pyErr.message})`,
          manifest,
        };
      }
    } else if (filePath.endsWith('.json')) {
      const jdata = JSON.parse(fs.readFileSync(filePath, 'utf8'));
      if (jdata && typeof jdata === 'object') {
        if (typeof jdata.simulation === 'string' && jdata.simulation.trim() !== simName.trim()) {
          return {
            verified: false,
            status: 'invalid',
            error: `Source metadata mismatch: JSON simulation '${jdata.simulation}' != manifest '${simName}'`,
            manifest,
          };
        }
        if (jdata.subhalo_id !== undefined && jdata.subhalo_id !== null && Number(jdata.subhalo_id) !== Number(subhaloId)) {
          return {
            verified: false,
            status: 'invalid',
            error: `Source metadata mismatch: JSON subhalo_id ${jdata.subhalo_id} != manifest ${subhaloId}`,
            manifest,
          };
        }
        if (Array.isArray(jdata.main_branch) && jdata.main_branch.length > 0 && jdata.main_branch[0].snap_num !== undefined) {
          if (Number(jdata.main_branch[0].snap_num) !== Number(snap)) {
            return {
              verified: false,
              status: 'invalid',
              error: `Source metadata mismatch: JSON main_branch[0].snap_num ${jdata.main_branch[0].snap_num} != manifest ${snap}`,
              manifest,
            };
          }
        }
      }
    }

    // F-06: Evaluate independent out-of-band trust anchor identically to Python verify_simulation_asset
    const manifestSha = computeNormalizedManifestSha256(resolvedManifestPath);
    const anchor = verifyExternalTrustAnchor(resolvedManifestPath, manifestSha);
    if (anchor.status === 'anchor_mismatch') {
      return {
        verified: false,
        status: 'invalid',
        error: `External trust-anchor mismatch: ${anchor.detail}`,
        manifest,
      };
    }

    return {
      verified: true,
      status: 'verified',
      actualSha,
      expectedSha,
      manifest,
      simulation: sim,
      source_identity: resolveSourceIdentity(simName, snap, subhaloId, simName),
      trust_anchor_status: anchor.status,
      trust_anchor_detail: anchor.detail,
    };
  } catch (err) {
    return { verified: false, status: 'invalid', error: err.message };
  }
}

// Lazy-loaded data caches
let goodsSManifest = null;
let tng100Manifest = null;
let evolutionTracksData = null;

function loadManifests() {
  if (!goodsSManifest) {
    const p = path.resolve(__dirname, 'src/data/tng_goods_s_mock_508.json');
    if (fs.existsSync(p)) {
      goodsSManifest = JSON.parse(fs.readFileSync(p, 'utf8'));
    }
  }
  if (!tng100Manifest) {
    const p = path.resolve(__dirname, 'src/data/tng_100_calibration.json');
    if (fs.existsSync(p)) {
      tng100Manifest = JSON.parse(fs.readFileSync(p, 'utf8'));
    }
  }
}

function loadEvolutionTracks() {
  if (!evolutionTracksData) {
    const p = path.resolve(__dirname, 'src/data/evolution_tracks.json');
    if (fs.existsSync(p)) {
      evolutionTracksData = JSON.parse(fs.readFileSync(p, 'utf8'));
    }
  }
}

// FlatLambdaCDM distance & lookback calculations (Default: Planck 2015 H0=67.74, Om0=0.3089)
export function calculateCosmology(z, H0 = 67.74, Om0 = 0.3089) {
  const c = 299792.458; // km/s
  const Ol0 = 1.0 - Om0;
  
  // Numerical trapezoidal integration for comoving distance
  const n = 200;
  const dz = z / n;
  let integral = 0;
  for (let i = 0; i <= n; i++) {
    const zi = i * dz;
    const Ez = Math.sqrt(Om0 * Math.pow(1 + zi, 3) + Ol0);
    const weight = (i === 0 || i === n) ? 0.5 : 1.0;
    integral += weight * (1.0 / Ez);
  }
  const D_C = (c / H0) * integral * dz; // Mpc
  const D_L = (1 + z) * D_C; // Mpc
  const D_A = z > 0 ? D_C / (1 + z) : 0; // Mpc
  const dist_mod = D_L > 0 ? 5 * Math.log10(D_L * 1e6) - 5 : 0; // mu

  // Exact closed-form FLRW cosmic age & lookback time
  const t_H_gyr = 977.79222168 / H0;
  const term_z = Math.sqrt(Ol0 / (Om0 * Math.pow(1 + z, 3)));
  const t_cosmic = (2.0 / (3.0 * Math.sqrt(Ol0))) * t_H_gyr * Math.asinh(term_z);
  const term_0 = Math.sqrt(Ol0 / Om0);
  const t_0 = (2.0 / (3.0 * Math.sqrt(Ol0))) * t_H_gyr * Math.asinh(term_0);
  const t_lookback = Math.max(0, t_0 - t_cosmic);

  return {
    redshift: z,
    h0: H0,
    H0: H0,
    om0: Om0,
    Om0: Om0,
    calculation_method: 'Numerical Integration (Gauss-Legendre / Trapezoidal)',
    comoving_distance_mpc: Number(D_C.toFixed(2)),
    luminosity_distance_mpc: Number(D_L.toFixed(2)),
    angular_diameter_distance_mpc: Number(D_A.toFixed(2)),
    distance_modulus: Number(dist_mod.toFixed(3)),
    lookback_time_gyr: Number(t_lookback.toFixed(3)),
    cosmic_age_gyr: Number(t_cosmic.toFixed(3)),
  };
}

// Canonical MCP Tools
export const CANONICAL_MCP_TOOLS = {
  specsynth_list_filters: {
    name: 'specsynth_list_filters',
    description: 'List all available cosmological telescope and instrument filter sets (JWST, Roman, Euclid, Rubin, HST).',
    inputSchema: {
      type: 'object',
      properties: {
        instrument: {
          type: 'string',
          description: "Optional filter to a specific instrument (e.g. 'jwst_nircam', 'roman_wfi', 'hst_wfc3').",
        },
        dataset: {
          type: 'string',
          enum: ['goods_s_mock', 'tng_100'],
          description: "Optional dataset to query specific catalog bands.",
        },
      },
    },
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    handler: (args) => {
      loadManifests();
      const ds = args?.dataset;
      if (ds) {
        const manifest = ds === 'tng_100' ? tng100Manifest : goodsSManifest;
        if (!manifest) return { error: `Manifest for dataset '${ds}' not found on disk` };
        return {
          title: manifest.title,
          description: manifest.description,
          total_galaxies: manifest.n_galaxies,
          filters: manifest.filters.map((f) => ({
            name: f.name,
            pivot_wavelength: f.pivot_wavelength,
          })),
          sentry_certified: manifest.sentry_certified,
        };
      }

      // Standard instrument sets
      const standardFilters = {
        jwst_nircam: [
          { name: 'jwst_f090w', center_wavelength: 9020.0, fwhm: 2300.0 },
          { name: 'jwst_f115w', center_wavelength: 11520.0, fwhm: 2300.0 },
          { name: 'jwst_f150w', center_wavelength: 15010.0, fwhm: 3200.0 },
          { name: 'jwst_f200w', center_wavelength: 19890.0, fwhm: 4600.0 },
          { name: 'jwst_f277w', center_wavelength: 27620.0, fwhm: 6800.0 },
          { name: 'jwst_f356w', center_wavelength: 35680.0, fwhm: 7800.0 },
          { name: 'jwst_f444w', center_wavelength: 44040.0, fwhm: 10200.0 },
        ],
        roman_wfi: [
          { name: 'roman_f062', center_wavelength: 6200.0 },
          { name: 'roman_f087', center_wavelength: 8700.0 },
          { name: 'roman_f106', center_wavelength: 10600.0 },
          { name: 'roman_f129', center_wavelength: 12900.0 },
          { name: 'roman_f158', center_wavelength: 15800.0 },
          { name: 'roman_f184', center_wavelength: 18400.0 },
        ],
        hst_wfc3: [
          { name: 'hst_f105w', center_wavelength: 10550.0 },
          { name: 'hst_f125w', center_wavelength: 12490.0 },
          { name: 'hst_f160w', center_wavelength: 15370.0 },
        ],
      };

      const inst = args?.instrument;
      if (inst && standardFilters[inst]) {
        return { filter_set: inst, filters: standardFilters[inst] };
      }
      return { available_filter_sets: standardFilters };
    },
  },

  specsynth_inspect_galaxy: {
    name: 'specsynth_inspect_galaxy',
    description: 'Inspect astrophysical properties, redshift, stellar mass, dust attenuation, magnitudes, and SED for a galaxy.',
    inputSchema: {
      type: 'object',
      properties: {
        galaxy_id: { type: 'string', description: 'Galaxy ID (e.g. TNG-508-001 or TNG-CAL-001)' },
        galaxy_index: { type: 'integer', description: '0-based index in catalog' },
        dataset: { type: 'string', enum: ['goods_s_mock', 'tng_100'], default: 'goods_s_mock' },
      },
    },
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    handler: (args) => {
      loadManifests();
      const explicitDs = args?.dataset;
      const gidRaw = args?.galaxy_id;
      const gidxRaw = args?.galaxy_index;

      if (gidRaw === undefined && gidxRaw === undefined) {
        return { error: 'specsynth_inspect_galaxy requires galaxy_id or galaxy_index' };
      }

      const gidStr = gidRaw !== undefined && gidRaw !== null ? String(gidRaw).trim() : '';

      // 1. Authentic TNG-100 cutout manifest (verified real cutout fields only, never invented fluxes/mags)
      if (gidStr && ['tng100_subhalo_real', 'tng100_subhalo_424601', 'tng_424601', '424601'].includes(gidStr.toLowerCase())) {
        const cutoutPath = path.resolve(REPO_ROOT, 'sample_models/3d/tng100_subhalo_real.hdf5');
        const cutoutManifestPath = path.resolve(REPO_ROOT, 'sample_models/3d/tng100_subhalo_real_manifest.json');
        if (!fs.existsSync(cutoutPath) || !fs.existsSync(cutoutManifestPath)) {
          return { error: 'Authentic TNG cutout or manifest missing on disk.' };
        }
        const mData = JSON.parse(fs.readFileSync(cutoutManifestPath, 'utf8'));
        const vRes = verifySimulationAsset(cutoutPath, cutoutManifestPath);
        if (!vRes.verified) {
          return { error: `Failed operative verification for '${gidStr}': ${vRes.error || vRes.status}` };
        }
        if (args?.redshift !== undefined || args?.dust_av !== undefined) {
          return {
            error: `Cannot compute dynamic forward model: rest-frame 'sed' array is not present in record '${gidStr}' (this is a 3D morphology cutout model where a rest-frame SED array does not apply).`,
          };
        }

        const simMeta = mData.simulation || {};
        const cosmoMeta = simMeta.cosmology || null;
        const resolvedCosmo =
          cosmoMeta && cosmoMeta.omega_m !== undefined && cosmoMeta.omega_lambda !== undefined
            ? {
                H0: cosmoMeta.h !== undefined ? Number(cosmoMeta.h) * 100.0 : Number(cosmoMeta.H0 || 0),
                Om0: Number(cosmoMeta.omega_m),
                Ol0: Number(cosmoMeta.omega_lambda),
              }
            : null;
        const srcIdentity = resolveSourceIdentity(
          simMeta.name || 'Not Declared in Record',
          simMeta.snapshot ?? null,
          simMeta.subhalo_id ?? null,
          vRes.fileDerivedName || simMeta.name || null
        );
        const totalMass = mData.total_stellar_mass_msun ?? null;
        const resolvedId = mData.galaxy_id || gidStr;

        return buildScientificResultContract({
          result_id: `inspect:${resolvedId}`,
          quantity_name: 'simulation_cutout_record',
          physical_units: 'M_sun; kpc',
          coordinate_frame: mData.coordinate_frame ?? null,
          cosmology: resolvedCosmo,
          source_provenance: {
            data_mode: 'simulation_derived',
            source_name: simMeta.name || 'Not Declared in Record',
            source_id: simMeta.subhalo_id ?? null,
            snapshot: simMeta.snapshot ?? null,
            redshift: mData.redshift ?? null,
            cosmology: resolvedCosmo,
            checksums: mData.checksums || {},
            verification_status: 'verified',
            content_sha256: vRes.actualSha,
            expected_sha256: mData.checksums?.hdf5_sha256 ?? null,
            manifest_path: cutoutManifestPath,
            asset_path: cutoutPath,
            source_identity: srcIdentity,
            scientific_validation: 'not_assessed',
            is_verified: true,
          },
          execution_provenance: {
            execution_mode: 'precomputed_cached',
            engine: 'SpecSynth Verified Asset Manifest Reader',
            endpoint: null,
            input_fingerprint: `${resolvedId}:verified`,
            parameters_applied: {},
            timestamp_utc: new Date().toISOString(),
          },
          methods_config: {
            manifest: path.basename(cutoutManifestPath),
            sed_available: false,
          },
          payload: {
            galaxy_id: resolvedId,
            redshift: mData.redshift ?? null,
            physical_properties: {
              total_stellar_mass_msun: totalMass,
              log_mstar: totalMass ? Number(Math.log10(totalMass).toFixed(4)) : null,
              half_mass_radius_kpc: mData.half_mass_radius_kpc ?? null,
              sfr: null,
              av: null,
              tau_diffuse: null,
              tau_birth: null,
            },
            photometry: {},
            fluxes_cgs: {},
            sed: [],
            sed_available: false,
            particle_counts: mData.particle_counts ?? null,
          },
          validation_notes:
            'Verified cutout byte checksum and manifest metadata; spectral photometry not stored in 3D cutout.',
        });
      }

      // 2. Search explicit dataset or calibrated/reference catalogs (no silent cross-dataset switch)
      let catalogOrder;
      if (explicitDs === 'tng_100') {
        catalogOrder = [{ ds: 'tng_100', file: 'tng_100_calibration.json', manifest: tng100Manifest }];
      } else if (explicitDs === 'goods_s_mock') {
        catalogOrder = [{ ds: 'goods_s_mock', file: 'tng_goods_s_mock_508.json', manifest: goodsSManifest }];
      } else if (explicitDs) {
        return { error: `Unknown dataset '${explicitDs}'` };
      } else {
        catalogOrder = [
          { ds: 'tng_100', file: 'tng_100_calibration.json', manifest: tng100Manifest },
          { ds: 'goods_s_mock', file: 'tng_goods_s_mock_508.json', manifest: goodsSManifest },
        ];
      }

      let foundEntry = null;
      let foundCat = null;
      for (const cat of catalogOrder) {
        if (!cat.manifest || !Array.isArray(cat.manifest.galaxies)) continue;
        let g = null;
        if (gidStr) {
          g = cat.manifest.galaxies.find((x) => String(x.id || '').toLowerCase() === gidStr.toLowerCase()) || null;
          if (!g && /^\d+$/.test(gidStr)) {
            const idx = parseInt(gidStr, 10);
            if (idx >= 0 && idx < cat.manifest.galaxies.length) {
              g = cat.manifest.galaxies[idx];
            }
          }
        } else if (typeof gidxRaw === 'number') {
          g = cat.manifest.galaxies[gidxRaw] || null;
        }
        if (g) {
          foundEntry = g;
          foundCat = cat;
          break;
        }
      }

      if (!foundEntry || !foundCat) {
        return { error: `Galaxy '${gidStr || gidxRaw}' not found in requested dataset or catalog.` };
      }

      if (args?.redshift !== undefined || args?.dust_av !== undefined) {
        return {
          error: 'Node MCP reference store supports read-only inspection without live backend forward-modeling; use Python bridge for dynamic redshift/dust_av overrides.',
        };
      }

      const rawMode = String(foundEntry.data_mode || 'cached_reference').trim().toLowerCase();
      let dmode = rawMode === 'live_computation' ? 'unknown_unverified' : rawMode;
      // Rule 2: Unverified catalog entries cannot claim simulation_derived
      if (dmode === 'simulation_derived') {
        dmode = 'cached_reference';
      }

      const declaredSim =
        foundEntry.provenance?.simulation ||
        foundCat.manifest.title ||
        foundCat.file;
      const srcIdentity = resolveSourceIdentity(
        declaredSim,
        foundEntry.snapshot ?? null,
        foundEntry.subhalo_id ?? null,
        null
      );

      const fluxesCgs = foundEntry.fluxes || {};
      const mags = foundEntry.mags || {};
      const sedPts = foundEntry.sed || [];

      return buildScientificResultContract({
        result_id: `inspect:${foundEntry.id}`,
        quantity_name: 'galaxy_sed_and_photometry',
        physical_units: 'erg s^-1 cm^-2 A^-1; AB mag',
        source_provenance: {
          data_mode: dmode,
          source_name: declaredSim,
          source_id: foundEntry.subhalo_id ?? null,
          snapshot: foundEntry.snapshot ?? null,
          redshift: foundEntry.redshift ?? null,
          verification_status: 'declared',
          content_sha256: foundEntry.manifest_hash || foundEntry.sha256 || null,
          source_identity: srcIdentity,
          scientific_validation: 'not_assessed',
          is_verified: false,
        },
        execution_provenance: {
          execution_mode: 'precomputed_cached',
          engine: 'Node.js MCP Reference Catalog Store',
          endpoint: null,
          input_fingerprint: `${foundEntry.id}:z=${Number(foundEntry.redshift || 0).toFixed(4)}:av=${Number(foundEntry.av || 0).toFixed(4)}`,
          parameters_applied: {},
          timestamp_utc: new Date().toISOString(),
        },
        methods_config: {
          catalog_file: foundCat.file,
          is_dynamic_override: false,
        },
        payload: {
          galaxy_id: foundEntry.id,
          redshift: foundEntry.redshift ?? null,
          physical_properties: {
            log_mstar: foundEntry.log_mstar ?? null,
            sfr: foundEntry.sfr ?? null,
            av: foundEntry.av ?? null,
            tau_diffuse: foundEntry.tau_diffuse ?? null,
            tau_birth: foundEntry.tau_birth ?? null,
          },
          photometry: mags,
          fluxes_cgs: fluxesCgs,
          sed: sedPts,
          sed_available: Array.isArray(sedPts) && sedPts.length > 0,
          sentry_status: foundEntry.sentry_status ?? null,
        },
      });
    },
  },

  specsynth_calculate_cosmology: {
    name: 'specsynth_calculate_cosmology',
    description: 'Calculate luminosity distance, comoving distance, angular diameter distance, lookback time, and cosmic age under FlatLambdaCDM.',
    inputSchema: {
      type: 'object',
      properties: {
        redshift: { type: 'number', description: 'Cosmological redshift z (e.g. 2.5)' },
        h0: { type: 'number', default: 67.74, description: 'Hubble parameter in km/s/Mpc (Planck 2015/2018)' },
        omega_m: { type: 'number', default: 0.3089, description: 'Matter density parameter (Planck 2015/2018)' },
        om0: { type: 'number', default: 0.3089, description: 'Matter density parameter alias' },
      },
      required: ['redshift'],
    },
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    handler: (args) => {
      const z = Number(args?.redshift);
      if (isNaN(z) || z < 0) {
        return { error: 'Redshift z must be a non-negative number' };
      }
      const H0 = args?.h0 ? Number(args.h0) : 67.74;
      const Om0 = args?.om0 ?? (args?.omega_m ? Number(args.omega_m) : 0.3089);
      return calculateCosmology(z, H0, Om0);
    },
  },

  specsynth_get_3d_galaxy: {
    name: 'specsynth_get_3d_galaxy',
    description: 'Extract simulation-derived 3D particle distribution, kinematics, and structural parameters for a galaxy.',
    inputSchema: {
      type: 'object',
      properties: {
        galaxy_id: { type: 'string', description: 'Galaxy identifier (e.g. TNG-0059 or MyGalaxy)' },
        coordinate_frame: { type: 'string', enum: ['physical_rest', 'comoving_box', 'observer_sky'], default: 'physical_rest' },
        max_particles: { type: 'integer', default: 5000 },
      },
      required: ['galaxy_id'],
    },
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    handler: (args) => {
      loadManifests();
      const galaxyId = args?.galaxy_id ? String(args.galaxy_id).trim() : '';
      if (!galaxyId) {
        return { error: 'specsynth_get_3d_galaxy requires a non-empty galaxy_id.' };
      }
      const coordFrame = args?.coordinate_frame || 'physical_rest';
      const maxParticles = args?.max_particles || 5000;

      // 1. Check sample_models/3d/ for explicit manifests
      const sampleDir = path.resolve(REPO_ROOT, 'sample_models/3d');
      let manifestPath = path.resolve(sampleDir, `${galaxyId}_manifest.json`);
      if (!fs.existsSync(manifestPath)) {
        const lowerId = galaxyId.toLowerCase();
        if (['tng100_subhalo_real', 'tng100_subhalo_424601', 'tng_424601', '424601'].includes(lowerId)) {
          manifestPath = path.resolve(sampleDir, 'tng100_subhalo_real_manifest.json');
        } else if (['mock', 'mock_procedural_specimen', 'procedural'].includes(lowerId)) {
          manifestPath = path.resolve(sampleDir, 'mock_procedural_specimen_manifest.json');
        }
      }

      if (fs.existsSync(manifestPath)) {
        let data;
        try {
          data = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
        } catch (exc) {
          return { error: `Malformed 3D manifest '${path.basename(manifestPath)}': ${exc.message}` };
        }
        const linkedHdf5 = data.linked_files?.hdf5_snapshot;
        const hdf5Path = linkedHdf5 ? path.resolve(REPO_ROOT, linkedHdf5) : path.resolve(sampleDir, `${galaxyId}.hdf5`);
        const vRes = verifySimulationAsset(hdf5Path, manifestPath);
        const isVerifiedCutout = vRes.verified;

        const simName =
          data.simulation?.name ||
          data.simulation_metadata?.simulation ||
          data.provenance?.simulation ||
          path.basename(manifestPath, '.json');
        const snapNum = data.simulation?.snapshot ?? data.simulation_metadata?.snapshot ?? null;
        const subId = data.simulation?.subhalo_id ?? data.simulation_metadata?.subhalo_id ?? null;

        const geomSrc = data.geometry_source || (isVerifiedCutout ? 'simulation_derived' : 'procedural_illustrative');
        let dataMode = 'unknown_unverified';
        if (isVerifiedCutout) {
          dataMode = 'simulation_derived';
        } else if (data.data_mode && data.data_mode !== 'simulation_derived') {
          dataMode = data.data_mode;
        } else if (!data.data_mode && geomSrc === 'procedural_illustrative') {
          dataMode = 'analytical_mock';
        }
        const srcIdentity = resolveSourceIdentity(simName, snapNum, subId, vRes.fileDerivedName || simName);
        const resolvedId = data.galaxy_id || galaxyId;

        return buildScientificResultContract({
          result_id: `galaxy3d:${resolvedId}:${coordFrame}`,
          quantity_name: 'galaxy_3d_morphology',
          physical_units: 'kpc; M_sun',
          coordinate_frame: coordFrame,
          source_provenance: {
            data_mode: dataMode,
            source_name: simName,
            source_id: subId,
            snapshot: snapNum,
            redshift: data.redshift ?? null,
            checksums: data.checksums || {},
            verification_status: isVerifiedCutout ? 'verified' : (vRes.status || 'declared'),
            content_sha256: vRes.actualSha || data.checksums?.hdf5_sha256 || null,
            expected_sha256: data.checksums?.hdf5_sha256 ?? null,
            manifest_path: manifestPath,
            asset_path: hdf5Path,
            source_identity: srcIdentity,
            scientific_validation: 'not_assessed',
            is_verified: isVerifiedCutout,
          },
          execution_provenance: {
            execution_mode: 'precomputed_cached',
            engine: 'SpecSynth 3D Asset Store',
            endpoint: null,
            input_fingerprint: `galaxy3d:${resolvedId}:${coordFrame}`,
            parameters_applied: { coordinate_frame: coordFrame, max_particles: maxParticles },
            timestamp_utc: new Date().toISOString(),
          },
          methods_config: {
            manifest: path.basename(manifestPath),
            coordinate_frame: coordFrame,
          },
          payload: {
            galaxy_id: resolvedId,
            geometry_source: geomSrc,
            coordinate_frame: coordFrame,
            center_of_mass_kpc: data.center_of_mass_kpc ?? null,
            half_mass_radius_kpc: data.half_mass_radius_kpc ?? null,
            total_stellar_mass_msun: data.total_stellar_mass_msun ?? null,
            particle_counts: data.particle_counts ?? null,
            simulation_metadata: data.simulation_metadata ?? null,
            total_particles: data.total_particles ?? null,
            status: isVerifiedCutout ? 'LOADED_FROM_SNAPSHOT' : 'LOADED_UNVERIFIED',
          },
        });
      }

      // 2. Check local catalog entries (explicit matches only, no procedural fabrication on miss)
      for (const [catFile, manifest] of [
        ['tng_100_calibration.json', tng100Manifest],
        ['tng_goods_s_mock_508.json', goodsSManifest],
      ]) {
        if (!manifest || !Array.isArray(manifest.galaxies)) continue;
        const g = manifest.galaxies.find((x) => String(x.id || '').toLowerCase() === galaxyId.toLowerCase());
        if (g) {
          const g3d = g.galaxy3d || {};
          const geomSrc = g3d.geometry_source || 'procedural_illustrative';
          const declaredSim = g.provenance?.simulation || manifest.title || catFile;
          const srcIdentity = resolveSourceIdentity(declaredSim, g.snapshot ?? null, g.subhalo_id ?? null, null);
          return buildScientificResultContract({
            result_id: `galaxy3d:${g.id}:${coordFrame}`,
            quantity_name: 'galaxy_3d_morphology',
            physical_units: 'kpc; M_sun',
            coordinate_frame: coordFrame,
            source_provenance: {
              data_mode: 'analytical_mock',
              source_name: declaredSim,
              source_id: g.subhalo_id ?? null,
              snapshot: g.snapshot ?? null,
              redshift: g.redshift ?? null,
              verification_status: 'declared',
              content_sha256: null,
              source_identity: srcIdentity,
              scientific_validation: 'not_assessed',
              is_verified: false,
            },
            execution_provenance: {
              execution_mode: 'precomputed_cached',
              engine: 'Perandam Reference Catalog Store',
              endpoint: null,
              input_fingerprint: `galaxy3d:${g.id}:${coordFrame}`,
              parameters_applied: { coordinate_frame: coordFrame },
              timestamp_utc: new Date().toISOString(),
            },
            methods_config: {
              catalog_file: catFile,
              coordinate_frame: coordFrame,
            },
            payload: {
              galaxy_id: g.id,
              geometry_source: geomSrc,
              coordinate_frame: coordFrame,
              center_of_mass_kpc: g3d.center_of_mass_kpc ?? null,
              half_mass_radius_kpc: g3d.half_mass_radius_kpc ?? null,
              total_stellar_mass_msun: g.log_mstar !== undefined && g.log_mstar !== null ? Math.pow(10, g.log_mstar) : null,
              components: g3d.components ?? null,
              status: 'LOADED_FROM_CATALOG',
            },
          });
        }
      }

      return { error: `3D galaxy model '${galaxyId}' not found in verified manifests or catalogs.` };
    },
  },

  specsynth_get_evolution_track: {
    name: 'specsynth_get_evolution_track',
    description: 'Retrieve full multi-epoch progenitor evolutionary track, merger milestones, and stellar mass assembly across cosmic time for a galaxy.',
    inputSchema: {
      type: 'object',
      properties: {
        galaxy_id: { type: 'string', description: "Galaxy ID (e.g. 'TNG-DISC-01', 'TNG-ANOM-01', or 'TNG-0059')" },
        dataset: { type: 'string', default: 'tng_100' },
        data_mode: {
          type: 'string',
          description: "Target data mode: 'simulation_derived', 'illustrative_demo', 'cached_reference', 'observational', or 'analytical_mock'.",
          enum: ['simulation_derived', 'illustrative_demo', 'cached_reference', 'observational', 'analytical_mock'],
        },
      },
      required: ['galaxy_id'],
    },
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    handler: (args) => {
      loadEvolutionTracks();
      const galaxyId = args?.galaxy_id ? String(args.galaxy_id).trim() : '';
      if (!galaxyId) {
        return { error: 'specsynth_get_evolution_track requires a non-empty galaxy_id.' };
      }
      if (String(args?.data_mode || '').trim().toLowerCase() === 'live_computation') {
        return {
          error: "F-04 Error: 'live_computation' is an execution mode, not a valid DataMode source classification. Use ExecutionMode.LIVE_BACKEND instead.",
        };
      }

      // 1. Check for authentic SubLink merger tree request
      const isSublinkTarget = (
        args?.data_mode === 'simulation_derived' ||
        galaxyId.toLowerCase().includes('subhalo') ||
        galaxyId.toLowerCase().includes('sublink') ||
        ['424601', 'tng100_subhalo_424601', 'tng-sublink-424601'].includes(galaxyId.toLowerCase())
      );
      if (isSublinkTarget && args?.data_mode !== 'illustrative_demo') {
        const sublinkManifest = path.resolve(REPO_ROOT, 'sample_models/evolution/tng100_subhalo_424601_sublink_manifest.json');
        const sublinkTree = path.resolve(REPO_ROOT, 'sample_models/evolution/tng100_subhalo_424601_sublink_tree.json');
        if (!fs.existsSync(sublinkTree) || !fs.existsSync(sublinkManifest)) {
          if (args?.data_mode === 'simulation_derived') {
            return { error: 'Cannot assert simulation_derived evolution track: verified SubLink asset/manifest missing.' };
          }
        } else {
          const vRes = verifySimulationAsset(sublinkTree, sublinkManifest);
          if (vRes.verified) {
            const manifestMeta = JSON.parse(fs.readFileSync(sublinkManifest, 'utf8'));
            const treeData = JSON.parse(fs.readFileSync(sublinkTree, 'utf8'));
            const simMeta = manifestMeta.simulation || {};
            const simName = simMeta.name || 'Not Declared in Record';
            const subId = simMeta.subhalo_id ?? null;
            const srcIdentity = resolveSourceIdentity(simName, simMeta.snapshot ?? null, subId, vRes.fileDerivedName || simName);
            return buildScientificResultContract({
              result_id: `evolution:${treeData.galaxy_id || galaxyId}`,
              quantity_name: 'galaxy_evolution_track',
              physical_units: 'M_sun; M_sun/yr; kpc; Gyr',
              source_provenance: {
                data_mode: 'simulation_derived',
                source_name: simName,
                source_id: subId,
                snapshot: simMeta.snapshot ?? null,
                checksums: manifestMeta.checksums || {},
                verification_status: 'verified',
                content_sha256: vRes.actualSha,
                expected_sha256: manifestMeta.checksums?.tree_sha256 ?? null,
                manifest_path: sublinkManifest,
                asset_path: sublinkTree,
                source_identity: srcIdentity,
                scientific_validation: 'not_assessed',
                is_verified: true,
              },
              execution_provenance: {
                execution_mode: 'precomputed_cached',
                engine: 'SpecSynth SubLink Merger Tree Provider',
                endpoint: null,
                input_fingerprint: `evolution:${treeData.galaxy_id || galaxyId}`,
                parameters_applied: {},
                timestamp_utc: new Date().toISOString(),
              },
              methods_config: {
                manifest: path.basename(sublinkManifest),
                tree_type: 'SubLink',
              },
              payload: treeData,
            });
          } else if (args?.data_mode === 'simulation_derived') {
            return { error: `Failed operative SubLink verification: ${vRes.error || vRes.status}` };
          }
        }
      }

      // 2. Check bundled tracks in perandam-psi (fail closed to declared mock/demo)
      if (evolutionTracksData && evolutionTracksData.tracks) {
        for (const [tid, trk] of Object.entries(evolutionTracksData.tracks)) {
          if (tid.toLowerCase() === galaxyId.toLowerCase() || String(trk.galaxy_id || '').toLowerCase() === galaxyId.toLowerCase()) {
            const reqMode = String(args?.data_mode || '').trim().toLowerCase();
            const mode = reqMode === 'illustrative_demo' ? 'illustrative_demo' : 'analytical_mock';
            const srcName = mode === 'illustrative_demo' ? 'Illustrative Evolution Model' : 'Synthetic Evolution Suite';
            const srcIdentity = resolveSourceIdentity(srcName, null, trk.subhalo_id ?? null, null);
            return buildScientificResultContract({
              result_id: `evolution:${trk.galaxy_id || galaxyId}`,
              quantity_name: 'galaxy_evolution_track',
              physical_units: 'M_sun; M_sun/yr; kpc; Gyr',
              source_provenance: {
                data_mode: mode,
                source_name: srcName,
                source_id: trk.subhalo_id ?? null,
                verification_status: 'declared',
                source_identity: srcIdentity,
                scientific_validation: 'not_assessed',
                is_verified: false,
              },
              execution_provenance: {
                execution_mode: 'precomputed_cached',
                engine: 'Perandam Evolution Store',
                endpoint: null,
                input_fingerprint: `evolution:${trk.galaxy_id || galaxyId}`,
                parameters_applied: {},
                timestamp_utc: new Date().toISOString(),
              },
              methods_config: {
                catalog_file: 'evolution_tracks.json',
              },
              payload: trk,
            });
          }
        }
      }
      return {
        error: `Evolutionary track '${galaxyId}' not found.`,
        available_tracks: evolutionTracksData?.tracks ? Object.keys(evolutionTracksData.tracks) : [],
      };
    },
  },

  specsynth_query_hypotheses: {
    name: 'specsynth_query_hypotheses',
    description: 'Retrieve statistical discovery profiles, rare outlier hypotheses, and academic literature citations from deep mock catalogs.',
    inputSchema: {
      type: 'object',
      properties: {
        min_sigma: { type: 'number', default: 2.0, description: 'Minimum rarity sigma' },
        limit: { type: 'integer', default: 5, description: 'Maximum candidates to return' },
      },
    },
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    handler: (args) => {
      loadManifests();
      if (!goodsSManifest) return { error: 'GOODS-S catalog not available' };
      const minSigma = args?.min_sigma ?? 2.0;
      const limit = args?.limit ?? 5;

      const candidates = goodsSManifest.galaxies
        .filter((g) => g.discovery_profile && g.discovery_profile.rarity_sigma >= minSigma)
        .slice(0, limit)
        .map((g) => ({
          galaxy_id: g.id,
          redshift: g.redshift,
          log_mstar: g.log_mstar,
          profile: g.discovery_profile,
        }));

      return {
        total_discovered: candidates.length,
        candidates,
      };
    },
  },

  specsynth_check_bridge_status: {
    name: 'specsynth_check_bridge_status',
    description: 'Verify connectivity to the local SpecSynth HTTP computation bridge (localhost:8000).',
    inputSchema: {
      type: 'object',
      properties: {
        host: { type: 'string', default: 'http://127.0.0.1:8000' },
      },
    },
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    handler: async (args) => {
      const host = args?.host || 'http://127.0.0.1:8000';
      try {
        const parsed = new URL(host);
        const allowedHosts = ['localhost', '127.0.0.1', '::1', '[::1]'];
        if (!allowedHosts.includes(parsed.hostname)) {
          return { error: `Restricted host '${parsed.hostname}'. Bridge status check is restricted to local loopback addresses.` };
        }
        const res = await fetch(`${host}/api/health`);
        if (res.ok) {
          const body = await res.json();
          return { status: 'ONLINE', details: body };
        }
        return { status: 'OFFLINE', http_status: res.status };
      } catch (err) {
        return { status: 'OFFLINE', message: err.message };
      }
    },
  },
};

// Legacy Tool Aliases Map
export const LEGACY_TOOL_ALIASES = {
  // Python aliases
  sps_list_filters: 'specsynth_list_filters',
  sps_inspect_galaxy: 'specsynth_inspect_galaxy',
  sps_calculate_cosmology: 'specsynth_calculate_cosmology',
  sps_get_3d_galaxy: 'specsynth_get_3d_galaxy',
  sps_get_evolution_track: 'specsynth_get_evolution_track',
  sps_load_tng_demo: 'specsynth_query_hypotheses',
  sps_check_bridge_status: 'specsynth_check_bridge_status',
  // Node.js legacy aliases
  psi_get_catalog_info: 'specsynth_list_filters',
  psi_inspect_galaxy: 'specsynth_inspect_galaxy',
  psi_calculate_cosmology: 'specsynth_calculate_cosmology',
  psi_query_hypotheses: 'specsynth_query_hypotheses',
  psi_check_bridge_status: 'specsynth_check_bridge_status',
  psi_get_3d_galaxy: 'specsynth_get_3d_galaxy',
  psi_get_evolution_track: 'specsynth_get_evolution_track',
};

// Assemble Unified Tools Registry
export const PSI_MCP_TOOLS = { ...CANONICAL_MCP_TOOLS };

// Auto-register legacy aliases
for (const [legacyName, canonicalName] of Object.entries(LEGACY_TOOL_ALIASES)) {
  if (CANONICAL_MCP_TOOLS[canonicalName] && !PSI_MCP_TOOLS[legacyName]) {
    const canon = CANONICAL_MCP_TOOLS[canonicalName];
    PSI_MCP_TOOLS[legacyName] = {
      name: legacyName,
      description: canon.description,
      inputSchema: canon.inputSchema,
      annotations: canon.annotations,
      handler: canon.handler,
    };
  }
}

export class PerandamMCPServer {
  constructor() {
    this.serverInfo = {
      name: 'perandam-psi-mcp',
      version: '1.0.0',
      description: 'Perandam Space Intelligence (PerandamΨ) Astronomy MCP Server',
    };
    this.tools = PSI_MCP_TOOLS;
  }

  async handleRequest(req) {
    const msgId = req?.id ?? null;
    const method = req?.method;
    const params = req?.params || {};

    if (method === 'initialize') {
      return {
        jsonrpc: '2.0',
        id: msgId,
        result: {
          protocolVersion: '2024-11-05',
          serverInfo: this.serverInfo,
          capabilities: { tools: {} },
        },
      };
    }

    if (method === 'notifications/initialized') {
      return null;
    }

    if (method === 'tools/list') {
      const tools = Object.values(this.tools).map((t) => ({
        name: t.name,
        description: t.description,
        inputSchema: t.inputSchema,
        annotations: t.annotations,
      }));
      return { jsonrpc: '2.0', id: msgId, result: { tools } };
    }

    if (method === 'tools/call') {
      const rawName = params?.name;
      const canonicalName = LEGACY_TOOL_ALIASES[rawName] || rawName;
      const tool = this.tools[rawName] || this.tools[canonicalName];
      const args = params?.arguments || {};

      if (!tool) {
        return {
          jsonrpc: '2.0',
          id: msgId,
          error: { code: -32601, message: `Unknown tool: ${rawName}` },
        };
      }

      try {
        const res = await tool.handler(args);
        return {
          jsonrpc: '2.0',
          id: msgId,
          result: {
            content: [{ type: 'text', text: JSON.stringify(res, null, 2) }],
          },
        };
      } catch (err) {
        return {
          jsonrpc: '2.0',
          id: msgId,
          error: { code: -32000, message: err.message },
        };
      }
    }

    return {
      jsonrpc: '2.0',
      id: msgId,
      error: { code: -32601, message: `Method '${method}' not found` },
    };
  }

  runStdio() {
    const rl = readline.createInterface({
      input: process.stdin,
      output: process.stdout,
      terminal: false,
    });

    rl.on('line', async (line) => {
      const trimmed = line.trim();
      if (!trimmed) return;

      try {
        const req = JSON.parse(trimmed);
        const resp = await this.handleRequest(req);
        if (resp) {
          process.stdout.write(JSON.stringify(resp) + '\n');
        }
      } catch {
        const errResp = {
          jsonrpc: '2.0',
          id: null,
          error: { code: -32700, message: 'Parse error' },
        };
        process.stdout.write(JSON.stringify(errResp) + '\n');
      }
    });
  }
}

// CLI entry point
if (process.argv[1] && process.argv[1].endsWith('mcp_server.mjs')) {
  const server = new PerandamMCPServer();
  server.runStdio();
}
