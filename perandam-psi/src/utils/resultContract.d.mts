import type { DataMode, ExecutionMode, VerificationStatus } from '../types/galaxy.ts';

export interface ScientificResultContractObject {
  schema_version: string;
  result_id: string;
  scientific_meaning: {
    quantity_name: string;
    physical_units: string;
    coordinate_frame: string | null;
    cosmology: Record<string, unknown> | null;
  };
  dimensions: {
    '1_source_identity': Record<string, unknown> | null;
    '2_source_verification': VerificationStatus | string;
    '3_data_classification': DataMode;
    '4_execution_provenance': Record<string, unknown> | null;
    '5_scientific_validation': string;
  };
  source_provenance: Record<string, unknown>;
  execution_provenance: Record<string, unknown> | null;
  methods_config: Record<string, unknown>;
  payload: Record<string, unknown>;
  payload_sha256: string;
  output_sha256: string;
  result_contract_sha256: string;
  uncertainty: {
    status: 'not_estimated' | 'propagated';
    values: Record<string, unknown>;
    method: string | null;
  };
  validation_evidence: {
    status: string;
    notes: string | null;
  };
  reproducibility: {
    package_version: string;
    git_sha: string | null;
    python_version: string | null;
    seed: number | null;
    deterministic: boolean;
    parent_result_sha256: string | null;
    remediation_history: unknown[];
  };
  diagnostics: unknown[];
  remediation_proposals: unknown[];
}

export function sha256HexSync(input: string): string;
export function canonicalJsonStringify(value: unknown): string;
export function computeCanonicalPayloadSha256(payload: Record<string, unknown>): string;
export function computeResultContractSha256(contractEnvelope: Record<string, unknown>): string;
export function buildScientificResultContract(params: {
  result_id: string;
  quantity_name: string;
  physical_units: string;
  coordinate_frame?: string | null;
  cosmology?: Record<string, unknown> | null;
  source_provenance: Record<string, unknown>;
  execution_provenance?: Record<string, unknown> | null;
  methods_config?: Record<string, unknown>;
  payload?: Record<string, unknown>;
  uncertainty?: {
    status?: 'not_estimated' | 'propagated';
    values?: Record<string, unknown>;
    method?: string | null;
  } | null;
  scientific_validation?: string | null;
  validation_notes?: string | null;
  reproducibility?: Record<string, unknown> | null;
  diagnostics?: unknown[];
  remediation_proposals?: unknown[];
  schema_version?: string;
}): ScientificResultContractObject;
export type CanonicalExecutionMode = ExecutionMode;
