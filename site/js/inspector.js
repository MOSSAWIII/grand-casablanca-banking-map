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
  WEALTH_LABELS,
} from './config.js';

function metricCard(label, formattedVal, sub = '') {
  const valHtml =
    formattedVal === null
      ? '<span class="m-val no-data">Données indisponibles</span>'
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
  badge.textContent = c.unbanked ? `${c.type} · Non bancarisée` : c.type;
  title.textContent = c.id;
  sub.textContent = `${c.province}${c.has_geom === false ? ' · Sans polygone OSM' : ''}`;

  const bizPerBranchDisplay = c.unbanked
    ? 'Non bancarisée (0 agence)'
    : fmtDec(c.biz_per_br);

  const sectorColors = [
    { key: 'biz_comm', label: 'Commerce', color: '#0f766e' },
    { key: 'biz_serv', label: 'Services', color: '#2563eb' },
    { key: 'biz_ind', label: 'Industrie', color: '#d97706' },
    { key: 'biz_const', label: 'BTP', color: '#64748b' },
  ];
  const barSegments = sectorColors
    .map((s) => `<span style="width:${c[s.key] || 0}%;background:${s.color}" title="${s.label} : ${c[s.key]} %"></span>`)
    .join('');
  const barLegend = sectorColors
    .map(
      (s) =>
        `<span><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${s.color};margin-right:4px"></i>${s.label} ${fmtDec(c[s.key], ' %') ?? 'Indisp.'}</span>`
    )
    .join('');

  body.innerHTML = `
    <div class="metric-grid">
      ${metricCard('Population (RGPH 2024)', fmtInt(c.pop24), c.pop14 ? `Est. 2014 : ${fmtInt(c.pop14)}` : 'Base 2014 : indisponible')}
      ${metricCard('TCAM pop. (2014–2024)', fmtSignedPct(c.cagr), isMissing(c.cagr) ? 'Sans base 2014' : 'Annualisé')}
      ${metricCard('Agences bancaires', fmtInt(c.branches), c.branches > 0 ? `AWB : ${c.awb} (${fmtDec(c.awb_share, ' %')})` : 'Aucune agence')}
      ${metricCard('Agences / 100k hab.', fmtDec(c.br_per_100k), c.unbanked ? 'Commune non bancarisée' : `${fmtInt(c.biz24)} entreprises`)}
    </div>

    <div class="detail-block">
      <h3>Réseau bancaire vs Tissu économique (HCP 2023–2024)</h3>
      <div class="kv-list">
        ${kvRow('Entreprises officielles HCP', fmtInt(c.biz24))}
        ${kvRow('Entreprises / 1 000 hab.', fmtDec(c.biz_per_1k))}
        ${kvRow('Entreprises par agence', bizPerBranchDisplay)}
        ${kvRow('Part des PME (10+ salariés)', fmtDec(c.biz_pme, ' %'))}
      </div>
      <div class="sector-bar" aria-hidden="true">${barSegments}</div>
      <div class="sector-legend">${barLegend}</div>
    </div>

    <div class="detail-block">
      <h3>Profil socio-économique (RGPH 2024)</h3>
      <div class="kv-list">
        ${kvRow('Ménages', fmtInt(c.hh24))}
        ${kvRow('Taille moyenne des ménages', fmtDec(c.hh_size))}
        ${kvRow('Études supérieures', fmtDec(c.hi_edu, ' %'))}
        ${kvRow("Taux d'activité", fmtDec(c.act_rate, ' %'))}
        ${kvRow('Taux de chômage', fmtDec(c.unemp, ' %'))}
        ${kvRow('Taux de pauvreté (2024)', fmtDec(c.poverty, ' %'))}
        ${kvRow('Propriétaires', fmtDec(c.homeown, ' %'))}
        ${kvRow('Appartements / Villas', isMissing(c.apts) ? null : `${fmtDec(c.apts, ' %')} / ${fmtDec(c.villas, ' %')}`)}
      </div>
    </div>

    ${
      c.branches > 0
        ? `<div class="detail-block"><button type="button" id="inspect-show-branches" class="secondary-btn" style="width:100%">Voir les agences à ${escapeHtml(c.id)}</button></div>`
        : ''
    }
  `;

  const btn = document.getElementById('inspect-show-branches');
  if (btn && onFilterCommune) {
    btn.addEventListener('click', () => onFilterCommune(c));
  }
  const gpsBtn = document.getElementById('copy-gps-btn');
  if (gpsBtn) {
    gpsBtn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(`${b.lat.toFixed(5)}, ${b.lon.toFixed(5)}`);
        gpsBtn.textContent = 'Copié !';
        setTimeout(() => { gpsBtn.textContent = 'Copier'; }, 1400);
      } catch {}
    });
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

  const commVsMed =
    !isMissing(b.crent_m2) && reMedians?.comm_rent_mid
      ? `Médiane : ${fmtDec(reMedians.comm_rent_mid)} MAD/m²`
      : '';

  body.innerHTML = `
    <div class="metric-grid">
      ${metricCard('Population (500 m)', fmtInt(b.pop500), `1 km : ${fmtInt(b.pop1k) ?? 'Indisp.'}`)}
      ${metricCard('Concurrents (500 m)', fmtInt(b.n_riv500), `1 km : ${fmtInt(b.n_riv1k) ?? 'Indisp.'}`)}
      ${metricCard('AWB la plus proche', fmtDist(b.d_awb), `Même enseigne : ${fmtDist(b.d_same) ?? 'Indisp.'}`)}
      ${metricCard('Loyer commercial 2026', isMissing(b.crent_m2) ? null : `${fmtDec(b.crent_m2)} MAD/m²`, commVsMed)}
    </div>

    <div class="detail-block">
      <h3>Implantation, Wafacash &amp; Accessibilité</h3>
      <div class="kv-list">
        ${kvRow('Format agence', FORMAT_LABELS[b.fmt] || b.fmt)}
        ${kvRow('Adresse (BAM)', b.addr)}
        ${kvRow('Points Wafacash (500 m)', isMissing(b.n_wafa500) ? null : `${fmtInt(b.n_wafa500)} (plus proche : ${fmtDist(b.d_wafa) ?? 'Indisp.'})`)}
        ${kvRow('GAB / guichets (500 m)', fmtInt(b.n_gab500))}
        ${kvRow('Bâtiments OSM (500 m)', fmtInt(b.bld500))}
        ${kvRow('Transport lourd le plus proche', b.tr_name ? `${b.tr_name} (${fmtDist(b.d_tr)})` : fmtDist(b.d_tr))}
        ${kvRow('Pôle économique le plus proche', fmtDist(b.d_pole))}
      </div>
    </div>

    <div class="detail-block">
      <h3>Cannibalisation interne &amp; Environnement (500 m)</h3>
      <div class="kv-list">
        ${kvRow('Même enseigne (250 m / 500 m / 1 km)', `${fmtInt(b.n_same250) ?? '0'} / ${fmtInt(b.n_same500) ?? '0'} / ${fmtInt(b.n_same1k) ?? '0'}`)}
        ${kvRow('Commerces & restauration (500 m)', fmtInt(b.shops500))}
        ${kvRow('Bureaux (500 m)', fmtInt(b.off500))}
        ${kvRow('Santé & éducation (500 m)', fmtInt(b.hlth500))}
        ${kvRow('Hôtels (500 m)', fmtInt(b.hot500))}
      </div>
    </div>

    <div class="detail-block">
      <h3>Repères immobiliers 2026 &amp; Fiabilité</h3>
      <div class="kv-list">
        ${kvRow('Quartier de référence', b.re_nb)}
        ${kvRow('Segment immobilier', WEALTH_LABELS[b.wealth] || b.wealth)}
        ${kvRow('Prix résidentiel (pouvoir d’achat)', isMissing(b.price_m2) ? null : `${fmtInt(b.price_m2)} MAD/m²`)}
        ${kvRow('Loyer résidentiel mensuel', isMissing(b.rent_m2) ? null : `${fmtDec(b.rent_m2)} MAD/m²`)}
        ${kvRow('Grade GPS', b.gps_grade === 'A' ? 'Grade A — Corroboré OSM / DQ' : b.gps_grade === 'B' ? 'Grade B — Rue vérifiée' : 'Grade C — Approximatif (Tier 2)')}
        <div class="kv-row">
          <span class="kv-k">Coordonnées (WGS84)</span>
          <span class="kv-v">
            <code>${b.lat?.toFixed(5)}, ${b.lon?.toFixed(5)}</code>
            <button type="button" id="copy-gps-btn" class="text-btn" style="margin-left:4px" title="Copier latitude, longitude">Copier</button>
          </span>
        </div>
      </div>
      <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap">
        <a class="secondary-btn" style="flex:1;text-align:center;text-decoration:none;display:inline-flex;align-items:center;justify-content:center" href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${b.lat},${b.lon}`)}" target="_blank" rel="noopener noreferrer">Ouvrir dans Google Maps ↗</a>
        <a class="secondary-btn" style="flex:1;text-align:center;text-decoration:none;display:inline-flex;align-items:center;justify-content:center" href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${b.brand} ${b.name} ${b.comm} Maroc`)}" target="_blank" rel="noopener noreferrer">Chercher l'agence ↗</a>
      </div>
    </div>

    <div class="detail-block">
      <h3>Temps réels réseau routier (OSRM · paires AWB)</h3>
      <div class="kv-list">
        ${kvRow('Distance à pied', fmtDist(b.foot_m))}
        ${kvRow('Temps de marche', isMissing(b.foot_min) ? null : `${fmtDec(b.foot_min)} min`)}
        ${kvRow('Ratio de détour piéton', isMissing(b.detour) ? null : `${fmtDec(b.detour)}×`)}
        ${kvRow('Distance en voiture', fmtDist(b.car_m))}
        ${kvRow('Temps de conduite', isMissing(b.car_min) ? null : `${fmtDec(b.car_min)} min`)}
      </div>
    </div>
  `;

  const gpsBtn = document.getElementById('copy-gps-btn');
  if (gpsBtn) {
    gpsBtn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(`${b.lat.toFixed(5)}, ${b.lon.toFixed(5)}`);
        gpsBtn.textContent = 'Copié !';
        setTimeout(() => { gpsBtn.textContent = 'Copier'; }, 1400);
      } catch {}
    });
  }
  openInspectorPanel();
}

