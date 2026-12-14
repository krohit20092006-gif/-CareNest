function setBadge(n) { document.querySelectorAll('[data-unread]').forEach(e => { e.textContent = n; e.classList.toggle('hide', !n); }); }
document.querySelectorAll('[data-read]').forEach(b => b.onclick = async () => {
  const row = b.closest('.nrow'), d = await CN.api('/api/notifications/' + row.dataset.id + '/read/');
  if (d.ok) { row.classList.remove('unread'); b.remove(); setBadge(d.unread); }
});
readAll.onclick = async () => {
  const d = await CN.api('/api/notifications/read-all/');
  if (d.ok) { document.querySelectorAll('.nrow').forEach(r => r.classList.remove('unread')); document.querySelectorAll('[data-read]').forEach(b => b.remove()); setBadge(0); CN.toast('All notifications marked as read.', '', 'Done'); }
};
