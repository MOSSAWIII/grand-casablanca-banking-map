// Configuration éditoriale FR, palettes daltonien-safe et formateurs honnêtes.

export const DEFAULT_VIEW = {
  center: [-7.56, 33.54],
  zoom: 10.3,
};

export const RING_LABELS = {
  '0_Core_Casablanca': 'Cœur historique (Casablanca)',
  '1_Inner_Suburbs': 'Première couronne',
  '2_Outer_Commuting_Belt': 'Grande couronne navetteuse',
};

export const FORMAT_LABELS = {
  Retail_Standard: 'Agence retail standard',
  Succursale: 'Succursale',
  Centre_Affaires_PME: "Centre d'Affaires PME",
  Dar_Al_Moukawil: 'Dar Al Moukawil',
  Banque_Privee: 'Banque Privée',
  Guichet_or_Corner: 'Guichet / Corner',
};

export const WEALTH_LABELS = {
  Premium: 'Premium',
  Upper_Mid: 'Supérieur / Intermédiaire+',
  Mid: 'Intermédiaire',
  Popular_or_Emerging: 'Populaire / Émergent',
  Unmapped_Secondary: 'Non référencé',
};

export const WEALTH_COLORS = {
  Premium: '#0f766e',
  Upper_Mid: '#2563eb',
  Mid: '#d97706',
  Popular_or_Emerging: '#9333ea',
  Unmapped_Secondary: '#94a3b8',
};

export const OVERLAY_CAT_LABELS = {
  tram_or_station: 'Station Tram / Busway',
  rail_oncf: 'Gare ONCF',
  landuse_industrial: 'Zone industrielle',
  landuse_commercial: 'Zone commerciale',
  landuse_retail: 'Zone retail',
  hospital: 'Hôpital / Clinique',
  university: 'Université / Campus',
  mall: 'Centre commercial',
  major_mall: 'Centre commercial majeur',
  business_park: "Parc d'activités",
  industrial_zone: 'Zone industrielle majeure',
  business_district: "Quartier d'affaires",
};

