"""Linear EXR + depth -> volumetric light -> emissive bloom -> filmic tone map -> colour grade -> PNG or video.
python grade.py EXR_DIR OUT.mp4 [AUDIO.wav]      or      python grade.py EXR_DIR OUT_DIR"""
import glob, json, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import OpenImageIO as oiio
from scipy.ndimage import gaussian_filter, zoom

W, H = 1920, 1080
FRAMES, FPS = 480, 24
# flood beams; keep in step with scene.py
BEAM_Y, BEAM_Z, BEAM_TY, BEAM_ANGLE = 23.6, 15.2, -3.5, .30
_W, _A, _C = (1, .60, .28), (1, .45, .15), (.42, .60, 1)
BEAMS = [(-13.8, -10, _W, 26040), (-6, -4, _A, 26040), (.8, 0, _W, 28520), (6.6, 4, _A, 26040), (14, 10, _W, 26040),
         (-22, -17, _C, 21080), (22, 17, _C, 21080)]


def bloom(img, px):
    """Multi-scale glow from pixels brighter than white, plus a faint warm anamorphic streak."""
    lum = img.max(2, keepdims=True)
    hot = img * np.clip((lum - .9) / 1.2, 0, 1)
    hot = np.minimum(hot, 14)
    out = np.zeros_like(img)
    for sigma, wt in ((.0022, .16), (.007, .085), (.022, .042), (.065, .019)):
        s = sigma * px
        k = max(1, int(s / 3))              # blur big radii at low resolution
        h, w = hot.shape[0] // k * k, hot.shape[1] // k * k
        sm = hot[:h, :w].reshape(h // k, k, w // k, k, 3).mean((1, 3)) if k > 1 else hot
        b = gaussian_filter(sm, (s / k, s / k, 0), mode="nearest")
        if k > 1:
            b = np.dstack([zoom(b[..., c], (img.shape[0] / b.shape[0], img.shape[1] / b.shape[1]), order=1) for c in range(3)])
        out += b * wt
    st = gaussian_filter(hot, (.0008 * px, .028 * px, 0), mode="constant")
    return img + out * np.array([1, .86, .70]) + st * np.array([.05, .032, .022])


_n = np.random.default_rng(5).standard_normal((256, 256))
_f = np.hypot(np.fft.fftfreq(256, 1 / 256)[None], np.fft.fftfreq(256, 1 / 256)[:, None])
MIST = np.fft.ifft2(np.fft.fft2(_n) * np.where((_f > 1) & (_f < 40), 1 / np.maximum(_f, 1) ** 1.7, 0)).real
MIST = np.clip(MIST / MIST.std() * .33 + 1, .25, 2)


def mist(u, v):
    """Bilinear tileable noise, one tile per 14 m."""
    u, v = u / 14 * 256, v / 14 * 256
    a, b = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - a, v - b
    g = lambda i, j: MIST[(b + j) % 256, (a + i) % 256]
    return (g(0, 0) * (1 - fu) + g(1, 0) * fu) * (1 - fv) + (g(0, 1) * (1 - fu) + g(1, 1) * fu) * fv


def volumetric(depth, meta, f, steps=40):
    """Single scattering, marched through the depth buffer: flood beams, lamp halos and river haze."""
    k = 4
    h, w = depth.shape[0] // k, depth.shape[1] // k
    d = np.minimum(depth[:h * k, :w * k], 90).reshape(h, k, w, k).mean((1, 3))
    cam = np.array(meta["cam"])
    x = (np.arange(w) + .5) / w - .5
    y = (.5 - (np.arange(h) + .5) / h) * h / w
    v = np.dstack([*np.meshgrid(x * 36 / meta["lens"], y * 36 / meta["lens"]), -np.ones((h, w))])
    dist = d * np.linalg.norm(v, axis=2)            # z-depth to ray length
    v = (v / np.linalg.norm(v, axis=2, keepdims=True)) @ cam[:3, :3].T
    o = cam[:3, 3]
    out = np.zeros((h, w, 3))
    t = f / FPS
    # --- beams: march only the slab of air above the ghat and the near river
    ty = np.stack([(-9 - o[1]) / v[..., 1], (24 - o[1]) / v[..., 1]])
    t0, t1 = np.clip(ty.min(0), 0, dist), np.clip(ty.max(0), 0, np.minimum(dist, 60))
    dt = np.maximum(t1 - t0, 0) / steps
    jit = np.random.default_rng(1).random((h, w))   # fixed dither hides banding without flicker
    for i in range(steps):
        p = o + v * (t0 + (i + jit) * dt)[..., None]
        dens = mist(p[..., 0] + p[..., 1] * .35 + t * .35, p[..., 2] * 1.6 - t * .28) * dt
        for bx, tx, col, pw in BEAMS:
            s = np.array([bx, BEAM_Y, BEAM_Z])
            ax = np.array([tx, BEAM_TY, 0]) - s
            ax /= np.linalg.norm(ax)
            q = p - s
            r = np.linalg.norm(q, axis=2) + 1e-6
            ca = np.clip((q @ ax) / r, -1, 1)
            ang = np.arccos(ca) / (BEAM_ANGLE / 2)
            cone = np.clip((1.05 - ang) / .75, 0, 1) ** 1.6
            mu = -(q * v).sum(2) / r                # forward scattering toward the lens
            ph = .55 + .9 * np.clip(mu, 0, 1) ** 3
            out += (dens * cone * ph * pw * 9e-5 / (r * r * .2 + 14))[..., None] * col
    # --- lamps: closed-form airlight integral around each point light
    pts = [(np.array(l[:3]), l[3] * .0005, (1, .45, .15)) for l in meta["lamps"]]
    for p, e, col in pts:
        q = o - p
        b = v @ q
        hh = np.sqrt(np.maximum((q * q).sum() - b * b, .03))
        out += (e * (np.arctan((dist + b) / hh) - np.arctan(b / hh)) / hh)[..., None] * col
    haze = 1 - np.exp(-np.minimum(dist, 70) * .007)
    out += haze[..., None] * np.array([.050, .034, .040])
    out = gaussian_filter(out, (1.0, 1.0, 0))
    H0, W0 = depth.shape
    return np.dstack([zoom(out[..., c], (H0 / h, W0 / w), order=1) for c in range(3)])


def aces(x):
    a = np.array([[.59719, .35458, .04823], [.076, .90834, .01566], [.0284, .13383, .83777]])
    b = np.array([[1.60475, -.53108, -.07367], [-.10208, 1.10813, -.00605], [-.00327, -.07276, 1.07602]])
    x = x @ a.T
    x = (x * (x + .0245786) - .000090537) / (x * (.983729 * x + .4329510) + .238081)
    return np.clip(x @ b.T, 0, 1)


def grade(img, f, exposure=1.15):
    h, w = img.shape[:2]
    x = aces(bloom(img, w) * exposure)
    x = np.where(x <= .0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-8) ** (1 / 2.4) - .055)
    lum = (x @ np.array([.2126, .7152, .0722]))[..., None]
    sh, hi = np.clip(1 - lum * 2.2, 0, 1) ** 1.5, np.clip(lum * 1.6 - .5, 0, 1)
    x = x + sh * np.array([-.006, .006, .022]) + hi * np.array([.020, .006, -.026])     # teal shadows, gold lights
    lum = (x @ np.array([.2126, .7152, .0722]))[..., None]
    x = lum + (x - lum) * 1.10
    x = x + .10 * (x - .42) * (4 * x * (1 - x))                                       # gentle S-curve
    yy, xx = np.mgrid[0:h, 0:w]
    r2 = ((xx / w - .5) ** 2 + ((yy / h - .5) * .8) ** 2) * 4
    x *= (1 - .26 * r2 ** 1.4)[..., None]
    if (w, h) != (W, H):
        z = np.dstack([zoom(x[..., c], (H / h, W / w), order=3) for c in range(3)])
        x = z + .35 * (z - gaussian_filter(z, (1.3, 1.3, 0)))
    g = np.random.default_rng(f).standard_normal((H, W))
    x += (gaussian_filter(g, .6) * .016)[..., None]
    fade = min(1, (f - 1) / 14) * min(1, (FRAMES - f) / 20)
    return (np.clip(x * fade, 0, 1) * 255 + .5).astype(np.uint8)


