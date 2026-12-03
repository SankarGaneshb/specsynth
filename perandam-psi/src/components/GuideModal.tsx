import React, { useState, useEffect } from 'react';
import { X, Sparkles, Sliders, ShieldCheck, Compass, Eye } from 'lucide-react';
import {
  CosmicFontScaleSelector,
  FontScale,
  FONT_SCALE_STORAGE_KEY,
} from './CosmicFontScaleSelector';

interface GuideModalProps {
  isOpen: boolean;
  onClose: () => void;
  fontScale?: FontScale;
  onChangeFontScale?: (scale: FontScale) => void;
}

const FONT_SCALE_STYLES: Record<
  FontScale,
  {
    modalWidth: string;
    title: string;
    subtitle: string;
    heading: string;
    body: string;
    card: string;
    button: string;
  }
> = {
  S: {
    modalWidth: 'max-w-2xl',
    title: 'text-lg',
    subtitle: 'text-xs',
    heading: 'text-sm',
    body: 'text-xs leading-relaxed',
    card: 'text-xs leading-snug',
    button: 'px-4 py-1.5 text-xs',
  },
  M: {
    modalWidth: 'max-w-3xl',
    title: 'text-xl',
    subtitle: 'text-sm',
    heading: 'text-base',
    body: 'text-sm leading-relaxed',
    card: 'text-sm leading-snug',
    button: 'px-5 py-2 text-sm',
  },
  L: {
    modalWidth: 'max-w-4xl',
    title: 'text-2xl',
    subtitle: 'text-base',
    heading: 'text-lg',
    body: 'text-base leading-relaxed',
    card: 'text-base leading-normal',
    button: 'px-6 py-2.5 text-base',
  },
};

