(function(){
  if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) return;
  const b=document.getElementById('enablePush');
  function b64(s){const p='='.repeat((4-s.length%4)%4);const raw=atob((s+p).replace(/-/g,'+').replace(/_/g,'/'));return Uint8Array.from([...raw].map(c=>c.charCodeAt(0)));}
  async function enable(){
    if(Notification.permission==='denied'){alert('Notifications are blocked in browser settings. Allow CareNest notifications there first.');return;}
    const perm=await Notification.requestPermission(); if(perm!=='granted'){alert('Please allow notifications for medicine reminders.');return;}
    const key=await fetch('/api/push/key/').then(r=>r.json()); if(!key.publicKey){alert('Push service is not configured yet. Add VAPID keys to .env.');return;}
    const reg=await navigator.serviceWorker.register('/carenest-sw.js');
    const sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:b64(key.publicKey)});
    const r=await fetch('/api/push/register/',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRFToken':(document.cookie.match(/csrftoken=([^;]+)/)||[])[1]||''},body:JSON.stringify(sub)});
    const d=await r.json(); if(d.ok){if(b){b.textContent='Notifications enabled';b.disabled=true;} alert('CareNest push notifications enabled on this device.');}else alert(d.error||'Could not register this device.');
  }
  if(b)b.addEventListener('click',enable);
  navigator.serviceWorker.register('/carenest-sw.js').catch(()=>{});
})();
