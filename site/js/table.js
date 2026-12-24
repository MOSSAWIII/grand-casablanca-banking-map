import { escapeHtml, fmtDec, fmtInt, fmtSignedPct, isMissing } from './config.js';

export function initCommuneTable(communes, onSelectCommune) {
  const modal = document.getElementById('table-modal');
  const tbody = document.getElementById('communes-table-body');
  const filterInput = document.getElementById('table-filter');
  const openBtn = document.getElementById('open-table-btn');
  const closeBtn = document.getElementById('close-table-btn');
  const headers = document.querySelectorAll('#communes-table th[data-sort]');

  let sortKey = 'pop24';
  let sortDir = -1;
  let query = '';

  function render() {
    const q = query.trim().toLowerCase();
    const rows = communes
      .filter((c) => !q || c.id.toLowerCase().includes(q) || c.province.toLowerCase().includes(q))
      .sort((a, b) => {
        const av = a[sortKey];
        const bv = b[sortKey];
        if (isMissing(av) && isMissing(bv)) return 0;
        if (isMissing(av)) return 1;
        if (isMissing(bv)) return -1;
        if (typeof av === 'string') return av.localeCompare(bv, 'fr') * sortDir;
        return (av - bv) * sortDir;
      });

    tbody.innerHTML = rows
      .map((c) => {
        const cagrHtml = isMissing(c.cagr)
          ? '<span class="kv-v no-data">Données indisponibles</span>'
          : escapeHtml(fmtSignedPct(c.cagr));
        const awbHtml = c.unbanked
          ? '<span class="pill-unbanked">Non bancarisée</span>'
          : escapeHtml(fmtDec(c.awb_share, ' %'));
        const noPoly = c.has_geom ? '' : '<span class="pill-nopoly">Sans polygone</span>';
        return `<tr data-id="${escapeHtml(c.id)}" tabindex="0">
          <td><strong>${escapeHtml(c.id)}</strong>${noPoly}</td>
          <td>${escapeHtml(c.province)}</td>
          <td class="num">${escapeHtml(fmtInt(c.pop24))}</td>
          <td class="num">${cagrHtml}</td>
          <td class="num">${escapeHtml(fmtInt(c.biz24))}</td>
          <td class="num">${escapeHtml(fmtInt(c.branches))}</td>
          <td class="num">${escapeHtml(fmtDec(c.br_per_100k))}</td>
          <td class="num">${awbHtml}</td>
        </tr>`;
      })
      .join('');
  }

  headers.forEach((th) => {
    th.addEventListener('click', () => {
      const key = th.dataset.sort;
      if (sortKey === key) sortDir *= -1;
      else {
        sortKey = key;
        sortDir = key === 'id' || key === 'province' ? 1 : -1;
      }
      render();
    });
  });

  filterInput.addEventListener('input', (e) => {
    query = e.target.value;
    render();
  });

  tbody.addEventListener('click', (e) => {
    const tr = e.target.closest('tr[data-id]');
    if (!tr) return;
    const item = communes.find((c) => c.id === tr.dataset.id);
    if (item) {
      modal.hidden = true;
      onSelectCommune(item);
    }
  });

  tbody.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      const tr = e.target.closest('tr[data-id]');
      if (!tr) return;
      e.preventDefault();
      tr.click();
    }
  });

  openBtn.addEventListener('click', () => {
    modal.hidden = false;
    render();
    filterInput.focus();
  });

  closeBtn.addEventListener('click', () => {
    modal.hidden = true;
  });

  modal.addEventListener('click', (e) => {
    if (e.target === modal) modal.hidden = true;
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !modal.hidden) modal.hidden = true;
  });
}
