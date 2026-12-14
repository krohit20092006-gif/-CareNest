(async function () {
  const d = await CN.api('/api/reports/?range=week', { method: 'GET' });
  if (!d.ok || !window.Chart) return;
  new Chart(document.getElementById('weekChart'), { type: 'bar',
    data: { labels: d.labels, datasets: [{ label: 'Taken', data: d.taken, backgroundColor: '#17a34a', borderRadius: 4 }, { label: 'Missed', data: d.missed, backgroundColor: '#e53935', borderRadius: 4 }] },
    options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } } });
  new Chart(document.getElementById('trendChart'), { type: 'line',
    data: { labels: d.trend.labels, datasets: [{ label: 'Compliance %', data: d.trend.values, borderColor: '#0f8f3f', backgroundColor: 'rgba(23,163,74,.15)', fill: true, tension: .35 }] },
    options: { plugins: { legend: { display: false } }, scales: { y: { min: 0, max: 100 } } } });
})();
