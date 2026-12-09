const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const pct = (x) => (100 * x).toFixed(0) + '%';
const st = {info: null, sens: new Set(), timer: null, seq: 0, preview: null};

async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
const advKey = () => (document.querySelector('input[name=adv]:checked').value === 'weak' ? 'leak_weak' : 'leak_infer');
function controls() {
  const b = parseInt($('#budget').value, 10), pool = parseInt($('#pool').value, 10);
  return {context: document.querySelector('input[name=ctx]:checked').value, skip: $('#skip').checked, budget: b > 0 ? b : null, pool: pool >= 3 ? pool : 8};
}

async function loadDataset(name) {
  st.info = await api('/api/dataset?name=' + name);
  st.sens = new Set(st.info.default_sensitive);
  $('#dsnote').textContent = st.info.note;
  $('#cols').innerHTML = st.info.columns.map((c, i) => {
    const ex = st.info.sample.slice(0, 2).map((r) => esc(r[i])).join(', ');
    const id = i === st.info.identity;
    return `<label class="colrow"><input type="checkbox" data-col="${i}" ${st.sens.has(i) ? 'checked' : ''} ${id ? 'disabled' : ''}>
      <span><strong>${esc(c)}</strong> ${id ? '<span class="tag">identifier</span>' : ''}<br><span class="ex">${ex}</span></span></label>`;
  }).join('');
  document.querySelectorAll('#cols input').forEach((el) => el.addEventListener('change', () => {
    const i = +el.dataset.col; el.checked ? st.sens.add(i) : st.sens.delete(i); schedule();
  }));
  schedule();
}

function schedule() {
  clearTimeout(st.timer);
  $('#est-note').textContent = 'Updating the estimate…';
  st.timer = setTimeout(runPreview, 250);
}
async function runPreview() {
  const seq = ++st.seq;
  try {
    const p = await api('/api/preview', {dataset: $('#dataset').value, sensitive: [...st.sens], controls: controls()});
    if (seq !== st.seq) return;
    st.preview = p; renderPreview(p);
  } catch (e) { $('#est-note').textContent = 'Could not update: ' + e.message; }
}

function viewTable(v) {
  const th = v.columns.map((c) => c.shown
    ? `<th class="${c.asked ? 'asked ' : ''}${c.sensitive ? 'sens' : ''}">${esc(c.name)}</th>`
    : '<th><span class="bar" title="withheld from workers"></span></th>').join('');
  const tr = v.rows.map((r) => '<tr>' + r.map((val, i) => v.columns[i].shown
    ? `<td class="${v.columns[i].sensitive ? 'sens' : ''}">${esc(val)}</td>` : '<td><span class="bar"></span></td>').join('') + '</tr>').join('');
  return `<table class="rows"><thead><tr>${th}</tr></thead><tbody>${tr}</tbody></table>`;
}

function renderPreview(p) {
  const w = p.worker_view;
  $('#wv-q').innerHTML = 'A typical question: <strong>' + esc(w.question) + '</strong>';
  $('#wv-opts').innerHTML = w.options.map((o) => `<li>${esc(o)}</li>`).join('');
  $('#wv-plain').innerHTML = viewTable(w.plain);
  $('#wv-yours').innerHTML = viewTable(w.yours);
  const f = w.fact_example;
  $('#wv-fact').innerHTML = `Workers also get yes/no questions such as <em>${esc(f.statement)}</em> These show only <strong>${f.shows.map(esc).join(', ')}</strong>.` +
    (f.touches_sensitive ? ' This one involves a sensitive column.' : '') + (w.skip_note ? ' ' + esc(w.skip_note) : '');
  drawChart(p); drawMetrics(p);
  $('#est-note').textContent = 'Estimated from 6 simulated runs on this table with simulated workers. Leakage is how much better than guessing an adversary who pools every question can find a sensitive value.';
}

