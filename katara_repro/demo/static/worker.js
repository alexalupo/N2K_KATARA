const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
let worker = parseInt(localStorage.getItem('worker') || '1', 10), current = null, poolSize = 0, busy = false;

function fillSelect(pool) {
  if (pool === poolSize) return;
  poolSize = pool;
  $('#worker').innerHTML = Array.from({length: pool}, (_, i) => `<option value="${i + 1}" ${i + 1 === worker ? 'selected' : ''}>Worker ${i + 1}</option>`).join('');
}
$('#worker').addEventListener('change', (e) => { worker = +e.target.value; localStorage.setItem('worker', worker); current = null; poll(); });
fillSelect(8);

function show(task) {
  let h = `<div class="task"><h2>${esc(task.question)}</h2>`;
  if (task.kind === 'pattern') {
    h += '<div style="overflow:auto"><table class="rows"><thead><tr>' + task.columns.map((c) => `<th>${esc(c)}</th>`).join('') + '</tr></thead><tbody>' +
      task.rows.map((r) => '<tr>' + r.map((v) => `<td>${esc(v)}</td>`).join('') + '</tr>').join('') + '</tbody></table></div>';
    if (task.withheld) h += `<div class="withheld"><span class="bar"></span><span>${task.withheld} other column${task.withheld > 1 ? 's are' : ' is'} withheld by the data owner.</span></div>`;
    h += '<fieldset style="border:0;padding:0;margin:1rem 0 0"><legend class="small muted" style="padding:0">Choose one</legend>' +
      task.options.map((o, i) => `<label class="choice"><input type="radio" name="a" value="${i}"><span>${esc(o)}</span></label>`).join('') + '</fieldset>' +
      '<button class="primary" id="go" disabled style="margin-top:.6rem">Submit answer</button>';
  } else {
    h += `<p class="statement">${esc(task.statement)}</p><div class="yn"><button class="primary" data-a="0">Yes</button><button data-a="1">No</button></div>`;
  }
  $('#stage').innerHTML = h + '</div>';
  document.querySelectorAll('input[name=a]').forEach((el) => el.addEventListener('change', () => ($('#go').disabled = false)));
  if ($('#go')) $('#go').onclick = () => send(task.id, +document.querySelector('input[name=a]:checked').value);
  document.querySelectorAll('.yn button').forEach((b) => (b.onclick = () => send(task.id, +b.dataset.a)));
}

async function send(id, answer) {
  busy = true;
  try {
    const r = await fetch('/api/worker/answer', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({worker: worker - 1, task: id, answer})});
    const j = await r.json();
    $('#stage').innerHTML = `<div class="empty">${esc(j.ok ? 'Thanks. Waiting for the next question…' : j.message)}</div>`;
  } finally { busy = false; current = null; poll(); }
}

async function poll() {
  if (busy) return;
  try {
    const r = await (await fetch('/api/worker/next?worker=' + (worker - 1))).json();
    if (r.pool) fillSelect(r.pool);
    if (r.stats) $('#stats').textContent = `Questions you have answered: ${r.stats.answered}` + (r.stats.budget ? `. Data limit: ${Math.min(r.stats.sensitive_seen, r.stats.budget)} of ${r.stats.budget} used.` : '');
    else $('#stats').textContent = '';
    if (r.task) { if (!current || current !== r.task.id) { current = r.task.id; show(r.task); } }
    else { current = null; $('#stage').innerHTML = `<div class="empty">${esc(r.message)}</div>`; }
  } catch (e) { $('#stage').innerHTML = '<div class="empty">Cannot reach the server.</div>'; }
}
poll(); setInterval(poll, 1000);
