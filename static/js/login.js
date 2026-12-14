const form = document.getElementById('loginForm'), mob = document.getElementById('mobile'), err = document.getElementById('err'), btn = document.getElementById('sendBtn');
mob.addEventListener('input', () => { mob.value = mob.value.replace(/\D/g, '').slice(0, 10); err.textContent = ''; });
form.addEventListener('submit', async e => {
  e.preventDefault();
  if (!/^\d{10}$/.test(mob.value)) { err.textContent = 'Enter a valid 10-digit mobile number.'; mob.focus(); return; }
  CN.busy(btn, true, 'Sending OTP…');
  const d = await CN.api('/api/otp/send/', { body: { mobile: mob.value, channel: document.getElementById('otpChannel').value } });
  CN.busy(btn, false);
  if (d.ok) { sessionStorage.setItem('cnOtpStart', Date.now()); location.href = '/verify/'; }
  else err.textContent = d.error || 'Could not send OTP.';
});
