import {
  DEFAULT_VIEW,
  escapeHtml,
  fmtDec,
  fmtDist,
  fmtInt,
  fmtSignedPct,
  isMissing,
  OVERLAY_CAT_LABELS,
  VIEW_CONFIG,
  WEALTH_COLORS,
} from './config.js';

const OPENFREEMAP_POSITRON = 'https://tiles.openfreemap.org/styles/positron';

const FALLBACK_STYLE = {
  version: 8,
  sources: {},
  layers: [
    {
      id: 'background',
      type: 'background',
      paint: { 'background-color': '#eef1f4' },
    },
  ],
};

const prefersReducedMotion = () =>
  window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function createHatchCanvas() {
  const size = 12;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#e8edf2';
  ctx.fillRect(0, 0, size, size);
  ctx.strokeStyle = '#b6c2cf';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(-2, size + 2);
  ctx.lineTo(size + 2, -2);
  ctx.moveTo(-2, 2);
  ctx.lineTo(2, -2);
  ctx.moveTo(size - 2, size + 2);
  ctx.lineTo(size + 2, size - 2);
  ctx.stroke();
  return ctx.getImageData(0, 0, size, size);
}

function buildInterpolateExpr(prop, stops) {
  const expr = ['interpolate', ['linear'], ['to-number', ['get', prop]]];
  for (const [val, color] of stops) {
    expr.push(val, color);
  }
  return expr;
}

