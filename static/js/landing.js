document.getElementById('burger').onclick = () => document.getElementById('navLinks').classList.toggle('open');
document.querySelectorAll('#navLinks a').forEach(a => a.addEventListener('click', () => document.getElementById('navLinks').classList.remove('open')));
document.getElementById('contactForm').addEventListener('submit', e => {
  e.preventDefault();
  CN.toast('Thank you! We will get back to you soon.', '', 'Message sent');
  e.target.reset();
});