def load(p):
    """Beauty and depth from the multilayer EXR."""
    rgb = z = None
    for i in range(oiio.ImageBuf(p).nsubimages):
        b = oiio.ImageBuf(p, i, 0)
        a = b.get_pixels(oiio.FLOAT)
        for c, n in enumerate(b.spec().channelnames):
            if n.endswith("Combined.R"):
                rgb = a[..., c:c + 3]
            if "Depth" in n:
                z = a[..., c]
    return np.nan_to_num(rgb.astype(np.float32)), np.nan_to_num(z, nan=1e4, posinf=1e4)


def work(p):
    f = int(os.path.basename(p)[1:5])
    img, z = load(p)
    vol = volumetric(z, json.load(open(p[:-3] + "json")), f)
    return f, grade(img + vol, f).tobytes()


if __name__ == "__main__":
    src, dst = sys.argv[1:3]
    files = sorted(glob.glob(f"{src}/f????.exr"))
    with ProcessPoolExecutor(4) as ex:
        if dst.endswith(".mp4"):
            assert len(files) == FRAMES, f"{len(files)} frames rendered, need {FRAMES}"
            cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
            if len(sys.argv) > 3:
                cmd += ["-i", sys.argv[3], "-c:a", "aac", "-b:a", "224k"]
            cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", dst]
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            for i in range(0, len(files), 16):
                for _, b in ex.map(work, files[i:i + 16]):
                    p.stdin.write(b)
            ex.shutdown()                       # forked workers hold a copy of the pipe; ffmpeg sees no EOF until they exit
            p.stdin.close()
            sys.exit(p.wait())
        from PIL import Image
        os.makedirs(dst, exist_ok=True)
        for f, b in ex.map(work, files):
            Image.frombytes("RGB", (W, H), b).save(f"{dst}/f{f:04d}.png")
