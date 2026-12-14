/* CareNest Web Push service worker. Browsers display system notifications, not forced full-screen overlays. */
self.addEventListener('push', event => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; } catch (_) {}
  const options = {
    body: data.body || 'You have a new CareNest alert.',
    icon: '/static/logo/app-icon-light.png',
    badge: '/static/logo/logo-mark.png',
    tag: 'carenest-' + (data.notification_id || Date.now()),
    renotify: true,
    requireInteraction: data.category === 'reminder' || data.category === 'missed',
    data: { url: data.url || '/dashboard/', dose_id: data.dose_id || null },
    actions: data.category === 'reminder' ? [
      { action: 'taken', title: 'YES - Taken' },
      { action: 'not_taken', title: 'NO - Not taken' }
    ] : []
  };
  event.waitUntil(self.registration.showNotification(data.title || 'CareNest', options));
});
self.addEventListener('notificationclick', event => {
  event.notification.close();
  const action = event.action;
  const url = event.notification.data && event.notification.data.url || '/dashboard/';
  event.waitUntil(clients.matchAll({ type: 'window', includeUncontrolled: true }).then(list => {
    for (const client of list) { if ('focus' in client) { if (action) client.postMessage({type:'CN_DOSE_ACTION', action, dose_id:event.notification.data && event.notification.data.dose_id}); return client.focus(); } }
    return clients.openWindow(action && event.notification.data && event.notification.data.dose_id ? url + '?dose_action=' + action + '&dose_id=' + event.notification.data.dose_id : url);
  }));
});
