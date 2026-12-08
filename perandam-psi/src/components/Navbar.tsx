import React from 'react';
import {
  Telescope,
  Cpu,
  CheckCircle2,
  Compass,
  GraduationCap,
  Palette,
  Sparkles,
  AlertTriangle,
  ShieldCheck,
  Layers,
  Box,
} from 'lucide-react';
import { Galaxy, SkyColorMode, ViewportMode } from '../types/galaxy';
import { CosmicFontScaleSelector, FontScale } from './CosmicFontScaleSelector';

interface NavbarProps {
  nGalaxies: number;
  selectedId: string | null;
  isConnected: boolean;
  colorMode: SkyColorMode;
  onChangeColorMode: (mode: SkyColorMode) => void;
  viewportMode: ViewportMode;
  onToggleViewportMode: () => void;
  onChangeViewportMode?: (mode: ViewportMode) => void;
  onResetView: () => void;
  onSelectGalaxy: (id: string) => void;
  onOpenGuide: () => void;
  onOpenAudit?: () => void;
  galaxies: Galaxy[];
  discoveryMode: boolean;
  onToggleDiscoveryMode: () => void;
  datasetId: 'goods_s_mock' | 'tng_100';
  onSwitchDataset: (id: 'goods_s_mock' | 'tng_100') => void;
  fontScale: FontScale;
  onChangeFontScale: (scale: FontScale) => void;
}

