import React, { useState, useEffect, useRef, useCallback, startTransition, Suspense, lazy } from 'react';
import { Navbar } from './components/Navbar';
import { SkyCanvas } from './components/SkyCanvas';
import { CosmicTimeScrubber } from './components/CosmicTimeScrubber';
import {
  FontScale,
  FONT_SCALE_ROOT_PX,
  FONT_SCALE_STORAGE_KEY,
} from './components/CosmicFontScaleSelector';
import { Galaxy, CatalogManifest, FilterCurveData, SkyColorMode, ViewportMode } from './types/galaxy';
import customGalaxiesData from './data/custom_galaxies.json';
import goodsSUrl from './data/tng_goods_s_mock_508.json?url';
import tng100Url from './data/tng_100_calibration.json?url';
import { Layers } from 'lucide-react';

const MilkyWayComparator3D = lazy(() =>
  import('./components/MilkyWayComparator3D').then((m) => ({ default: m.MilkyWayComparator3D }))
);
const LightconeCanvas3D = lazy(() =>
  import('./components/LightconeCanvas3D').then((m) => ({ default: m.LightconeCanvas3D }))
);
const GalaxyInspector = lazy(() =>
  import('./components/GalaxyInspector').then((m) => ({ default: m.GalaxyInspector }))
);
const GuideModal = lazy(() =>
  import('./components/GuideModal').then((m) => ({ default: m.GuideModal }))
);
const SentryAuditModal = lazy(() =>
  import('./components/SentryAuditModal').then((m) => ({ default: m.SentryAuditModal }))
);

export type DatasetId = 'goods_s_mock' | 'tng_100';

const DEFAULT_FIELD_CENTER: Record<DatasetId, { ra: number; dec: number; radius_deg: number }> = {
  goods_s_mock: { ra: 53.15, dec: -27.78, radius_deg: 0.08 },
  tng_100: { ra: 53.15, dec: -27.78, radius_deg: 0.05 },
};

const datasetCache: Partial<Record<DatasetId, CatalogManifest>> = {};
const datasetInflight: Partial<Record<DatasetId, Promise<CatalogManifest>>> = {};