export class CasablancaMap {
  constructor(containerId, { onSelectCommune, onSelectBranch, onSelectGrid }) {
    this.containerId = containerId;
    this.onSelectCommune = onSelectCommune;
    this.onSelectBranch = onSelectBranch;
    this.onSelectGrid = onSelectGrid;
    this.tooltip = document.getElementById('hover-tooltip');
    this.gridLoaded = false;
    this.gridLoadingPromise = null;
    this.currentState = null;

    this.map = new maplibregl.Map({
      container: containerId,
      center: DEFAULT_VIEW.center,
      zoom: DEFAULT_VIEW.zoom,
      minZoom: 8.5,
      maxZoom: 17.5,
      attributionControl: false,
      style: OPENFREEMAP_POSITRON,
    });

    this.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
    this.map.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: 'metric' }), 'bottom-right');
  }

  whenReady() {
    return new Promise((resolve) => {
      if (this.map.isStyleLoaded()) {
        resolve();
        return;
      }
      let settled = false;
      const done = () => {
        if (settled) return;
        settled = true;
        resolve();
      };
      this.map.once('load', done);
      // Graceful fallback if external vector style is unreachable
      setTimeout(() => {
        if (!settled) {
          this.map.setStyle(FALLBACK_STYLE);
          this.map.once('styledata', done);
        }
      }, 12000);
    });
  }

  getFirstSymbolLayerId() {
    const layers = this.map.getStyle()?.layers || [];
    const sym = layers.find((l) => l.type === 'symbol');
    return sym ? sym.id : undefined;
  }

  cleanPlaceLabelsToLatin() {
    // Avoid unshaped RTL Arabic glyphs when mapbox-gl-rtl-text plugin isn't loaded
    const layers = this.map.getStyle()?.layers || [];
    for (const l of layers) {
      if (l.type === 'symbol' && l.layout && l.layout['text-field']) {
        const tf = JSON.stringify(l.layout['text-field']);
        if (tf.includes('name')) {
          try {
            this.map.setLayoutProperty(l.id, 'text-field', [
              'coalesce',
              ['get', 'name:fr'],
              ['get', 'name:latin'],
              ['get', 'name:en'],
            ]);
          } catch {
            // Ignore layers whose text-field expression is incompatible
          }
        }
      }
    }
  }

  initDataLayers({ communesGeo, branchesGeo, overlaysGeo }) {
    this.cleanPlaceLabelsToLatin();
    if (!this.map.hasImage('no-data-hatch')) {
      this.map.addImage('no-data-hatch', createHatchCanvas(), { pixelRatio: 2 });
    }

    const beforeLabelId = this.getFirstSymbolLayerId();

    this.map.addSource('communes', { type: 'geojson', data: communesGeo });
    this.map.addSource('branches', { type: 'geojson', data: branchesGeo });
    this.map.addSource('overlays', { type: 'geojson', data: overlaysGeo });
    this.map.addSource('grid', {
      type: 'geojson',
      data: { type: 'FeatureCollection', features: [] },
    });

    // 1. Commune Choropleth layers (inserted BELOW vector place labels!)
    this.map.addLayer(
      {
        id: 'communes-fill',
        type: 'fill',
        source: 'communes',
        paint: {
          'fill-color': '#e2e8f0',
          'fill-opacity': 0.68,
        },
      },
      beforeLabelId
    );

    this.map.addLayer(
      {
        id: 'communes-nodata-hatch',
        type: 'fill',
        source: 'communes',
        layout: { visibility: 'none' },
        paint: {
          'fill-pattern': 'no-data-hatch',
          'fill-opacity': 0.82,
        },
      },
      beforeLabelId
    );

    // 2. 250 m WebGL Grid (below place labels, fill-antialias: false eliminates seams)
    this.map.addLayer(
      {
        id: 'grid-fill',
        type: 'fill',
        source: 'grid',
        layout: { visibility: 'none' },
        paint: {
          'fill-antialias': false,
          'fill-color': '#0284c7',
          'fill-opacity': 0.82,
        },
      },
      beforeLabelId
    );

    this.map.addLayer(
      {
        id: 'communes-outline',
        type: 'line',
        source: 'communes',
        paint: {
          'line-color': '#475569',
          'line-width': ['interpolate', ['linear'], ['zoom'], 9, 0.7, 13, 1.3],
          'line-opacity': 0.55,
        },
      },
      beforeLabelId
    );

    this.map.addLayer(
      {
        id: 'communes-selected',
        type: 'line',
        source: 'communes',
        filter: ['==', ['get', 'id'], ''],
        paint: {
          'line-color': '#0f172a',
          'line-width': 2.6,
        },
      },
      beforeLabelId
    );

    // 3. Context overlays (above labels so markers stay clickable)
    this.map.addLayer({
      id: 'poles-layer',
      type: 'circle',
      source: 'overlays',
      filter: ['==', ['get', 'layer'], 'economic_pole'],
      layout: { visibility: 'none' },
      paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 2.2, 13, 4.8],
        'circle-color': '#7c3aed',
        'circle-opacity': 0.65,
        'circle-stroke-color': '#ffffff',
        'circle-stroke-width': 0.7,
      },
    });

    this.map.addLayer({
      id: 'transit-layer',
      type: 'circle',
      source: 'overlays',
      filter: ['==', ['get', 'layer'], 'rapid_transit'],
      layout: { visibility: 'none' },
      paint: {
        'circle-radius': [
          'interpolate',
          ['linear'],
          ['zoom'],
          9,
          ['case', ['==', ['get', 'cat'], 'rail_oncf'], 4.5, 2.8],
          13,
          ['case', ['==', ['get', 'cat'], 'rail_oncf'], 7.5, 5.2],
        ],
        'circle-color': ['case', ['==', ['get', 'cat'], 'rail_oncf'], '#1d4ed8', '#0284c7'],
        'circle-stroke-color': '#ffffff',
        'circle-stroke-width': 1.2,
      },
    });

    // 4. Bank branches (Rivals below, AWB highlighted above with halo)
    this.map.addLayer({
      id: 'branches-rivals',
      type: 'circle',
      source: 'branches',
      filter: ['==', ['get', 'awb'], false],
      paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 2.5, 12, 4.2, 15, 6.8],
        'circle-color': '#475569',
        'circle-opacity': 0.78,
        'circle-stroke-color': '#ffffff',
        'circle-stroke-width': 0.85,
      },
    });

    this.map.addLayer({
      id: 'branches-awb-halo',
      type: 'circle',
      source: 'branches',
      filter: ['==', ['get', 'awb'], true],
      paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 6.0, 12, 9.2, 15, 12.5],
        'circle-color': '#f59e0b',
        'circle-opacity': 0.24,
      },
    });

    this.map.addLayer({
      id: 'branches-awb',
      type: 'circle',
      source: 'branches',
      filter: ['==', ['get', 'awb'], true],
      paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 3.6, 12, 5.8, 15, 8.2],
        'circle-color': '#d97706',
        'circle-opacity': 0.96,
        'circle-stroke-color': '#ffffff',
        'circle-stroke-width': 1.35,
      },
    });

    this.bindInteractions();
  }

  async ensureGridLoaded(basePath) {
    if (this.gridLoaded) return;
    if (this.gridLoadingPromise) return this.gridLoadingPromise;

    this.gridLoadingPromise = fetch(`${basePath}data/grid_250m.json`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((g) => {
        const halfLat = g.dlat / 2;
        const halfLon = g.dlon / 2;
        const features = new Array(g.n);
        for (let i = 0; i < g.n; i++) {
          const lat = g.lat[i];
          const lon = g.lon[i];
          const pop = g.pop[i];
          const dbank = g.dbank[i];
          const dawb = g.dawb[i];
          const underserved = dbank >= 500 ? Math.round((pop * Math.min(dbank, 6000)) / 1000) : 0;
          const awbGap = dawb >= 500 ? Math.round((pop * Math.min(dawb, 8000)) / 1000) : 0;
          features[i] = {
            type: 'Feature',
            properties: {
              pop,
              bld: g.bld[i],
              dbank,
              dawb,
              nbank: g.nbank[i],
              nawb: g.nawb[i],
              dtr: g.dtr[i],
              ring: g.rings[g.ring[i]],
              commune: g.communes[g.comm[i]],
              lat,
              lon,
              underserved,
              awb_gap: awbGap,
            },
            geometry: {
              type: 'Polygon',
              coordinates: [
                [
                  [lon - halfLon, lat - halfLat],
                  [lon + halfLon, lat - halfLat],
                  [lon + halfLon, lat + halfLat],
                  [lon - halfLon, lat + halfLat],
                  [lon - halfLon, lat - halfLat],
                ],
              ],
            },
          };
        }
        this.map.getSource('grid').setData({ type: 'FeatureCollection', features });
        this.gridLoaded = true;
      });
    return this.gridLoadingPromise;
  }

  applyState(state) {
    this.currentState = state;
    const { view, sub, brand, ring, format, branchesOverlay, transit, poles } = state;

    const showCommunes = view === 'coverage' || view === 'growth';
    const showGrid = view === 'grid';
    const showBranches = view === 'branches' || branchesOverlay;

    this.map.setLayoutProperty('communes-fill', 'visibility', showCommunes ? 'visible' : 'none');
    this.map.setPaintProperty('communes-outline', 'line-opacity', showCommunes ? 0.58 : 0.3);
    this.map.setLayoutProperty('grid-fill', 'visibility', showGrid ? 'visible' : 'none');
    this.map.setLayoutProperty('transit-layer', 'visibility', transit ? 'visible' : 'none');
    this.map.setLayoutProperty('poles-layer', 'visibility', poles ? 'visible' : 'none');

    if (showCommunes) {
      const cfg = VIEW_CONFIG[view].submetrics.find((s) => s.id === sub) || VIEW_CONFIG[view].submetrics[0];
      if (sub === 'cagr') {
        this.map.setPaintProperty('communes-fill', 'fill-color', [
          'case',
          ['==', ['get', 'cagr'], null],
          '#e8edf2',
          buildInterpolateExpr('cagr', cfg.stops),
        ]);
        this.map.setLayoutProperty('communes-nodata-hatch', 'visibility', 'visible');
        this.map.setFilter('communes-nodata-hatch', ['==', ['get', 'cagr'], null]);
      } else if (sub === 'br_per_100k' || sub === 'biz_per_br' || sub === 'awb_share') {
        this.map.setLayoutProperty('communes-nodata-hatch', 'visibility', 'none');
        this.map.setPaintProperty('communes-fill', 'fill-color', [
          'case',
          ['==', ['get', 'unbanked'], true],
          cfg.unbankedColor,
          ['==', ['get', sub], null],
          '#e8edf2',
          buildInterpolateExpr(sub, cfg.stops),
        ]);
      } else {
        this.map.setLayoutProperty('communes-nodata-hatch', 'visibility', 'none');
        this.map.setPaintProperty('communes-fill', 'fill-color', buildInterpolateExpr(sub, cfg.stops));
      }
    } else {
      this.map.setLayoutProperty('communes-nodata-hatch', 'visibility', 'none');
    }

    // GPU-side 250 m Grid styling (constant fill-opacity, alpha encoded in fill-color)
    if (showGrid) {
      const cfg = VIEW_CONFIG.grid.submetrics.find((s) => s.id === sub) || VIEW_CONFIG.grid.submetrics[0];
      const colorExpr =
        sub === 'underserved' || sub === 'awb_gap'
          ? ['case', ['<=', ['to-number', ['get', sub]], 0], 'rgba(0,0,0,0)', buildInterpolateExpr(sub, cfg.stops)]
          : buildInterpolateExpr(sub, cfg.stops);
      this.map.setPaintProperty('grid-fill', 'fill-color', colorExpr);
      this.map.setPaintProperty('grid-fill', 'fill-opacity', 0.82);
      if (ring !== 'ALL') {
        this.map.setFilter('grid-fill', ['==', ['get', 'ring'], ring]);
      } else {
        this.map.setFilter('grid-fill', null);
      }
    }

    // Bank branch filtering & styling
    const baseFilters = [];
    if (ring !== 'ALL') baseFilters.push(['==', ['get', 'ring'], ring]);
    if (format !== 'ALL') baseFilters.push(['==', ['get', 'fmt'], format]);
    if (brand !== 'ALL' && brand !== 'AWB_ONLY' && brand !== 'RIVALS_ONLY') {
      baseFilters.push(['==', ['get', 'brand'], brand]);
    }

    const showAwb = showBranches && brand !== 'RIVALS_ONLY';
    const showRivals = showBranches && brand !== 'AWB_ONLY';

    this.map.setLayoutProperty('branches-awb', 'visibility', showAwb ? 'visible' : 'none');
    this.map.setLayoutProperty('branches-awb-halo', 'visibility', showAwb ? 'visible' : 'none');
    this.map.setLayoutProperty('branches-rivals', 'visibility', showRivals ? 'visible' : 'none');

    this.map.setFilter('branches-awb', ['all', ['==', ['get', 'awb'], true], ...baseFilters]);
    this.map.setFilter('branches-awb-halo', ['all', ['==', ['get', 'awb'], true], ...baseFilters]);
    this.map.setFilter('branches-rivals', ['all', ['==', ['get', 'awb'], false], ...baseFilters]);

    if (view === 'branches' && sub === 'wealth') {
      const wealthExpr = [
        'match',
        ['get', 'wealth'],
        'Premium', WEALTH_COLORS.Premium,
        'Upper_Mid', WEALTH_COLORS.Upper_Mid,
        'Mid', WEALTH_COLORS.Mid,
        'Popular_or_Emerging', WEALTH_COLORS.Popular_or_Emerging,
        WEALTH_COLORS.Unmapped_Secondary,
      ];
      this.map.setPaintProperty('branches-rivals', 'circle-color', wealthExpr);
      this.map.setPaintProperty('branches-awb', 'circle-color', wealthExpr);
      this.map.setPaintProperty('branches-awb-halo', 'circle-opacity', 0.14);
    } else {
      this.map.setPaintProperty('branches-rivals', 'circle-color', '#475569');
      this.map.setPaintProperty('branches-awb', 'circle-color', '#d97706');
      this.map.setPaintProperty('branches-awb-halo', 'circle-opacity', 0.24);
    }
  }

  highlightCommune(communeId) {
    this.map.setFilter('communes-selected', ['==', ['get', 'id'], communeId || '']);
  }

  flyTo(center, zoom = 12.2) {
    const opts = { center, zoom };
    if (prefersReducedMotion()) this.map.jumpTo(opts);
    else this.map.flyTo({ ...opts, duration: 650, essential: true });
  }

  bindInteractions() {
    const interactiveLayers = ['branches-awb', 'branches-rivals', 'transit-layer', 'poles-layer', 'grid-fill', 'communes-fill'];

    this.map.on('mousemove', (e) => {
      const visibleLayers = interactiveLayers.filter(
        (id) => this.map.getLayer(id) && this.map.getLayoutProperty(id, 'visibility') !== 'none'
      );
      const features = this.map.queryRenderedFeatures(e.point, { layers: visibleLayers });
      if (!features.length) {
        this.map.getCanvas().style.cursor = '';
        this.tooltip.hidden = true;
        return;
      }

      this.map.getCanvas().style.cursor = 'pointer';
      const f = features[0];
      const p = f.properties;
      let html = '';

      if (f.layer.id === 'branches-awb' || f.layer.id === 'branches-rivals') {
        html = `<strong>${escapeHtml(p.name || p.brand)}</strong><span class="tt-muted">${escapeHtml(p.brand)} · ${escapeHtml(p.comm)}</span>`;
      } else if (f.layer.id === 'transit-layer' || f.layer.id === 'poles-layer') {
        const catLabel = OVERLAY_CAT_LABELS[p.cat] || p.cat.replaceAll('_', ' ');
        const label = p.name || catLabel;
        html = `<strong>${escapeHtml(label)}</strong><span class="tt-muted">${escapeHtml(catLabel)}</span>`;
      } else if (f.layer.id === 'grid-fill') {
        html = `<strong>${escapeHtml(p.commune)} (carreau 250 m)</strong><span class="tt-muted">Pop : ${fmtInt(Math.round(p.pop))} · Banque : ${fmtDist(p.dbank)}</span>`;
      } else if (f.layer.id === 'communes-fill') {
        const cagrStr = isMissing(p.cagr) ? 'Données indisponibles' : fmtSignedPct(p.cagr);
        const brStr = p.unbanked
          ? 'Non bancarisée (0 agence)'
          : `${fmtInt(p.branches)} agences (${fmtDec(p.br_per_100k)} / 100k)`;
        html = `<strong>${escapeHtml(p.id)}</strong><span class="tt-muted">${brStr}<br>Pop 2024 : ${fmtInt(p.pop24)} · TCAM : ${cagrStr}</span>`;
      }

      this.tooltip.innerHTML = html;
      this.tooltip.style.left = `${e.point.x}px`;
      this.tooltip.style.top = `${e.point.y}px`;
      this.tooltip.hidden = false;
    });

    this.map.on('mouseleave', () => {
      this.tooltip.hidden = true;
    });

    this.map.on('click', (e) => {
      const clickable = ['branches-awb', 'branches-rivals', 'grid-fill', 'communes-fill'].filter(
        (id) => this.map.getLayer(id) && this.map.getLayoutProperty(id, 'visibility') !== 'none'
      );
      const features = this.map.queryRenderedFeatures(e.point, { layers: clickable });
      if (!features.length) return;

      const f = features[0];
      if (f.layer.id === 'branches-awb' || f.layer.id === 'branches-rivals') {
        this.highlightCommune('');
        this.onSelectBranch(f.properties, f.geometry.coordinates);
      } else if (f.layer.id === 'grid-fill') {
        this.highlightCommune('');
        this.onSelectGrid(f.properties);
      } else if (f.layer.id === 'communes-fill') {
        this.highlightCommune(f.properties.id);
        this.onSelectCommune(f.properties);
      }
    });
  }
}
