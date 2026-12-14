const form = document.getElementById('medForm'), err = document.getElementById('medErr');
const timeList = document.getElementById('timeList');
function addTime(v) {
  const r = document.createElement('div'); r.className = 'trow';
  r.innerHTML = '<input class="input" type="time" required><button type="button" class="btn btn-ghost btn-sm" aria-label="Remove time">✕</button>';
  r.querySelector('input').value = v || '09:00';
  r.querySelector('button').onclick = () => { if (timeList.children.length > 1) r.remove(); };
  timeList.appendChild(r);
}
function setFreq() {
  const f = f_freq.value;
  document.getElementById('wdBox').classList.toggle('hide', f !== 'weekly');
  if (f === 'twice_daily' && timeList.children.length < 2) { while (timeList.children.length < 2) addTime(timeList.children.length ? '21:00' : '09:00'); }
}
function calcEnd() {
  const s = f_start.value, d = parseInt(f_dur.value, 10), el = document.getElementById('endCalc');
  if (!s || !d || d < 1) { el.textContent = 'End date = start date + duration − 1 day'; return; }
  const e = new Date(s + 'T00:00:00'); e.setDate(e.getDate() + d - 1);
  el.textContent = 'Ends on ' + e.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}
if (form) {
  f_freq.onchange = setFreq; f_start.oninput = calcEnd; f_dur.oninput = calcEnd;
  document.getElementById('addTime').onclick = () => addTime('12:00');
  function openForm(d) {
    form.reset(); err.textContent = ''; timeList.innerHTML = '';
    document.getElementById('medTitle').textContent = d ? 'Edit medicine' : 'Add medicine';
    document.getElementById('medId').value = d ? d.id : '';
    f_start.value = d ? d.start : window.TODAY;
    if (d) {
      f_name.value = d.name; f_dosage.value = d.dosage; f_type.value = d.type; f_patient.value = d.patient; f_freq.value = d.freq;
      f_dur.value = d.duration; f_instr.value = d.instr;
      d.times.split(',').filter(Boolean).forEach(addTime);
      d.weekdays.split(',').forEach(w => { const c = form.querySelector('input[name=weekdays][value="' + w + '"]'); if (c) c.checked = true; });
    } else addTime('09:00');
    setFreq(); calcEnd(); CN.openModal('medModal');
  }
  document.getElementById('addMed') && (addMed.onclick = () => openForm());
  if (new URLSearchParams(location.search).get('add')) openForm();
  document.querySelectorAll('.med').forEach(c => {
    c.querySelector('[data-edit]').onclick = () => openForm(c.dataset);
    c.querySelector('[data-toggle]').onclick = async () => {
      const r = await CN.api('/api/medicines/' + c.dataset.id + '/toggle/');
      if (r.ok) { CN.toast(r.active ? 'Medicine activated.' : 'Medicine deactivated.', '', 'Done'); setTimeout(() => location.reload(), 500); } else CN.toast(r.error, 'error');
    };
    c.querySelector('[data-del]').onclick = async () => {
      if (!(await CN.confirm('Delete ' + c.dataset.name + '?', 'Its reminder history will be deleted too. This cannot be undone.', 'Yes, delete', 'btn-danger'))) return;
      const r = await CN.api('/api/medicines/' + c.dataset.id + '/delete/');
      if (r.ok) { CN.toast('Medicine deleted.', '', 'Done'); setTimeout(() => location.reload(), 500); } else CN.toast(r.error, 'error');
    };
  });
  form.addEventListener('submit', async e => {
    e.preventDefault(); err.textContent = '';
    if (!f_name.value.trim() || !f_dosage.value.trim()) return err.textContent = 'Medicine name and dosage are required.';
    if (!f_patient.value) return err.textContent = 'Choose a patient.';
    const fd = new FormData(form); fd.delete('times');
    timeList.querySelectorAll('input').forEach(i => i.value && fd.append('times', i.value));
    if (!fd.getAll('times').length) return err.textContent = 'Add at least one dose time.';
    const id = document.getElementById('medId').value, btn = document.getElementById('medSave');
    CN.busy(btn, true, 'Saving…');
    const r = await CN.api(id ? '/api/medicines/' + id + '/save/' : '/api/medicines/save/', { body: fd });
    CN.busy(btn, false);
    if (r.ok) { CN.toast('Medicine saved. Ends ' + r.end_date, '', 'Saved'); setTimeout(() => location.href = '/medicines/', 600); } else err.textContent = r.error;
  });
}
