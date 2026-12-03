import React, { useState, useEffect } from 'react';
import {
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  X,
  RefreshCw,
  Cpu,
  FileCheck,
  Lock,
  Layers,
} from 'lucide-react';

interface SentryAuditModalProps {
  isOpen: boolean;
  onClose: () => void;
  isConnected: boolean;
}

export interface SentryAuditData {
  status: string;
  total_galaxies_evaluated: number;
  passed_count: number;
  flagged_count: number;
  pass_rate_pct: number;
  base_dir: string | null;
  tier_summary: {
    tier1_numerical: number;
    tier2_physical: number;
    tier3_population: number;
    tier4_quarantine: number;
  };
  provenance: {
    engine: string;
    dataset: string;
    timestamp: string | null;
    result_contract_sha256: string;
  };
}

export const SentryAuditModal: React.FC<SentryAuditModalProps> = ({
  isOpen,
  onClose,
  isConnected,
}) => {
  const [loading, setLoading] = useState<boolean>(false);
  const [auditData, setAuditData] = useState<SentryAuditData | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runAudit = async () => {
    if (!isConnected) {
      setAuditData(null);
      setError(
        'Backend engine (:8000) is offline. Connect to SpecSynth bridge with an active Zarr run store (./run or ./demo_run) to execute Scientific Sentry QA.'
      );
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const res = await fetch('http://127.0.0.1:8000/api/audit?sample_size=5000');
      const json = await res.json().catch(() => null);
      if (!res.ok || !json || json.error) {
        const errMsg = json?.error || `HTTP ${res.status}: Sentry QA audit failed`;
        setAuditData(null);
        setError(errMsg);
        return;
      }

      const payload = json.payload;
      const tierSummary = payload?.tier_summary;
      const hasValidMetrics =
        payload &&
        typeof payload.status === 'string' &&
        typeof payload.total_galaxies_evaluated === 'number' &&
        Number.isFinite(payload.total_galaxies_evaluated) &&
        typeof payload.passed_count === 'number' &&
        Number.isFinite(payload.passed_count) &&
        typeof payload.flagged_count === 'number' &&
        Number.isFinite(payload.flagged_count) &&
        typeof payload.pass_rate_pct === 'number' &&
        Number.isFinite(payload.pass_rate_pct) &&
        tierSummary &&
        typeof json.result_contract_sha256 === 'string';

      if (!hasValidMetrics) {
        setAuditData(null);
        setError('Malformed Sentry audit ScientificResultContract response from backend.');
        return;
      }

      setAuditData({
        status: payload.status,
        total_galaxies_evaluated: payload.total_galaxies_evaluated,
        passed_count: payload.passed_count,
        flagged_count: payload.flagged_count,
        pass_rate_pct: payload.pass_rate_pct,
        base_dir: payload.base_dir ?? null,
        tier_summary: {
          tier1_numerical: Number(tierSummary.tier1_numerical ?? 0),
          tier2_physical: Number(tierSummary.tier2_physical ?? 0),
          tier3_population: Number(tierSummary.tier3_population ?? 0),
          tier4_quarantine: Number(tierSummary.tier4_quarantine ?? 0),
        },
        provenance: {
          engine: json.execution_provenance?.engine || 'Not Recorded',
          dataset: json.source_provenance?.source_name || payload.base_dir || 'Not Declared in Record',
          timestamp: json.execution_provenance?.timestamp_utc ?? payload.timestamp ?? null,
          result_contract_sha256: json.result_contract_sha256,
        },
      });
    } catch (err: any) {
      setAuditData(null);
      setError(err?.message || 'Failed to execute Sentry QA audit');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      void runAudit();
    }
  }, [isOpen, isConnected]);

  if (!isOpen) return null;

  const tierEntries = auditData
    ? [
        {
          title: 'Tier 1: Numerical Integrity & Input Schema',
          description: 'Finiteness, non-negative flux, and dust/SFH input bounds',
          anomalies: auditData.tier_summary.tier1_numerical,
        },
        {
          title: 'Tier 2: Astrophysical Invariants',
          description: 'Dn(4000) break, UV continuum slope, and AB magnitude bounds',
          anomalies: auditData.tier_summary.tier2_physical,
        },
        {
          title: 'Tier 3: Population Dispersion Statistics',
          description: 'Color dispersion and anti-collapse verification',
          anomalies: auditData.tier_summary.tier3_population,
        },
        {
          title: 'Tier 4: Runtime Chunk Quarantine',
          description: 'Isolated chunk fault checks and crash quarantine status',
          anomalies: auditData.tier_summary.tier4_quarantine,
        },
      ]
    : [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md animate-in fade-in duration-200">
      <div className="bg-cosmos-900 border border-cosmos-700 rounded-2xl w-full max-w-2xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="py-3.5 px-6 border-b border-cosmos-800 flex items-center justify-between bg-cosmos-950/80 flex-shrink-0">
          <div className="flex items-center space-x-2.5">
            <ShieldCheck className="w-5 h-5 text-emerald-400" />
            <h2 className="text-lg font-bold text-slate-100 font-mono tracking-tight">
              Scientific Sentry 4-Tier QA Audit
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-cosmos-800 transition"
            title="Close Sentry Modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto space-y-5 text-sm text-slate-200 flex-1">
          {/* Provenance Badge */}
          <div className="flex flex-wrap items-center justify-between gap-2 bg-cosmos-950/70 p-3.5 rounded-xl border border-cosmos-800">
            <div className="flex items-center space-x-2.5">
              <Cpu className={`w-4 h-4 ${isConnected ? 'text-emerald-400' : 'text-rose-400'}`} />
              <span className="text-slate-300 font-medium">Audit Engine:</span>
              <span
                className={`px-2.5 py-0.5 rounded font-mono font-bold text-xs ${
                  isConnected
                    ? 'bg-emerald-950/80 text-emerald-300 border border-emerald-600/70'
                    : 'bg-rose-950/80 text-rose-300 border border-rose-700/70'
                }`}
              >
                {isConnected ? auditData?.provenance.engine || 'Live SpecSynth Engine (:8000)' : 'Offline (Audit Unavailable)'}
              </span>
            </div>
            <button
              onClick={runAudit}
              disabled={loading || !isConnected}
              className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-cosmos-800 hover:bg-cosmos-700 border border-cosmos-700 text-cyan-300 text-xs font-semibold transition cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>{loading ? 'Auditing...' : 'Re-Run'}</span>
            </button>
          </div>

          {error && (
            <div className="bg-rose-950/60 border border-rose-800/80 rounded-xl p-3.5 text-sm text-rose-200 flex items-start space-x-2.5">
              <AlertTriangle className="w-4 h-4 text-rose-400 flex-shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {auditData && (
            <>
              {/* Compliance Scoreboard */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="bg-cosmos-950/80 p-3.5 rounded-xl border border-cosmos-800 text-center">
                  <div className="text-xs uppercase font-bold text-slate-400">Compliance Rate</div>
                  <div className="text-2xl font-extrabold text-emerald-400 font-mono mt-1">
                    {auditData.pass_rate_pct.toFixed(1)}%
                  </div>
                  <div className="text-xs text-emerald-500/90 font-medium mt-0.5">
                    Status: {auditData.status}
                  </div>
                </div>

                <div className="bg-cosmos-950/80 p-3.5 rounded-xl border border-cosmos-800 text-center">
                  <div className="text-xs uppercase font-bold text-slate-400">Pristine Objects</div>
                  <div className="text-2xl font-extrabold text-indigo-300 font-mono mt-1">
                    {auditData.passed_count}
                  </div>
                  <div className="text-xs text-slate-400 mt-0.5">
                    of {auditData.total_galaxies_evaluated} sample
                  </div>
                </div>

                <div className="bg-cosmos-950/80 p-3.5 rounded-xl border border-cosmos-800 text-center">
                  <div className="text-xs uppercase font-bold text-slate-400">Flagged</div>
                  <div className="text-2xl font-extrabold text-amber-400 font-mono mt-1">
                    {auditData.flagged_count}
                  </div>
                  <div className="text-xs text-amber-500/90 font-medium mt-0.5">
                    Store: {auditData.base_dir || 'Not Recorded'}
                  </div>
                </div>
              </div>

              {/* 4-Tier Invariant Checks */}
              <div className="space-y-2.5">
                <div className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center space-x-1.5">
                  <Layers className="w-4 h-4 text-indigo-400" />
                  <span>4-Tier Invariant Verification Matrix</span>
                </div>

                <div className="space-y-2">
                  {tierEntries.map((tier) => {
                    const passed = tier.anomalies === 0;
                    return (
                      <div
                        key={tier.title}
                        className="bg-cosmos-950/70 p-3 rounded-xl border border-cosmos-800 flex items-center justify-between gap-3"
                      >
                        <div className="flex items-center space-x-2.5">
                          {passed ? (
                            <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                          ) : (
                            <AlertTriangle className="w-4 h-4 text-amber-400 flex-shrink-0" />
                          )}
                          <div>
                            <div className="font-semibold text-slate-100 text-sm">{tier.title}</div>
                            <div className="text-xs text-slate-400 mt-0.5">{tier.description}</div>
                          </div>
                        </div>
                        <span
                          className={`text-xs font-mono font-bold px-2.5 py-1 rounded-md border flex-shrink-0 ${
                            passed
                              ? 'text-emerald-400 bg-emerald-950/60 border-emerald-800/60'
                              : 'text-amber-300 bg-amber-950/60 border-amber-800/60'
                          }`}
                        >
                          {passed ? 'PASSED' : `FLAGGED (${tier.anomalies})`}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Provenance Stamp */}
              <div className="bg-cosmos-950/90 border border-cosmos-800/80 rounded-xl p-3.5 flex flex-wrap items-center justify-between text-xs font-mono text-slate-400 gap-2">
                <div className="flex items-center space-x-2 min-w-0">
                  <FileCheck className="w-4 h-4 text-cyan-400 flex-shrink-0" />
                  <span className="flex-shrink-0">Contract SHA-256:</span>
                  <span className="text-cyan-300 font-bold truncate" title={auditData.provenance.result_contract_sha256}>
                    {auditData.provenance.result_contract_sha256}
                  </span>
                </div>
                <div className="flex items-center space-x-1.5 text-slate-400 flex-shrink-0">
                  <Lock className="w-3.5 h-3.5 text-slate-400" />
                  <span>{auditData.provenance.dataset}</span>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="py-3.5 px-6 border-t border-cosmos-800 bg-cosmos-950/60 flex items-center justify-between text-xs text-slate-400 flex-shrink-0">
          <span>Evidence-only Zarr QA report</span>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg bg-cosmos-800 hover:bg-cosmos-700 text-slate-100 text-sm font-semibold transition cursor-pointer"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
};
