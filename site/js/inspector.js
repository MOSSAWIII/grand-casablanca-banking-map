import {
  escapeHtml,
  fmtDec,
  fmtDist,
  fmtInt,
  fmtSignedPct,
  FORMAT_LABELS,
  isMissing,
  RING_LABELS,
  valCell,
} from './config.js';

function metricCard(label, formattedVal, sub = '') {
  const valHtml =
    formattedVal === null
      ? '<span class="m-val no-data">No data</span>'
      : `<span class="m-val">${escapeHtml(formattedVal)}</span>`;
  const subHtml = sub ? `<span class="m-sub">${escapeHtml(sub)}</span>` : '';
  return `<div class="metric-card"><span class="m-lbl">${escapeHtml(label)}</span>${valHtml}${subHtml}</div>`;
}

function openInspectorPanel() {
  const appEl = document.getElementById('app');
  if (appEl) appEl.classList.remove('mobile-drawer-open');
  const mobBtn = document.getElementById('sidebar-toggle');
  if (mobBtn) mobBtn.setAttribute('aria-expanded', 'false');
  document.getElementById('inspector-panel').hidden = false;
}

function kvRow(label, formattedVal) {
  return `<div class="kv-row"><span class="kv-k">${escapeHtml(label)}</span>${valCell(formattedVal)}</div>`;
}

export function renderCommuneInspector(c, { onFilterCommune }) {
  const badge = document.getElementById('inspector-badge');
  const title = document.getElementById('inspector-title');
  const sub = document.getElementById('inspector-sub');
  const body = document.getElementById('inspector-body');

  badge.className = c.unbanked ? 'badge badge-warn' : 'badge badge-teal';
  badge.textContent = c.unbanked ? `${c.type} · Unbanked` : c.type;
  title.textContent = c.id;
  sub.textContent = `${c.province}${c.has_geom === false ? ' · No OSM polygon' : ''}`;

  const bizPerBranchDisplay = c.unbanked
    ? 'Unbanked (0 branches)'
    : fmtDec(c.biz_per_br);

  const sectorColors = [
    { key: 'biz_comm', label: 'Commerce', color: '#0f766e' },
    { key: 'biz_serv', label: 'Services', color: '#2563eb' },
    { key: 'biz_ind', label: 'Industry', color: '#d97706' },
    { key: 'biz_const', label: 'Construction', color: '#64748b' },
  ];
  const barSegments = sectorColors
    .map((s) => `<span style="width:${c[s.key] || 0}%;background:${s.color}" title="${s.label}: ${c[s.key]}%"></span>`)
    .join('');
  const barLegend = sectorColors
    .map(
      (s) =>
        `<span><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${s.color};margin-right:4px"></i>${s.label} ${fmtDec(c[s.key], '%') ?? 'No data'}</span>`
    )
    .join('');

  body.innerHTML = `
    <div class="metric-grid">
      ${metricCard('Population (RGPH 2024)', fmtInt(c.pop24), c.pop14 ? `2014 est: ${fmtInt(c.pop14)}` : '2014 baseline: No data')}
      ${metricCard('Pop CAGR (2014–2024)', fmtSignedPct(c.cagr), isMissing(c.cagr) ? 'No 2014 baseline' : 'Annualized')}
      ${metricCard('Bank branches', fmtInt(c.branches), c.branches > 0 ? `AWB: ${c.awb} (${fmtDec(c.awb_share, '%')})` : 'No bank branches')}
      ${metricCard('Branches / 100k', fmtDec(c.br_per_100k), c.unbanked ? 'Unbanked commune' : `${fmtInt(c.biz24)} businesses`)}
    </div>

    <div class="detail-block">
      <h3>Banking vs. Official Businesses (2023–2024)</h3>
      <div class="kv-list">
        ${kvRow('Official HCP businesses', fmtInt(c.biz24))}
        ${kvRow('Businesses per 1k residents', fmtDec(c.biz_per_1k))}
        ${kvRow('Businesses per bank branch', bizPerBranchDisplay)}
        ${kvRow('SMEs (10+ employees)', fmtDec(c.biz_pme, '%'))}
      </div>
      <div class="sector-bar" aria-hidden="true">${barSegments}</div>
      <div class="sector-legend">${barLegend}</div>
    </div>

    <div class="detail-block">
      <h3>Socioeconomic Profile (RGPH 2024)</h3>
      <div class="kv-list">
        ${kvRow('Households', fmtInt(c.hh24))}
        ${kvRow('Avg. household size', fmtDec(c.hh_size))}
        ${kvRow('Higher education', fmtDec(c.hi_edu, '%'))}
        ${kvRow('Activity rate', fmtDec(c.act_rate, '%'))}
        ${kvRow('Unemployment rate', fmtDec(c.unemp, '%'))}
        ${kvRow('Poverty rate (2024)', fmtDec(c.poverty, '%'))}
        ${kvRow('Homeowners', fmtDec(c.homeown, '%'))}
        ${kvRow('Apartments / Villas', isMissing(c.apts) ? null : `${fmtDec(c.apts, '%')} / ${fmtDec(c.villas, '%')}`)}
      </div>
    </div>

    ${
      c.branches > 0
        ? `<div class="detail-block"><button type="button" id="inspect-show-branches" class="secondary-btn" style="width:100%">Show branches in ${escapeHtml(c.id)}</button></div>`
        : ''
    }
  `;

  const btn = document.getElementById('inspect-show-branches');
  if (btn && onFilterCommune) {
    btn.addEventListener('click', () => onFilterCommune(c));
  }
  openInspectorPanel();
}

