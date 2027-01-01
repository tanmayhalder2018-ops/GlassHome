/* ChordSathi YouTube Live – Side Panel Controller */
'use strict';

const SHARP = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
const QUALITIES = [
  { id: '',     iv: [0, 4, 7],     simple: '' },
  { id: 'm',    iv: [0, 3, 7],     simple: 'm' },
  { id: '7',    iv: [0, 4, 7, 10], simple: '' },
  { id: 'm7',   iv: [0, 3, 7, 10], simple: 'm' },
  { id: 'maj7', iv: [0, 4, 7, 11], simple: '' },
  { id: 'sus4', iv: [0, 5, 7],     simple: '' },
  { id: 'dim',  iv: [0, 3, 6],     simple: 'm' }
];
const OPEN = {
  'C': [-1, 3, 2, 0, 1, 0], 'C7': [-1, 3, 2, 3, 1, 0], 'Cmaj7': [-1, 3, 2, 0, 0, 0], 'Csus4': [-1, 3, 3, 0, 1, 1],
  'D': [-1, -1, 0, 2, 3, 2], 'Dm': [-1, -1, 0, 2, 3, 1], 'D7': [-1, -1, 0, 2, 1, 2], 'Dm7': [-1, -1, 0, 2, 1, 1],
  'Dmaj7': [-1, -1, 0, 2, 2, 2], 'Dsus4': [-1, -1, 0, 2, 3, 3],
  'G': [3, 2, 0, 0, 0, 3], 'G7': [3, 2, 0, 0, 0, 1], 'Gmaj7': [3, 2, 0, 0, 0, 2], 'Gsus4': [3, 3, 0, 0, 1, 3],
  'Fmaj7': [-1, -1, 3, 2, 1, 0], 'B7': [-1, 2, 1, 2, 0, 2]
};
const E_SHAPE = { '': [0, 2, 2, 1, 0, 0], 'm': [0, 2, 2, 0, 0, 0], '7': [0, 2, 0, 1, 0, 0], 'm7': [0, 2, 0, 0, 0, 0], 'maj7': [0, 2, 1, 1, 0, 0], 'sus4': [0, 2, 2, 2, 0, 0] };
const A_SHAPE = { '': [-1, 0, 2, 2, 2, 0], 'm': [-1, 0, 2, 2, 1, 0], '7': [-1, 0, 2, 0, 2, 0], 'm7': [-1, 0, 2, 0, 1, 0], 'maj7': [-1, 0, 2, 1, 2, 0], 'sus4': [-1, 0, 2, 2, 3, 0], 'dim': [-1, 0, 1, 2, 1, -1] };
const OPEN_PC = [4, 9, 2, 7, 11, 4];

const $ = (id) => document.getElementById(id);
const noteName = (pc) => SHARP[((pc % 12) + 12) % 12];
const fmt = (t) => { t = Math.max(0, t | 0); return Math.floor(t / 60) + ':' + String(t % 60).padStart(2, '0'); };

function guitarShape(root, qid) {
  const name = SHARP[root] + qid;
  if (OPEN[name]) return { frets: OPEN[name], barre: 0 };
  const opts = [];
  if (E_SHAPE[qid]) opts.push({ fr: (root - 4 + 12) % 12, t: E_SHAPE[qid] });
  if (A_SHAPE[qid]) opts.push({ fr: (root - 9 + 12) % 12, t: A_SHAPE[qid] });
  opts.sort((a, b) => a.fr - b.fr);
  const o = opts[0];
  return { frets: o.t.map((x) => (x < 0 ? -1 : x + o.fr)), barre: o.fr };
}