export const GuideModal: React.FC<GuideModalProps> = ({
  isOpen,
  onClose,
  fontScale: controlledFontScale,
  onChangeFontScale,
}) => {
  const [internalFontScale, setInternalFontScale] = useState<FontScale>(() => {
    if (typeof window === 'undefined') return 'M';
    const saved = window.localStorage.getItem(FONT_SCALE_STORAGE_KEY);
    return saved === 'S' || saved === 'M' || saved === 'L' ? saved : 'M';
  });

  const fontScale = controlledFontScale ?? internalFontScale;
  const setFontScale = (scale: FontScale) => {
    if (onChangeFontScale) {
      onChangeFontScale(scale);
    } else {
      setInternalFontScale(scale);
    }
  };

  useEffect(() => {
    if (!controlledFontScale && typeof window !== 'undefined') {
      window.localStorage.setItem(FONT_SCALE_STORAGE_KEY, internalFontScale);
    }
  }, [controlledFontScale, internalFontScale]);

  if (!isOpen) return null;

  const s = FONT_SCALE_STYLES[fontScale];

  return (
    <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4 select-none">
      <div className={`bg-cosmos-900 border border-cosmos-700 rounded-2xl ${s.modalWidth} w-full max-h-[90vh] flex flex-col shadow-2xl text-slate-200 overflow-hidden transition-all`}>
        {/* Header */}
        <div className="flex items-center justify-between gap-3 px-6 py-4 border-b border-cosmos-800 flex-shrink-0">
          <div className="flex items-center space-x-3">
            <div className="w-9 h-9 rounded-lg bg-indigo-600/30 border border-indigo-500/50 flex items-center justify-center text-indigo-400 flex-shrink-0">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <h2 className={`${s.title} font-bold text-slate-100`}>Student & Beginner's Guide to PerandamΨ</h2>
              <p className={`${s.subtitle} text-slate-400`}>Zero Astrophysics background needed — here is what you are looking at!</p>
            </div>
          </div>

          <div className="flex items-center space-x-2 flex-shrink-0">
            <CosmicFontScaleSelector
              fontScale={fontScale}
              onChangeFontScale={setFontScale}
            />

            <button
              onClick={onClose}
              aria-label="Close guide"
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-cosmos-800 transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="px-6 py-5 space-y-5 overflow-y-auto flex-1">
          {/* Section 1 */}
          <div className="bg-cosmos-950/80 border border-cosmos-800/80 rounded-xl p-4">
            <h3 className={`${s.heading} font-semibold text-cyan-300 flex items-center space-x-2 mb-2`}>
              <Eye className="w-4 h-4 flex-shrink-0" />
              <span>1. What are those glowing dots?</span>
            </h3>
            <p className={`${s.body} text-slate-300`}>
              Every single dot on screen is <strong>not a star</strong> — it is an entire <strong>galaxy</strong> containing billions of stars! Datasets include analytical forward-modeled mocks and <em>IllustrisTNG</em>-calibrated reference samples, rendered as if observed through NASA's <strong>James Webb Space Telescope (JWST)</strong>. Inspect Provenance in each galaxy card to see whether a record is verified simulation-derived or analytical mock.
            </p>
            <div className={`mt-3 grid grid-cols-1 sm:grid-cols-3 gap-2.5 ${s.card}`}>
              <div className="bg-sky-950/40 border border-sky-800/40 rounded-lg p-3 text-sky-200">
                <span className="font-bold text-sky-400">🔵 Blue Galaxies:</span> Young, energetic baby galaxies bursting with hot newly formed stars.
              </div>
              <div className="bg-amber-950/40 border border-amber-800/40 rounded-lg p-3 text-amber-200">
                <span className="font-bold text-amber-400">🟡 Gold Galaxies:</span> Mature, middle-aged galaxies (similar to our Milky Way).
              </div>
              <div className="bg-rose-950/40 border border-rose-800/40 rounded-lg p-3 text-rose-200">
                <span className="font-bold text-rose-400">🔴 Red Galaxies:</span> Either filled with cosmic dust smoke, or very distant primordial galaxies near the Big Bang.
              </div>
            </div>
          </div>

          {/* Section 2 */}
          <div className="bg-cosmos-950/80 border border-cosmos-800/80 rounded-xl p-4">
            <h3 className={`${s.heading} font-semibold text-amber-300 flex items-center space-x-2 mb-2.5`}>
              <Compass className="w-4 h-4 flex-shrink-0" />
              <span>2. The 4 Letters in the Inspector (ABCD of Astrophysics)</span>
            </h3>
            <div className={`grid grid-cols-1 sm:grid-cols-2 gap-3 ${s.card}`}>
              <div className="p-3 bg-cosmos-900 rounded-lg border border-cosmos-800">
                <span className="font-bold text-indigo-400 font-mono">log M* (Stellar Mass):</span>
                <p className={`${s.body} text-slate-300 mt-1`}>
                  How heavy the galaxy is compared to our Sun (M☉). 10<sup>10</sup> means 10 billion suns.
                </p>
              </div>
              <div className="p-3 bg-cosmos-900 rounded-lg border border-cosmos-800">
                <span className="font-bold text-amber-400 font-mono">z (Redshift):</span>
                <p className={`${s.body} text-slate-300 mt-1`}>
                  The cosmic time machine! <em>z = 0.5</em> is recent (5 billion years ago), while <em>z = 7</em> is looking back 13 billion years into cosmic dawn.
                </p>
              </div>
              <div className="p-3 bg-cosmos-900 rounded-lg border border-cosmos-800">
                <span className="font-bold text-cyan-400 font-mono">ψ(t) (SFR):</span>
                <p className={`${s.body} text-slate-300 mt-1`}>
                  Star Formation Rate. How many new suns this galaxy births each year (e.g. 5 M☉/year).
                </p>
              </div>
              <div className="p-3 bg-cosmos-900 rounded-lg border border-cosmos-800">
                <span className="font-bold text-rose-400 font-mono">Av (Dust Attenuation):</span>
                <p className={`${s.body} text-slate-300 mt-1`}>
                  Cosmic sunglasses / smog. Higher values mean more dust absorbing blue and ultraviolet light.
                </p>
              </div>
            </div>
          </div>

          {/* Section 3 */}
          <div className="bg-cosmos-950/80 border border-cosmos-800/80 rounded-xl p-4">
            <h3 className={`${s.heading} font-semibold text-emerald-300 flex items-center space-x-2 mb-2`}>
              <Sliders className="w-4 h-4 flex-shrink-0" />
              <span>3. Try These 2 Experiments with the Sliders!</span>
            </h3>
            <ul className={`${s.body} text-slate-300 space-y-2.5 list-disc list-inside`}>
              <li>
                <strong>Experiment 1 (The Time Machine):</strong> Move the <strong>Redshift (z)</strong> slider to 7.0. Notice how the vertical JWST filter lines shift relative to the galaxy spectrum—because distant light is stretched into the infrared by the expanding universe!
              </li>
              <li>
                <strong>Experiment 2 (The Smog Test):</strong> Move the <strong>Dust (Av)</strong> slider up to 2.5. Watch the left (UV) side of the curve collapse downward while the right side stays protected!
              </li>
            </ul>
          </div>

          {/* Section 4 */}
          <div className={`bg-emerald-950/40 border border-emerald-800/40 rounded-xl p-3.5 flex items-start space-x-3 ${s.card} text-emerald-200`}>
            <ShieldCheck className="w-6 h-6 text-emerald-400 flex-shrink-0 mt-0.5" />
            <div>
              <span className="font-bold text-emerald-300">What does "Sentry Pristine" mean?</span>
              <p className={`${s.body} text-emerald-200/90 mt-1`}>
                SpecSynth runs an automated quality guard called "Scientific Sentry" across 4 numerical and astrophysical tiers (non-negative fluxes, stellar population age limits, population variance, and NaN/Inf quarantine). Open "Sentry QA Audit" in the top bar for live Zarr audit counts; galaxies flagged "ANOMALY" represent intentional diagnostic edge cases.
              </p>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-3.5 border-t border-cosmos-800 flex justify-end flex-shrink-0 bg-cosmos-900">
          <button
            onClick={onClose}
            className={`${s.button} font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white transition-colors`}
          >
            Got it, Let's Explore!
          </button>
        </div>
      </div>
    </div>
  );
};
