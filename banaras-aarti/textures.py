"""Tileable PBR maps (albedo / roughness / normal), generated from scratch with numpy."""
import os, sys
import numpy as np
from PIL import Image

N = 1024
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)
Y, X = np.mgrid[0:N, 0:N] / N


def noise(beta, lo=1, hi=400, stretch=(1, 1)):
    """Periodic 1/f^beta noise, 0..1."""
    fx = np.fft.fftfreq(N, 1 / N)[None, :] * stretch[0]
    fy = np.fft.fftfreq(N, 1 / N)[:, None] * stretch[1]
    f = np.hypot(fx, fy)
    amp = np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1e-6) ** beta, 0)
    n = np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * amp).real
    a, b = np.percentile(n, [1, 99])
    return np.clip((n - a) / (b - a), 0, 1)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def save(name, albedo, rough, height, strength):
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-gx, gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    for suffix, img in (("albedo", albedo), ("rough", rough), ("normal", n * .5 + .5)):
        Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(f"{OUT}/{name}_{suffix}.png")


def mix(a, b, t):
    return np.asarray(a) * (1 - t[..., None]) + np.asarray(b) * t[..., None]


def stone():
    rows, cols = 4, 2                       # staggered sandstone slabs
    r = np.floor(Y * rows)
    u = (X * cols + (r % 2) * .5) % cols
    wob = (noise(1.6, 2, 60) - .5) * .02
    du = np.abs((u + wob) % 1 - .5) * 2 / cols
    dv = np.abs((Y * rows + wob * 2) % 1 - .5) * 2 / rows
    edge = np.minimum((1 / cols - du), (1 / rows - dv))
    joint = smooth(.002, .014, edge)
    tone = rng.random((rows, cols))[r.astype(int), np.floor(u).astype(int)]
    big, fine, pits = noise(1.5), noise(.7, 20), noise(.9, 30)
    pit = smooth(.80, .95, pits)
    h = joint * .6 + big * .35 + fine * .12 - pit * .25
    a = mix((.42, .25, .16), (.60, .42, .29), np.clip(big * .6 + tone * .5, 0, 1))
    a *= (.75 + .3 * fine)[..., None] * (.35 + .65 * joint)[..., None] * (1 - .35 * pit)[..., None]
    stain = smooth(.55, .9, noise(2))
    a = mix(a, a * np.array([.5, .48, .45]), stain)
    save("stone", a, .82 - .42 * stain + .12 * fine, h, 9)


def plaster():
    big, fine = noise(1.8), noise(.8, 10)
    streak = smooth(.5, .95, noise(1.3, 1, 300, (1, 8)))
    flake = smooth(.68, .72, noise(1.4, 3))
    a = mix((.66, .42, .24), (.80, .60, .40), big) * (.85 + .2 * fine)[..., None]
    a = mix(a, (.36, .25, .20), flake * .7)
    a = mix(a, a * .45, streak)
    save("plaster", a, .85 - .1 * fine, big * .3 + fine * .15 - flake * .3, 6)


def silk():
    warp = np.sin(X * 2 * np.pi * 128) * .5 + .5
    weft = np.sin(Y * 2 * np.pi * 128) * .5 + .5
    k = (np.floor(X * 256) + np.floor(Y * 256)) % 2
    weave = warp * k + weft * (1 - k)
    # small gold buti motif, half-drop repeat
    c = 8
    cx = (X * c) % 1 - .5
    cy = (Y * c + (np.floor(X * c) % 2) * .5) % 1 - .5
    rad, th = np.hypot(cx, cy), np.arctan2(cy, cx)
    m = 1 - smooth(-.015, .015, rad - (.13 + .07 * np.cos(5 * th)))
    fold = noise(2, 1, 12)
    a = mix(np.ones(3) * .82, (1.0, .80, .35), m) * (.82 + .18 * weave)[..., None]
    save("silk", a, .62 - .28 * m + .1 * weave, weave * .05 + m * .12 + fold * .5, 5)


def brass():
    r, s, sp = noise(1.2, 4), noise(.6, 10, 500, (1, 14)), smooth(.75, .95, noise(1.2, 8))
    a = mix((.86, .58, .22), (.95, .72, .34), r)
    a = mix(a, (.40, .24, .10), sp * .6)
    save("brass", a, .16 + .16 * r + .1 * s + .25 * sp, s * .05 + r * .08 - sp * .05, 3)


def wood():
    plank = np.floor(Y * 6)
    off = rng.random(6)[plank.astype(int)]
    grain = noise(1.1, 2, 500, (.12, 1.6))
    gap = smooth(.0, .06, np.minimum(Y * 6 % 1, 1 - Y * 6 % 1))
    a = mix((.13, .065, .035), (.34, .19, .10), np.clip(grain * .75 + off * .3, 0, 1)) * (.3 + .7 * gap)[..., None]
    save("wood", a, .5 + .3 * grain, grain * .2 + gap * .5, 6)


for f in (stone, plaster, silk, brass, wood):
    f()
