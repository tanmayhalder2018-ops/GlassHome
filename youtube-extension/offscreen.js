/* ChordSathi YouTube Live – Offscreen Audio Analyzer
   Runs ChordSathi's overtone-suppressed FFT chroma + template matching engine
   on the captured tab audio stream and routes audio back to the speakers. */
'use strict';

const QUALITIES = [
  { id: '',     iv: [0, 4, 7],     w: [1, 0.9, 0.9],      cost: 0,     simple: '' },
  { id: 'm',    iv: [0, 3, 7],     w: [1, 0.9, 0.9],      cost: 0,     simple: 'm' },
  { id: '7',    iv: [0, 4, 7, 10], w: [1, 0.9, 0.9, 0.7], cost: 0.035, simple: '' },
  { id: 'm7',   iv: [0, 3, 7, 10], w: [1, 0.9, 0.9, 0.7], cost: 0.035, simple: 'm' },
  { id: 'maj7', iv: [0, 4, 7, 11], w: [1, 0.9, 0.9, 0.7], cost: 0.045, simple: '' },
  { id: 'sus4', iv: [0, 5, 7],     w: [1, 0.9, 0.9],      cost: 0.06,  simple: '' },
  { id: 'dim',  iv: [0, 3, 6],     w: [1, 0.9, 0.9],      cost: 0.07,  simple: 'm' }
];

function zNorm(v) {
  let m = 0; for (let i = 0; i < v.length; i++) m += v[i]; m /= v.length;
  let n = 0; for (let i = 0; i < v.length; i++) { v[i] -= m; n += v[i] * v[i]; }
  n = Math.sqrt(n) || 1;
  for (let i = 0; i < v.length; i++) v[i] /= n;
  return v;
}

function buildTemplates(qualIdx) {
  const states = [];
  for (const qi of qualIdx) {
    const q = QUALITIES[qi];
    for (let r = 0; r < 12; r++) {
      const v = new Float64Array(12);
      q.iv.forEach((iv, i) => { v[(r + iv) % 12] = q.w[i]; });
      zNorm(v);
      states.push({ root: r, q: qi, v, cost: q.cost });
    }
  }
  return states;
}

const _pk = { f: new Float64Array(1024), a: new Float64Array(1024) };
function spectrumToChroma(mag, binHz, chroma, bass, refHz = 440) {
  chroma.fill(0); bass.fill(0);
  const kMin = Math.max(2, Math.floor(38 / binHz));
  const kMax = Math.min(mag.length - 2, Math.ceil(4200 / binHz));
  let n = 0;
  for (let k = kMin; k <= kMax && n < 1024; k++) {
    const b = mag[k];
    if (b <= mag[k - 1] || b < mag[k + 1] || b <= 0) continue;
    const a = mag[k - 1], c = mag[k + 1], den = a - 2 * b + c;
    const p = den !== 0 ? 0.5 * (a - c) / den : 0;
    _pk.f[n] = (k + p) * binHz; _pk.a[n] = b; n++;
  }
  let maxA = 0; for (let i = 0; i < n; i++) if (_pk.a[i] > maxA) maxA = _pk.a[i];
  const floor = maxA * 0.004;
  for (let i = 0; i < n; i++) {
    const f = _pk.f[i]; if (f > 2100) continue;
    let amp = _pk.a[i]; if (amp < floor) continue;
    for (let h = 2; h <= 6; h++) {
      const target = f / h; if (target < 38) break;
      let lo = 0, hi = i - 1;
      while (lo < hi) { const m = (lo + hi + 1) >> 1; if (_pk.f[m] <= target) lo = m; else hi = m - 1; }
      for (let q = Math.max(0, lo - 1); q <= Math.min(i - 1, lo + 1); q++) {
        if (Math.abs(12 * Math.log2(_pk.f[q] / target)) < 0.35) { amp -= _pk.a[q] * 0.9 / h; break; }
      }
    }
    if (amp <= floor) continue;
    const midi = 69 + 12 * Math.log2(f / refHz);
    const nearest = Math.round(midi), dev = Math.abs(midi - nearest);
    const w = Math.sqrt(amp) * Math.max(0, 1 - dev * 1.6);
    const pc = ((nearest % 12) + 12) % 12;
    if (f >= 60) chroma[pc] += w * (f > 1100 ? 0.6 : 1);
    if (f <= 260) bass[pc] += w;
  }
}

const statesFull = buildTemplates([0, 1, 2, 3, 4, 5, 6]);
const statesSimple = buildTemplates([0, 1]);

let session = null;
let settings = { simple: false, sensitivity: 0.55 };

function stopSession(notifyEnded) {
  if (!session) return;
  clearInterval(session.timer);
  session.stream.getTracks().forEach((t) => t.stop());
  if (session.ctx && session.ctx.close) session.ctx.close().catch(() => {});
  session = null;
  if (notifyEnded) chrome.runtime.sendMessage({ type: 'OFFSCREEN_ENDED' }).catch(() => {});
}

