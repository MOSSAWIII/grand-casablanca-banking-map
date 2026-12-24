import {
  DEFAULT_VIEW,
  escapeHtml,
  fmtInt,
  FORMAT_LABELS,
  PRESETS,
  VIEW_CONFIG,
} from './config.js';
import { renderBranchInspector, renderCommuneInspector, renderGridInspector } from './inspector.js';
import { CasablancaMap } from './map.js';
import { initCommuneTable } from './table.js';

const getBasePath = () => {
  const path = window.location.pathname;
  return path.substring(0, path.lastIndexOf('/') + 1);
};
const BASE_PATH = getBasePath();

const state = {
  view: 'coverage',
  sub: 'br_per_100k',
  brand: 'ALL',
  ring: 'ALL',
  format: 'ALL',
  branchesOverlay: false,
  transit: false,
  poles: false,
  activePreset: null,
};

let meta = null;
let communesAll = [];
let communesGeo = null;
let branchesGeo = null;
let overlaysGeo = null;
let realEstate = null;
let dqReport = null;
let casaMap = null;

function showToast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => {
    el.hidden = true;
  }, 2200);
}

function resetStateDefaults() {
  state.view = 'coverage';
  state.sub = 'br_per_100k';
  state.brand = 'ALL';
  state.ring = 'ALL';
  state.format = 'ALL';
  state.branchesOverlay = false;
  state.transit = false;
  state.poles = false;
  state.activePreset = null;
}

