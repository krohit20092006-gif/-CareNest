const boxes = [...document.querySelectorAll('#boxes input')], err = document.getElementById('err');
const verifyBtn = document.getElementById('verifyBtn'), resendBtn = document.getElementById('resendBtn');
const countEl = document.getElementById('count'), numEl = document.getElementById('num');
const m = numEl.dataset.mobile; numEl.textContent = m.slice(0, 5) + ' ' + m.slice(5);
let left = 120, tick = null;

function startTimer(sec, resendAfter) {
  left = sec; clearInterval(tick); resendBtn.disabled = true; let wait = resendAfter;
  tick = setInterval(() => {
    left--; wait--;
    const mm = String(Math.floor(Math.max(left, 0) / 60)).padStart(2, '0'), ss = String(Math.max(left, 0) % 60).padStart(2, '0');
    countEl.textContent = mm + ':' + ss;
    if (wait <= 0) resendBtn.disabled = false;
    if (left <= 0) { clearInterval(tick); resendBtn.disabled = false; err.textContent = 'This OTP has expired. Please resend.'; }
  }, 1000);
}
const elapsed = Math.floor((Date.now() - Number(sessionStorage.getItem('cnOtpStart') || Date.now())) / 1000);
startTimer(Math.max(120 - elapsed, 0) || 1, Math.max(30 - elapsed, 0));

boxes.forEach((b, i) => {
  b.addEventListener('input', () => { b.value = b.value.replace(/\D/g, '').slice(-1); err.textContent = ''; document.getElementById('boxes').classList.remove('err'); if (b.value && boxes[i + 1]) boxes[i + 1].focus(); if (boxes.every(x => x.value)) verify(); });
  b.addEventListener('keydown', e => { if (e.key === 'Backspace' && !b.value && boxes[i - 1]) boxes[i - 1].focus(); if (e.key === 'ArrowLeft' && boxes[i - 1]) boxes[i - 1].focus(); if (e.key === 'ArrowRight' && boxes[i + 1]) boxes[i + 1].focus(); });
  b.addEventListener('paste', e => {
    e.preventDefault();
    const t = (e.clipboardData.getData('text') || '').replace(/\D/g, '').slice(0, 6);
    t.split('').forEach((c, k) => boxes[k].value = c);
    (boxes[Math.min(t.length, 5)]).focus(); if (t.length === 6) verify();
  });
});
boxes[0].focus();

async function verify() {
  const code = boxes.map(b => b.value).join('');
  if (code.length < 6) { err.textContent = 'Enter all 6 digits.'; return; }
  CN.busy(verifyBtn, true, 'Verifying…');
  const d = await CN.api('/api/otp/verify/', { body: { otp: code } });
  if (d.ok) { CN.toast('Mobile number verified.', '', 'Success'); location.href = d.next; return; }
  CN.busy(verifyBtn, false);
  err.textContent = d.error || 'Could not verify.';
  document.getElementById('boxes').classList.add('err');
  boxes.forEach(b => b.value = ''); boxes[0].focus();
}
verifyBtn.onclick = verify;

resendBtn.onclick = async () => {
  CN.busy(resendBtn, true, 'Sending…');
  const d = await CN.api('/api/otp/send/', { body: { mobile: m } });
  CN.busy(resendBtn, false);
  if (d.ok) { CN.toast('A new OTP has been sent.', '', 'OTP sent'); err.textContent = ''; boxes.forEach(b => b.value = ''); boxes[0].focus(); startTimer(d.expires_in, 30); }
  else { err.textContent = d.error; if (d.retry_after) { resendBtn.disabled = true; setTimeout(() => resendBtn.disabled = false, d.retry_after * 1000); } }
};
