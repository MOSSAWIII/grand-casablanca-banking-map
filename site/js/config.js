// Shared configuration, colorblind-safe palettes, view metadata, and honest formatters.

export const DEFAULT_VIEW = {
  center: [-7.56, 33.54],
  zoom: 10.3,
};

export const RING_LABELS = {
  '0_Core_Casablanca': 'Core Casablanca',
  '1_Inner_Suburbs': 'Inner suburbs',
  '2_Outer_Commuting_Belt': 'Outer commuting belt',
};

export const FORMAT_LABELS = {
  Retail_Standard: 'Retail standard',
  Succursale: 'Succursale',
  Centre_Affaires_PME: 'PME business center',
  Dar_Al_Moukawil: 'Dar Al Moukawil',
  Banque_Privee: 'Private banking',
  Guichet_or_Corner: 'Guichet / corner',
};

export const WEALTH_COLORS = {
  Premium: '#0f766e',
  Upper_Mid: '#2563eb',
  Mid: '#d97706',
  Popular_or_Emerging: '#9333ea',
  Unmapped_Secondary: '#94a3b8',
};

// Colorblind-safe palettes (Paul Tol & Viridis/Cividis inspired)
export const VIEW_CONFIG = {
  coverage: {
    label: 'Banking coverage',
    defaultSub: 'br_per_100k',
    submetrics: [
      {
        id: 'br_per_100k',
        label: 'Branches per 100k residents',
        unit: 'branches / 100k hab.',
        stops: [
          [0.1, '#e6f2f1'],
          [5, '#99d5cf'],
          [15, '#4db6ac'],
          [35, '#0f766e'],
          [75, '#115e59'],
          [120, '#042f2e'],
        ],
        labels: ['>0', '15', '35', '75', '120+'],
        unbankedColor: '#f5ebe0',
        note: 'Normalized rate across RGPH 2024 population. Communes with 0 branches are shown distinctly as Unbanked.',
      },
      {
        id: 'biz_per_br',
        label: 'Businesses per bank branch',
        unit: 'businesses / branch',
        stops: [
          [50, '#eef4fb'],
          [120, '#bdd7ee'],
          [250, '#6baed6'],
          [500, '#2171b5'],
          [1000, '#084594'],
        ],
        labels: ['50', '120', '250', '500', '1,000+'],
        unbankedColor: '#fde68a',
        note: 'Higher values indicate more official HCP businesses competing per branch. 28 communes have 0 branches (Unbanked).',
      },
      {
        id: 'awb_share',
        label: 'Attijariwafa bank share',
        unit: '% of commune branches',
        stops: [
          [0, '#fef9e7'],
          [10, '#fde68a'],
          [20, '#fbbf24'],
          [30, '#d97706'],
          [45, '#92400e'],
        ],
        labels: ['0%', '10%', '20%', '30%', '45%+'],
        unbankedColor: '#eceff3',
        note: 'AWB share of total bank branches in banked communes. Communes with 0 branches are marked Unbanked.',
      },
    ],
  },

  growth: {
    label: 'Demographic growth',
    defaultSub: 'cagr',
    submetrics: [
      {
        id: 'cagr',
        label: 'Population CAGR (2014–2024)',
        unit: '% / year',
        // Diverging purple (decline) <-> pale neutral <-> teal-green (growth) — colorblind-safe
        stops: [
          [-3.5, '#762a83'],
          [-1.5, '#af8dc3'],
          [-0.2, '#e7d4e8'],
          [0.0, '#f7f7f7'],
          [1.5, '#a6dba0'],
          [3.5, '#1b9e77'],
          [7.0, '#005a32'],
        ],
        labels: ['-3.5%', '-1.5%', '0%', '+3.5%', '+7.4%'],
        hasNoData: true,
        note: 'Purple = shrinking urban core; green = fast-growing suburbs. 38 of 69 communes lack a 2014 baseline and are hatched as No data (never 0%).',
      },
      {
        id: 'biz_per_1k',
        label: 'Official businesses per 1k residents',
        unit: 'businesses / 1k hab.',
        stops: [
          [5, '#f1f5f9'],
          [20, '#cbd5e1'],
          [40, '#64748b'],
          [75, '#334155'],
          [130, '#0f172a'],
        ],
        labels: ['5', '20', '40', '75', '130+'],
        note: 'HCP 2023–2024 business census normalized per 1,000 RGPH 2024 inhabitants.',
      },
    ],
  },

  grid: {
    label: '250 m Grid',
    defaultSub: 'underserved',
    submetrics: [
      {
        id: 'underserved',
        label: 'Underserved hotspots (pop × distance to bank)',
        unit: 'pop · km to nearest bank',
        stops: [
          [50, '#f0f9ff'],
          [200, '#bae6fd'],
          [500, '#38bdf8'],
          [1200, '#0284c7'],
          [2500, '#9a3412'],
          [4500, '#7c2d12'],
        ],
        labels: ['Low', '200', '500', '1.2k', '4.5k+'],
        note: 'Highlights populated 250 m cells (>1 km from any bank). Click any cell for exact population and distance in meters.',
      },
      {
        id: 'pop',
        label: 'Recalibrated population (RGPH 2024)',
        unit: 'inhabitants / 250 m cell',
        stops: [
          [20, '#fefce8'],
          [150, '#fde047'],
          [500, '#f59e0b'],
          [1200, '#ea580c'],
          [2500, '#9a3412'],
          [4500, '#451a03'],
        ],
        labels: ['20', '150', '500', '1.2k', '4.5k+'],
        note: '12,080 inhabited ~250 m cells reconciled commune-by-commune to official RGPH 2024 totals.',
      },
      {
        id: 'awb_gap',
        label: 'AWB white space (pop × distance to AWB)',
        unit: 'pop · km to nearest AWB',
        stops: [
          [100, '#fefce8'],
          [400, '#fde68a'],
          [1000, '#f59e0b'],
          [2200, '#d97706'],
          [4500, '#78350f'],
        ],
        labels: ['Low', '400', '1k', '2.2k', '4.5k+'],
        note: 'Populated cells far from the nearest Attijariwafa bank branch.',
      },
      {
        id: 'bld',
        label: 'OSM building footprints',
        unit: 'buildings / 250 m cell',
        stops: [
          [0, '#f8fafc'],
          [15, '#cbd5e1'],
          [60, '#64748b'],
          [180, '#334155'],
          [450, '#0f172a'],
        ],
        labels: ['0', '15', '60', '180', '450+'],
        note: '71,577 OSM building footprints indexed. Note: n_osm_shops_500m is 0 across all cells and omitted.',
      },
    ],
  },

  branches: {
    label: 'Bank branches',
    defaultSub: 'awb_vs_rivals',
    submetrics: [
      {
        id: 'awb_vs_rivals',
        label: 'Attijariwafa bank vs. rivals',
        unit: '1,356 branches',
        categorical: [
          { color: '#d97706', label: 'Attijariwafa bank (239)' },
          { color: '#475569', label: 'Rival banks (1,117)' },
        ],
        note: 'AWB branches are highlighted in amber-gold with a halo. Click any dot for catchment, rent, and OSRM routing.',
      },
      {
        id: 'wealth',
        label: 'Real-estate wealth tier (2026)',
        unit: '2026 market tier',
        categorical: [
          { color: '#0f766e', label: 'Premium' },
          { color: '#2563eb', label: 'Upper Mid' },
          { color: '#d97706', label: 'Mid' },
          { color: '#9333ea', label: 'Popular / Emerging' },
          { color: '#94a3b8', label: 'Unmapped / No data' },
        ],
        note: 'Neighborhood 2026 residential & commercial pricing tiers (ReaConsult, Yakeey, FeenWay).',
      },
    ],
  },
};