function readUrlHash() {
  resetStateDefaults();
  const hash = window.location.hash.replace(/^#/, '');
  if (!hash) return null;
  const params = new URLSearchParams(hash);
  if (params.get('view') && VIEW_CONFIG[params.get('view')]) state.view = params.get('view');
  if (params.get('sub')) state.sub = params.get('sub');
  if (params.get('brand')) state.brand = params.get('brand');
  if (params.get('ring')) state.ring = params.get('ring');
  if (params.get('format')) state.format = params.get('format');
  if (params.has('br')) state.branchesOverlay = params.get('br') === '1';
  if (params.has('tr')) state.transit = params.get('tr') === '1';
  if (params.has('po')) state.poles = params.get('po') === '1';

  const z = params.get('z');
  if (z) {
    const parts = z.split('/').map(Number);
    if (parts.length === 3 && parts.every((n) => !Number.isNaN(n))) {
      return { zoom: parts[0], center: [parts[2], parts[1]] };
    }
  }
  return null;
}

function writeUrlHash() {
  if (!casaMap) return;
  const c = casaMap.map.getCenter();
  const z = casaMap.map.getZoom();
  const params = new URLSearchParams();
  params.set('view', state.view);
  params.set('sub', state.sub);
  if (state.brand !== 'ALL') params.set('brand', state.brand);
  if (state.ring !== 'ALL') params.set('ring', state.ring);
  if (state.format !== 'ALL') params.set('format', state.format);
  params.set('br', state.branchesOverlay ? '1' : '0');
  if (state.transit) params.set('tr', '1');
  if (state.poles) params.set('po', '1');
  params.set('z', `${z.toFixed(2)}/${c.lat.toFixed(4)}/${c.lng.toFixed(4)}`);
  history.replaceState(null, '', `#${params.toString()}`);
}

function populateSubmetrics() {
  const cfg = VIEW_CONFIG[state.view];
  const sel = document.getElementById('submetric-select');
  sel.innerHTML = cfg.submetrics
    .map((m) => `<option value="${m.id}">${escapeHtml(m.label)}</option>`)
    .join('');
  if (!cfg.submetrics.some((m) => m.id === state.sub)) {
    state.sub = cfg.defaultSub;
  }
  sel.value = state.sub;
}

function renderLegend() {
  const cfg = VIEW_CONFIG[state.view].submetrics.find((s) => s.id === state.sub) || VIEW_CONFIG[state.view].submetrics[0];
  document.getElementById('legend-unit').textContent = cfg.unit || '';
  document.getElementById('legend-note').textContent = cfg.note || '';
  const body = document.getElementById('legend-body');

  if (cfg.categorical) {
    body.innerHTML = `<div class="legend-special-row">${cfg.categorical
      .map(
        (item) =>
          `<span class="legend-item"><span class="legend-swatch" style="background:${item.color}"></span>${escapeHtml(item.label)}</span>`
      )
      .join('')}</div>`;
    return;
  }

  const rampHtml = `<div class="legend-ramp">${cfg.stops
    .map(([, color]) => `<span style="background:${color}"></span>`)
    .join('')}</div>`;
  const labelsHtml = `<div class="legend-labels">${cfg.labels
    .map((l) => `<span>${escapeHtml(l)}</span>`)
    .join('')}</div>`;

  const specials = [];
  if (cfg.unbankedColor) {
    specials.push(
      `<span class="legend-item"><span class="legend-swatch" style="background:${cfg.unbankedColor}"></span>Non bancarisée (0 agence)</span>`
    );
  }
  if (cfg.hasNoData) {
    specials.push(
      `<span class="legend-item"><span class="legend-swatch hatch"></span>Données indisponibles (sans base 2014)</span>`
    );
  }
  const specialHtml = specials.length ? `<div class="legend-special-row">${specials.join('')}</div>` : '';
  body.innerHTML = rampHtml + labelsHtml + specialHtml;
}

function updateKpis() {
  if (!branchesGeo || !meta) return;
  const filtered = branchesGeo.features.filter((f) => {
    const p = f.properties;
    if (state.ring !== 'ALL' && p.ring !== state.ring) return false;
    if (state.format !== 'ALL' && p.fmt !== state.format) return false;
    if (state.brand === 'AWB_ONLY' && !p.awb) return false;
    if (state.brand === 'RIVALS_ONLY' && p.awb) return false;
    if (state.brand !== 'ALL' && state.brand !== 'AWB_ONLY' && state.brand !== 'RIVALS_ONLY' && p.brand !== state.brand) {
      return false;
    }
    return true;
  });
  const total = filtered.length;
  const awb = filtered.filter((f) => f.properties.awb).length;
  const share = total > 0 ? `${((awb / total) * 100).toFixed(1).replace('.', ',')} %` : '0,0 %';

  document.getElementById('kpi-branches').textContent = fmtInt(total);
  document.getElementById('kpi-awb').textContent = fmtInt(awb);
  const awbLbl = document.querySelector('#kpi-strip .kpi-accent .kpi-lbl');
  if (awbLbl) awbLbl.textContent = `AWB · ${share}`;
  document.getElementById('kpi-pop').textContent = `${(meta.totals.pop_rgph2024 / 1e6).toFixed(2).replace('.', ',')} M`;
}

async function syncUiAndMap() {
  document.querySelectorAll('.view-btn').forEach((btn) => {
    const active = btn.dataset.view === state.view;
    btn.classList.toggle('active', active);
    if (btn.getAttribute('role') === 'tab') {
      btn.setAttribute('aria-selected', String(active));
    }
  });

  document.querySelectorAll('.ring-pill').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.ring === state.ring);
  });

  document.querySelectorAll('.chip-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.preset === state.activePreset);
  });

  populateSubmetrics();
  document.getElementById('filter-brand').value = state.brand;
  document.getElementById('filter-ring').value = state.ring;
  document.getElementById('filter-format').value = state.format;
  document.getElementById('toggle-branches-overlay').checked = state.view === 'branches' ? true : state.branchesOverlay;
  document.getElementById('toggle-branches-overlay').disabled = state.view === 'branches';
  document.getElementById('toggle-transit').checked = state.transit;
  document.getElementById('toggle-poles').checked = state.poles;

  renderLegend();
  updateKpis();

  if (state.view === 'grid' && !casaMap.gridLoaded) {
    const loader = document.getElementById('map-loading');
    loader.hidden = false;
    try {
      await casaMap.ensureGridLoaded(BASE_PATH);
    } catch {
      showToast('Erreur de chargement de la grille 250 m.');
    } finally {
      loader.hidden = true;
    }
  }

  casaMap.applyState(state);
  writeUrlHash();
}

function selectCommuneById(communeObj) {
  const full = communesAll.find((c) => c.id === communeObj.id) || communeObj;
  renderCommuneInspector(full, {
    onFilterCommune: (c) => {
      state.view = 'branches';
      state.sub = 'awb_vs_rivals';
      state.activePreset = null;
      syncUiAndMap();
      const feat = communesGeo.features.find((f) => f.properties.id === c.id);
      if (feat) casaMap.flyTo([feat.properties.clon, feat.properties.clat], 13.0);
    },
  });
  const feat = communesGeo.features.find((f) => f.properties.id === full.id);
  if (feat) {
    casaMap.highlightCommune(full.id);
    casaMap.flyTo([feat.properties.clon, feat.properties.clat], 12.2);
  } else {
    casaMap.highlightCommune('');
    showToast(`${full.id} n'a pas de polygone OSM — fiche RGPH affichée.`);
  }
}