function drawChart(p) {
  const key = advKey(), W = 560, H = 330, L = 64, R = 24, T = 18, B = 54;
  const short = {plain: 'Plain KATARA', hide: 'Hide sensitive', hide_skip: 'Hide + never ask', needed: 'Only what is needed'};
  const pts = p.presets.map((x) => ({id: x.id, label: short[x.id], x: x.metrics[key], y: x.metrics.recall}));
  pts.push({id: 'yours', label: 'Your settings', x: p.yours[key], y: p.yours.recall});
  const xmax = Math.max(0.2, Math.ceil((Math.max(0, ...pts.map((q) => q.x)) * 1.1) / 0.2) * 0.2);   // round axis limits so ticks read cleanly
  const ymin = Math.max(0, Math.floor((Math.min(...pts.map((q) => q.y)) - 0.05) * 5) / 5), ymax = 1.02;
  const sx = (v) => L + (v / xmax) * (W - L - R), sy = (v) => T + (1 - (v - ymin) / (ymax - ymin)) * (H - T - B);
  let g = '';
  for (let i = 0; i <= 4; i++) {
    const xv = (xmax * i) / 4, yv = ymin + ((1 - ymin) * i) / 4;
    g += `<line x1="${sx(xv)}" y1="${T}" x2="${sx(xv)}" y2="${H - B}" stroke="#d8dde6"/><text x="${sx(xv)}" y="${H - B + 18}" text-anchor="middle" font-size="12" fill="#566175">${pct(xv)}</text>`;
    g += `<line x1="${L}" y1="${sy(yv)}" x2="${W - R}" y2="${sy(yv)}" stroke="#d8dde6"/><text x="${L - 8}" y="${sy(yv) + 4}" text-anchor="end" font-size="12" fill="#566175">${pct(yv)}</text>`;
  }
  g += `<text x="${(L + W - R) / 2}" y="${H - 10}" text-anchor="middle" font-size="13" fill="#141c2b">What workers learn about sensitive values (lower is better)</text>`;
  g += `<text transform="translate(16 ${(T + H - B) / 2}) rotate(-90)" text-anchor="middle" font-size="13" fill="#141c2b">Errors caught (higher is better)</text>`;
  const placed = [], marks = [], labels = [];
  pts.slice().sort((p1, p2) => (p1.id === 'yours') - (p2.id === 'yours')).forEach((q) => {
    const cx = sx(q.x), cy = sy(q.y), left = cx > W * 0.62, you = q.id === 'yours';
    const w = q.label.length * 6.8, x0 = left ? cx - 14 - w : cx + 14;
    let ly = cy + 4;
    for (const d of [0, -16, 16, -32, 32, -48, 48]) {                 // nudge the label until it clears the others
      const box = {x0, x1: x0 + w, y0: cy + 4 + d - 11, y1: cy + 4 + d + 3};
      if (!placed.some((o) => box.x0 < o.x1 && box.x1 > o.x0 && box.y0 < o.y1 && box.y1 > o.y0)) { ly = cy + 4 + d; placed.push(box); break; }
    }
    const fill = you ? '#2a5bd7' : q.id === 'plain' ? '#b13a3a' : '#7c879a';
    marks.push(you ? `<rect x="${cx - 7}" y="${cy - 7}" width="14" height="14" transform="rotate(45 ${cx} ${cy})" fill="${fill}" stroke="#fff" stroke-width="2"><title>${q.label}</title></rect>`
                   : `<circle cx="${cx}" cy="${cy}" r="6.5" fill="${fill}" stroke="#fff" stroke-width="2"><title>${q.label}</title></circle>`);
    if (Math.abs(ly - (cy + 4)) > 6) labels.push(`<line x1="${cx + (left ? -8 : 8)}" y1="${cy}" x2="${left ? cx - 12 : cx + 12}" y2="${ly - 4}" stroke="#9aa3b2" stroke-width="1"/>`);
    labels.push(`<text x="${left ? cx - 14 : cx + 14}" y="${ly}" text-anchor="${left ? 'end' : 'start'}" font-size="12.5" ${you ? 'font-weight="700" fill="#2a5bd7"' : 'fill="#141c2b"'}>${esc(q.label)}</text>`);
  });
  g += marks.join('') + labels.join('');
  $('#chart').innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Errors caught against what workers learn, for four preset ways of running the job and your settings">${g}</svg>`;
}