export const Navbar: React.FC<NavbarProps> = React.memo(({
  nGalaxies,
  selectedId,
  isConnected,
  colorMode,
  onChangeColorMode,
  viewportMode,
  onToggleViewportMode,
  onChangeViewportMode,
  onResetView,
  onSelectGalaxy,
  onOpenGuide,
  onOpenAudit,
  galaxies,
  discoveryMode,
  onToggleDiscoveryMode,
  datasetId,
  onSwitchDataset,
  fontScale,
  onChangeFontScale,
}) => {
  const selectedGalaxy = galaxies.find((g) => g.id === selectedId);
  const discoveries = galaxies.filter((g) => Boolean(g.discovery_profile));
  const anomalies = galaxies.filter((g) => g.sentry_status === 'ANOMALY');
  const standardGalaxies = galaxies.filter((g) => !g.discovery_profile && g.sentry_status !== 'ANOMALY');
  return (
    <header className="bg-cosmos-900 border-b border-cosmos-700/80 z-30 select-none">
      {/* Row 1: Brand, Viewport Mode Switcher, Help/Font & Engine Status */}
      <div className="px-4 py-2 flex flex-wrap items-center justify-between gap-2">
        {/* Brand & Signature Mark */}
        <div className="flex items-center space-x-2.5 flex-shrink-0">
          <div className="flex items-center space-x-2">
            <span className="text-xl font-black bg-gradient-to-r from-indigo-400 via-cyan-400 to-amber-300 bg-clip-text text-transparent tracking-wider whitespace-nowrap">
              PerandamΨ
            </span>
            <span className="hidden sm:inline text-xs px-2 py-0.5 rounded-full bg-indigo-950/80 border border-indigo-700/60 text-indigo-300 font-medium whitespace-nowrap">
              PSI Space
            </span>
          </div>
          <div className="hidden 2xl:flex items-center text-xs text-slate-400 pl-3 border-l border-cosmos-700 whitespace-nowrap">
            <span title="Active calibration/mock dataset view using analytical_reference proxy + JWST NIRCam forward-modeling">
              {datasetId === 'tng_100'
                ? 'TNG-100 Calibration · Analytical Proxy + NIRCam'
                : 'GOODS-S Deep Mock · Analytical Proxy + NIRCam'}
            </span>
          </div>
        </div>

        {/* Viewport Mode Segmented Selector (2D Sky / 3D Lightcone / 3D Stage) */}
        <div className="flex items-center bg-cosmos-950/90 border border-cosmos-700 rounded-lg p-0.5 text-xs">
          <button
            onClick={() => onChangeViewportMode ? onChangeViewportMode('2d') : onToggleViewportMode()}
            className={`px-2.5 py-1 rounded-md font-semibold transition-all cursor-pointer whitespace-nowrap ${
              viewportMode === '2d'
                ? 'bg-cosmos-800 text-cyan-300 shadow-sm'
                : 'text-slate-400 hover:text-slate-200'
            }`}
            title="2D Projected Sky Canvas"
          >
            2D Sky
          </button>
          <button
            onClick={() => onChangeViewportMode ? onChangeViewportMode('3d') : onToggleViewportMode()}
            className={`flex items-center space-x-1 px-2.5 py-1 rounded-md font-semibold transition-all cursor-pointer whitespace-nowrap ${
              viewportMode === '3d'
                ? 'bg-indigo-950 border border-indigo-500/60 text-indigo-200 shadow-sm'
                : 'text-slate-400 hover:text-slate-200'
            }`}
            title="3D Cosmological Lightcone & Progenitor Trajectories"
          >
            <Compass className="w-3.5 h-3.5 text-indigo-400" />
            <span>3D Lightcone</span>
          </button>
          <button
            onClick={() => onChangeViewportMode ? onChangeViewportMode('twin') : onToggleViewportMode()}
            className={`flex items-center space-x-1 px-2.5 py-1 rounded-md font-semibold transition-all cursor-pointer whitespace-nowrap ${
              viewportMode === 'twin'
                ? 'bg-gradient-to-r from-indigo-950 to-cyan-950 border border-cyan-400 text-cyan-200 shadow-sm'
                : 'text-slate-400 hover:text-slate-200'
            }`}
            title="3D Multi-Galaxy Stage & Milky Way Benchmark"
          >
            <Sparkles className="w-3.5 h-3.5 text-amber-300" />
            <span>3D Stage</span>
          </button>
        </div>

        {/* Right: Cosmic Font Size, Sentry QA, Engine Status & Guide */}
        <div className="flex flex-wrap items-center gap-2 text-xs flex-shrink-0">
          <CosmicFontScaleSelector
            fontScale={fontScale}
            onChangeFontScale={onChangeFontScale}
            compact
          />

          {/* Global Catalog Sentry QA Status */}
          <button
            onClick={onOpenAudit}
            title={
              galaxies.length > 0
                ? `Catalog Sentry: ${galaxies.length - anomalies.length} pristine objects, ${anomalies.length} quarantined anomalies (${((1 - anomalies.length / galaxies.length) * 100).toFixed(1)}% invariant compliance). Click to view full 4-tier audit.`
                : 'Catalog Sentry: Loading catalog...'
            }
            className="hidden sm:flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-cosmos-950/90 hover:bg-cosmos-800 border border-cosmos-700 text-slate-300 shadow-sm cursor-pointer transition whitespace-nowrap"
          >
            <ShieldCheck className="w-3.5 h-3.5 text-cyan-400" />
            <span>Sentry: <strong className="text-emerald-400 font-mono">{galaxies.length - anomalies.length}</strong>/{galaxies.length}</span>
          </button>

          {/* Engine Connectivity Indicator */}
          <div
            data-testid="engine-status-badge"
            data-engine-status={isConnected ? 'connected' : 'standalone'}
            title={
              isConnected
                ? 'SpecSynth In-Flight Computational Synthesis Engine Connected (:8000). Active Python GEMM backend evaluating matrix contractions in real time via BLAS.'
                : 'Running in In-Browser Standalone Mock Mode. Pre-computed catalog snapshot.'
            }
            className={`flex items-center space-x-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold whitespace-nowrap ${
              isConnected
                ? 'bg-emerald-950/70 border-emerald-500/70 text-emerald-300 shadow-sm ring-1 ring-emerald-500/30'
                : 'bg-cosmos-950/90 border-cosmos-700 text-slate-400'
            }`}
          >
            <Cpu className={`w-3.5 h-3.5 ${isConnected ? 'text-emerald-400 animate-pulse' : 'text-slate-500'}`} />
            <span>{isConnected ? '⚡ SpecSynth Engine' : '📦 Standalone'}</span>
          </div>

          <button
            onClick={onOpenGuide}
            title="Student & Scientific Walkthrough Guide"
            className="flex items-center space-x-1.5 px-2.5 py-1 text-xs bg-indigo-900/70 hover:bg-indigo-800 border border-indigo-600/80 rounded-lg text-indigo-100 font-semibold transition-colors whitespace-nowrap shadow-sm"
          >
            <GraduationCap className="w-3.5 h-3.5 text-indigo-300" />
            <span>Guide</span>
          </button>
        </div>
      </div>

      {/* Row 2: Secondary Data & Field Controls Strip */}
      <div className="px-4 py-1.5 bg-cosmos-950/60 border-t border-cosmos-800/70 flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          {/* Dual Dataset Switcher */}
          <div className="flex items-center space-x-1.5 bg-cosmos-900/90 border border-indigo-700/50 rounded-lg px-2.5 py-1">
            <Layers className="w-3.5 h-3.5 text-indigo-400 flex-shrink-0" />
            <span className="hidden md:inline text-slate-400 font-medium">Dataset:</span>
            <select
              value={datasetId}
              onChange={(e) => onSwitchDataset(e.target.value as 'goods_s_mock' | 'tng_100')}
              className="bg-transparent text-indigo-200 focus:outline-none cursor-pointer pr-1 font-medium font-mono"
              title="Switch between Synthetic GOODS-S Mock and IllustrisTNG-100 Calibration Sample"
            >
              <option value="goods_s_mock" className="bg-cosmos-900 text-slate-200 font-sans">
                GOODS-S Deep Mock (508)
              </option>
              <option value="tng_100" className="bg-cosmos-900 text-slate-200 font-sans">
                TNG-100 Calibration (100)
              </option>
            </select>
          </div>

          {/* Scientific Colormap Selector */}
          <div className="flex items-center space-x-1.5 bg-cosmos-900/90 border border-cosmos-700 rounded-lg px-2.5 py-1">
            <Palette className="w-3.5 h-3.5 text-indigo-400 flex-shrink-0" />
            <span className="hidden md:inline text-slate-400 font-medium">Color:</span>
            <select
              value={colorMode}
              onChange={(e) => onChangeColorMode(e.target.value as SkyColorMode)}
              className="bg-transparent text-slate-200 focus:outline-none cursor-pointer pr-1 font-medium"
            >
              <option value="rgb" className="bg-cosmos-900 text-slate-200">
                JWST RGB Composite
              </option>
              <option value="redshift" className="bg-cosmos-900 text-slate-200">
                Redshift (z)
              </option>
              <option value="ssfr" className="bg-cosmos-900 text-slate-200">
                Specific SFR (Bimodality)
              </option>
              <option value="mass" className="bg-cosmos-900 text-slate-200">
                Stellar Mass (log M*)
              </option>
            </select>
          </div>

          {/* Discovery Mode Toggle */}
          <button
            onClick={onToggleDiscoveryMode}
            title="Toggle Frontier Discovery Mining Mode"
            className={`flex items-center space-x-1.5 px-2.5 py-1 border rounded-lg font-semibold transition-all cursor-pointer whitespace-nowrap ${
              discoveryMode
                ? 'bg-purple-900/80 border-purple-500 text-purple-200 shadow-lg shadow-purple-900/40 ring-1 ring-purple-400/50'
                : 'bg-cosmos-900/90 hover:bg-cosmos-800 border-cosmos-700 text-slate-300'
            }`}
          >
            <Sparkles className={`w-3.5 h-3.5 ${discoveryMode ? 'text-purple-300 animate-pulse' : 'text-purple-400'}`} />
            <span>Discovery</span>
            {discoveryMode && (
              <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-ping" />
            )}
          </button>
        </div>

        {/* Right Side of Strip: Galaxy Jump & Center */}
        <div className="flex items-center gap-2">
          <div className="flex items-center space-x-1.5 bg-cosmos-900/90 border border-cosmos-700 rounded-lg px-2.5 py-1">
            <Telescope className="w-3.5 h-3.5 text-cyan-400 flex-shrink-0" />
            <select
              value={selectedId || ''}
              onChange={(e) => e.target.value && onSelectGalaxy(e.target.value)}
              className="bg-transparent text-slate-200 focus:outline-none cursor-pointer pr-1 max-w-[210px] truncate"
            >
              <option value="" disabled className="bg-cosmos-900">
                Jump to Galaxy ({nGalaxies})...
              </option>
              {discoveries.length > 0 && (
                <optgroup label={`✨ Frontier Discoveries & Extrema (${discoveries.length})`}>
                  {discoveries.map((g) => (
                    <option key={g.id} value={g.id} className="bg-cosmos-900 text-purple-300 font-mono">
                      ✨ {g.id} — {g.discovery_profile?.class_title.split('(')[0].trim()} ({g.rarity_score?.toFixed(1)}σ)
                    </option>
                  ))}
                </optgroup>
              )}
              {anomalies.length > 0 && (
                <optgroup label={`⚠️ QC Failed Anomalies (${anomalies.length})`}>
                  {anomalies.map((g) => (
                    <option key={g.id} value={g.id} className="bg-cosmos-900 text-rose-300 font-mono">
                      ⚠️ {g.id} ({g.qc_failure_code || 'Anomaly'})
                    </option>
                  ))}
                </optgroup>
              )}
              <optgroup label={`Standard Galaxies (${standardGalaxies.length})`}>
                {standardGalaxies.slice(0, 100).map((g) => (
                  <option key={g.id} value={g.id} className="bg-cosmos-900 text-slate-200">
                    {g.id} (z={g.redshift.toFixed(2)}, logM={g.log_mstar.toFixed(1)})
                  </option>
                ))}
              </optgroup>
            </select>
          </div>

          <button
            onClick={onResetView}
            title="Reset Viewport & Center Field"
            className="flex items-center space-x-1.5 px-2.5 py-1 bg-cosmos-800 hover:bg-cosmos-700 border border-cosmos-700 rounded-lg text-slate-300 transition-colors whitespace-nowrap"
          >
            <Compass className="w-3.5 h-3.5 text-amber-400" />
            <span>Center</span>
          </button>
        </div>
      </div>
    </header>
  );
});