function initSearch() {
  const input = document.getElementById('global-search');
  const resultsEl = document.getElementById('search-results');

  const index = [
    ...communesAll.map((c) => ({
      type: 'commune',
      title: c.id,
      sub: `${c.province} · ${fmtInt(c.pop24)} hab.${c.has_geom ? '' : ' · Sans polygone'}`,
      tag: c.unbanked ? 'Non banc.' : `${c.branches} ag.`,
      awb: false,
      ref: c,
    })),
    ...branchesGeo.features.map((f) => ({
      type: 'branch',
      title: f.properties.name || f.properties.brand,
      sub: `${f.properties.brand} · ${f.properties.comm}`,
      tag: f.properties.awb ? 'AWB' : 'Agence',
      awb: f.properties.awb,
      ref: f,
    })),
    ...overlaysGeo.features
      .filter((f) => f.properties.name)
      .map((f) => ({
        type: 'overlay',
        title: f.properties.name,
        sub: f.properties.cat.replaceAll('_', ' '),
        tag: f.properties.layer === 'rapid_transit' ? 'Transport' : 'Pôle',
        awb: false,
        ref: f,
      })),
  ];

  let activeIdx = -1;
  let currentMatches = [];

  function renderMatches(q) {
    const term = q.trim().toLowerCase();
    if (!term) {
      resultsEl.hidden = true;
      currentMatches = [];
      return;
    }
    currentMatches = index
      .filter((item) => item.title.toLowerCase().includes(term) || item.sub.toLowerCase().includes(term))
      .slice(0, 12);
    activeIdx = -1;

    if (!currentMatches.length) {
      resultsEl.innerHTML = '<div class="search-item"><span class="search-item-sub">Aucun résultat correspondant.</span></div>';
      resultsEl.hidden = false;
      return;
    }

    resultsEl.innerHTML = currentMatches
      .map(
        (m, i) => `<button type="button" class="search-item" role="option" data-idx="${i}" aria-selected="false">
          <span class="search-item-main">
            <span class="search-item-title">${escapeHtml(m.title)}</span>
            <span class="search-item-sub">${escapeHtml(m.sub)}</span>
          </span>
          <span class="search-tag ${m.awb ? 'tag-awb' : ''}">${escapeHtml(m.tag)}</span>
        </button>`
      )
      .join('');
    resultsEl.hidden = false;
  }

  function pick(item) {
    resultsEl.hidden = true;
    input.value = '';
    if (item.type === 'commune') {
      selectCommuneById(item.ref);
    } else if (item.type === 'branch') {
      const coords = item.ref.geometry.coordinates;
      casaMap.flyTo(coords, 15.0);
      renderBranchInspector(item.ref.properties, realEstate.medians);
    } else if (item.type === 'overlay') {
      if (item.ref.properties.layer === 'rapid_transit') state.transit = true;
      else state.poles = true;
      syncUiAndMap();
      casaMap.flyTo(item.ref.geometry.coordinates, 14.5);
    }
  }

  input.addEventListener('input', (e) => renderMatches(e.target.value));
  resultsEl.addEventListener('click', (e) => {
    const btn = e.target.closest('.search-item[data-idx]');
    if (!btn) return;
    pick(currentMatches[Number(btn.dataset.idx)]);
  });

  input.addEventListener('keydown', (e) => {
    if (resultsEl.hidden || !currentMatches.length) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      activeIdx = (activeIdx + 1) % currentMatches.length;
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      activeIdx = (activeIdx - 1 + currentMatches.length) % currentMatches.length;
    } else if (e.key === 'Enter' && activeIdx >= 0) {
      e.preventDefault();
      pick(currentMatches[activeIdx]);
      return;
    } else if (e.key === 'Escape') {
      resultsEl.hidden = true;
      return;
    }
    resultsEl.querySelectorAll('.search-item[data-idx]').forEach((el, i) => {
      el.setAttribute('aria-selected', String(i === activeIdx));
    });
  });

  document.addEventListener('click', (e) => {
    if (!e.target.closest('.search-bar-wrap')) resultsEl.hidden = true;
  });

  document.addEventListener('keydown', (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      input.focus();
      input.select();
    }
  });
}

