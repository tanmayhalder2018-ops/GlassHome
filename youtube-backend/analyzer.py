"""ChordSathi chord, key, and tempo analyzer (NumPy implementation).

Mirrors ChordSathi's browser accuracy engine:
- Tuning reference estimation (circular mean of peak deviations)
- Peak-picked chroma + bass chroma with overtone suppression (harmonics 2-6)
- Krumhansl-Schmuckler key detection + diatonic key prior
- Viterbi chord decoding with configurable change sensitivity
- Spectral-flux onset envelope + autocorrelation BPM estimation
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

SR = 22050
NFFT = 8192
HOP = 2048

SHARP = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
FLAT = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']

QUALITIES = [
    {'id': '',     'iv': (0, 4, 7),     'w': (1.0, 0.9, 0.9),      'cost': 0.0,   'simple': ''},
    {'id': 'm',    'iv': (0, 3, 7),     'w': (1.0, 0.9, 0.9),      'cost': 0.0,   'simple': 'm'},
    {'id': '7',    'iv': (0, 4, 7, 10), 'w': (1.0, 0.9, 0.9, 0.7), 'cost': 0.035, 'simple': ''},
    {'id': 'm7',   'iv': (0, 3, 7, 10), 'w': (1.0, 0.9, 0.9, 0.7), 'cost': 0.035, 'simple': 'm'},
    {'id': 'maj7', 'iv': (0, 4, 7, 11), 'w': (1.0, 0.9, 0.9, 0.7), 'cost': 0.045, 'simple': ''},
    {'id': 'sus4', 'iv': (0, 5, 7),     'w': (1.0, 0.9, 0.9),      'cost': 0.06,  'simple': ''},
    {'id': 'dim',  'iv': (0, 3, 6),     'w': (1.0, 0.9, 0.9),      'cost': 0.07,  'simple': 'm'},
]

KMAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88], dtype=np.float64)
KMIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17], dtype=np.float64)


def _z_norm(v: np.ndarray) -> np.ndarray:
    v = v - np.mean(v)
    norm = float(np.linalg.norm(v))
    return v / (norm if norm > 0 else 1.0)


def _build_templates(qual_indices: list[int]) -> list[dict[str, Any]]:
    states = []
    for qi in qual_indices:
        q = QUALITIES[qi]
        for root in range(12):
            vec = np.zeros(12, dtype=np.float64)
            for iv, w in zip(q['iv'], q['w']):
                vec[(root + iv) % 12] = w
            states.append({'root': root, 'q': qi, 'v': _z_norm(vec), 'cost': q['cost']})
    return states


def _prefers_flats(root_pc: int, minor: bool) -> bool:
    maj_root = (root_pc + 3) % 12 if minor else root_pc
    return maj_root in {5, 10, 3, 8, 1, 6}


def _peak_deviation(mag: np.ndarray, bin_hz: float) -> tuple[float, float]:
    k_min = max(2, int(math.floor(80.0 / bin_hz)))
    k_max = min(len(mag) - 2, int(math.ceil(2000.0 / bin_hz)))
    c_acc = 0.0
    s_acc = 0.0
    for k in range(k_min, k_max + 1):
        b = mag[k]
        if b <= mag[k - 1] or b < mag[k + 1] or b <= 0.0:
            continue
        a, c = mag[k - 1], mag[k + 1]
        den = a - 2.0 * b + c
        p = 0.5 * (a - c) / den if den != 0.0 else 0.0
        midi = 69.0 + 12.0 * math.log2((k + p) * bin_hz / 440.0)
        dev = midi - round(midi)
        w = math.sqrt(b)
        c_acc += w * math.cos(2.0 * math.pi * dev)
        s_acc += w * math.sin(2.0 * math.pi * dev)
    return c_acc, s_acc


def _spectrum_to_chroma(mag: np.ndarray, bin_hz: float, ref_hz: float) -> tuple[np.ndarray, np.ndarray]:
    chroma = np.zeros(12, dtype=np.float64)
    bass = np.zeros(12, dtype=np.float64)
    k_min = max(2, int(math.floor(38.0 / bin_hz)))
    k_max = min(len(mag) - 2, int(math.ceil(4200.0 / bin_hz)))

    freqs: list[float] = []
    amps: list[float] = []
    for k in range(k_min, k_max + 1):
        b = mag[k]
        if b <= mag[k - 1] or b < mag[k + 1] or b <= 0.0:
            continue
        a, c = mag[k - 1], mag[k + 1]
        den = a - 2.0 * b + c
        p = 0.5 * (a - c) / den if den != 0.0 else 0.0
        freqs.append((k + p) * bin_hz)
        amps.append(float(b))
        if len(freqs) >= 1024:
            break

    if not amps:
        return chroma, bass
    floor = max(amps) * 0.004
    for i, f in enumerate(freqs):
        if f > 2100.0:
            continue
        amp = amps[i]
        if amp < floor:
            continue
        for h in range(2, 7):
            target = f / h
            if target < 38.0:
                break
            lo, hi = 0, i - 1
            if hi < 0:
                break
            while lo < hi:
                mid = (lo + hi + 1) >> 1
                if freqs[mid] <= target:
                    lo = mid
                else:
                    hi = mid - 1
            for q in range(max(0, lo - 1), min(i - 1, lo + 1) + 1):
                if abs(12.0 * math.log2(freqs[q] / target)) < 0.35:
                    amp -= amps[q] * 0.9 / h
                    break
        if amp <= floor:
            continue
        midi = 69.0 + 12.0 * math.log2(f / ref_hz)
        nearest = round(midi)
        dev = abs(midi - nearest)
        w = math.sqrt(amp) * max(0.0, 1.0 - dev * 1.6)
        pc = int(nearest) % 12
        if f >= 60.0:
            chroma[pc] += w * (0.6 if f > 1100.0 else 1.0)
        if f <= 260.0:
            bass[pc] += w
    return chroma, bass


def _estimate_key(chroma: np.ndarray, silent: np.ndarray) -> dict[str, Any]:
    tot = np.zeros(12, dtype=np.float64)
    for t in range(len(chroma)):
        if silent[t]:
            continue
        m = float(np.max(chroma[t]))
        if m > 0:
            tot += chroma[t] / m
    tot = _z_norm(tot)
    best: dict[str, Any] = {'r': 0, 'minor': False, 'score': -9.0}
    for prof, minor in ((KMAJ, False), (KMIN, True)):
        p = _z_norm(prof)
        for r in range(12):
            score = float(np.dot(np.roll(tot, -r), p))
            if score > best['score']:
                best = {'r': r, 'minor': minor, 'score': score}
    return best


def _key_bonus(states: list[dict[str, Any]], key: dict[str, Any]) -> np.ndarray:
    major = (key['r'] + 3) % 12 if key['minor'] else key['r']
    ok: set[tuple[int, str]] = set()
    for deg, qid in (
        (0, ''), (2, 'm'), (4, 'm'), (5, ''), (7, ''), (9, 'm'), (11, 'dim'),
        (0, 'maj7'), (5, 'maj7'), (2, 'm7'), (4, 'm7'), (9, 'm7'),
        (7, '7'), (7, 'sus4'), (0, 'sus4'), (2, 'sus4'), (9, 'sus4'),
    ):
        ok.add(((major + deg) % 12, qid))
    if key['minor']:
        ok.add(((major + 4) % 12, ''))
        ok.add(((major + 4) % 12, '7'))
    return np.array([0.035 if (st['root'], QUALITIES[st['q']]['id']) in ok else 0.0 for st in states], dtype=np.float64)


def _estimate_bpm(data: np.ndarray, sr: int = SR) -> float | None:
    n2, h2 = 1024, 512
    if len(data) < n2 * 8:
        return None
    win = np.hanning(n2)
    n_on = max(1, (len(data) - n2) // h2 + 1)
    on_raw = np.zeros(n_on, dtype=np.float64)
    prev_s = np.zeros(n2 // 2 + 1, dtype=np.float64)
    for f in range(n_on):
        frame = data[f * h2:f * h2 + n2] * win
        cur_s = np.log1p(100.0 * np.abs(np.fft.rfft(frame)))
        diff = cur_s[1:] - prev_s[1:]
        if f > 0:
            on_raw[f] = float(np.sum(diff[diff > 0]))
        prev_s = cur_s
    # Local mean subtraction
    w = 8
    pre = np.concatenate(([0.0], np.cumsum(on_raw)))
    idx = np.arange(n_on)
    a = np.maximum(0, idx - w)
    b = np.minimum(n_on, idx + w + 1)
    onset = np.maximum(0.0, on_raw - (pre[b] - pre[a]) / (b - a))
    sd = float(np.sqrt(np.mean(onset * onset))) or 1.0
    onset /= sd

    fps = sr / h2
    min_lag = fps * 60.0 / 200.0
    max_lag = fps * 60.0 / 50.0
    if len(onset) < max_lag * 3:
        return None
    kernel = np.array([0.054, 0.244, 0.403, 0.244, 0.054], dtype=np.float64)
    sm = np.convolve(onset, kernel, mode='same')
    top = min(len(sm) - 1, int(math.ceil(4 * max_lag)) + 2)
    r = np.correlate(sm, sm, mode='full')[len(sm) - 1:len(sm) + top]
    denom = np.arange(len(sm), len(sm) - len(r), -1, dtype=np.float64)
    r = r / np.maximum(denom, 1.0)

    def at(x: float) -> float:
        i = int(math.floor(x))
        frac = x - i
        if i + 1 >= len(r):
            return 0.0
        return float(r[i] * (1.0 - frac) + r[i + 1] * frac)

    best_lag, best_val = min_lag, -1e9
    lag = min_lag
    while lag <= max_lag:
        bpm = 60.0 * fps / lag
        prior = math.exp(-0.5 * (math.log2(bpm / 110.0)) ** 2)
        val = prior * (at(lag) + 0.5 * at(2 * lag) + 0.33 * at(3 * lag) + 0.25 * at(4 * lag))
        if val > best_val:
            best_val = val
            best_lag = lag
        lag += 0.5
    return round(60.0 * fps / best_lag, 1)


def analyze_audio(samples: np.ndarray, sr: int = SR, simple: bool = False, sensitivity: float = 0.5) -> dict[str, Any]:
    """Analyze a mono float32/float64 waveform and return key, BPM, and chord segments."""
    data = np.asarray(samples, dtype=np.float64)
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    duration = float(len(data)) / sr
    if len(data) < NFFT:
        padded = np.zeros(NFFT, dtype=np.float64)
        padded[:len(data)] = data
        data = padded

    win = np.hanning(NFFT)
    n_frames = max(1, (len(data) - NFFT) // HOP + 1)
    bin_hz = sr / NFFT

    # Pass 1: tuning reference
    c_acc = s_acc = 0.0
    for f in range(0, n_frames, 6):
        mag = np.abs(np.fft.rfft(data[f * HOP:f * HOP + NFFT] * win))
        dc, ds = _peak_deviation(mag, bin_hz)
        c_acc += dc
        s_acc += ds
    tuning_semis = math.atan2(s_acc, c_acc) / (2.0 * math.pi)
    ref_hz = 440.0 * (2.0 ** (tuning_semis / 12.0))

    # Pass 2: chroma + bass chroma + energy
    chroma = np.zeros((n_frames, 12), dtype=np.float64)
    bass = np.zeros((n_frames, 12), dtype=np.float64)
    energy = np.zeros(n_frames, dtype=np.float64)
    for f in range(n_frames):
        frame = data[f * HOP:f * HOP + NFFT]
        energy[f] = float(np.mean(frame * frame))
        mag = np.abs(np.fft.rfft(frame * win))
        c12, b12 = _spectrum_to_chroma(mag, bin_hz, ref_hz)
        chroma[f] = c12
        bass[f] = b12

    # Smooth over ±2 frames
    sm = np.zeros_like(chroma)
    sb = np.zeros_like(bass)
    for d in range(-2, 3):
        src_start = max(0, -d)
        src_end = n_frames - max(0, d)
        dst_start = max(0, d)
        dst_end = n_frames - max(0, -d)
        sm[dst_start:dst_end] += chroma[src_start:src_end]
        sb[dst_start:dst_end] += bass[src_start:src_end]

    max_e = float(np.max(energy)) if n_frames else 0.0
    silent = energy < (max_e * 2e-4)

    key = _estimate_key(sm, silent)
    flats = _prefers_flats(key['r'], key['minor'])
    names = FLAT if flats else SHARP

    # Viterbi chord decoding
    qual_idx = [0, 1] if simple else [0, 1, 2, 3, 4, 5, 6]
    states = _build_templates(qual_idx)
    kb = _key_bonus(states, key)
    tmpl = np.array([st['v'] for st in states], dtype=np.float64)
    costs = np.array([st['cost'] for st in states], dtype=np.float64)
    roots = np.array([st['root'] for st in states], dtype=np.int32)

    n_states = len(states)
    total_states = n_states + 1  # last state = N.C. (silence)
    sens = max(0.0, min(1.0, float(sensitivity)))
    penalty = 0.4 + (1.0 - sens) * 2.6

    back = np.zeros((n_frames, total_states), dtype=np.int16)
    prev = np.zeros(total_states, dtype=np.float64)
    for t in range(n_frames):
        cz = _z_norm(sm[t])
        bmax = float(np.max(sb[t]))
        bb = (sb[t, roots] / bmax) if bmax > 0 else np.zeros(n_states, dtype=np.float64)
        scores = np.empty(total_states, dtype=np.float64)
        scores[:n_states] = tmpl @ cz + 0.12 * bb - costs + kb
        scores[n_states] = 1.5 if silent[t] else -0.4

        if t == 0:
            prev = scores
            back[0] = np.arange(total_states, dtype=np.int16)
            continue

        pa = int(np.argmax(prev))
        sw = prev[pa] - penalty
        switch_mask = sw > prev
        prev = np.where(switch_mask, sw, prev) + scores
        back[t] = np.where(switch_mask, pa, np.arange(total_states, dtype=np.int16))

    path = np.zeros(n_frames, dtype=np.int16)
    best = int(np.argmax(prev))
    for t in range(n_frames - 1, -1, -1):
        path[t] = best
        best = int(back[t, best])

    hop_sec = HOP / sr
    frame_sec = NFFT / sr
    offset = frame_sec / 2.0 - hop_sec / 2.0

    raw_segs: list[dict[str, Any]] = []
    for t in range(n_frames):
        s = int(path[t])
        start = max(0.0, t * hop_sec + offset)
        if raw_segs and raw_segs[-1]['s'] == s:
            continue
        if raw_segs:
            raw_segs[-1]['end'] = start
        raw_segs.append({'s': s, 'start': start, 'end': 0.0})
    if raw_segs:
        raw_segs[-1]['end'] = max(duration, n_frames * hop_sec + frame_sec)
        raw_segs[0]['start'] = 0.0

    merged: list[dict[str, Any]] = []
    for seg in raw_segs:
        if merged and (seg['end'] - seg['start']) < 0.35:
            merged[-1]['end'] = seg['end']
            continue
        if merged and merged[-1]['s'] == seg['s']:
            merged[-1]['end'] = seg['end']
            continue
        merged.append(seg)

    segments: list[dict[str, Any]] = []
    for seg in merged:
        s = seg['s']
        if s == n_states:
            segments.append({
                'start': round(seg['start'], 2),
                'end': round(seg['end'], 2),
                'root': -1,
                'q': -1,
                'label': 'N.C.',
            })
        else:
            st = states[s]
            q_info = QUALITIES[st['q']]
            label = names[st['root']] + (q_info['simple'] if simple else q_info['id'])
            segments.append({
                'start': round(seg['start'], 2),
                'end': round(seg['end'], 2),
                'root': st['root'],
                'q': st['q'],
                'label': label,
            })

    bpm = _estimate_bpm(data, sr)
    return {
        'duration': round(duration, 2),
        'refHz': round(ref_hz, 2),
        'key': {
            'root': key['r'],
            'minor': key['minor'],
            'label': names[key['r']] + (' minor' if key['minor'] else ' major'),
        },
        'bpm': bpm,
        'segments': segments,
    }