export function renderGridInspector(cell) {
  const badge = document.getElementById('inspector-badge');
  const title = document.getElementById('inspector-title');
  const sub = document.getElementById('inspector-sub');
  const body = document.getElementById('inspector-body');

  badge.className = 'badge badge-teal';
  badge.textContent = 'Carreau 250 m';
  title.textContent = cell.commune;
  sub.textContent = `${RING_LABELS[cell.ring] || cell.ring} · ${cell.lat.toFixed(4)}, ${cell.lon.toFixed(4)}`;

  body.innerHTML = `
    <div class="metric-grid">
      ${metricCard('Population recalée (2024)', fmtInt(Math.round(cell.pop)), 'Calée sur RGPH 2024')}
      ${metricCard('Banque la plus proche', fmtDist(cell.dbank), `${cell.nbank} à moins de 500 m`)}
      ${metricCard('AWB la plus proche', fmtDist(cell.dawb), `${cell.nawb} à moins de 500 m`)}
      ${metricCard('Bâtiments OSM (250 m)', fmtInt(cell.bld), 'Empreintes indexées')}
    </div>

    <div class="detail-block">
      <h3>Accessibilité &amp; Potentiel</h3>
      <div class="kv-list">
        ${kvRow('Transport lourd le plus proche', fmtDist(cell.dtr))}
        ${kvRow('Indice de sous-bancarisation', fmtInt(Math.round(cell.underserved)))}
        ${kvRow('Indice zone blanche AWB', fmtInt(Math.round(cell.awb_gap)))}
      </div>
      <div style="margin-top:10px">
        <a class="secondary-btn" style="width:100%;text-align:center;text-decoration:none;display:inline-flex;align-items:center;justify-content:center" href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${cell.lat},${cell.lon}`)}" target="_blank" rel="noopener noreferrer">Ouvrir ce carreau dans Google Maps ↗</a>
      </div>
    </div>
  `;

  const gpsBtn = document.getElementById('copy-gps-btn');
  if (gpsBtn) {
    gpsBtn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(`${b.lat.toFixed(5)}, ${b.lon.toFixed(5)}`);
        gpsBtn.textContent = 'Copié !';
        setTimeout(() => { gpsBtn.textContent = 'Copier'; }, 1400);
      } catch {}
    });
  }
  openInspectorPanel();
}