function step() {
  const S = session;
  if (!S) return;
  if (S.ctx.state === 'suspended') S.ctx.resume().catch(() => {});

  S.an.getFloatTimeDomainData(S.td);
  let rms = 0;
  for (let i = 0; i < S.td.length; i++) rms += S.td[i] * S.td[i];
  rms = Math.sqrt(rms / S.td.length);

  S.an.getFloatFrequencyData(S.db);
  for (let i = 0; i < S.db.length; i++) S.mag[i] = isFinite(S.db[i]) ? Math.pow(10, S.db[i] / 20) : 0;

  const c = new Float64Array(12), b = new Float64Array(12);
  spectrumToChroma(S.mag, S.ctx.sampleRate / S.an.fftSize, c, b);

  const sens = settings.sensitivity;
  const alpha = 0.25 + sens * 0.30;
  const needN = Math.max(3, Math.round(8 - sens * 5));

  let m = 0; for (let i = 0; i < 12; i++) m = Math.max(m, c[i]);
  if (m > 0) for (let i = 0; i < 12; i++) S.avg[i] = (1 - alpha) * S.avg[i] + alpha * (c[i] / m);
  let am = 0; for (let i = 0; i < 12; i++) am = Math.max(am, S.avg[i]);
  const chromaNorm = Array.from(S.avg, (v) => (am ? v / am : 0));

  let changedChord = null;
  if (rms < 0.004) {
    S.candN = 0;
  } else {
    const states = settings.simple ? statesSimple : statesFull;
    const z = zNorm(Float64Array.from(S.avg));
    let bm = 0; for (let i = 0; i < 12; i++) bm = Math.max(bm, b[i]);
    let best = null, bs = -9;
    for (const st of states) {
      let d = 0;
      for (let i = 0; i < 12; i++) d += z[i] * st.v[i];
      d += 0.1 * (bm ? b[st.root] / bm : 0) - st.cost;
      if (d > bs) { bs = d; best = st; }
    }
    if (best && bs >= 0.45) {
      const id = best.root + ':' + best.q;
      if (id === S.cand) S.candN++;
      else {
        S.cand = id;
        S.candN = 1;
        S.candElapsed = (performance.now() - S.t0) / 1000;
      }
      if (S.candN >= needN && id !== S.shown) {
        S.shown = id;
        changedChord = { root: best.root, q: best.q, elapsed: Math.max(0, S.candElapsed - 0.24) };
      }
    }
  }

  chrome.runtime.sendMessage({
    type: 'CHORD_FRAME',
    tabId: S.tabId,
    rms,
    chroma: chromaNorm,
    chord: changedChord
  }).catch(() => {});
}

async function startSession(msg) {
  stopSession(false);
  settings.simple = !!msg.simple;
  settings.sensitivity = typeof msg.sensitivity === 'number' ? msg.sensitivity : 0.55;

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      mandatory: {
        chromeMediaSource: 'tab',
        chromeMediaSourceId: msg.streamId
      }
    },
    video: false
  });
  const track = stream.getAudioTracks()[0];
  if (!track) {
    stream.getTracks().forEach((t) => t.stop());
    throw new Error('No audio track found in this tab.');
  }

  const ctx = new AudioContext();
  if (ctx.state === 'suspended') await ctx.resume();
  const src = ctx.createMediaStreamSource(stream);
  const an = ctx.createAnalyser();
  an.fftSize = 16384;
  an.smoothingTimeConstant = 0.3;

  // Analyze AND play back to speakers so the captured YouTube tab stays audible
  src.connect(an);
  src.connect(ctx.destination);

  track.addEventListener('ended', () => stopSession(true));

  session = {
    tabId: msg.tabId,
    stream,
    ctx,
    an,
    db: new Float32Array(an.frequencyBinCount),
    mag: new Float64Array(an.frequencyBinCount),
    td: new Float32Array(an.fftSize),
    avg: new Float64Array(12),
    cand: null,
    candN: 0,
    shown: null,
    t0: performance.now(),
    candElapsed: 0,
    timer: setInterval(step, 120)
  };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || !msg.type) return;
  if (msg.type === 'OFFSCREEN_START') {
    startSession(msg)
      .then(() => sendResponse({ ok: true }))
      .catch((e) => sendResponse({ ok: false, error: e?.message || String(e) }));
    return true;
  }
  if (msg.type === 'OFFSCREEN_STOP') {
    stopSession(false);
    sendResponse({ ok: true });
    return true;
  }
  if (msg.type === 'OFFSCREEN_SETTINGS') {
    if (typeof msg.simple === 'boolean') settings.simple = msg.simple;
    if (typeof msg.sensitivity === 'number') settings.sensitivity = msg.sensitivity;
    if (session) session.shown = null;
    sendResponse({ ok: true });
    return true;
  }
});
