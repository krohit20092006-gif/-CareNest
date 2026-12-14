const f = document.getElementById('setupForm'), err = document.getElementById('err'), btn = document.getElementById('saveBtn');
document.getElementById('dob').max = new Date().toISOString().slice(0, 10);
document.getElementById('photo').addEventListener('change', e => {
  const file = e.target.files[0]; if (!file) return;
  if (file.size > 3 * 1024 * 1024) { err.textContent = 'Photo must be smaller than 3 MB.'; e.target.value = ''; return; }
  document.getElementById('prev').src = URL.createObjectURL(file);
});
f.addEventListener('submit', async e => {
  e.preventDefault(); err.textContent = '';
  const fd = new FormData(f);
  if ((fd.get('full_name') || '').trim().length < 2) return err.textContent = 'Please enter your full name.';
  if (!fd.get('dob')) return err.textContent = 'Please enter your date of birth.';
  if (!fd.get('gender')) return err.textContent = 'Please select your gender.';
  if (!fd.get('role')) return err.textContent = 'Please choose your role.';
  CN.busy(btn, true, 'Saving…');
  const d = await CN.api('/profile-setup/', { body: fd });
  if (d.ok) location.href = d.next; else { CN.busy(btn, false); err.textContent = d.error; }
});