function drawMetrics(p) {
  const base = p.presets[0].metrics, you = p.yours, key = advKey();
  const rows = [
    ['What workers learn', 'about sensitive values, versus guessing', key, pct, true],
    ['Sensitive cells shown', 'share of all of them that any worker saw', 'sens_seen', pct, true],
    ['Most one worker sees', 'sensitive cells', 'worst_worker_cells', (v) => v.toFixed(0), true],
    ['Errors caught', 'share of the real errors flagged', 'recall', pct, false],
    ['Questions asked', 'to workers, in total', 'questions', (v) => v.toFixed(0), null],
  ];
  const cls = (a, b, lower) => lower === null || Math.abs(a - b) < 0.005 ? '' : ((a < b) === lower ? 'better' : 'worse');
  $('#metrics').innerHTML = '<table class="metrics"><thead><tr><th></th><th class="num">Plain KATARA</th><th class="num">Your settings</th></tr></thead><tbody>' +
    rows.map(([n, h, k, f, lower]) => `<tr><td>${n}<span class="hint">${h}</span></td><td class="num">${f(base[k])}</td><td class="num ${cls(you[k], base[k], lower)}">${f(you[k])}</td></tr>`).join('') + '</tbody></table>';
}

// ---------------------------------------------------------------- the job
async function startJob() {
  try {
    const c = controls();
    await api('/api/job/start', {dataset: $('#dataset').value, sensitive: [...st.sens], controls: c, human_votes: +$('#hv').value});
    $('#jobsec').scrollIntoView({behavior: 'smooth'}); pollJob();
  } catch (e) { $('#job').innerHTML = '<p class="verdict-bad">Could not start: ' + esc(e.message) + '</p>'; }
}
async function jobAction(a) { await api('/api/job/' + a, {}); pollJob(); }

function renderJob(s) {
  if (s.state === 'idle') { $('#job').innerHTML = '<p class="muted">No job has been started.</p>'; return; }
  const cls = s.state === 'running' ? 'run' : s.state === 'done' ? 'done' : '';
  let h = `<p><span class="status ${cls}">${{running: 'Running', done: 'Finished', cancelled: 'Cancelled', error: 'Error'}[s.state]}</span>
    <span class="muted small"> ${s.pattern_q} pattern questions and ${s.fact_q} yes/no questions so far</span></p>`;
  if (s.error) h += `<p class="verdict-bad">${esc(s.error)}</p>`;
  if (s.state === 'running') {
    h += s.awaiting_human
      ? `<p class="note">Waiting for a person to answer (${s.answers_so_far} of ${s.human_votes_needed}). Open the worker page, or <button id="ff">fast-forward with simulated workers</button> <button id="cx">cancel</button></p>`
      : `<p class="muted small">${s.auto ? 'Fast-forwarding with simulated workers.' : 'Working…'} <button id="cx">cancel</button></p>`;
  }
  const top = Math.max(s.budget || 0, ...s.exposure.map((e) => e.sensitive_seen), 1);
  h += '<h3 style="margin-top:1rem">Sensitive cells each worker has seen' + (s.budget ? ` (limit ${s.budget})` : '') + '</h3><div class="expo">' +
    s.exposure.map((e) => `<span>Worker ${e.worker}</span><span class="track"><span class="fill" style="display:block;width:${(100 * e.sensitive_seen) / top}%"></span></span><span class="mono">${e.sensitive_seen}</span>`).join('') + '</div>';
  if (s.events.length) h += '<ul class="events">' + s.events.slice().reverse().map((e) => `<li>${esc(e)}</li>`).join('') + '</ul>';
  if (s.result) h += renderResult(s.result);
  $('#job').innerHTML = h;
  if ($('#ff')) $('#ff').onclick = () => jobAction('fastforward');
  if ($('#cx')) $('#cx').onclick = () => jobAction('cancel');
}