export const VIEW_CONFIG = {
  coverage: {
    label: 'Couverture bancaire',
    defaultSub: 'br_per_100k',
    submetrics: [
      {
        id: 'br_per_100k',
        label: 'Agences pour 100 000 habitants',
        unit: 'agences / 100k hab.',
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
        note: 'Taux normalisé sur la population RGPH 2024. Les 28 communes sans agence sont distinguées en beige.',
      },
      {
        id: 'biz_per_br',
        label: 'Entreprises par agence bancaire',
        unit: 'entreprises / agence',
        stops: [
          [50, '#eef4fb'],
          [120, '#bdd7ee'],
          [250, '#6baed6'],
          [500, '#2171b5'],
          [1000, '#084594'],
        ],
        labels: ['50', '120', '250', '500', '1 000+'],
        unbankedColor: '#fde68a',
        note: "Nombre d'entreprises HCP 2023–2024 par agence. 28 communes sont non bancarisées (0 agence).",
      },
      {
        id: 'awb_share',
        label: "Part d'Attijariwafa bank (%)",
        unit: '% des agences',
        stops: [
          [0, '#fef9e7'],
          [10, '#fde68a'],
          [20, '#fbbf24'],
          [30, '#d97706'],
          [45, '#92400e'],
        ],
        labels: ['0 %', '10 %', '20 %', '30 %', '45 %+'],
        unbankedColor: '#eceff3',
        note: "Part d'AWB dans le total des agences des communes bancarisées.",
      },
    ],
  },

  growth: {
    label: 'Croissance 2014–2024',
    defaultSub: 'cagr',
    submetrics: [
      {
        id: 'cagr',
        label: 'Croissance démographique annuelle (TCAM 2014–2024)',
        unit: '% / an',
        stops: [
          [-3.5, '#762a83'],
          [-1.5, '#af8dc3'],
          [-0.2, '#e7d4e8'],
          [0.0, '#f7f7f7'],
          [2.0, '#a6dba0'],
          [6.0, '#1b9e77'],
          [12.0, '#00441b'],
        ],
        labels: ['-3,5 %', '-1,5 %', '0 %', '+6 %', '+14 %'],
        hasNoData: false,
        note: '69/69 communes couvertes (RGPH 2014→2024 HCP). Violet = dépeuplement du cœur ; vert foncé = boom périphérique.',
      },
      {
        id: 'biz_per_1k',
        label: 'Entreprises officielles pour 1 000 habitants',
        unit: 'ent. / 1 000 hab.',
        stops: [
          [5, '#f1f5f9'],
          [20, '#cbd5e1'],
          [40, '#64748b'],
          [75, '#334155'],
          [130, '#0f172a'],
        ],
        labels: ['5', '20', '40', '75', '130+'],
        note: 'Densité entrepreneuriale HCP 2023–2024 rapportée à la population RGPH 2024.',
      },
    ],
  },

  grid: {
    label: 'Grille 250 m',
    defaultSub: 'underserved',
    submetrics: [
      {
        id: 'underserved',
        label: 'Poches peuplées sous-bancarisées (pop × distance)',
        unit: 'hab. · km vers banque',
        stops: [
          [40, '#e0f2fe'],
          [180, '#7dd3fc'],
          [450, '#0284c7'],
          [1100, '#ea580c'],
          [2200, '#9a3412'],
          [4000, '#450a0a'],
        ],
        labels: ['Faible', '180', '450', '1,1k', '4k+'],
        note: 'Repère les carreaux de 250 m habités situés à >500 m de toute agence. Cliquez un carreau pour le détail.',
      },
      {
        id: 'pop',
        label: 'Population recalée RGPH 2024 (12 080 carreaux)',
        unit: 'hab. / carreau 250 m',
        stops: [
          [20, '#fefce8'],
          [150, '#fde047'],
          [500, '#f59e0b'],
          [1200, '#ea580c'],
          [2500, '#9a3412'],
          [4500, '#451a03'],
        ],
        labels: ['20', '150', '500', '1,2k', '4,5k+'],
        note: '12 080 carreaux habités (~250 m) recalés commune par commune sur le RGPH 2024.',
      },
      {
        id: 'awb_gap',
        label: 'Zones blanches Attijariwafa bank (pop × dist. AWB)',
        unit: 'hab. · km vers AWB',
        stops: [
          [80, '#fef9c3'],
          [350, '#fde047'],
          [900, '#f59e0b'],
          [2000, '#d97706'],
          [4000, '#78350f'],
        ],
        labels: ['Faible', '350', '900', '2k', '4k+'],
        note: "Poches résidentielles éloignées de l'agence Attijariwafa bank la plus proche.",
      },
      {
        id: 'bld',
        label: 'Empreintes de bâtiments OSM',
        unit: 'bâtiments / 250 m',
        stops: [
          [0, '#f8fafc'],
          [15, '#cbd5e1'],
          [60, '#64748b'],
          [180, '#334155'],
          [450, '#0f172a'],
        ],
        labels: ['0', '15', '60', '180', '450+'],
        note: '71 577 empreintes de bâtiments OSM indexées sur le bassin métropolitain.',
      },
    ],
  },

  branches: {
    label: 'Réseau agences',
    defaultSub: 'awb_vs_rivals',
    submetrics: [
      {
        id: 'awb_vs_rivals',
        label: 'Attijariwafa bank vs concurrents',
        unit: '1 429 agences',
        categorical: [
          { color: '#d97706', label: 'Attijariwafa bank (274)' },
          { color: '#475569', label: 'Concurrents (1 155)' },
        ],
        note: 'AWB en or-ambre avec halo. Cliquez une agence pour voir Wafacash, GAB, loyers 2026 et temps OSRM.',
      },
      {
        id: 'wealth',
        label: 'Standing immobilier 2026 (prix & loyers)',
        unit: 'Segment 2026',
        categorical: [
          { color: '#0f766e', label: 'Premium' },
          { color: '#2563eb', label: 'Supérieur' },
          { color: '#d97706', label: 'Intermédiaire' },
          { color: '#9333ea', label: 'Populaire / Émergent' },
          { color: '#94a3b8', label: 'Non référencé' },
        ],
        note: 'Segmentation immobilière 2026 (ReaConsult, Yakeey, FeenWay).',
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
    branchesOverlay: false,
    transit: false,
    poles: false,
    center: [-7.58, 33.50],
    zoom: 10.8,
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

const intFmt = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 });
const dec1Fmt = new Intl.NumberFormat('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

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
  return `${sign}${dec1Fmt.format(v)} %`;
}

export function fmtDist(meters) {
  if (isMissing(meters)) return null;
  if (meters >= 1000) return `${(meters / 1000).toFixed(2).replace('.', ',')} km`;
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
    return '<span class="kv-v no-data">Données indisponibles</span>';
  }
  return `<span class="kv-v">${escapeHtml(formatted)}</span>`;
}