function diagramSVG(root, qid) {
  const { frets, barre } = guitarShape(root, qid);
  const pos = frets.filter((f) => f > 0);
  const maxF = Math.max(0, ...pos);
  const base = maxF <= 4 ? 1 : Math.min(...pos);
  const W = 122, H = 136, x0 = 22, y0 = 24, sw = 15.5, fh = 20;
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Guitar diagram">`;
  s += '<g stroke-width="1.2">';
  for (let i = 0; i < 6; i++) s += `<line class="gd-line" x1="${x0 + i * sw}" y1="${y0}" x2="${x0 + i * sw}" y2="${y0 + 5 * fh}"/>`;
  for (let j = 0; j <= 5; j++) s += `<line class="${j === 0 && base === 1 ? 'gd-nut' : 'gd-line'}" x1="${x0}" y1="${y0 + j * fh}" x2="${x0 + 5 * sw}" y2="${y0 + j * fh}" ${j === 0 && base === 1 ? 'stroke-width="3.5"' : ''}/>`;
  s += '</g>';
  if (base > 1) s += `<text class="gd-txt" x="${x0 - 7}" y="${y0 + fh * 0.65}" font-size="10" text-anchor="end">${base}fr</text>`;
  if (barre > 0) {
    const first = frets.findIndex((f) => f >= 0), row = barre - base;
    s += `<rect class="gd-barre" x="${x0 + first * sw - 5}" y="${y0 + row * fh + fh / 2 - 5}" width="${(5 - first) * sw + 10}" height="10" rx="5"/>`;
  }
  frets.forEach((f, i) => {
    const x = x0 + i * sw, isRoot = f >= 0 && (OPEN_PC[i] + f) % 12 === root;
    if (f < 0) s += `<text class="gd-txt" x="${x}" y="${y0 - 8}" font-size="11" text-anchor="middle">×</text>`;
    else if (f === 0) s += `<circle class="${isRoot ? 'gd-root' : 'gd-open'}" cx="${x}" cy="${y0 - 11}" r="4" stroke-width="1.5"/>`;
    else if (!(barre > 0 && f === barre) || isRoot) {
      const row = f - base;
      s += `<circle class="${isRoot ? 'gd-root' : 'gd-dot'}" cx="${x}" cy="${y0 + row * fh + fh / 2}" r="6.2"/>`;
    }
  });
  return s + '</svg>';
}

function pianoSVG(root, ivs) {
  const notes = new Set(ivs.map((iv) => root + iv));
  const WW = 18, WH = 68, BW = 11, BH = 42, octs = 2, W = WW * 7 * octs + 2;
  const WHITE = [0, 2, 4, 5, 7, 9, 11], BLACK = { 1: 1, 3: 2, 6: 4, 8: 5, 10: 6 };
  let s = `<svg width="${W}" height="${WH + 2}" viewBox="0 0 ${W} ${WH + 2}" role="img" aria-label="Piano diagram">`;
  for (let o = 0; o < octs; o++) WHITE.forEach((pc, i) => {
    const n = o * 12 + pc, x = 1 + (o * 7 + i) * WW, on = notes.has(n), isRoot = n === root;
    s += `<rect class="${isRoot ? 'pk-root' : on ? 'pk-on' : 'pk-w'}" x="${x}" y="1" width="${WW - 1}" height="${WH}" rx="3"/>`;
    if (on) s += `<text class="pk-lbl" x="${x + WW / 2 - 0.5}" y="${WH - 6}" text-anchor="middle">${noteName(n)}</text>`;
  });
  for (let o = 0; o < octs; o++) for (const pc in BLACK) {
    const n = o * 12 + (+pc), x = 1 + (o * 7 + BLACK[pc]) * WW - BW / 2 - 0.5, on = notes.has(n), isRoot = n === root;
    s += `<rect class="${isRoot ? 'pk-root' : on ? 'pk-on' : 'pk-b'}" x="${x}" y="1" width="${BW}" height="${BH}" rx="2.5"/>`;
  }
  return s + '</svg>';
}

let capture = { active: false, tabId: null, tabTitle: '', tabUrl: '' };
let instrument = 'guitar';
let transpose = 0;
let capo = 0;
let lastChord = null;
let log = [];

