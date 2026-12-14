document.getElementById('doses').addEventListener('click', async e => {
  const b = e.target.closest('[data-resp]'); if (!b) return;
  const card = b.closest('.dose'), resp = b.dataset.resp;
  if (resp === 'not_taken' && !(await CN.confirm('Mark as NOT taken?', 'Your Family Head will be told you skipped this dose.', 'Yes, not taken', 'btn-danger'))) return;
  const fd = new FormData(); fd.append('response', resp);
  CN.busy(b, true, 'Saving…');
  const d = await CN.api('/api/doses/' + card.dataset.id + '/respond/', { body: fd });
  if (d.ok) { CN.toast(resp === 'taken' ? 'Great job! Dose recorded.' : 'Recorded as not taken.', '', 'Saved'); setTimeout(() => location.reload(), 700); }
  else { CN.busy(b, false); CN.toast(d.error, 'error'); }
});