function populateFilterOptions() {
  const brandSel = document.getElementById('filter-brand');
  const tot = meta.totals;
  const optAll = brandSel.querySelector('option[value="ALL"]');
  const optAwb = brandSel.querySelector('option[value="AWB_ONLY"]');
  const optRiv = brandSel.querySelector('option[value="RIVALS_ONLY"]');
  if (optAll) optAll.textContent = `Toutes les banques (${fmtInt(tot.branches)})`;
  if (optAwb) optAwb.textContent = `Attijariwafa bank uniquement (${fmtInt(tot.awb_branches)})`;
  if (optRiv) optRiv.textContent = `Concurrents uniquement (${fmtInt(tot.rival_branches)})`;

  meta.brands.forEach((b) => {
    const opt = document.createElement('option');
    opt.value = b.name;
    opt.textContent = `${b.name} (${b.count})`;
    brandSel.appendChild(opt);
  });

  const fmtSel = document.getElementById('filter-format');
  Object.entries(meta.formats).forEach(([k, count]) => {
    const opt = document.createElement('option');
    opt.value = k;
    opt.textContent = `${FORMAT_LABELS[k] || k} (${count})`;
    fmtSel.appendChild(opt);
  });

  // Keep dynamic legend counts & notes synchronized with meta.json
  const brSub = VIEW_CONFIG.branches.submetrics[0];
  if (brSub) {
    brSub.unit = `${fmtInt(tot.branches)} agences`;
    if (brSub.categorical?.[0]) brSub.categorical[0].label = `Attijariwafa bank (${fmtInt(tot.awb_branches)})`;
    if (brSub.categorical?.[1]) brSub.categorical[1].label = `Concurrents (${fmtInt(tot.rival_branches)})`;
  }
  const unb = tot.communes_unbanked;
  if (VIEW_CONFIG.coverage.submetrics[0]) {
    VIEW_CONFIG.coverage.submetrics[0].note = `Taux normalisé sur la population RGPH 2024. Les ${unb} communes sans agence sont distinguées en beige.`;
  }
  if (VIEW_CONFIG.coverage.submetrics[1]) {
    VIEW_CONFIG.coverage.submetrics[1].note = `Nombre d'entreprises HCP 2023–2024 par agence. ${unb} communes sont non bancarisées (0 agence).`;
  }
  if (VIEW_CONFIG.grid.submetrics[1]) {
    VIEW_CONFIG.grid.submetrics[1].label = `Population recalée RGPH 2024 (${fmtInt(tot.grid_cells)} carreaux)`;
    VIEW_CONFIG.grid.submetrics[1].note = `${fmtInt(tot.grid_cells)} carreaux habités (~250 m) couvrant ${tot.grid_communes_covered || 69}/69 communes recalés sur le RGPH 2024.`;
  }
  const trLbl = document.getElementById('toggle-transit-lbl');
  if (trLbl) trLbl.textContent = `Transport lourd (${fmtInt(tot.transit_nodes)} stations)`;
  const poLbl = document.getElementById('toggle-poles-lbl');
  if (poLbl) poLbl.textContent = `Pôles économiques (${fmtInt(tot.economic_poles)} hubs)`;
}