export const PRESETS = {
  core: {
    view: 'coverage',
    sub: 'br_per_100k',
    brand: 'ALL',
    ring: '0_Core_Casablanca',
    format: 'ALL',
    branchesOverlay: true,
    transit: false,
    poles: false,
    center: [-7.615, 33.582],
    zoom: 12.1,
  },
  whitespace: {
    view: 'grid',
    sub: 'underserved',
    brand: 'ALL',
    ring: 'ALL',
    format: 'ALL',
    branchesOverlay: true,
    transit: false,
    poles: false,
    center: [-7.62, 33.48],
    zoom: 10.9,
  },
  awb: {
    view: 'branches',
    sub: 'awb_vs_rivals',
    brand: 'ALL',
    ring: 'ALL',
    format: 'ALL',
    branchesOverlay: true,
    transit: false,
    poles: false,
    center: [-7.58, 33.565],
    zoom: 11.4,
  },
  transit: {
    view: 'growth',
    sub: 'cagr',
    brand: 'AWB_ONLY',
    ring: 'ALL',
    format: 'ALL',
    branchesOverlay: true,
    transit: true,
    poles: true,
    center: [-7.58, 33.57],
    zoom: 11.3,
  },
};

// Honest formatters — never coerce null/NaN to 0
const intFmt = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const dec1Fmt = new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export function isMissing(v) {
  return v === null || v === undefined || (typeof v === 'number' && Number.isNaN(v));
}

export function fmtInt(v, suffix = '') {
  if (isMissing(v)) return null;
  return `${intFmt.format(v)}${suffix}`;
}

export function fmtDec(v, suffix = '') {
  if (isMissing(v)) return null;
  return `${dec1Fmt.format(v)}${suffix}`;
}

export function fmtSignedPct(v) {
  if (isMissing(v)) return null;
  const sign = v > 0 ? '+' : '';
  return `${sign}${dec1Fmt.format(v)}%`;
}

export function fmtDist(meters) {
  if (isMissing(meters)) return null;
  if (meters >= 1000) return `${(meters / 1000).toFixed(2)} km`;
  return `${Math.round(meters)} m`;
}

export function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

export function valCell(formatted) {
  if (formatted === null || formatted === undefined) {
    return '<span class="kv-v no-data">No data</span>';
  }
  return `<span class="kv-v">${escapeHtml(formatted)}</span>`;
}
