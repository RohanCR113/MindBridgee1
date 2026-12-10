const $ = s => document.querySelector(s);
const post = (u, b) => fetch(u, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(b)}).then(r => r.json());
const md = t => t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/^- /gm,'• ');

function add(text, who, crisis) {
  const d = document.createElement('div'); d.className = 'msg ' + who + (crisis ? ' crisis' : '');
  d.innerHTML = who === 'bot' ? md(text) : ''; if (who === 'user') d.textContent = text;
  $('#chatlog').appendChild(d); $('#chatlog').scrollTop = 1e9; return d;
}
function setRisk(label) { const b = $('#riskBadge'); b.className = 'risk ' + label; b.textContent = label[0].toUpperCase() + label.slice(1); }

$('#chatForm').addEventListener('submit', async e => {
  e.preventDefault(); const t = $('#chatInput').value.trim(); if (!t) return;
  $('#chatInput').value = ''; add(t, 'user'); const typing = add('…', 'bot');
  try {
    const r = await post('/api/chat', {message: t});
    typing.remove(); add(r.reply, 'bot', r.level >= 3); setRisk(r.risk);
    $('#riskNote').textContent = r.signals.length ? 'Detected: ' + r.signals.join(', ') : 'No distress words detected.';
    $('#sources').innerHTML = r.sources.length ? r.sources.map(s => `<li>${s}</li>`).join('') : '<li class="text-muted">None for this message.</li>';
    $('#helpBar').classList.toggle('d-none', !r.show_help);
    if (r.level >= 3) new bootstrap.Modal('#helpModal').show();
    if (r.alert.sent) add(`With your consent, an alert was sent to ${r.alert.to}.`, 'bot');
  } catch { typing.textContent = 'Connection problem. Please try again.'; }
});

// breathing
let breathing = null;
$('#breathCircle').addEventListener('click', () => {
  const c = $('#breathCircle');
  if (breathing) { clearInterval(breathing); breathing = null; c.className = 'breath'; c.textContent = 'Start'; return; }
  const ph = [['in', 'Breathe in'], ['in', 'Hold'], ['', 'Breathe out'], ['', 'Hold']]; let i = 0;
  const step = () => { c.className = 'breath ' + ph[i % 4][0]; c.textContent = ph[i % 4][1]; i++; };
  step(); breathing = setInterval(step, 4000);
});

// check-in
$('#mood').oninput = e => $('#moodVal').textContent = e.target.value;
$('#stress').oninput = e => $('#stressVal').textContent = e.target.value;
$('#saveCheckin').onclick = async () => {
  const r = await post('/api/checkin', {mood: $('#mood').value, stress: $('#stress').value, note: $('#note').value});
  $('#reflection').classList.remove('d-none'); $('#reflectionText').innerHTML = md(r.reflection);
  $('#ciRisk').innerHTML = `Signal: <span class="risk ${r.risk}">${r.risk}</span>` + (r.alert.sent ? `<div class="small mt-2">Alert sent to ${r.alert.to} (with your consent).</div>` : '');
  if (r.level >= 3) new bootstrap.Modal('#helpModal').show();
  $('#note').value = '';
};

// insights
let chart;
async function loadInsights() {
  const d = await (await fetch('/api/insights')).json();
  const fl = d.forecast ? d.forecast.pred : [];
  const labels = d.labels.concat(fl.map((_, i) => 'Forecast +' + (i + 1)));
  const pad = new Array(Math.max(0, d.labels.length - 1)).fill(null);
  const last = d.stress[d.stress.length - 1];
  if (chart) chart.destroy();
  chart = new Chart($('#chart'), {type: 'line', data: {labels, datasets: [
    {label: 'Stress (0-10)', data: d.stress, borderColor: '#b3392f', tension: .3},
    {label: 'Mood (1-5)', data: d.mood, borderColor: '#2e7d82', tension: .3},
    {label: 'Forecast stress', data: fl.length ? pad.concat([last], fl) : [], borderColor: '#e9a35b', borderDash: [6, 4], tension: .3}]},
    options: {scales: {y: {min: 0, max: 10}}}});
  $('#fcText').textContent = !d.forecast ? 'Add at least 3 days of check-ins to unlock your stress forecast.'
    : d.forecast.peak ? 'Heads up: your stress is trending toward a peak in the next few days. Consider the suggestions on the right.'
    : 'Your stress looks steady for the next few days. Keep up what is working.';
  $('#tips').innerHTML = d.tips.map(t => `<li>${t}</li>`).join('');
  if (d.alerts.length) $('#alerts').innerHTML = d.alerts.map(a => `<li>${a.ts.replace('T',' ')} – ${a.sent_to}</li>`).join('');
}
document.querySelector('[data-bs-target="#t-insights"]').addEventListener('shown.bs.tab', loadInsights);

// learn filters
const tags = ['all', ...new Set([...document.querySelectorAll('.kb')].map(e => e.dataset.tag))];
$('#filters').innerHTML = tags.map((t, i) => `<button class="filter ${i ? '' : 'on'}" data-t="${t}">${t}</button>`).join('');
$('#filters').onclick = e => { const t = e.target.dataset.t; if (!t) return;
  document.querySelectorAll('.filter').forEach(b => b.classList.toggle('on', b === e.target));
  document.querySelectorAll('.kb').forEach(k => k.classList.toggle('d-none', t !== 'all' && k.dataset.tag !== t)); };

// consent
$('#saveConsent').onclick = async () => { await post('/api/consent', {consent: $('#consent').checked, name: $('#cName').value, contact: $('#cInfo').value});
  $('#consentMsg').textContent = 'Saved.'; };
$('#resetData').onclick = async () => { if (confirm('Delete all your messages and check-ins?')) { await post('/api/reset', {}); location.reload(); } };
