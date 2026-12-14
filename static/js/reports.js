let bar, trend;
async function load() {
  const q = '?range=' + range.value + (patientSel.value ? '&patient=' + patientSel.value : '');
  const d = await CN.api('/api/reports/' + q, { method: 'GET' });
  if (!d.ok) return CN.toast('Could not load report.', 'error');
  const s = d.summary;
  pct.textContent = s.compliance + '%'; ring.style.setProperty('--p', s.compliance);
  sTotal.textContent = s.total; sTaken.textContent = s.taken; sMissed.textContent = s.missed; sPending.textContent = s.pending;
  barTitle.textContent = { day: 'Today by dose time', week: 'Daily adherence', month: 'Last 30 days' }[range.value];
  bar && bar.destroy(); trend && trend.destroy();
  bar = new Chart(document.getElementById('bar'), { type: 'bar', data: { labels: d.labels, datasets: [
    { label: 'Taken', data: d.taken, backgroundColor: '#17a34a', borderRadius: 4 }, { label: 'Missed', data: d.missed, backgroundColor: '#e53935', borderRadius: 4 }] },
    options: { scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } } });
  trend = new Chart(document.getElementById('trend'), { type: 'line', data: { labels: d.trend.labels, datasets: [{ label: 'Compliance %', data: d.trend.values, borderColor: '#0f8f3f', backgroundColor: 'rgba(23,163,74,.15)', fill: true, tension: .35 }] },
    options: { scales: { y: { min: 0, max: 100 } } } });
}
range.onchange = load; patientSel.onchange = load; load();
