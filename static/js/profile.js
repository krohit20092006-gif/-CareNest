profForm.addEventListener('submit', async e => {
  e.preventDefault(); err.textContent = '';
  if (full_name.value.trim().length < 2) return err.textContent = 'Please enter your full name.';
  CN.busy(saveBtn, true, 'Saving…');
  const d = await CN.api('/api/profile/', { body: new FormData(profForm) });
  CN.busy(saveBtn, false);
  if (d.ok) { CN.toast('Profile updated.', '', 'Saved'); setTimeout(() => location.reload(), 600); } else err.textContent = d.error;
});
