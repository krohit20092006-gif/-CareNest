/* Shared helpers: CSRF, fetch wrapper, toasts, modals, confirm, sidebar, notification polling */
(function () {
  function cookie(n) { const m = document.cookie.match('(^|;)\\s*' + n + '=([^;]+)'); return m ? decodeURIComponent(m[2]) : ''; }
  window.CN = window.CN || {};

  CN.api = async function (url, opts = {}) {
    const o = { method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': cookie('csrftoken') }, ...opts };
    if (o.body && !(o.body instanceof FormData) && typeof o.body === 'object') {
      o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(o.body);
    }
    let r, data = {};
    try { r = await fetch(url, o); data = await r.json(); }
    catch (e) { data = { ok: false, error: 'Network problem. Check your connection and try again.' }; }
    if (r && r.status === 401) location.href = '/login/';
    return data;
  };

  CN.toast = function (msg, type, title) {
    let box = document.getElementById('toasts');
    if (!box) { box = document.createElement('div'); box.id = 'toasts'; document.body.appendChild(box); }
    const t = document.createElement('div'); t.className = 'toast ' + (type || '');
    t.innerHTML = (title ? '<b></b>' : '') + '<span></span>';
    if (title) t.querySelector('b').textContent = title;
    t.querySelector('span').textContent = msg;
    box.appendChild(t); setTimeout(() => t.remove(), 4500);
  };

  CN.busy = function (btn, on, label) {
    if (!btn) return;
    if (on) { btn.dataset.label = btn.innerHTML; btn.disabled = true; btn.innerHTML = '<span class="spin"></span> ' + (label || 'Please wait…'); }
    else { btn.disabled = false; btn.innerHTML = btn.dataset.label || btn.innerHTML; if (window.lucide) lucide.createIcons(); }
  };

  CN.openModal = id => document.getElementById(id).classList.add('open');
  CN.closeModal = id => document.getElementById(id).classList.remove('open');

  /* Confirmation dialog -> Promise<boolean> */
  CN.confirm = function (title, text, yes, cls) {
    return new Promise(res => {
      const b = document.createElement('div'); b.className = 'modal-back open';
      b.innerHTML = '<div class="modal" style="max-width:420px;text-align:center"><h3></h3><p style="color:var(--muted);margin-bottom:18px"></p>' +
        '<div class="modal-actions" style="justify-content:center"><button class="btn btn-ghost" data-v="0">CANCEL</button><button class="btn ' + (cls || 'btn-primary') + '" data-v="1"></button></div></div>';
      b.querySelector('h3').textContent = title; b.querySelector('p').textContent = text;
      b.querySelector('[data-v="1"]').textContent = yes || 'Yes';
      b.addEventListener('click', e => { const v = e.target.closest('[data-v]'); if (v || e.target === b) { b.remove(); res(v && v.dataset.v === '1'); } });
      document.body.appendChild(b);
    });
  };

  document.addEventListener('click', e => {
    const c = e.target.closest('[data-close]'); if (c) CN.closeModal(c.dataset.close);
    if (e.target.classList && e.target.classList.contains('modal-back') && e.target.id) e.target.classList.remove('open');
  });

  /* sidebar toggle (mobile) */
  const sb = document.getElementById('sidebar'), sc = document.getElementById('scrim'), mb = document.getElementById('menuBtn');
  if (mb) { const t = () => { sb.classList.toggle('open'); sc.classList.toggle('open'); }; mb.onclick = t; sc.onclick = t; }

  /* notification badge polling + toast for newest unread */
  const bell = document.getElementById('bellCount');
  if (bell) {
    let lastId = Number(sessionStorage.getItem('cnLastNote') || 0), first = true;
    const poll = async () => {
      const d = await CN.api('/api/notifications/poll/', { method: 'GET' });
      if (!d.ok) return;
      document.querySelectorAll('[data-unread]').forEach(el => { el.textContent = d.unread; el.classList.toggle('hide', !d.unread); });
      if (d.latest && d.latest.id > lastId) {
        if (!first) CN.toast(d.latest.message, '', d.latest.title);
        lastId = d.latest.id; sessionStorage.setItem('cnLastNote', lastId);
      }
      first = false;
    };
    poll(); setInterval(poll, 20000);
  }

  /* Emergency SOS - confirmation, optional location with permission */
  CN.sos = async function (btn) {
    const ok = await CN.confirm('Are you sure you need emergency help?', 'Your family will be alerted right away.', 'YES, SEND SOS', 'btn-danger');
    if (!ok) return;
    const share = await CN.confirm('Share your location?', 'Only if you allow it. You can send the alert without a location.', 'Share location', 'btn-primary');
    let fd = new FormData();
    const send = async () => {
      CN.busy(btn, true, 'Sending…');
      const d = await CN.api('/api/sos/', { body: fd });
      CN.busy(btn, false);
      if (d.ok) { CN.toast('Your family has been notified.', '', 'SOS sent'); document.dispatchEvent(new Event('sos-sent')); }
      else CN.toast(d.error || 'Could not send SOS. Call your local emergency number.', 'error');
    };
    if (share && navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(p => { fd.append('lat', p.coords.latitude); fd.append('lng', p.coords.longitude); send(); }, () => send(), { timeout: 8000 });
    } else send();
  };
  document.querySelectorAll('[data-sos]').forEach(b => b.addEventListener('click', () => CN.sos(b)));

  if (window.lucide) lucide.createIcons();
  document.addEventListener('DOMContentLoaded', () => window.lucide && lucide.createIcons());
})();
if(localStorage.cnBig==='1')document.documentElement.style.fontSize='18px';