function bindControls() {
  document.querySelectorAll('.view-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.view = btn.dataset.view;
      state.sub = VIEW_CONFIG[state.view].defaultSub;
      state.activePreset = null;
      syncUiAndMap();
    });
  });

  document.querySelectorAll('.ring-pill').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.ring = btn.dataset.ring;
      state.activePreset = null;
      syncUiAndMap();
    });
  });

  document.getElementById('submetric-select').addEventListener('change', (e) => {
    state.sub = e.target.value;
    state.activePreset = null;
    syncUiAndMap();
  });

  document.querySelectorAll('.chip-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const key = btn.dataset.preset;
      const p = PRESETS[key];
      if (!p) return;
      Object.assign(state, {
        view: p.view,
        sub: p.sub,
        brand: p.brand,
        ring: p.ring,
        format: p.format,
        branchesOverlay: p.branchesOverlay,
        transit: p.transit,
        poles: p.poles,
        activePreset: key,
      });
      syncUiAndMap();
      casaMap.flyTo(p.center, p.zoom);
    });
  });

  document.getElementById('filter-brand').addEventListener('change', (e) => {
    state.brand = e.target.value;
    state.activePreset = null;
    syncUiAndMap();
  });

  document.getElementById('filter-ring').addEventListener('change', (e) => {
    state.ring = e.target.value;
    state.activePreset = null;
    syncUiAndMap();
  });

  document.getElementById('filter-format').addEventListener('change', (e) => {
    state.format = e.target.value;
    state.activePreset = null;
    syncUiAndMap();
  });

  document.getElementById('toggle-branches-overlay').addEventListener('change', (e) => {
    state.branchesOverlay = e.target.checked;
    syncUiAndMap();
  });

  document.getElementById('toggle-transit').addEventListener('change', (e) => {
    state.transit = e.target.checked;
    syncUiAndMap();
  });

  document.getElementById('toggle-poles').addEventListener('change', (e) => {
    state.poles = e.target.checked;
    syncUiAndMap();
  });

  document.getElementById('reset-filters-btn').addEventListener('click', () => {
    Object.assign(state, {
      brand: 'ALL',
      ring: 'ALL',
      format: 'ALL',
      branchesOverlay: false,
      transit: false,
      poles: false,
      activePreset: null,
    });
    syncUiAndMap();
    casaMap.flyTo(DEFAULT_VIEW.center, DEFAULT_VIEW.zoom);
  });

  // Collapse / Expand desktop sidebar
  const appEl = document.getElementById('app');
  const expandBtn = document.getElementById('expand-panel-btn');
  document.getElementById('collapse-panel-btn').addEventListener('click', () => {
    appEl.classList.add('sidebar-collapsed');
    expandBtn.hidden = false;
  });
  expandBtn.addEventListener('click', () => {
    appEl.classList.remove('sidebar-collapsed');
    expandBtn.hidden = true;
  });

  // Mobile drawer toggle (mutually exclusive with Inspector bottom sheet)
  const mobBtn = document.getElementById('sidebar-toggle');
  mobBtn.addEventListener('click', () => {
    const open = appEl.classList.toggle('mobile-drawer-open');
    mobBtn.setAttribute('aria-expanded', String(open));
    if (open) {
      document.getElementById('inspector-panel').hidden = true;
      casaMap.highlightCommune('');
    }
  });

  // Close inspector
  const closeInspector = () => {
    document.getElementById('inspector-panel').hidden = true;
    casaMap.highlightCommune('');
  };
  document.getElementById('close-inspector-btn').addEventListener('click', closeInspector);

  // About modal
  const aboutModal = document.getElementById('about-modal');
  document.getElementById('open-about-btn').addEventListener('click', () => {
    aboutModal.hidden = false;
  });
  document.getElementById('close-about-btn').addEventListener('click', () => {
    aboutModal.hidden = true;
  });
  aboutModal.addEventListener('click', (e) => {
    if (e.target === aboutModal) aboutModal.hidden = true;
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (!aboutModal.hidden) aboutModal.hidden = true;
      else if (!document.getElementById('inspector-panel').hidden) closeInspector();
    }
  });

  // Copy view URL
  document.getElementById('copy-link-btn').addEventListener('click', async () => {
    writeUrlHash();
    try {
      await navigator.clipboard.writeText(window.location.href);
      showToast('Lien de la vue copié');
    } catch {
      showToast("URL mise à jour dans la barre d'adresse");
    }
  });
}

