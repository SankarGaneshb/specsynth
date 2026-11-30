import React, { useState } from 'react';
import { X, Check, Copy, ShieldCheck, Database, Cpu, Atom, Sparkles, Sliders, Activity, AlertCircle } from 'lucide-react';
import { Galaxy, DataMode, ExecutionMode, SourceProvenance, ExecutionProvenance } from '../types/galaxy';

interface ProvenanceModalProps {
  galaxy: Galaxy | null;
  isOpen: boolean;
  onClose: () => void;
  isConnected?: boolean;
  activeExecution?: ExecutionProvenance;
}

export const ProvenanceModal: React.FC<ProvenanceModalProps> = ({
  galaxy,
  isOpen,
  onClose,
  isConnected = false,
  activeExecution,
}) => {
  const [activeTab, setActiveTab] = useState<'source' | 'execution'>('source');
  const [copied, setCopied] = useState<boolean>(false);

  if (!isOpen || !galaxy) return null;

  // 1. Extract Source Provenance strictly from evidence (never infer verified_authentic or default to cached_reference)
  const gProv = galaxy.provenance as any;
  const gSrc = galaxy.source_provenance as any;
  const sourceProv: SourceProvenance = galaxy.source_provenance || {
    data_mode: galaxy.data_mode || 'unknown_unverified',
    simulation: galaxy.provenance?.simulation || gProv?.source_name || null,
    snapshot: gProv?.snapshot ?? (galaxy.galaxy3d?.provenance?.snapshot ?? null),
    subhalo_id: galaxy.subhalo_id || null,
    dataset_name: galaxy.provenance_type || gProv?.dataset_name || null,
    checksum_sha256: gProv?.manifest_hash || (galaxy.galaxy3d?.provenance as any)?.sha256 || gSrc?.checksum_sha256 || null,
    content_sha256: gSrc?.content_sha256 || null,
    expected_sha256: gSrc?.expected_sha256 || null,
    verification_status: gSrc?.verification_status || gProv?.verification_status || 'unknown',
    verified_authentic: Boolean(gSrc?.verified_authentic === true && gSrc?.verification_status === 'verified'),
  };

  const effectiveSourceMode: DataMode = sourceProv.data_mode || 'unknown_unverified';
  const sourceIdentity = (sourceProv as any).source_identity || null;
  const scientificValidation: string = (sourceProv as any).scientific_validation || 'not_assessed';

  // 2. Extract Execution Provenance strictly from recorded execution metadata (never synthesize timestamps/endpoints/latency)
  const recordedExec: ExecutionProvenance | null = activeExecution || galaxy.execution_provenance || null;
  const effectiveExecMode: ExecutionMode | null = recordedExec?.execution_mode || null;

  // Source Mode Configurations (factual, evidence-scoped descriptions)
  const sourceModeConfig: Record<
    DataMode,
    { label: string; badge: string; bg: string; border: string; text: string; icon: React.ReactNode; desc: string }
  > = {
    simulation_derived: {
      label: 'SIMULATION-DERIVED',
      badge: 'bg-emerald-950/90 text-emerald-300 border-emerald-500/70',
      bg: 'bg-emerald-950/30',
      border: 'border-emerald-700/50',
      text: 'text-emerald-300',
      icon: <Database className="w-4 h-4 text-emerald-400" />,
      desc: 'Source asset matched its registered manifest checksum and metadata checks.',
    },
    cached_reference: {
      label: 'CACHED REFERENCE',
      badge: 'bg-indigo-950/90 text-indigo-300 border-indigo-500/70',
      bg: 'bg-indigo-950/30',
      border: 'border-indigo-700/50',
      text: 'text-indigo-300',
      icon: <ShieldCheck className="w-4 h-4 text-indigo-400" />,
      desc: 'Pre-computed reference catalog record. Verification and independent scientific validation are tracked separately.',
    },
    live_computation: {
      label: 'LIVE COMPUTATION',
      badge: 'bg-amber-950/90 text-amber-300 border-amber-500/70',
      bg: 'bg-amber-950/30',
      border: 'border-amber-700/50',
      text: 'text-amber-300',
      icon: <Cpu className="w-4 h-4 text-amber-400" />,
      desc: 'Legacy data mode value; active execution environment is recorded under Execution Provenance.',
    },
    analytical_mock: {
      label: 'ANALYTICAL MOCK',
      badge: 'bg-purple-950/90 text-purple-300 border-purple-500/70',
      bg: 'bg-purple-950/30',
      border: 'border-purple-700/50',
      text: 'text-purple-300',
      icon: <Atom className="w-4 h-4 text-purple-400" />,
      desc: 'Procedural analytical model (e.g., Hernquist bulge, exponential disk, NFW halo). Not derived from a verified simulation snapshot.',
    },
    illustrative_demo: {
      label: 'ILLUSTRATIVE DEMO',
      badge: 'bg-slate-900/90 text-slate-300 border-slate-600/70',
      bg: 'bg-slate-950/30',
      border: 'border-slate-700/50',
      text: 'text-slate-300',
      icon: <Sparkles className="w-4 h-4 text-slate-400" />,
      desc: 'Synthetic visual illustration track used for interface demonstrations.',
    },
    unknown_unverified: {
      label: 'UNKNOWN / UNVERIFIED',
      badge: 'bg-zinc-900/90 text-zinc-300 border-zinc-600/70',
      bg: 'bg-zinc-950/30',
      border: 'border-zinc-700/50',
      text: 'text-zinc-300',
      icon: <AlertCircle className="w-4 h-4 text-zinc-400" />,
      desc: 'Unverified record or incomplete provenance evidence. Fail-closed classification applied.',
    },
  };

  // Execution Mode Configurations
  const execModeConfig: Record<
    ExecutionMode,
    { label: string; badge: string; bg: string; border: string; text: string; icon: React.ReactNode; desc: string }
  > = {
    live_backend: {
      label: 'LIVE BACKEND (PYTHON)',
      badge: 'bg-cyan-950/90 text-cyan-300 border-cyan-500/80',
      bg: 'bg-cyan-950/30',
      border: 'border-cyan-700/50',
      text: 'text-cyan-300',
      icon: <Cpu className="w-4 h-4 text-cyan-400" />,
      desc: 'Computed by the SpecSynth Python backend for the active parameter fingerprint.',
    },
    client_browser: {
      label: 'CLIENT BROWSER (JAVASCRIPT)',
      badge: 'bg-amber-950/90 text-amber-300 border-amber-500/80',
      bg: 'bg-amber-950/30',
      border: 'border-amber-700/50',
      text: 'text-amber-300',
      icon: <Sliders className="w-4 h-4 text-amber-400" />,
      desc: 'Computed in-flight inside the browser JavaScript thread via forwardModelGalaxy.',
    },
    precomputed_cached: {
      label: 'PRECOMPUTED CACHE',
      badge: 'bg-indigo-950/90 text-indigo-300 border-indigo-500/80',
      bg: 'bg-indigo-950/30',
      border: 'border-indigo-700/50',
      text: 'text-indigo-300',
      icon: <ShieldCheck className="w-4 h-4 text-indigo-400" />,
      desc: 'Static baseline reference loaded from recorded catalog values.',
    },
  };

  const unrecordedExecCfg = {
    label: 'EXECUTION NOT RECORDED',
    badge: 'bg-zinc-900/90 text-zinc-300 border-zinc-600/70',
    bg: 'bg-zinc-950/30',
    border: 'border-zinc-700/50',
    text: 'text-zinc-300',
    icon: <AlertCircle className="w-4 h-4 text-zinc-400" />,
    desc: 'No execution provenance record was attached to this payload.',
  };

  const currentSourceCfg = sourceModeConfig[effectiveSourceMode] || sourceModeConfig.unknown_unverified;
  const currentExecCfg = (effectiveExecMode && execModeConfig[effectiveExecMode]) || unrecordedExecCfg;

  // Particle counts (dynamically extracted from payload, no hardcoded galaxy IDs)
  const g3d = galaxy.galaxy3d as any;
  const starCount = galaxy.galaxy3d?.particles?.star?.coordinates_kpc?.length ??
    (g3d?.components?.star?.count as number | undefined);
  const gasCount = galaxy.galaxy3d?.particles?.gas?.coordinates_kpc?.length ??
    (g3d?.components?.gas?.count as number | undefined);
  const dmCount = galaxy.galaxy3d?.particles?.dark_matter?.coordinates_kpc?.length ??
    (g3d?.components?.dark_matter?.count as number | undefined);

  // Full Provenance Document (evidence-only, no fabricated fields)
  const fullProvenanceManifest = {
    schema_version: '2.0.0',
    galaxy_id: galaxy.id,
    dimensions: {
      source_identity: sourceIdentity || {
        canonical_family: sourceProv.simulation || 'Not Declared in Record',
        snapshot: sourceProv.snapshot ?? null,
        subhalo_id: sourceProv.subhalo_id ?? null,
      },
      source_verification: sourceProv.verification_status || 'unknown',
      data_classification: effectiveSourceMode,
      execution_provenance: recordedExec ? {
        execution_mode: recordedExec.execution_mode,
        executor: recordedExec.executor,
        backend_url: recordedExec.backend_url ?? null,
        latency_ms: recordedExec.latency_ms ?? null,
        timestamp_utc: recordedExec.timestamp_utc || null,
        is_dynamic_override: recordedExec.is_dynamic_override ?? false,
        parameters_applied: recordedExec.parameters_applied || {},
      } : null,
      scientific_validation: scientificValidation,
    },
    source_provenance: {
      data_mode: effectiveSourceMode,
      simulation: sourceProv.simulation || 'Not Declared in Record',
      snapshot: sourceProv.snapshot ?? 'Not Declared in Record',
      subhalo_id: sourceProv.subhalo_id || 'Not Declared in Record',
      dataset_name: sourceProv.dataset_name || 'Not Declared in Record',
      checksum_sha256: sourceProv.checksum_sha256 || 'Not Recorded',
      verification_status: sourceProv.verification_status || 'unknown',
      verified_authentic: Boolean(sourceProv.verified_authentic === true && sourceProv.verification_status === 'verified'),
    },
    execution_provenance: recordedExec ? {
      execution_mode: effectiveExecMode,
      executor: recordedExec.executor,
      backend_url: recordedExec.backend_url ?? 'Not Recorded',
      latency_ms: recordedExec.latency_ms ?? null,
      timestamp_utc: recordedExec.timestamp_utc || 'Not Recorded',
      is_dynamic_override: recordedExec.is_dynamic_override ?? false,
      parameters_applied: recordedExec.parameters_applied || {},
    } : {
      execution_mode: 'Not Recorded',
      executor: 'Not Recorded',
      backend_url: 'Not Recorded',
      latency_ms: null,
      timestamp_utc: 'Not Recorded',
      is_dynamic_override: false,
      parameters_applied: {},
    },
    cosmology: galaxy.provenance?.cosmology ? {
      model: 'FlatLambdaCDM',
      H0: (galaxy.provenance.cosmology as any)?.h0 ?? (galaxy.provenance.cosmology as any)?.H0,
      Om0: (galaxy.provenance.cosmology as any)?.om0 ?? (galaxy.provenance.cosmology as any)?.Om0,
      Ol0: (galaxy.provenance.cosmology as any)?.ol0 ?? (galaxy.provenance.cosmology as any)?.Ol0,
      source: (galaxy.provenance as any)?.cosmology_source || 'Declared in Catalog Metadata',
    } : 'Not Declared in Record',
    particle_accounting: {
      star_particles: starCount ?? 'Not Declared in Record',
      gas_particles: gasCount ?? 'Not Declared in Record',
      dark_matter_particles: dmCount ?? 'Not Declared in Record',
      coordinate_frame: 'physical_rest (kpc)',
    },
    sentry_status: galaxy.sentry_status || 'Not Recorded',
    truth_in_labeling: 'Strict non-promotion invariant enforced: source identity, verification, data classification, execution provenance, and scientific validation are tracked independently.',
  };

  const handleCopyManifest = () => {
    navigator.clipboard.writeText(JSON.stringify(fullProvenanceManifest, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
      <div className="bg-cosmos-900 border border-cosmos-700/80 rounded-2xl max-w-2xl w-full max-h-[90vh] flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        {/* Header */}
        <div className="p-4 border-b border-cosmos-800 flex items-center justify-between bg-cosmos-950/80">
          <div className="flex items-center space-x-3">
            <div className="p-2 rounded-xl bg-cosmos-800 border border-cosmos-700 text-cyan-400">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-100 flex items-center space-x-2">
                <span>Scientific Provenance & Audit Trail</span>
                <span className="text-xs font-mono text-slate-400 font-normal">({galaxy.id})</span>
              </h3>
              <p className="text-xs text-slate-400">Pillar 2 Scientific Reproducibility & Truthful Execution Reporting</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-cosmos-800 transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tab Selector */}
        <div className="flex border-b border-cosmos-800 bg-cosmos-950 px-4 pt-2 gap-4">
          <button
            onClick={() => setActiveTab('source')}
            className={`pb-2.5 text-xs font-bold border-b-2 flex items-center space-x-1.5 transition-colors cursor-pointer ${
              activeTab === 'source'
                ? 'border-indigo-400 text-indigo-300'
                : 'border-transparent text-slate-400 hover:text-slate-300'
            }`}
          >
            <Database className="w-3.5 h-3.5" />
            <span>1. Source & Data Provenance</span>
          </button>
          <button
            onClick={() => setActiveTab('execution')}
            className={`pb-2.5 text-xs font-bold border-b-2 flex items-center space-x-1.5 transition-colors cursor-pointer ${
              activeTab === 'execution'
                ? 'border-cyan-400 text-cyan-300'
                : 'border-transparent text-slate-400 hover:text-slate-300'
            }`}
          >
            <Cpu className="w-3.5 h-3.5" />
            <span>2. Execution Provenance</span>
          </button>
        </div>

        {/* Content Body */}
        <div className="p-5 overflow-y-auto space-y-4 text-xs scrollbar-thin scrollbar-thumb-cosmos-800">
          {activeTab === 'source' ? (
            <>
              {/* Source Mode Banner */}
              <div className={`p-3.5 rounded-xl border ${currentSourceCfg.bg} ${currentSourceCfg.border} flex items-start space-x-3`}>
                <div className="mt-0.5">{currentSourceCfg.icon}</div>
                <div className="space-y-1">
                  <div className="flex items-center space-x-2">
                    <span className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold border ${currentSourceCfg.badge}`}>
                      {currentSourceCfg.label}
                    </span>
                    <span className="text-[11px] font-semibold text-slate-300">Data Origin Classification</span>
                  </div>
                  <p className="text-slate-300 text-[11px] leading-relaxed">{currentSourceCfg.desc}</p>
                </div>
              </div>

              {/* Simulation Identity */}
              <div className="bg-cosmos-950/60 border border-cosmos-800 rounded-xl p-3.5 space-y-2.5">
                <div className="flex items-center space-x-2 text-slate-200 font-bold text-xs uppercase tracking-wider">
                  <Database className="w-3.5 h-3.5 text-cyan-400" />
                  <span>Simulation & Snapshot Provenance</span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Simulation</div>
                    <div className="font-mono font-semibold text-slate-200 truncate">
                      {sourceProv.simulation || 'Not Declared in Record'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Subhalo ID</div>
                    <div className="font-mono font-semibold text-cyan-300">
                      {sourceProv.subhalo_id || 'Not Declared in Record'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Snapshot / z</div>
                    <div className="font-mono font-semibold text-amber-300">
                      {sourceProv.snapshot ? `Snap ${sourceProv.snapshot}` : 'Not Declared'} (z={galaxy.redshift.toFixed(2)})
                    </div>
                  </div>
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Verification Status</div>
                    <div className={`font-mono font-semibold text-[10px] ${
                      sourceProv.verification_status === 'verified' ? 'text-emerald-400' :
                      sourceProv.verification_status === 'declared' ? 'text-amber-400' :
                      sourceProv.verification_status === 'invalid' ? 'text-rose-400' : 'text-slate-400'
                    }`}>
                      {sourceProv.verification_status ? sourceProv.verification_status.toUpperCase() : 'UNKNOWN'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Particle Accounting Breakdown (Dynamic) */}
              <div className="bg-cosmos-950/60 border border-cosmos-800 rounded-xl p-3.5 space-y-2.5">
                <div className="flex items-center space-x-2 text-slate-200 font-bold text-xs uppercase tracking-wider">
                  <Atom className="w-3.5 h-3.5 text-indigo-400" />
                  <span>Particle Accounting</span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-[11px]">
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Stars (PartType4)</div>
                    <div className="font-mono font-semibold text-amber-300">
                      {starCount !== undefined ? `${starCount.toLocaleString()} particles` : 'Not Declared in Record'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Gas (PartType0)</div>
                    <div className="font-mono font-semibold text-cyan-300">
                      {gasCount !== undefined ? `${gasCount.toLocaleString()} particles` : 'Not Declared in Record'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Dark Matter (PartType1)</div>
                    <div className="font-mono font-semibold text-purple-300">
                      {dmCount !== undefined ? `${dmCount.toLocaleString()} particles` : 'Not Declared in Record'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Cryptographic Digests (Dynamic) */}
              <div className="bg-cosmos-950/60 border border-cosmos-800 rounded-xl p-3.5 space-y-2">
                <span className="font-bold text-slate-200 uppercase tracking-wider text-[11px]">
                  Cryptographic Integrity Checksums
                </span>
                <div className="space-y-1 font-mono text-[10px] text-slate-300">
                  <div className="flex items-center justify-between p-1.5 rounded bg-cosmos-900 border border-cosmos-800/60">
                    <span className="text-slate-400">Dataset / Cutout SHA-256:</span>
                    <span className="text-cyan-300 truncate max-w-[340px]">
                      {sourceProv.checksum_sha256 || 'Unverified / Not Checked'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between p-1.5 rounded bg-cosmos-900 border border-cosmos-800/60">
                    <span className="text-slate-400">QC Status:</span>
                    <span className="text-slate-200 font-semibold">{galaxy.sentry_status || 'Not Recorded'}</span>
                  </div>
                  <div className="flex items-center justify-between p-1.5 rounded bg-cosmos-900 border border-cosmos-800/60">
                    <span className="text-slate-400">Scientific Validation:</span>
                    <span className="text-slate-200 font-semibold">{scientificValidation}</span>
                  </div>
                  {sourceIdentity?.documentation_url && (
                    <div className="flex items-center justify-between p-1.5 rounded bg-cosmos-900 border border-cosmos-800/60">
                      <span className="text-slate-400">Source Docs:</span>
                      <a
                        href={sourceIdentity.documentation_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-cyan-300 underline truncate max-w-[340px]"
                      >
                        {sourceIdentity.canonical_family} {sourceIdentity.canonical_suite || ''}
                      </a>
                    </div>
                  )}
                </div>
              </div>
            </>
          ) : (
            <>
              {/* Execution Mode Banner */}
              <div className={`p-3.5 rounded-xl border ${currentExecCfg.bg} ${currentExecCfg.border} flex items-start space-x-3`}>
                <div className="mt-0.5">{currentExecCfg.icon}</div>
                <div className="space-y-1">
                  <div className="flex items-center space-x-2">
                    <span className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold border ${currentExecCfg.badge}`}>
                      {currentExecCfg.label}
                    </span>
                    <span className="text-[11px] font-semibold text-slate-300">Active Computation Mode</span>
                  </div>
                  <p className="text-slate-300 text-[11px] leading-relaxed">{currentExecCfg.desc}</p>
                </div>
              </div>

              {/* Execution Details */}
              <div className="bg-cosmos-950/60 border border-cosmos-800 rounded-xl p-3.5 space-y-2.5">
                <div className="flex items-center space-x-2 text-slate-200 font-bold text-xs uppercase tracking-wider">
                  <Cpu className="w-3.5 h-3.5 text-cyan-400" />
                  <span>Execution Metadata</span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-[11px]">
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Active Executor</div>
                    <div className="font-mono font-semibold text-slate-200 truncate">
                      {recordedExec?.executor || 'Not Recorded'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Compute Latency</div>
                    <div className="font-mono font-semibold text-cyan-300">
                      {recordedExec?.latency_ms !== null && recordedExec?.latency_ms !== undefined ? `${recordedExec.latency_ms} ms` : 'Not Recorded'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Backend Server URL</div>
                    <div className="font-mono font-semibold text-indigo-300 truncate">
                      {recordedExec?.backend_url || 'Not Recorded'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-cosmos-900 border border-cosmos-800/80">
                    <div className="text-slate-400 text-[10px]">Dynamic Override Active</div>
                    <div className={`font-mono font-semibold ${recordedExec?.is_dynamic_override ? 'text-amber-400' : 'text-slate-400'}`}>
                      {recordedExec ? (recordedExec.is_dynamic_override ? 'YES (User Parameters)' : 'NO (Reference Baseline)') : 'Not Recorded'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Applied Parameters */}
              <div className="bg-cosmos-950/60 border border-cosmos-800 rounded-xl p-3.5 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-slate-200 uppercase tracking-wider text-[11px]">
                    Applied Dynamic Parameters
                  </span>
                  <span className="text-[10px] text-slate-400 font-mono">
                    {recordedExec?.timestamp_utc ? new Date(recordedExec.timestamp_utc).toLocaleTimeString() : 'Not Recorded'}
                  </span>
                </div>
                {recordedExec?.parameters_applied && Object.keys(recordedExec.parameters_applied).length > 0 ? (
                  <div className="grid grid-cols-2 gap-2 font-mono text-[11px] text-slate-300">
                    {Object.entries(recordedExec.parameters_applied).map(([k, v]) => (
                      <div key={k} className="p-1.5 rounded bg-cosmos-900 border border-cosmos-800/80">
                        <span className="text-slate-400">{k}:</span> <span className="text-amber-300 font-bold">{String(v)}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-slate-400 text-[11px] italic">
                    {recordedExec ? 'No active slider overrides applied.' : 'Execution parameters not recorded.'}
                  </p>
                )}
              </div>

              {/* Connectivity vs Execution Rule */}
              <div className="bg-cosmos-950/40 border border-cosmos-800/60 rounded-xl p-3 flex items-start space-x-2.5">
                <Activity className="w-4 h-4 text-cyan-400 flex-shrink-0 mt-0.5" />
                <p className="text-[11px] text-slate-400 leading-relaxed">
                  <strong className="text-slate-200">Decoupled Architecture:</strong> Backend connectivity (:8000 Online) confirms network reachability. The Active Computation Mode truthfully reflects whether numbers were produced by the Python GEMM engine or evaluated in-browser.
                </p>
              </div>
            </>
          )}

          {/* Non-Promotion Invariant Notice */}
          <div className="p-2.5 rounded-lg bg-indigo-950/30 border border-indigo-800/40 text-[10px] text-indigo-300 flex items-center space-x-2">
            <ShieldCheck className="w-4 h-4 text-indigo-400 flex-shrink-0" />
            <span>
              <strong>Truth-in-Labeling Directive:</strong> Analytical mocks and client-side approximations are strictly barred from claiming simulation-derived or live backend status.
            </span>
          </div>
        </div>

        {/* Footer */}
        <div className="p-3.5 border-t border-cosmos-800 bg-cosmos-950/80 flex items-center justify-between">
          <button
            onClick={handleCopyManifest}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-cosmos-800 hover:bg-cosmos-700 text-slate-200 font-medium text-xs transition-colors cursor-pointer"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            <span>{copied ? 'Copied Manifest JSON!' : 'Copy Full Manifest JSON'}</span>
          </button>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