export function renderBranchInspector(b, reMedians) {
  const badge = document.getElementById('inspector-badge');
  const title = document.getElementById('inspector-title');
  const sub = document.getElementById('inspector-sub');
  const body = document.getElementById('inspector-body');

  badge.className = b.awb ? 'badge badge-awb' : 'badge';
  badge.textContent = b.brand;
  title.textContent = b.name || b.brand;
  sub.textContent = `${b.comm} · ${RING_LABELS[b.ring] || b.ring}`;

  const priceVsMed =
    !isMissing(b.price_m2) && reMedians?.price_mid
      ? `Median: ${fmtInt(reMedians.price_mid)} MAD/m²`
      : '';
  const commVsMed =
    !isMissing(b.crent_m2) && reMedians?.comm_rent_mid
      ? `Median: ${fmtDec(reMedians.comm_rent_mid)} MAD/m²`
      : '';

  body.innerHTML = `
    <div class="metric-grid">
      ${metricCard('Population (500 m)', fmtInt(b.pop500), `1 km: ${fmtInt(b.pop1k) ?? 'No data'}`)}
      ${metricCard('Rivals within 500 m', fmtInt(b.n_riv500), `1 km: ${fmtInt(b.n_riv1k) ?? 'No data'}`)}
      ${metricCard('Nearest AWB', fmtDist(b.d_awb), `Same brand: ${fmtDist(b.d_same) ?? 'No data'}`)}
      ${metricCard('Commercial rent 2026', isMissing(b.crent_m2) ? null : `${fmtDec(b.crent_m2)} MAD/m²`, commVsMed)}
    </div>

    <div class="detail-block">
      <h3>Location &amp; Format</h3>
      <div class="kv-list">
        ${kvRow('Branch format', FORMAT_LABELS[b.fmt] || b.fmt)}
        ${kvRow('Address (BAM)', b.addr)}
        ${kvRow('OSM buildings (500 m)', fmtInt(b.bld500))}
        ${kvRow('ATMs / GAB (500 m)', fmtInt(b.n_gab500))}
        ${kvRow('Nearest rapid transit', b.tr_name ? `${b.tr_name} (${fmtDist(b.d_tr)})` : fmtDist(b.d_tr))}
        ${kvRow('Nearest economic pole', fmtDist(b.d_pole))}
      </div>
    </div>

    <div class="detail-block">
      <h3>2026 Real Estate Benchmark</h3>
      <div class="kv-list">
        ${kvRow('Neighborhood match', b.re_nb)}
        ${kvRow('Wealth tier', b.wealth ? b.wealth.replaceAll('_', ' ') : null)}
        ${kvRow('Res. sale price', isMissing(b.price_m2) ? null : `${fmtInt(b.price_m2)} MAD/m²`)}
        ${kvRow('Res. monthly rent', isMissing(b.rent_m2) ? null : `${fmtDec(b.rent_m2)} MAD/m²`)}
        ${priceVsMed ? `<div class="kv-row"><span class="kv-k">Grand Casa median</span><span class="kv-v">${escapeHtml(priceVsMed)}</span></div>` : ''}
      </div>
    </div>

    <div class="detail-block">
      <h3>OSRM Network Routing (AWB Pairs)</h3>
      <div class="kv-list">
        ${kvRow('Walking distance', fmtDist(b.foot_m))}
        ${kvRow('Walking time', isMissing(b.foot_min) ? null : `${fmtDec(b.foot_min)} min`)}
        ${kvRow('Driving distance', fmtDist(b.car_m))}
        ${kvRow('Driving time', isMissing(b.car_min) ? null : `${fmtDec(b.car_min)} min`)}
      </div>
    </div>
  `;

  openInspectorPanel();
}

export function renderGridInspector(cell) {
  const badge = document.getElementById('inspector-badge');
  const title = document.getElementById('inspector-title');
  const sub = document.getElementById('inspector-sub');
  const body = document.getElementById('inspector-body');

  badge.className = 'badge badge-teal';
  badge.textContent = '250 m Grid Cell';
  title.textContent = cell.commune;
  sub.textContent = `${RING_LABELS[cell.ring] || cell.ring} · ${cell.lat.toFixed(4)}, ${cell.lon.toFixed(4)}`;

  body.innerHTML = `
    <div class="metric-grid">
      ${metricCard('Recalibrated pop (2024)', fmtInt(Math.round(cell.pop)), 'RGPH 2024 reconciled')}
      ${metricCard('Nearest any bank', fmtDist(cell.dbank), `${cell.nbank} within 500 m`)}
      ${metricCard('Nearest AWB', fmtDist(cell.dawb), `${cell.nawb} within 500 m`)}
      ${metricCard('OSM buildings (250 m)', fmtInt(cell.bld), 'Footprints indexed')}
    </div>

    <div class="detail-block">
      <h3>Accessibility &amp; Context</h3>
      <div class="kv-list">
        ${kvRow('Nearest rapid transit', fmtDist(cell.dtr))}
        ${kvRow('Underserved index', fmtInt(Math.round(cell.underserved)))}
        ${kvRow('AWB gap index', fmtInt(Math.round(cell.awb_gap)))}
      </div>
    </div>
  `;

  openInspectorPanel();
}
