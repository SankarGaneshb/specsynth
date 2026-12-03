import type {
  Galaxy,
  SourceProvenance,
  ExecutionProvenance,
} from '../types/galaxy.ts';
import { normalizeDataMode } from '../types/galaxy.ts';
import {
  buildScientificResultContract,
  type ScientificResultContractObject,
} from './resultContract.mjs';

export interface SourceIdentitySummary {
  canonical_family?: string | null;
  canonical_suite?: string | null;
  snapshot?: number | string | null;
  subhalo_id?: number | string | null;
  documentation_url?: string | null;
  citation?: string | null;
  [key: string]: unknown;
}

export interface ResolvedSourceProvenance extends SourceProvenance {
  source_identity: SourceIdentitySummary | null;
  scientific_validation: string;
}

export type ProvenanceExportManifest = ScientificResultContractObject;

/**
 * Single authoritative source-provenance resolver shared by GalaxyInspector,
 * ProvenanceModal, and buildProvenanceExportManifest.
 * Enforces Rule 2 fail-closed: simulation_derived requires verification_status === 'verified',
 * verified_authentic === true, and a non-empty cryptographic SHA-256 digest.
 */
export function resolveSourceProvenance(galaxy: Galaxy): ResolvedSourceProvenance {
  const gProv = galaxy.provenance as any;
  const gSrc = galaxy.source_provenance as any;
  const g3dProv = galaxy.galaxy3d?.provenance as any;

  let rawMode: unknown = gSrc?.data_mode ?? galaxy.data_mode;
  if (
    !rawMode &&
    (galaxy.is_synthetic_scenario || galaxy.galaxy3d?.geometry_source === 'procedural_illustrative')
  ) {
    rawMode = 'analytical_mock';
  }
  const normalizedMode = normalizeDataMode(rawMode);

  const verificationStatus: string =
    gSrc?.verification_status || gProv?.verification_status || 'unknown';
  const checksumSha: string | null =
    gSrc?.content_sha256 ||
    gSrc?.checksum_sha256 ||
    gProv?.manifest_hash ||
    g3dProv?.sha256 ||
    gProv?.sha256 ||
    null;
  const hasChecksum = typeof checksumSha === 'string' && checksumSha.trim().length > 0;
  const verifiedAuthentic = Boolean(
    (gSrc?.is_verified === true || gSrc?.verified_authentic === true) &&
      verificationStatus === 'verified' &&
      hasChecksum
  );

  const safeDataMode =
    normalizedMode === 'simulation_derived' && !verifiedAuthentic
      ? 'unknown_unverified'
      : normalizedMode;

  return {
    data_mode: safeDataMode,
    simulation: gSrc?.simulation || gSrc?.source_name || galaxy.provenance?.simulation || gProv?.source_name || null,
    snapshot: gSrc?.snapshot ?? gProv?.snapshot ?? g3dProv?.snapshot ?? null,
    subhalo_id: gSrc?.subhalo_id ?? gSrc?.source_id ?? galaxy.subhalo_id ?? gProv?.subhalo_id ?? null,
    dataset_name:
      gSrc?.dataset_name ||
      galaxy.provenance_type ||
      gProv?.dataset_name ||
      gProv?.dataset ||
      null,
    checksum_sha256: checksumSha,
    content_sha256: gSrc?.content_sha256 || checksumSha || null,
    expected_sha256: gSrc?.expected_sha256 || null,
    verification_status: verificationStatus as any,
    verified_authentic: verifiedAuthentic,
    source_identity: (gSrc?.source_identity || null) as SourceIdentitySummary | null,
    scientific_validation: gSrc?.scientific_validation || 'not_assessed',
  };
}

/**
 * Build an evidence-only canonical ScientificResultContract export for a galaxy payload.
 * Uses resolveSourceProvenance() + buildScientificResultContract() so UI displays,
 * API/MCP contracts, and exported JSON share identical 5-dimension semantics & integrity digests.
 */