function renderResult(r) {
  const flagged = r.rows.filter((x) => x.label === 'erroneous'), real = r.rows.filter((x) => x.truly_wrong);
  const caught = flagged.filter((x) => x.truly_wrong).length, falseFlags = flagged.length - caught;
  const L = r.leakage;
  let h = `<h3 style="margin-top:1.4rem">Result</h3>
   <p>${flagged.length} of ${r.rows.length} rows flagged as wrong. ${caught} of the ${real.length} real errors were caught${falseFlags ? ` and ${falseFlags} correct rows were flagged by mistake` : ''}.
   Workers answered ${r.questions.human_answers} question${r.questions.human_answers === 1 ? '' : 's'} themselves; the rest were simulated.</p>
   <p>Across all workers, ${pct(L.sensitive_cells_seen)} of the sensitive cells were shown. An adversary who pooled every question could find a sensitive value ${pct(Math.max(0, L.inference_aware))} better than guessing; the most any single worker saw was ${L.worst_worker_cells} sensitive cells.</p>`;
  const verdict = {kb_validated: ['Matches the knowledge base', 'verdict-ok'], crowd_validated: ['Confirmed by workers', 'verdict-ok'], erroneous: ['Flagged as wrong', 'verdict-bad'], partially_verified: ['Partly unchecked', '']};
  h += '<div style="overflow:auto"><table class="rows"><thead><tr><th>#</th>' + r.columns.map((c, i) => `<th class="${r.sensitive.includes(i) ? 'sens' : ''}">${esc(c)}</th>`).join('') + '<th>Verdict</th><th>Suggested fix</th></tr></thead><tbody>' +
    r.rows.map((x) => `<tr class="${x.truly_wrong ? 'row-wrong' : ''}"><td>${x.i + 1}</td>` + x.values.map((v, i) => `<td class="${r.sensitive.includes(i) ? 'sens' : ''}">${esc(v)}</td>`).join('') +
      `<td class="${verdict[x.label][1]}">${verdict[x.label][0]}${x.truly_wrong ? ' (a real error)' : ''}</td><td>${x.fix ? Object.entries(x.fix).map(([k, v]) => `${esc(k)}: ${esc(v)}`).join(', ') : ''}</td></tr>`).join('') +
    '</tbody></table></div><p class="small muted">Red rows are the errors injected into this demo table, so you can see what the cleaning caught.</p>';
  return h;
}
let pollTimer = null;
async function pollJob() {
  clearTimeout(pollTimer);
  try { const s = await api('/api/job/status'); renderJob(s); pollTimer = setTimeout(pollJob, s.state === 'running' ? 800 : 3000); }
  catch (e) { pollTimer = setTimeout(pollJob, 3000); }
}

(async function init() {
  const ds = await api('/api/datasets');
  $('#dataset').innerHTML = ds.map((d) => `<option value="${d.name}">${esc(d.label)}</option>`).join('');
  $('#dataset').addEventListener('change', () => loadDataset($('#dataset').value));
  document.querySelectorAll('input[name=ctx], #skip, #budget, #pool').forEach((el) => el.addEventListener('change', schedule));
  document.querySelectorAll('input[name=adv]').forEach((el) => el.addEventListener('change', () => st.preview && (drawChart(st.preview), drawMetrics(st.preview))));
  $('#start').addEventListener('click', startJob);
  await loadDataset($('#dataset').value); pollJob();
})();
