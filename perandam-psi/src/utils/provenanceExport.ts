import type {
  Galaxy,
  DataMode,
  ExecutionMode,
  SourceProvenance,
  ExecutionProvenance,
} from '../types/galaxy.ts';
import { normalizeDataMode } from '../types/galaxy.ts';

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

export interface ProvenanceExportManifest {
  schema_version: string;
  galaxy_id: string;
  dimensions: {
    source_identity: SourceIdentitySummary;
    source_verification: string;
    data_classification: DataMode;
    execution_provenance: {
      execution_mode: ExecutionMode;
      executor: string;
      backend_url: string | null;
      latency_ms: number | null;
      timestamp_utc: string | null;
      is_dynamic_override: boolean;
      parameters_applied: Record<string, unknown>;
    } | null;
    scientific_validation: string;
  };
  source_provenance: {
    data_mode: DataMode;
    simulation: string;
    snapshot: number | string;
    subhalo_id: number | string;
    dataset_name: string;
    checksum_sha256: string;
    verification_status: string;
    verified_authentic: boolean;
  };
  execution_provenance: Record<string, unknown>;
  cosmology: Record<string, unknown> | string;
  particle_accounting: {
    star_particles: number | string;
    gas_particles: number | string;
    dark_matter_particles: number | string;
    coordinate_frame: string;
  };
  sentry_status: string;
  truth_in_labeling: string;
}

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
  const normalizedMode: DataMode = normalizeDataMode(rawMode);

  const verificationStatus: string =
    gSrc?.verification_status || gProv?.verification_status || 'unknown';
  const checksumSha: string | null =
    gSrc?.checksum_sha256 ||
    gSrc?.content_sha256 ||
    gProv?.manifest_hash ||
    g3dProv?.sha256 ||
    gProv?.sha256 ||
    null;
  const hasChecksum = typeof checksumSha === 'string' && checksumSha.trim().length > 0;
  const verifiedAuthentic = Boolean(
    gSrc?.verified_authentic === true && verificationStatus === 'verified' && hasChecksum
  );

  const safeDataMode: DataMode =
    normalizedMode === 'simulation_derived' && !verifiedAuthentic
      ? 'unknown_unverified'
      : normalizedMode;

  return {
    data_mode: safeDataMode,
    simulation: gSrc?.simulation || galaxy.provenance?.simulation || gProv?.source_name || null,
    snapshot: gSrc?.snapshot ?? gProv?.snapshot ?? g3dProv?.snapshot ?? null,
    subhalo_id: gSrc?.subhalo_id ?? galaxy.subhalo_id ?? gProv?.subhalo_id ?? null,
    dataset_name:
      gSrc?.dataset_name ||
      galaxy.provenance_type ||
      gProv?.dataset_name ||
      gProv?.dataset ||
      null,
    checksum_sha256: checksumSha,
    content_sha256: gSrc?.content_sha256 || null,
    expected_sha256: gSrc?.expected_sha256 || null,
    verification_status: verificationStatus as any,
    verified_authentic: verifiedAuthentic,
    source_identity: (gSrc?.source_identity || null) as SourceIdentitySummary | null,
    scientific_validation: gSrc?.scientific_validation || 'not_assessed',
  };
}

/**
 * Build an evidence-only 5-dimension provenance export manifest for a galaxy payload.
 * Uses resolveSourceProvenance() so UI displays and exported JSON share identical Rule 2 semantics.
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

  return {
    schema_version: '2.0.0',
    galaxy_id: galaxy.id,
    dimensions: {
      source_identity: sourceProv.source_identity || {
        canonical_family: sourceProv.simulation || 'Not Declared in Record',
        snapshot: sourceProv.snapshot ?? null,
        subhalo_id: sourceProv.subhalo_id ?? null,
      },
      source_verification: sourceProv.verification_status || 'unknown',
      data_classification: sourceProv.data_mode,
      execution_provenance: recordedExec
        ? {
            execution_mode: recordedExec.execution_mode,
            executor: recordedExec.executor,
            backend_url: recordedExec.backend_url ?? null,
            latency_ms: recordedExec.latency_ms ?? null,
            timestamp_utc: recordedExec.timestamp_utc || null,
            is_dynamic_override: recordedExec.is_dynamic_override ?? false,
            parameters_applied: recordedExec.parameters_applied || {},
          }
        : null,
      scientific_validation: sourceProv.scientific_validation,
    },
    source_provenance: {
      data_mode: sourceProv.data_mode,
      simulation: sourceProv.simulation || 'Not Declared in Record',
      snapshot: sourceProv.snapshot ?? 'Not Declared in Record',
      subhalo_id: sourceProv.subhalo_id || 'Not Declared in Record',
      dataset_name: sourceProv.dataset_name || 'Not Declared in Record',
      checksum_sha256: sourceProv.checksum_sha256 || 'Not Recorded',
      verification_status: sourceProv.verification_status || 'unknown',
      verified_authentic: Boolean(sourceProv.verified_authentic),
    },
    execution_provenance: recordedExec
      ? {
          execution_mode: recordedExec.execution_mode,
          executor: recordedExec.executor,
          backend_url: recordedExec.backend_url ?? 'Not Recorded',
          latency_ms: recordedExec.latency_ms ?? null,
          timestamp_utc: recordedExec.timestamp_utc || 'Not Recorded',
          is_dynamic_override: recordedExec.is_dynamic_override ?? false,
          parameters_applied: recordedExec.parameters_applied || {},
        }
      : {
          execution_mode: 'Not Recorded',
          executor: 'Not Recorded',
          backend_url: 'Not Recorded',
          latency_ms: null,
          timestamp_utc: 'Not Recorded',
          is_dynamic_override: false,
          parameters_applied: {},
        },
    cosmology: galaxy.provenance?.cosmology
      ? {
          model: 'FlatLambdaCDM',
          H0: (galaxy.provenance.cosmology as any)?.h0 ?? (galaxy.provenance.cosmology as any)?.H0,
          Om0: (galaxy.provenance.cosmology as any)?.om0 ?? (galaxy.provenance.cosmology as any)?.Om0,
          Ol0: (galaxy.provenance.cosmology as any)?.ol0 ?? (galaxy.provenance.cosmology as any)?.Ol0,
          source: (galaxy.provenance as any)?.cosmology_source || 'Declared in Catalog Metadata',
        }
      : 'Not Declared in Record',
    particle_accounting: {
      star_particles: starCount ?? 'Not Declared in Record',
      gas_particles: gasCount ?? 'Not Declared in Record',
      dark_matter_particles: dmCount ?? 'Not Declared in Record',
      coordinate_frame: 'physical_rest (kpc)',
    },
    sentry_status: galaxy.sentry_status || 'Not Recorded',
    truth_in_labeling:
      'Strict non-promotion invariant enforced: source identity, verification, data classification, execution provenance, and scientific validation are tracked independently.',
  };
}
