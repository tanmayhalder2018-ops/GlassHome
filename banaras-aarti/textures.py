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


# ---- character fabrics, added after the scene's maps so that those come out exactly as before
def threads(n, twill=0):
    """Over-under weave of round threads, n per tile."""
    u, v = X * n, Y * n
    over = (np.floor(u) + np.floor(v) * (1 + twill)) % (2 + twill) == 0
    warp, weft = np.abs(np.sin(np.pi * u)), np.abs(np.sin(np.pi * v))
    return np.where(over, warp * (.7 + .3 * weft), weft * (.7 + .3 * warp) * .8)


def cotton():
    """Block-printed cotton: small flowers in a half-drop repeat."""
    w, slub, fold = threads(160), noise(.7, 8, 300, (.15, 1.5)), noise(2, 1, 10)
    c = 6
    cx, cy = (X * c) % 1 - .5, (Y * c + (np.floor(X * c) % 2) * .5) % 1 - .5
    r, th = np.hypot(cx, cy), np.arctan2(cy, cx)
    petal = 1 - smooth(-.02, .02, r - (.085 + .05 * np.cos(6 * th)))
    ring = 1 - smooth(.0, .018, np.abs(r - .19) - .006)
    dots = 1 - smooth(.0, .02, np.hypot((cx + .5) % 1 - .5, (cy + .5) % 1 - .5) - .035)
    m = np.clip(petal + ring * (np.cos(12 * th) > 0) + dots, 0, 1) * (.8 + .2 * w)
    a = mix(np.ones(3) * .86, (1.0, .93, .66), m) * (.74 + .22 * w + .08 * slub)[..., None]
    a = mix(a, np.array([.62, .30, .22]) * .8, (1 - smooth(.02, .05, r)) * .8)
    save("cotton", a, .55 + .35 * slub - .25 * m, w * .035 + slub * .05 + fold * .35, 5)


def khadi():
    """Handspun: thick uneven threads and a fine self stripe."""
    w, slub, fold = threads(110), noise(.6, 6, 300, (.1, 1.8)), noise(2, 1, 10)
    stripe = smooth(.86, .96, np.sin(X * 2 * np.pi * 16) * .5 + .5)
    a = np.ones((N, N, 3)) * (.78 + .16 * w + .12 * slub)[..., None] * (1 - .10 * stripe[..., None])
    save("khadi", a, .45 + .45 * slub, w * .06 + slub * .07 + fold * .3, 5)


def print_():
    """Twill with a running diamond border and small paisley-like drops."""
    w, fold = threads(140, 1), noise(2, 1, 10)
    c = 8
    cx, cy = (X * c) % 1 - .5, (Y * c) % 1 - .5
    row = np.floor(Y * c) % 4
    dia = 1 - smooth(-.02, .02, np.abs(cx) + np.abs(cy) - .26)
    dia -= 1 - smooth(-.02, .02, np.abs(cx) + np.abs(cy) - .13)
    drop = 1 - smooth(-.02, .02, np.hypot(cx * 1.5, cy) - .16 * (1 - cy * 1.6))
    line = 1 - smooth(.0, .03, np.abs(np.abs(cy) - .42) - .02)
    m = np.clip(np.where(row == 0, dia + line, np.where((row == 2) & (np.floor(X * c) % 2 == 0), drop, 0)), 0, 1)
    a = mix(np.ones(3) * .85, (1.35, 1.0, .55), m) * (.74 + .26 * w)[..., None]
    save("print", a, .60 + .2 * w - .3 * m, w * .035 + m * .04 + fold * .35, 5)


for f in (cotton, khadi, print_):
    f()