function renderDqScorecard(dq) {
  if (meta?.totals) {
    const t = meta.totals;
    const rs = meta.ring_summary || {};
    const setTxt = (id, val) => {
      const node = document.getElementById(id);
      if (node) node.textContent = val;
    };
    setTxt('about-total-branches', `${fmtInt(t.branches)} agences bancaires`);
    setTxt('about-awb-branches', `${fmtInt(t.awb_branches)} pour Attijariwafa bank`);
    if (rs['0_Core_Casablanca']) setTxt('about-ring-core', `${fmtInt(rs['0_Core_Casablanca'].branches)} agences`);
    if (rs['1_Inner_Suburbs']) setTxt('about-ring-inner', `${fmtInt(rs['1_Inner_Suburbs'].branches)} agences`);
    if (rs['2_Outer_Commuting_Belt']) setTxt('about-ring-outer', `${fmtInt(rs['2_Outer_Commuting_Belt'].branches)} agences`);
    const gridEl = document.getElementById('about-grid-summary');
    if (gridEl) {
      gridEl.textContent = `${fmtInt(t.grid_cells)} carreaux habités (${t.grid_communes_covered || 69}/69 communes) recalés sur le RGPH 2024 et croisés avec les empreintes de bâtiments OSM.`;
    }
    const infraEl = document.getElementById('about-infra-summary');
    if (infraEl) {
      infraEl.textContent = `${fmtInt(t.transit_nodes)} stations de transport lourd dédupliquées (Tram T1–T4, Busway BW1–BW2, ONCF), ${fmtInt(t.economic_poles)} pôles économiques nommés et temps réels OSRM marche/voiture pour ${fmtInt(t.osrm_awb_foot_covered || t.awb_branches)}/${fmtInt(t.awb_branches)} agences AWB.`;
    }
    const enr = dq?.enrichments_applied;
    if (enr) {
      setTxt(
        'about-enrichment-note',
        `Les données brutes restent immuables ; ${enr.osm_polygons_patched} polygones OSM manquants, ${enr.rgph2014_patched} populations officielles HCP RGPH 2014, ${enr.branch_gps_patched} corrections GPS et ${enr.branches_added_post_bam} agences vérifiées post-BAM sont tracés dans data_enrichment/ et contrôlés à chaque déploiement par scripts/dq_audit.py.`
      );
    }
  }
  const el = document.getElementById('dq-scorecard-grid');
  if (!el || !dq?.scorecard) return;
  const s = dq.scorecard;
  const cards = [
    ['Polygones communes', `${s.communes_polygons.covered} / ${s.communes_polygons.total}`, `${s.communes_polygons.pct} %`],
    ['TCAM RGPH 2014–2024', `${s.communes_cagr_2014_2024.covered} / ${s.communes_cagr_2014_2024.total}`, `${s.communes_cagr_2014_2024.pct} %`],
    ['Précision GPS (Tier 0+1)', `${s.branches_gps_precision_t01.pct} %`, `${s.gps_spatial_outliers} outlier spatial`],
    ['Couverture Immo 2026', `${s.branches_realestate_2026.pct} %`, `${s.branch_commune_reconciliation_mismatches} écart inter-tables`],
  ];
  el.innerHTML = cards
    .map(
      ([lbl, val, sub]) =>
        `<div class="metric-card"><span class="m-lbl">${escapeHtml(lbl)}</span><span class="m-val">${escapeHtml(val)}</span><span class="m-sub">${escapeHtml(sub)}</span></div>`
    )
    .join('');
}

async function boot() {
  const initialCamera = readUrlHash();

  casaMap = new CasablancaMap('map', {
    onSelectCommune: (props) => selectCommuneById(props),
    onSelectBranch: (props) => renderBranchInspector(props, realEstate.medians),
    onSelectGrid: (props) => renderGridInspector(props),
  });

  try {
    const [mRes, cAllRes, cGeoRes, bRes, oRes, reRes, dqRes] = await Promise.all([
      fetch(`${BASE_PATH}data/meta.json`),
      fetch(`${BASE_PATH}data/communes_all.json`),
      fetch(`${BASE_PATH}data/communes.geojson`),
      fetch(`${BASE_PATH}data/branches.geojson`),
      fetch(`${BASE_PATH}data/overlays.geojson`),
      fetch(`${BASE_PATH}data/realestate_2026.json`),
      fetch(`${BASE_PATH}data/dq_report.json`),
    ]);

    if (![mRes, cAllRes, cGeoRes, bRes, oRes, reRes, dqRes].every((r) => r.ok)) {
      throw new Error('Échec de chargement des fichiers statiques.');
    }

    [meta, communesAll, communesGeo, branchesGeo, overlaysGeo, realEstate, dqReport] = await Promise.all([
      mRes.json(),
      cAllRes.json(),
      cGeoRes.json(),
      bRes.json(),
      oRes.json(),
      reRes.json(),
      dqRes.json(),
    ]);
    renderDqScorecard(dqReport);

    await casaMap.whenReady();
    casaMap.initDataLayers({ communesGeo, branchesGeo, overlaysGeo });

    populateFilterOptions();
    bindControls();
    initSearch();
    initCommuneTable(communesAll, (c) => selectCommuneById(c));

    if (initialCamera) {
      casaMap.map.jumpTo(initialCamera);
    }

    casaMap.map.on('moveend', writeUrlHash);
    window.addEventListener('hashchange', async () => {
      const cam = readUrlHash();
      if (cam) casaMap.map.jumpTo(cam);
      await syncUiAndMap();
    });
    await syncUiAndMap();
  } catch (err) {
    console.error(err);
    showToast('Erreur de chargement des données cartographiques.');
  } finally {
    document.getElementById('map-loading').hidden = true;
  }
}

boot();
