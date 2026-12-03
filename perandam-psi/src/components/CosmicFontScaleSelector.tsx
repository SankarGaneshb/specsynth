import React from 'react';

export type FontScale = 'S' | 'M' | 'L';

export const FONT_SCALE_STORAGE_KEY = 'perandam_ui_font_scale';

export const FONT_SCALE_ROOT_PX: Record<FontScale, number> = {
  S: 14,
  M: 16,
  L: 18,
};

interface CosmicFontScaleSelectorProps {
  fontScale: FontScale;
  onChangeFontScale: (scale: FontScale) => void;
  compact?: boolean;
}

export const CosmicFontScaleSelector: React.FC<CosmicFontScaleSelectorProps> = ({
  fontScale,
  onChangeFontScale,
  compact = false,
}) => {
  return (
    <div
      role="group"
      aria-label="Interface font size"
      className={`flex items-center space-x-1 bg-cosmos-950 border border-cosmos-700 rounded-lg px-1.5 ${
        compact ? 'py-0.5' : 'py-0.5'
      }`}
      title="Adjust interface text size (Compact / Standard / Large)"
    >
      <span className="text-[11px] font-mono text-slate-400 pl-1 pr-0.5 select-none" aria-hidden="true">
        Aa
      </span>

      {/* Small: Compact Star */}
      <button
        type="button"
        onClick={() => onChangeFontScale('S')}
        aria-pressed={fontScale === 'S'}
        aria-label="Compact text size"
        title="Compact text (Star)"
        className={`p-1 rounded-md transition-all cursor-pointer flex items-center justify-center ${
          fontScale === 'S'
            ? 'bg-indigo-600 text-white shadow-sm ring-1 ring-indigo-400/60'
            : 'text-slate-400 hover:text-slate-200 hover:bg-cosmos-800/70'
        }`}
      >
        <svg viewBox="0 0 24 24" className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M12 3l1.9 5.6L19.5 10.5l-5.6 1.9L12 18l-1.9-5.6L4.5 10.5l5.6-1.9L12 3z" fill="currentColor" fillOpacity="0.25" />
        </svg>
      </button>

      {/* Medium: Spiral Galaxy */}
      <button
        type="button"
        onClick={() => onChangeFontScale('M')}
        aria-pressed={fontScale === 'M'}
        aria-label="Standard text size"
        title="Standard text (Spiral Galaxy)"
        className={`p-1 rounded-md transition-all cursor-pointer flex items-center justify-center ${
          fontScale === 'M'
            ? 'bg-indigo-600 text-white shadow-sm ring-1 ring-indigo-400/60'
            : 'text-slate-400 hover:text-slate-200 hover:bg-cosmos-800/70'
        }`}
      >
        <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round">
          <circle cx="12" cy="12" r="2" fill="currentColor" />
          <path d="M12 10c2.8-3 7.5-1.5 7.5 2.5 0 3.5-3.2 6.5-7.5 6.5" />
          <path d="M12 14c-2.8 3-7.5 1.5-7.5-2.5 0-3.5 3.2-6.5 7.5-6.5" />
        </svg>
      </button>

      {/* Large: Super-Galaxy / JWST Hex */}
      <button
        type="button"
        onClick={() => onChangeFontScale('L')}
        aria-pressed={fontScale === 'L'}
        aria-label="Large text size"
        title="Large text (JWST Deep Field)"
        className={`p-1 rounded-md transition-all cursor-pointer flex items-center justify-center ${
          fontScale === 'L'
            ? 'bg-indigo-600 text-white shadow-sm ring-1 ring-indigo-400/60'
            : 'text-slate-400 hover:text-slate-200 hover:bg-cosmos-800/70'
        }`}
      >
        <svg viewBox="0 0 24 24" className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round">
          <polygon points="12,2.5 20.2,7.25 20.2,16.75 12,21.5 3.8,16.75 3.8,7.25" fill="currentColor" fillOpacity="0.18" />
          <polygon points="12,7 16.3,9.5 16.3,14.5 12,17 7.7,14.5 7.7,9.5" />
          <circle cx="12" cy="12" r="1.4" fill="currentColor" />
        </svg>
      </button>
    </div>
  );
};