const bars = $('chromaBars');
SHARP.forEach((n) => {
  bars.insertAdjacentHTML('beforeend', '<div></div>');
  $('chromaLabels').insertAdjacentHTML('beforeend', `<span>${n}</span>`);
});
for (let i = 0; i <= 7; i++) $('capoSel').insertAdjacentHTML('beforeend', `<option value="${i}">${i ? 'Fret ' + i : 'No capo'}</option>`);

function labelOf(ch) {
  const simple = $('simpleChk').checked;
  const q = QUALITIES[ch.q];
  return noteName(ch.root + transpose - capo) + (simple ? q.simple : q.id);
}
function notesOf(ch) {
  const r = ch.root + transpose - capo;
  return QUALITIES[ch.q].iv.map((iv) => noteName(r + iv)).join(' · ');
}
function diagramOf(ch) {
  const simple = $('simpleChk').checked;
  const q = QUALITIES[ch.q];
  const qi = simple ? QUALITIES.findIndex((x) => x.id === q.simple) : ch.q;
  const pc = ((ch.root + transpose - capo) % 12 + 12) % 12;
  let h = '';
  if (instrument !== 'piano') h += diagramSVG(pc, QUALITIES[qi].id);
  if (instrument !== 'guitar') h += pianoSVG(pc, QUALITIES[qi].iv);
  return h;
}

function renderStage() {
  $('trVal').textContent = (transpose > 0 ? '+' : '') + transpose;
  if (lastChord) {
    $('nowChord').textContent = labelOf(lastChord);
    $('nowNotes').textContent = notesOf(lastChord);
    $('diagram').innerHTML = diagramOf(lastChord);
  }
  $('hist').innerHTML = log.map((e, i) => `<button type="button" class="chip" data-i="${i}"><span class="c">${labelOf(e)}</span><span class="t">${fmt(Math.round(e.t))}</span></button>`).join('');
}

function paintState(state) {
  capture = state || { active: false, tabId: null, tabTitle: '', tabUrl: '' };
  $('statusPill').textContent = capture.active ? 'Live' : 'Idle';
  $('statusPill').classList.toggle('on', capture.active);
  $('toggleBtn').textContent = capture.active ? 'Stop listening' : 'Listen to this tab';
  $('toggleBtn').classList.toggle('stop', capture.active);
  $('toggleBtn').classList.toggle('primary', !capture.active);
  $('tabName').textContent = capture.active && capture.tabTitle ? capture.tabTitle : 'YouTube Live Side Panel';
  if (!capture.active) $('levelBar').style.width = '0';
}

function showErr(msg) {
  const el = $('errBox');
  if (!msg) { el.classList.add('hidden'); el.textContent = ''; return; }
  el.textContent = msg;
  el.classList.remove('hidden');
}

async function getVideoTime(tabId) {
  try {
    const [res] = await chrome.scripting.executeScript({
      target: { tabId },
      func: () => {
        const v = document.querySelector('video');
        return v ? { time: v.currentTime || 0, title: document.title, url: location.href } : null;
      }
    });
    return res?.result || null;
  } catch (_) {
    return null;
  }
}

async function seekVideo(tabId, seconds) {
  try {
    await chrome.scripting.executeScript({
      target: { tabId },
      args: [seconds],
      func: (t) => {
        const v = document.querySelector('video');
        if (v) { v.currentTime = Math.max(0, t); v.play?.().catch(() => {}); }
      }
    });
  } catch (_) {}
}

$('toggleBtn').onclick = async () => {
  showErr('');
  if (capture.active) {
    const r = await chrome.runtime.sendMessage({ type: 'STOP_CAPTURE' });
    paintState(r?.state);
    return;
  }
  const r = await chrome.runtime.sendMessage({
    type: 'START_CAPTURE',
    simple: $('simpleChk').checked,
    sensitivity: $('sensRange').value / 100
  });
  if (!r || !r.ok) {
    showErr(r?.error || 'Could not start listening.');
    return;
  }
  paintState(r.state);
  $('nowNotes').textContent = 'Listening to tab audio…';
};

