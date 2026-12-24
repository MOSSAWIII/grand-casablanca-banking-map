import {
  DEFAULT_VIEW,
  escapeHtml,
  fmtInt,
  FORMAT_LABELS,
  PRESETS,
  VIEW_CONFIG,
} from './config.js';
import { renderBranchInspector, renderCommuneInspector, renderGridInspector } from './inspector.js';
import { AtlasMap } from './map.js';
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
  branchesOverlay: true,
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
let atlasMap = null;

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
  state.branchesOverlay = true;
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
  if (!atlasMap) return;
  const c = atlasMap.map.getCenter();
  const z = atlasMap.map.getZoom();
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
      `<span class="legend-item"><span class="legend-swatch" style="background:${cfg.unbankedColor}"></span>Unbanked (0 branches)</span>`
    );
  }
  if (cfg.hasNoData) {
    specials.push(
      `<span class="legend-item"><span class="legend-swatch hatch"></span>No data (no 2014 baseline)</span>`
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
  const share = total > 0 ? `${((awb / total) * 100).toFixed(1)}%` : '0.0%';

  document.getElementById('kpi-branches').textContent = fmtInt(total);
  document.getElementById('kpi-awb').textContent = `${fmtInt(awb)} (${share})`;
  document.getElementById('kpi-pop').textContent = `${(meta.totals.pop_rgph2024 / 1e6).toFixed(2)}M`;
}

async function syncUiAndMap() {
  document.querySelectorAll('.view-btn').forEach((btn) => {
    const active = btn.dataset.view === state.view;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-selected', String(active));
  });

  document.querySelectorAll('.chip-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.preset === state.activePreset);
  });

  populateSubmetrics();
  document.getElementById('filter-brand').value = state.brand;
  document.getElementById('filter-ring').value = state.ring;
  document.getElementById('filter-format').value = state.format;
  document.getElementById('toggle-branches-overlay').checked = state.branchesOverlay;
  document.getElementById('toggle-branches-overlay').disabled = state.view === 'branches';
  document.getElementById('toggle-transit').checked = state.transit;
  document.getElementById('toggle-poles').checked = state.poles;

  renderLegend();
  updateKpis();

  if (state.view === 'grid' && !atlasMap.gridLoaded) {
    const loader = document.getElementById('map-loading');
    loader.hidden = false;
    try {
      await atlasMap.ensureGridLoaded(BASE_PATH);
    } catch {
      showToast('Failed to load 250 m grid data.');
    } finally {
      loader.hidden = true;
    }
  }

  atlasMap.applyState(state);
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
      if (feat) atlasMap.flyTo([feat.properties.clon, feat.properties.clat], 13.0);
    },
  });
  const feat = communesGeo.features.find((f) => f.properties.id === full.id);
  if (feat) {
    atlasMap.highlightCommune(full.id);
    atlasMap.flyTo([feat.properties.clon, feat.properties.clat], 12.2);
  } else {
    atlasMap.highlightCommune('');
    showToast(`${full.id} has no OSM polygon geometry — showing HCP census profile.`);
  }
}