function loadDatasetManifest(id: DatasetId): Promise<CatalogManifest> {
  const cached = datasetCache[id];
  if (cached) return Promise.resolve(cached);
  const inflight = datasetInflight[id];
  if (inflight) return inflight;
  const assetUrl = id === 'goods_s_mock' ? goodsSUrl : tng100Url;
  const p = fetch(assetUrl)
    .then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status} loading dataset ${id}`);
      return res.json() as Promise<CatalogManifest>;
    })
    .then((manifest) => {
      datasetCache[id] = manifest;
      return manifest;
    })
    .finally(() => {
      delete datasetInflight[id];
    });
  datasetInflight[id] = p;
  return p;
}

const customGalaxies: Galaxy[] = ((customGalaxiesData as any)?.galaxies || []) as Galaxy[];

export const App: React.FC = () => {
  const [datasetId, setDatasetId] = useState<DatasetId>('goods_s_mock');
  const [fieldCenter, setFieldCenter] = useState<{ ra: number; dec: number; radius_deg: number }>(
    DEFAULT_FIELD_CENTER.goods_s_mock
  );
  const [filters, setFilters] = useState<FilterCurveData[]>([]);
  const [galaxies, setGalaxies] = useState<Galaxy[]>(() => [...customGalaxies]);
  const [isDatasetLoading, setIsDatasetLoading] = useState<boolean>(true);
  const activeDatasetReqRef = useRef<DatasetId>('goods_s_mock');
  const [selectedGalaxy, setSelectedGalaxy] = useState<Galaxy | null>(null);
  const [resetTrigger, setResetTrigger] = useState<number>(0);
  const [isConnected, setIsConnected] = useState<boolean>(false);
  const [isGuideOpen, setIsGuideOpen] = useState<boolean>(false);
  const [isAuditOpen, setIsAuditOpen] = useState<boolean>(false);
  const [colorMode, setColorMode] = useState<SkyColorMode>('rgb');
  const [viewportMode, setViewportMode] = useState<ViewportMode>('2d');
  const [previousViewportMode, setPreviousViewportMode] = useState<ViewportMode>('3d');
  const [visited3D, setVisited3D] = useState<boolean>(false);
  const [visitedTwin, setVisitedTwin] = useState<boolean>(false);
  const [discoveryMode, setDiscoveryMode] = useState<boolean>(false);
  const [scrubberZ, setScrubberZ] = useState<number>(0.0);
  const [fontScale, setFontScale] = useState<FontScale>(() => {
    if (typeof window === 'undefined') return 'M';
    const saved = window.localStorage.getItem(FONT_SCALE_STORAGE_KEY);
    return saved === 'S' || saved === 'M' || saved === 'L' ? saved : 'M';
  });

  useEffect(() => {
    if (typeof document !== 'undefined') {
      if (fontScale === 'M') {
        document.documentElement.style.removeProperty('font-size');
      } else {
        document.documentElement.style.fontSize = `${FONT_SCALE_ROOT_PX[fontScale]}px`;
      }
    }
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(FONT_SCALE_STORAGE_KEY, fontScale);
    }
  }, [fontScale]);

  useEffect(() => {
    let cancelled = false;
    activeDatasetReqRef.current = datasetId;
    setIsDatasetLoading(true);
    // Yield until after initial paint so FCP/LCP settle cleanly before parsing the 10 MB dataset JSON
    let rafId = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    rafId = requestAnimationFrame(() => {
      timer = setTimeout(() => {
        if (cancelled) return;
        loadDatasetManifest(datasetId)
          .then((manifest) => {
            if (cancelled || activeDatasetReqRef.current !== datasetId) return;
            startTransition(() => {
              setFieldCenter(manifest.field_center || DEFAULT_FIELD_CENTER[datasetId]);
              setFilters(manifest.filters || []);
              setGalaxies([...customGalaxies, ...(manifest.galaxies || [])]);
              setIsDatasetLoading(false);
            });
          })
          .catch(() => {
            if (!cancelled && activeDatasetReqRef.current === datasetId) {
              setIsDatasetLoading(false);
            }
          });
      }, 50);
    });
    return () => {
      cancelled = true;
      cancelAnimationFrame(rafId);
      if (timer !== undefined) clearTimeout(timer);
    };
  }, [datasetId]);

  const handleViewportChange = useCallback((newMode: ViewportMode) => {
    if (newMode === '3d') setVisited3D(true);
    if (newMode === 'twin') setVisitedTwin(true);
    setViewportMode((prev) => {
      if (newMode !== prev) {
        if (prev !== 'twin') {
          setPreviousViewportMode(prev);
        }
        return newMode;
      }
      return prev;
    });
  }, []);

  // Switch active dataset (clear stale dataset galaxies immediately while next chunk loads)
  const handleSwitchDataset = useCallback((newId: DatasetId) => {
    setDatasetId(newId);
    setFieldCenter(DEFAULT_FIELD_CENTER[newId]);
    setFilters([]);
    setGalaxies([...customGalaxies]);
    setSelectedGalaxy(null);
    setResetTrigger((prev) => prev + 1);
  }, []);

  // Check connection to local SpecSynth HTTP bridge (localhost:8000)
  useEffect(() => {
    const checkConnection = async () => {
      try {
        const res = await fetch('http://127.0.0.1:8000/api/health', { method: 'GET' });
        if (res.ok) {
          setIsConnected(true);
        } else {
          setIsConnected(false);
        }
      } catch {
        setIsConnected(false);
      }
    };

    checkConnection();
    const interval = setInterval(checkConnection, 5000);
    return () => clearInterval(interval);
  }, []);

  // Keyboard shortcut: Escape closes the inspector
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setSelectedGalaxy(null);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const handleSelectGalaxy = useCallback((galaxy: Galaxy | null) => {
    setSelectedGalaxy(galaxy);
    if (galaxy && typeof galaxy.redshift === 'number') {
      setScrubberZ(galaxy.redshift);
    }
  }, []);

  const handleToggleViewportMode = useCallback(() => {
    handleViewportChange(viewportMode === 'twin' ? '2d' : 'twin');
  }, [handleViewportChange, viewportMode]);

  const handleResetView = useCallback(() => setResetTrigger((prev) => prev + 1), []);
  const handleOpenGuide = useCallback(() => setIsGuideOpen(true), []);
  const handleOpenAudit = useCallback(() => setIsAuditOpen(true), []);
  const handleToggleDiscoveryMode = useCallback(() => setDiscoveryMode((prev) => !prev), []);

  const handleScrubberChange = (newZ: number) => {
    setScrubberZ(newZ);
    if (selectedGalaxy) {
      handleUpdateGalaxy({
        ...selectedGalaxy,
        redshift: newZ,
      });
    } else if (galaxies.length > 0) {
      // Find closest galaxy to this redshift so the right side is visible and active
      let closest = galaxies[0];
      let minDiff = Math.abs((galaxies[0].redshift ?? 0) - newZ);
      for (let i = 1; i < galaxies.length; i++) {
        const diff = Math.abs((galaxies[i].redshift ?? 0) - newZ);
        if (diff < minDiff) {
          minDiff = diff;
          closest = galaxies[i];
        }
      }
      if (closest && minDiff < 1.2) {
        setSelectedGalaxy(closest);
      }
    }
  };

  const handleSelectById = useCallback((id: string) => {
    const found = galaxies.find((g) => g.id === id);
    if (found) {
      handleSelectGalaxy(found);
    }
  }, [galaxies, handleSelectGalaxy]);

  const handleUpdateGalaxy = useCallback((updated: Galaxy) => {
    setGalaxies((prev) => prev.map((g) => (g.id === updated.id ? updated : g)));
    setSelectedGalaxy(updated);
  }, []);

  return (
    <div className="w-screen h-screen relative flex flex-col bg-cosmos-950 text-slate-100 overflow-hidden font-sans">
      {/* Top Navbar */}
      <Navbar
        nGalaxies={galaxies.length}
        selectedId={selectedGalaxy?.id || null}
        isConnected={isConnected}
        colorMode={colorMode}
        onChangeColorMode={setColorMode}
        viewportMode={viewportMode}
        onToggleViewportMode={handleToggleViewportMode}
        onChangeViewportMode={handleViewportChange}
        onResetView={handleResetView}
        onSelectGalaxy={handleSelectById}
        onOpenGuide={handleOpenGuide}
        onOpenAudit={handleOpenAudit}
        galaxies={galaxies}
        discoveryMode={discoveryMode}
        onToggleDiscoveryMode={handleToggleDiscoveryMode}
        datasetId={datasetId}
        onSwitchDataset={handleSwitchDataset}
        fontScale={fontScale}
        onChangeFontScale={setFontScale}
      />

      {/* Main Sky & 3D Viewport Area: Persistent Viewports (Zero WebGL Context Churn once visited) */}
      <div className="flex-1 min-h-0 relative flex overflow-hidden">
          {/* 3D Galaxy Stage (Milky Way Comparator) */}
          {(visitedTwin || viewportMode === 'twin') && (selectedGalaxy || galaxies[0]) && (
            <div className={`flex-1 h-full relative ${viewportMode === 'twin' ? 'block' : 'hidden'}`}>
              <Suspense fallback={null}>
                <MilkyWayComparator3D
                  galaxy={selectedGalaxy || galaxies[0]}
                  allGalaxies={galaxies}
                  onSelectGalaxy={(g) => handleSelectGalaxy(g)}
                  onClose={() => handleViewportChange(previousViewportMode)}
                  onCloseLabel={previousViewportMode === '3d' ? 'Back to 3D Lightcone' : 'Back to 2D Sky'}
                  isActive={viewportMode === 'twin'}
                />
              </Suspense>
            </div>
          )}

          {/* 3D Cosmological Lightcone Canvas & Progenitor Trajectories */}
          {(visited3D || viewportMode === '3d') && (
            <div className={`flex-1 h-full relative ${viewportMode === '3d' ? 'block' : 'hidden'}`}>
              <Suspense fallback={null}>
                <LightconeCanvas3D
                  galaxies={galaxies}
                  selectedGalaxy={selectedGalaxy}
                  onSelectGalaxy={handleSelectGalaxy}
                  centerRa={fieldCenter.ra}
                  centerDec={fieldCenter.dec}
                  fieldRadius={fieldCenter.radius_deg}
                  resetTrigger={resetTrigger}
                  colorMode={colorMode}
                  discoveryMode={discoveryMode}
                  scrubberZ={scrubberZ}
                  onScrubberChange={handleScrubberChange}
                  isActive={viewportMode === '3d'}
                />
              </Suspense>
              <CosmicTimeScrubber
                currentRedshift={scrubberZ}
                onRedshiftChange={handleScrubberChange}
                minZ={0.0}
                maxZ={8.5}
              />
            </div>
          )}

          {/* 2D Projected Sky Canvas */}
          <div className={`flex-1 h-full relative ${viewportMode === '2d' ? 'block' : 'hidden'}`}>
            <SkyCanvas
              galaxies={galaxies}
              selectedGalaxy={selectedGalaxy}
              onSelectGalaxy={handleSelectGalaxy}
              centerRa={fieldCenter.ra}
              centerDec={fieldCenter.dec}
              fieldRadius={fieldCenter.radius_deg}
              resetTrigger={resetTrigger}
              colorMode={colorMode}
              discoveryMode={discoveryMode}
              isActive={viewportMode === '2d'}
            />

            {/* Floating Field Summary Badge (Bottom Left) */}
            <div className="absolute bottom-4 left-4 z-10 flex items-center space-x-2 bg-cosmos-900/95 border border-cosmos-800 px-3 py-1.5 rounded-lg text-xs shadow-lg pointer-events-none font-mono">
              <Layers className="w-3.5 h-3.5 text-indigo-400" />
              <span className="text-slate-300 font-semibold font-sans">
                {datasetId === 'goods_s_mock' ? 'GOODS-S Deep Mock' : 'TNG-100 Calibration'}
              </span>
              <span className="text-slate-500">•</span>
              <span className="text-slate-400">
                RA {fieldCenter.ra.toFixed(2)}°, Dec {fieldCenter.dec.toFixed(2)}°
              </span>
              <span className="text-slate-500">•</span>
              <span className="text-amber-400 font-bold">
                {isDatasetLoading ? `${galaxies.length}+ loading...` : `${galaxies.length} galaxies`}
              </span>
            </div>
          </div>
        </div>

      {/* Full-Height Right-Docked Slide-Over Galaxy Inspector (Zero Layout Shift / CLS) */}
      {selectedGalaxy && viewportMode !== 'twin' && (
        <div className="fixed top-0 right-0 bottom-0 z-40 flex">
          <Suspense fallback={null}>
            <GalaxyInspector
              galaxy={selectedGalaxy}
              allGalaxies={galaxies}
              filters={filters}
              onClose={() => setSelectedGalaxy(null)}
              onUpdateGalaxy={handleUpdateGalaxy}
              onOpenGalaxyTwin={() => handleViewportChange('twin')}
              externalZ={scrubberZ}
              onExternalZChange={setScrubberZ}
              isConnected={isConnected}
            />
          </Suspense>
        </div>
      )}

      {/* Beginner & Student Guide Modal */}
      {isGuideOpen && (
        <Suspense fallback={null}>
          <GuideModal
            isOpen={isGuideOpen}
            onClose={() => setIsGuideOpen(false)}
            fontScale={fontScale}
            onChangeFontScale={setFontScale}
          />
        </Suspense>
      )}

      {/* Scientific Sentry 4-Tier QA Audit Modal */}
      {isAuditOpen && (
        <Suspense fallback={null}>
          <SentryAuditModal isOpen={isAuditOpen} onClose={() => setIsAuditOpen(false)} isConnected={isConnected} />
        </Suspense>
      )}
    </div>
  );
};

export default App;