$('instSeg').onclick = (e) => {
  const b = e.target.closest('button'); if (!b) return;
  instrument = b.dataset.inst;
  document.querySelectorAll('#instSeg button').forEach((x) => x.classList.toggle('on', x === b));
  renderStage();
};
$('trUp').onclick = () => { transpose = Math.min(11, transpose + 1); renderStage(); };
$('trDown').onclick = () => { transpose = Math.max(-11, transpose - 1); renderStage(); };
$('capoSel').onchange = () => { capo = +$('capoSel').value; renderStage(); };
$('simpleChk').onchange = () => {
  chrome.runtime.sendMessage({ type: 'UPDATE_SETTINGS', simple: $('simpleChk').checked }).catch(() => {});
  renderStage();
};
$('sensRange').onchange = () => {
  chrome.runtime.sendMessage({ type: 'UPDATE_SETTINGS', sensitivity: $('sensRange').value / 100 }).catch(() => {});
};
$('clearBtn').onclick = () => { log = []; renderStage(); };

$('hist').onclick = (e) => {
  const chip = e.target.closest('.chip'); if (!chip) return;
  const entry = log[+chip.dataset.i]; if (!entry) return;
  lastChord = { root: entry.root, q: entry.q };
  renderStage();
  if (entry.tabId && entry.isVideoTime) seekVideo(entry.tabId, entry.t);
};

function sheetText() {
  let txt = (capture.tabTitle || 'ChordSathi YouTube Live') + (capture.tabUrl ? '\n' + capture.tabUrl : '') + '\n\n';
  log.forEach((e) => { txt += `${fmt(Math.round(e.t)).padStart(6)}  ${labelOf(e)}\n`; });
  txt += '\nProgression: ' + log.map(labelOf).join(' → ') + '\n\nMade with ChordSathi\n';
  return txt;
}

$('copyBtn').onclick = () => {
  if (!log.length) return;
  navigator.clipboard.writeText(sheetText()).then(() => {
    $('copyBtn').textContent = 'Copied';
    setTimeout(() => { $('copyBtn').textContent = 'Copy'; }, 1400);
  }).catch(() => {});
};
$('exportBtn').onclick = () => {
  if (!log.length) return;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([sheetText()], { type: 'text/plain' }));
  a.download = 'chordsathi-youtube - chords.txt';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
};

chrome.runtime.onMessage.addListener((msg) => {
  if (!msg || !msg.type) return;
  if (msg.type === 'CAPTURE_STATE') {
    paintState(msg.state);
    return;
  }
  if (msg.type === 'CHORD_FRAME') {
    $('levelBar').style.width = Math.min(100, (msg.rms || 0) * 400) + '%';
    if (Array.isArray(msg.chroma)) {
      [...bars.children].forEach((d, i) => { d.style.height = (msg.chroma[i] * 100) + '%'; });
    }
    if (msg.chord) {
      const ch = { root: msg.chord.root, q: msg.chord.q };
      lastChord = ch;
      renderStage();
      (async () => {
        const vt = msg.tabId ? await getVideoTime(msg.tabId) : null;
        if (vt?.title && capture.active) { capture.tabTitle = vt.title; capture.tabUrl = vt.url || capture.tabUrl; $('tabName').textContent = vt.title; }
        const t = vt ? Math.max(0, vt.time - 0.24) : msg.chord.elapsed;
        const last = log[log.length - 1];
        if (last && Math.abs(t - last.t) < 1.0) {
          last.root = ch.root; last.q = ch.q;
          if (log.length > 1 && log[log.length - 2].root === ch.root && log[log.length - 2].q === ch.q) log.pop();
        } else {
          log.push({ t, root: ch.root, q: ch.q, tabId: msg.tabId, isVideoTime: !!vt });
        }
        renderStage();
        $('hist').scrollTop = $('hist').scrollHeight;
      })();
    }
  }
});

chrome.runtime.sendMessage({ type: 'GET_STATE' }).then((r) => {
  if (r?.state) paintState(r.state);
}).catch(() => {});