export function buildProvenanceExportManifest(
  galaxy: Galaxy,
  activeExecution?: ExecutionProvenance | null
): ProvenanceExportManifest {
  const sourceProv = resolveSourceProvenance(galaxy);
  const recordedExec: ExecutionProvenance | null = activeExecution || galaxy.execution_provenance || null;

  const g3d = galaxy.galaxy3d as any;
  const starCount =
    galaxy.galaxy3d?.particles?.star?.coordinates_kpc?.length ??
    (g3d?.components?.star?.count as number | undefined);
  const gasCount =
    galaxy.galaxy3d?.particles?.gas?.coordinates_kpc?.length ??
    (g3d?.components?.gas?.count as number | undefined);
  const dmCount =
    galaxy.galaxy3d?.particles?.dark_matter?.coordinates_kpc?.length ??
    (g3d?.components?.dark_matter?.count as number | undefined);

  const coordinateFrame: string | null =
    (g3d?.coordinate_frame as string | undefined) || null;

  const cosmology = galaxy.provenance?.cosmology
    ? {
        H0: (galaxy.provenance.cosmology as any)?.h0 ?? (galaxy.provenance.cosmology as any)?.H0 ?? null,
        Om0: (galaxy.provenance.cosmology as any)?.om0 ?? (galaxy.provenance.cosmology as any)?.Om0 ?? null,
        Ol0: (galaxy.provenance.cosmology as any)?.ol0 ?? (galaxy.provenance.cosmology as any)?.Ol0 ?? null,
      }
    : null;

  return buildScientificResultContract({
    result_id: `export:${galaxy.id}`,
    quantity_name: 'galaxy_scientific_record',
    physical_units: 'M_sun; uJy; AB mag; erg s^-1 cm^-2 A^-1',
    coordinate_frame: coordinateFrame,
    cosmology,
    source_provenance: {
      data_mode: sourceProv.data_mode,
      source_name: sourceProv.simulation || 'Not Declared in Record',
      source_id: sourceProv.subhalo_id ?? null,
      snapshot: sourceProv.snapshot ?? null,
      redshift: galaxy.redshift ?? null,
      cosmology,
      checksums: (galaxy.source_provenance as any)?.checksums ?? {},
      verification_status: sourceProv.verification_status || 'unknown',
      content_sha256: sourceProv.content_sha256 || sourceProv.checksum_sha256 || null,
      expected_sha256: sourceProv.expected_sha256 ?? null,
      manifest_path: (galaxy.source_provenance as any)?.manifest_path ?? null,
      asset_path: (galaxy.source_provenance as any)?.asset_path ?? null,
      source_identity: sourceProv.source_identity || {
        canonical_family: sourceProv.simulation || 'Not Declared in Record',
        canonical_suite: null,
        snapshot: sourceProv.snapshot ?? null,
        subhalo_id: sourceProv.subhalo_id ?? null,
        declared_identity: sourceProv.simulation || 'Not Declared in Record',
        file_derived_identity: null,
        identity_conflict: false,
        conflict_details: null,
        documentation_url: null,
        citation: null,
        release_notes_url: null,
        troubleshooting_url: null,
      },
      scientific_validation: sourceProv.scientific_validation,
      is_verified: sourceProv.verified_authentic,
      verified_authentic: sourceProv.verified_authentic,
      dataset_name: sourceProv.dataset_name ?? null,
    },
    execution_provenance: recordedExec
      ? {
          execution_mode: recordedExec.execution_mode,
          engine: (recordedExec as any).engine || recordedExec.executor,
          engine_version: (recordedExec as any).engine_version || '1.0.0',
          endpoint: (recordedExec as any).endpoint ?? recordedExec.backend_url ?? null,
          request_id: recordedExec.request_id ?? null,
          input_fingerprint: recordedExec.input_fingerprint ?? null,
          parameters_applied: recordedExec.parameters_applied || {},
          latency_ms: recordedExec.latency_ms ?? null,
          timestamp_utc: recordedExec.timestamp_utc || null,
        }
      : null,
    methods_config: {
      dataset_name: sourceProv.dataset_name ?? null,
      is_dynamic_override: Boolean(recordedExec?.is_dynamic_override),
      parameters_applied: recordedExec?.parameters_applied || {},
    },
    payload: {
      galaxy_id: galaxy.id,
      redshift: galaxy.redshift ?? null,
      dataset_name: sourceProv.dataset_name ?? null,
      particle_accounting: {
        star_particles: starCount ?? null,
        gas_particles: gasCount ?? null,
        dark_matter_particles: dmCount ?? null,
        coordinate_frame: coordinateFrame ?? 'Not Declared in Record',
      },
      sentry_status: galaxy.sentry_status ?? null,
    },
    scientific_validation: sourceProv.scientific_validation,
    validation_notes:
      'Strict non-promotion invariant enforced: source identity, verification, data classification, execution provenance, and scientific validation are tracked independently.',
  });
}
