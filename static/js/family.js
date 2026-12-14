const modal = 'memModal', form = document.getElementById('memForm'), err = document.getElementById('memErr');
function openForm(data) {
  if (!form) return;
  form.reset(); err.textContent = '';
  document.getElementById('memTitle').textContent = data ? 'Edit family member' : 'Add family member';
  document.getElementById('memId').value = data ? data.id : '';
  if (data) { m_name.value = data.name; m_rel.value = data.rel; m_mobile.value = data.mobile; m_dob.value = data.dob; m_gender.value = data.gender; m_role.value = data.role; }
  CN.openModal(modal);
}
document.getElementById('addBtn') && (addBtn.onclick = () => openForm());
if (new URLSearchParams(location.search).get('add')) openForm();
document.querySelectorAll('.fam').forEach(c => {
  const e = c.querySelector('[data-edit]'), d = c.querySelector('[data-del]');
  e && e.addEventListener('click', () => openForm(c.dataset));
  d && d.addEventListener('click', async () => {
    if (!(await CN.confirm('Remove ' + c.dataset.name + '?', 'Their medicines and history will also be removed.', 'Yes, remove', 'btn-danger'))) return;
    const r = await CN.api('/api/family/' + c.dataset.id + '/delete/');
    if (r.ok) { CN.toast('Member removed.', '', 'Done'); setTimeout(() => location.reload(), 500); } else CN.toast(r.error, 'error');
  });
});
form && form.addEventListener('submit', async ev => {
  ev.preventDefault(); err.textContent = '';
  if (m_name.value.trim().length < 2) return err.textContent = "Please enter the member's name.";
  if (m_mobile.value && !/^\d{10}$/.test(m_mobile.value)) return err.textContent = 'Mobile number must be 10 digits.';
  const id = document.getElementById('memId').value, btn = document.getElementById('memSave');
  CN.busy(btn, true, 'Saving…');
  const r = await CN.api(id ? '/api/family/' + id + '/save/' : '/api/family/save/', { body: new FormData(form) });
  CN.busy(btn, false);
  if (r.ok) { CN.toast('Family member saved.', '', 'Saved'); setTimeout(() => location.href = '/family/', 500); } else err.textContent = r.error;
});