function initSearch() {
  const input = document.getElementById('global-search');
  const resultsEl = document.getElementById('search-results');

  const index = [
    ...communesAll.map((c) => ({
      type: 'commune',
      title: c.id,
      sub: `${c.province} · ${fmtInt(c.pop24)} hab.${c.has_geom ? '' : ' · No polygon'}`,
      tag: c.unbanked ? 'Unbanked' : `${c.branches} br`,
      awb: false,
      ref: c,
    })),
    ...branchesGeo.features.map((f) => ({
      type: 'branch',
      title: f.properties.name || f.properties.brand,
      sub: `${f.properties.brand} · ${f.properties.comm}`,
      tag: f.properties.awb ? 'AWB' : 'Branch',
      awb: f.properties.awb,
      ref: f,
    })),
    ...overlaysGeo.features
      .filter((f) => f.properties.name)
      .map((f) => ({
        type: 'overlay',
        title: f.properties.name,
        sub: f.properties.cat.replaceAll('_', ' '),
        tag: f.properties.layer === 'rapid_transit' ? 'Transit' : 'Hub',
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
      resultsEl.innerHTML = '<div class="search-item"><span class="search-item-sub">No matching communes, branches, or hubs.</span></div>';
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
      atlasMap.flyTo(coords, 15.0);
      renderBranchInspector(item.ref.properties, realEstate.medians);
    } else if (item.type === 'overlay') {
      if (item.ref.properties.layer === 'rapid_transit') state.transit = true;
      else state.poles = true;
      syncUiAndMap();
      atlasMap.flyTo(item.ref.geometry.coordinates, 14.5);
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
      atlasMap.flyTo(p.center, p.zoom);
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
      branchesOverlay: true,
      transit: false,
      poles: false,
      activePreset: null,
    });
    syncUiAndMap();
    atlasMap.flyTo(DEFAULT_VIEW.center, DEFAULT_VIEW.zoom);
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
      atlasMap.highlightCommune('');
    }
  });

  // Close inspector
  const closeInspector = () => {
    document.getElementById('inspector-panel').hidden = true;
    atlasMap.highlightCommune('');
  };
  document.getElementById('close-inspector-btn').addEventListener('click', closeInspector);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !document.getElementById('inspector-panel').hidden) {
      closeInspector();
    }
  });

  // Copy view URL
  document.getElementById('copy-link-btn').addEventListener('click', async () => {
    writeUrlHash();
    try {
      await navigator.clipboard.writeText(window.location.href);
      showToast('Shareable view link copied');
    } catch {
      showToast('URL updated in address bar');
    }
  });
}

async function boot() {
  const initialCamera = readUrlHash();

  atlasMap = new AtlasMap('map', {
    onSelectCommune: (props) => selectCommuneById(props),
    onSelectBranch: (props) => renderBranchInspector(props, realEstate.medians),
    onSelectGrid: (props) => renderGridInspector(props),
  });

  try {
    const [mRes, cAllRes, cGeoRes, bRes, oRes, reRes] = await Promise.all([
      fetch(`${BASE_PATH}data/meta.json`),
      fetch(`${BASE_PATH}data/communes_all.json`),
      fetch(`${BASE_PATH}data/communes.geojson`),
      fetch(`${BASE_PATH}data/branches.geojson`),
      fetch(`${BASE_PATH}data/overlays.geojson`),
      fetch(`${BASE_PATH}data/realestate_2026.json`),
    ]);

    if (![mRes, cAllRes, cGeoRes, bRes, oRes, reRes].every((r) => r.ok)) {
      throw new Error('One or more static data files failed to load.');
    }

    [meta, communesAll, communesGeo, branchesGeo, overlaysGeo, realEstate] = await Promise.all([
      mRes.json(),
      cAllRes.json(),
      cGeoRes.json(),
      bRes.json(),
      oRes.json(),
      reRes.json(),
    ]);

    await atlasMap.whenReady();
    atlasMap.initDataLayers({ communesGeo, branchesGeo, overlaysGeo });

    populateFilterOptions();
    bindControls();
    initSearch();
    initCommuneTable(communesAll, (c) => selectCommuneById(c));

    if (initialCamera) {
      atlasMap.map.jumpTo(initialCamera);
    }

    atlasMap.map.on('moveend', writeUrlHash);
    window.addEventListener('hashchange', async () => {
      const cam = readUrlHash();
      if (cam) atlasMap.map.jumpTo(cam);
      await syncUiAndMap();
    });
    await syncUiAndMap();
  } catch (err) {
    console.error(err);
    showToast('Error loading map dataset. Check console.');
  } finally {
    document.getElementById('map-loading').hidden = true;
  }
}

boot();
