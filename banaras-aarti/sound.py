"""Synthesised aarti ambience (no samples): tanpura, temple bells, hand bell, conch, damaru, crowd and river."""
import sys
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile

SR, T = 48000, 20.0
n = int(SR * T)
rng = np.random.default_rng(4)
t = np.arange(n) / SR
mix = np.zeros((n, 2))
send = np.zeros((n, 2))
SA = 138.59                      # C#


def put(sig, at, gain, pan=0.0, rev=.4):
    i = int(at * SR)
    s = sig[:max(0, n - i)]
    g = np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * gain
    mix[i:i + len(s)] += s[:, None] * g
    send[i:i + len(s)] += s[:, None] * g * rev


def band(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)


def bell(f, dur, bright=1.0):
    tt = np.arange(int(dur * SR)) / SR
    s = np.zeros_like(tt)
    for r, a, d in ((.5, .35, 1), (1, 1, .8), (1.19, .6, .6), (1.5, .4, .5), (2, .7, .42), (2.66, .45 * bright, .28), (3.76, .3 * bright, .18), (5.1, .2 * bright, .1)):
        s += a * np.sin(2 * np.pi * f * r * tt + rng.random() * 6) * np.exp(-tt / (dur * d * .33))
    return s * np.minimum(1, tt / .002) / 3


def pluck(f, dur=4.5):           # tanpura string with a buzzing jawari
    tt = np.arange(int(dur * SR)) / SR
    s = np.zeros_like(tt)
    for k in range(1, 26):
        s += np.sin(2 * np.pi * f * k * (1 + 1e-5 * k * k) * tt + k) / k ** .75 * np.exp(-tt * (.45 + .05 * k)) * (1 - np.exp(-tt * (30 / k + 3)))
    return s / 4


for c in range(6):
    for k, f in enumerate((SA * .75, SA, SA, SA / 2)):
        put(pluck(f), c * 3.6 + k * .9 - 0, .20, (-.4, .3, -.2, .1)[k], .5)

for at, f, g in ((.4, 311, .34), (3.6, 233, .32), (6.0, 311, .38), (9.4, 233, .26), (11.0, 392, .3), (15.0, 233, .36), (17.6, 311, .28)):
    put(bell(f, 6), at, g, rng.uniform(-.5, .5), .8)

# hand bells, 6.2 strikes a second like the on-screen swing; closer in the priest shots
for k in range(int(T * 6.2)):
    at = k / 6.2 + rng.normal(0, .006)
    lvl = .035 if at < 6 else .085 if at < 11 else .075 if at < 15 else .04
    if at > 0:
        put(bell(1480 * (1 + .01 * (k % 2)), .7, 1.4), at, lvl * rng.uniform(.75, 1.1), .25 * (-1) ** k, .35)


def conch(dur, f0):
    tt = np.arange(int(dur * SR)) / SR
    f = f0 * (1 - .10 * np.exp(-tt * 5)) * (1 + .004 * np.sin(2 * np.pi * 5 * tt) * np.minimum(1, tt))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = sum(np.sin(k * ph) * a for k, a in ((1, 1), (2, .55), (3, .32), (4, .16), (5, .08)))
    s += band(rng.standard_normal(len(tt)), 300, 1500) * .10
    return s * np.minimum(1, tt / .35) * np.clip((dur - tt) / .7, 0, 1) ** 1.3 / 2


put(conch(4.4, 277), .7, .20, -.3, .9)
put(conch(4.0, 277), 15.2, .20, .3, .9)


def damaru(p):
    tt = np.arange(int(.16 * SR)) / SR
    return np.sin(2 * np.pi * (p * tt + 14 * (1 - np.exp(-tt * 40)) * .1)) * np.exp(-tt * 34) + band(rng.standard_normal(len(tt)), 800, 4000) * np.exp(-tt * 130) * .5


beat = 60 / 92
for k in range(int((T - 5.6) / (beat / 4))):
    acc = (1, .35, .55, .4)[k % 4]
    put(damaru(210 if k % 4 else 150), 5.6 + k * beat / 4 + rng.normal(0, .003), .13 * acc * min(1, k / 12 + .2), .45, .35)

crowd = np.c_[band(rng.standard_normal(n), 180, 900), band(rng.standard_normal(n), 180, 900)]
crowd *= (1 + .35 * np.sin(2 * np.pi * .23 * t) + .2 * np.sin(2 * np.pi * .61 * t + 1))[:, None]
lap = np.c_[band(rng.standard_normal(n), 250, 2600), band(rng.standard_normal(n), 250, 2600)]
lap *= (np.clip(np.sin(2 * np.pi * .43 * t) + .5 * np.sin(2 * np.pi * .71 * t + 2), 0, 2) ** 2)[:, None]
near = np.interp(t, [0, 5, 6, 14.7, 15.2, 18, 20], [1, .8, .25, .25, 1.2, .7, .5])[:, None]
mix += crowd * .022 + lap * .009 * near

L = int(2.8 * SR)
ir = rng.standard_normal((L, 2)) * np.exp(-np.arange(L) / SR * 2.3)[:, None]
ir = np.c_[band(ir[:, 0], 150, 5500), band(ir[:, 1], 150, 5500)]
ir /= np.sqrt((ir ** 2).sum(0))
mix += np.c_[fftconvolve(send[:, 0], ir[:, 0])[:n], fftconvolve(send[:, 1], ir[:, 1])[:n]] * .8
mix *= (np.minimum(1, t / .8) * np.clip((T - t) / 1.6, 0, 1))[:, None]
mix = np.tanh(mix / np.percentile(np.abs(mix), 99.9) * 1.0) * .62
wavfile.write(sys.argv[1], SR, (mix * 32767).astype(np.int16))
