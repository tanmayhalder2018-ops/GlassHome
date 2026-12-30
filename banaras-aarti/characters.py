"""Cartoon people for the aarti film: sculpted heads, lathed clothes, spline limbs, a small skeleton and eased motion.

Every character is one mesh made of parts:
  sculpt()  smooth blends of soft volumes, meshed with marching cubes (heads, hands, feet, tops with their sleeves)
  lathe()   profiles turned around an axis (dhoti, skirts)
  tube()    a tapered sweep along a Catmull-Rom spline (arms, brows, lips, moustache, trims)
Vertices carry bone weights and their rest position, so cloth patterns stay put while the body moves.
This module has its own random generator: scene.py's sequence, and so the environment, is untouched."""
import math
import numpy as np
import bpy
from mathutils import Matrix, Quaternion, Vector
from skimage.measure import marching_cubes

TAU = 2 * math.pi
rng = np.random.default_rng(2024)
BONES = ["root", "hips", "chest", "head", "jaw", "brow", "eye_r", "eye_l", "lid_r", "lid_l",
         "upper_r", "fore_r", "hand_r", "upper_l", "fore_l", "hand_l", "foot_r", "foot_l"]
B = {b: i for i, b in enumerate(BONES)}


class K:
    """Materials."""


# ---------------------------------------------------------------- materials
def eye_texture(path, n=1024):
    """Canvas-style iris: radius 0..1 on the canvas is 0..90 degrees from the gaze axis."""
    from PIL import Image
    y, x = np.mgrid[1:-1:n * 1j, -1:1:n * 1j]
    r, a = np.hypot(x, y), np.arctan2(y, x)
    st = lambda lo, hi, v: np.clip((v - lo) / (hi - lo), 0, 1) ** 2 * (3 - 2 * np.clip((v - lo) / (hi - lo), 0, 1))
    R, P = .43, .215
    img = np.ones((n, n, 3)) * (.93, .91, .88)
    img -= (st(.6, 1, r)[..., None]) * (.05, .16, .16)                              # warmer towards the corners
    fib = .5 + .25 * np.sin(a * 61 + 3 * np.sin(a * 7)) + .25 * np.sin(a * 97 + 2 * np.sin(a * 5) + r * 25)
    k = np.clip((r - P) / (R - P), 0, 1)[..., None]
    iris = np.array([.42, .19, .055]) * (1 - k) + np.array([.17, .065, .022]) * k
    iris = iris * (.65 + .7 * fib[..., None]) * (1 + .5 * st(.2, -1, y / R)[..., None])   # lighter at the bottom
    iris = iris * (1 - .85 * st(R - .06, R, r))[..., None]                            # limbal ring
    m = st(R + .012, R - .012, r)[..., None]
    img = img * (1 - m) + iris * m
    m = st(P + .012, P - .012, r)[..., None]
    img = img * (1 - m) + .006 * m
    for cx, cy, cr in ((-.15, .17, .078), (.13, -.15, .034)):                         # catchlights
        m = st(cr + .012, cr - .012, np.hypot(x - cx, y - cy))[..., None]
        img = img * (1 - m) + m
    img = np.clip(img, 0, 1)
    img = np.where(img <= .0031308, 12.92 * img, 1.055 * np.maximum(img, 1e-8) ** (1 / 2.4) - .055)
    Image.fromarray((img * 255).astype(np.uint8)).save(path)


def _ramp(nt, info, cols):
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = "CONSTANT"
    e = r.color_ramp.elements
    while len(e) < len(cols):
        e.new(.5)
    for i, c in enumerate(cols):
        e[i].position, e[i].color = i / len(cols), (*c, 1)
    nt.links.new(info, r.inputs[0])
    return r.outputs[0]


def _attr(nt, name):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = name
    return a


def _base(new_mat, name, rough, coat=0, sheen=0, sheen_rough=.5, sss=0):
    m, nt, out = new_mat(name)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    for k, v in (("Roughness", rough), ("Metallic", 0), ("Coat Weight", coat), ("Coat Roughness", .3), ("Sheen Weight", sheen),
                 ("Sheen Roughness", sheen_rough), ("Subsurface Weight", sss), ("Subsurface Radius", (.02, .008, .004))):
        b.inputs[k].default_value = v
    nt.links.new(b.outputs[0], out.inputs[0])
    return m, nt, b


def skin(new_mat, name, cols):
    """Soft matte plastic: roughness .45, clearcoat .12, gentle sheen; 'blush' warms cheeks, nose and ears."""
    m, nt, b = _base(new_mat, name, .45, .12, .15, .4, .06)
    c = _ramp(nt, nt.nodes.new("ShaderNodeObjectInfo").outputs["Random"], cols)
    mul, mix = nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeMix")
    mul.operation, mul.inputs[1].default_value = "MULTIPLY", (1.22, .66, .60)
    mix.data_type = "RGBA"
    nt.links.new(c, mul.inputs[0])
    nt.links.new(_attr(nt, "blush").outputs["Fac"], mix.inputs[0])
    nt.links.new(c, mix.inputs[6])
    nt.links.new(mul.outputs[0], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    return m


def fabric(new_mat, texdir, name, tex, size, cols, rough, sheen=.35, bump=.8, metal=0):
    """Woven cloth. The map's roughness channel varies the given roughness by a few hundredths around it."""
    m, nt, b = _base(new_mat, name, rough, 0, sheen)
    N, L = nt.nodes, nt.links.new
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    L(_attr(nt, "rest").outputs["Vector"], mp.inputs[0])
    t = {}
    for k in ("albedo", "rough", "normal"):
        i = N.new("ShaderNodeTexImage")
        i.image = bpy.data.images.load(f"{texdir}/{tex}_{k}.png", check_existing=True)
        if k != "albedo":
            i.image.colorspace_settings.name = "Non-Color"
        i.projection, i.projection_blend = "BOX", .3
        L(mp.outputs[0], i.inputs[0])
        t[k] = i.outputs[0]
    c = _ramp(nt, N.new("ShaderNodeObjectInfo").outputs["Random"], cols)
    mul, ad, nm = N.new("ShaderNodeVectorMath"), N.new("ShaderNodeMath"), N.new("ShaderNodeNormalMap")
    mul.operation, ad.operation = "MULTIPLY", "MULTIPLY_ADD"
    L(t["albedo"], mul.inputs[0])
    L(c, mul.inputs[1])
    L(mul.outputs[0], b.inputs["Base Color"])
    ad.inputs[1].default_value, ad.inputs[2].default_value = .10, rough - .05
    L(t["rough"], ad.inputs[0])
    L(ad.outputs[0], b.inputs["Roughness"])
    nm.inputs["Strength"].default_value = bump
    L(t["normal"], nm.inputs["Color"])
    L(nm.outputs[0], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = metal
    return m


def materials(new_mat, texdir):
    def flat(name, cols, rough, **kw):
        m, nt, b = _base(new_mat, name, rough, **kw)
        nt.links.new(_ramp(nt, nt.nodes.new("ShaderNodeObjectInfo").outputs["Random"], cols), b.inputs["Base Color"])
        return m
    K.skin_a = skin(new_mat, "skin_a", [(.46, .235, .130)])
    K.skin_b = skin(new_mat, "skin_b", [(.36, .175, .092)])
    K.skin_c = skin(new_mat, "skin_c", [(.52, .285, .165)])
    K.skins = skin(new_mat, "skin_crowd", [(.42, .215, .12), (.30, .145, .08), (.50, .28, .165), (.23, .11, .062), (.38, .19, .105)])
    f = lambda *a, **k: fabric(new_mat, texdir, *a, **k)
    K.kurta = f("kurta", "cotton", .36, [(.98, .36, .045)], .80)
    K.dhoti = f("dhoti_khadi", "khadi", .30, [(.95, .83, .60)], .88, sheen=.25)
    K.stole = f("stole", "print", .34, [(.74, .035, .03)], .75)
    K.zari = f("zari", "khadi", .10, [(1.0, .58, .13)], .75, metal=.35, sheen=0)
    K.cloth = f("crowd_cloth", "cotton", .36, [(.66, .08, .05), (.82, .38, .05), (.78, .73, .62), (.10, .17, .40), (.60, .10, .30), (.09, .30, .21),
                                              (.88, .62, .12), (.42, .48, .56), (.30, .10, .33), (.74, .22, .10)], .82)
    K.drape = f("crowd_drape", "print", .34, [(.85, .55, .08), (.62, .05, .08), (.90, .82, .66), (.80, .22, .06), (.07, .30, .30), (.70, .10, .34)], .77)
    K.hair = flat("k_hair", [(.016, .011, .009)], .5, sheen=.2)
    K.hairs = flat("k_hairs", [(.016, .011, .009), (.022, .013, .009), (.014, .010, .010), (.30, .28, .26), (.018, .012, .010)], .55, sheen=.2)
    K.grey = flat("k_grey", [(.70, .67, .62)], .6, sheen=.3)
    K.lash = flat("k_lash", [(.012, .008, .007)], .5)
    K.lip = flat("k_lip", [(.40, .115, .085)], .38, coat=.2)
    K.mouth = flat("k_mouth", [(.045, .010, .010)], .5)
    K.teeth = flat("k_teeth", [(.86, .83, .76)], .2, coat=.3)
    K.ash = flat("k_ash", [(.80, .74, .62)], .8)
    K.red = flat("k_red", [(.80, .035, .02)], .55)
    K.petal = flat("k_petal", [(1, .30, .01)], .6)
    K.jasmine = flat("k_jasmine", [(.86, .84, .74)], .6)
    K.dark = flat("k_dark", [(.02, .014, .01)], .3)
    m, nt, out = new_mat("k_phone")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value, e.inputs[1].default_value = (.6, .75, 1, 1), 1.6
    nt.links.new(e.outputs[0], out.inputs[0])
    m.cycles.emission_sampling = "NONE"
    K.phone = m
    eye_texture(f"{texdir}/eye_iris.png")
    m, nt, b = _base(new_mat, "k_eye", .05, coat=1)
    b.inputs["Coat Roughness"].default_value = .03
    i = nt.nodes.new("ShaderNodeTexImage")
    i.image, i.extension = bpy.data.images.load(f"{texdir}/eye_iris.png"), "EXTEND"
    nt.links.new(_attr(nt, "iris").outputs["Vector"], i.inputs[0])
    nt.links.new(i.outputs[0], b.inputs["Base Color"])
    K.eye = m


# ---------------------------------------------------------------- volumes
def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def st(lo, hi, v):
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def ell(p, c, r):
    q, r = p - np.asarray(c, np.float32), np.asarray(r, np.float32)
    a, b = np.linalg.norm(q / r, axis=-1), np.linalg.norm(q / (r * r), axis=-1)
    return a * (a - 1) / np.maximum(b, 1e-6)


def cap(p, a, b, ra, rb):
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    d = b - a
    h = np.clip((p - a) @ d / max(1e-9, d @ d), 0, 1)
    return np.linalg.norm(p - a - h[..., None] * d, axis=-1) - (ra + (rb - ra) * h)


def chain(p, pts, rad, k=.0):
    d = None
    for i in range(len(pts) - 1):
        e = cap(p, pts[i], pts[i + 1], rad[i], rad[i + 1])
        d = e if d is None else (smin(d, e, k) if k else np.minimum(d, e))
    return d


def sculpt(f, lo, hi, vox):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    ax = [np.arange(a, b + vox, vox, dtype=np.float32) for a, b in zip(lo, hi)]
    g = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    v = np.concatenate([f(g[i:i + 24]) for i in range(0, len(g), 24)])
    V, F, _, _ = marching_cubes(v, 0, spacing=(vox,) * 3, gradient_direction="ascent")
    V = V + lo
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    if np.einsum("ij,ij->i", a, np.cross(b, c)).sum() < 0:
        F = F[:, ::-1]
    return V, F


def hit(f, o, d, off=0.0, far=.5):
    """March rays from o along d to the surface of f (raised by off)."""
    o, d = np.asarray(o, np.float32), np.asarray(d, np.float32)
    t = np.zeros(o.shape[:-1], np.float32)
    for _ in range(70):
        t = np.minimum(t + .8 * (f(o + t[..., None] * d) - off), far)
    return o + t[..., None] * d


def front(f, xz, off=0.0):
    """Drop points given as (x, z) onto the front (-y side) of f."""
    xz = np.asarray(xz, float)
    o = np.stack([xz[..., 0], np.full(xz.shape[:-1], -.45), xz[..., 1]], -1)
    return hit(f, o, np.broadcast_to((0, 1, 0), o.shape), off, .6)


def snap(f, p, off):
    """Newton steps onto the surface f = off."""
    p, h = np.asarray(p, np.float32).copy(), 2e-3
    for _ in range(14):
        g = np.stack([f(p + e) - f(p - e) for e in np.eye(3, dtype=np.float32) * h], -1)
        g /= np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)
        p -= .8 * (f(p) - off)[..., None] * g
    return p


# ---------------------------------------------------------------- parts
class Part:
    def __init__(s, V, F, mat, bone="root", W=None, blush=None, iris=None):
        s.V, s.F, s.mat = np.asarray(V, float), F, mat
        n = len(s.V)
        if W is None:
            W = np.zeros((n, len(BONES)))
            W[:, B[bone]] = 1
        s.W = W
        s.blush = np.zeros(n) if blush is None else blush
        s.iris = np.full((n, 3), .5) if iris is None else iris


def weights(n, **kw):
    """Named bone weights; whatever is left over goes to the first bone named."""
    W = np.zeros((n, len(BONES)))
    ks = list(kw)
    for k in ks[1:]:
        W[:, B[k]] = kw[k]
    W[:, B[ks[0]]] = np.clip(1 - W.sum(1), 0, 1)
    return W / W.sum(1, keepdims=True)


def grid_faces(m, n, wrap=True, flip=False):
    i, j = np.meshgrid(np.arange(m - 1), np.arange(n if wrap else n - 1), indexing="ij")
    k = (j + 1) % n
    q = np.stack([i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j], -1).reshape(-1, 4)
    return q[:, ::-1] if flip else q


def catmull(pts, n):
    p = np.asarray(pts, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    u = np.linspace(0, len(p) - 3 - 1e-9, n)
    i = u.astype(int)
    t = (u - i)[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)


def tube(pts, rad, mat, n=24, seg=12, bone="root", flat=1.0, up=None, closed=False, resample=True):
    """Tapered round-ended sweep along a Catmull-Rom spline. flat squashes the section along 'up'."""
    P = catmull(pts, n) if resample else np.asarray(pts, float)
    n = len(P)
    R = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(rad)), rad)
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    if not closed:                                              # rounded ends
        k = np.array([.0, .35, .72, 1.0])
        e = lambda q, t, r, s: (q + s * t * r * np.sqrt(1 - k[:, None] ** 2))
        P = np.vstack([e(P[0], T[0], R[0], -1), P[1:-1], e(P[-1], T[-1], R[-1], 1)[::-1]])
        R = np.r_[np.maximum(k, .02) * R[0], R[1:-1], (np.maximum(k, .02) * R[-1])[::-1]]
        T = np.vstack([np.repeat(T[:1], 4, 0), T[1:-1], np.repeat(T[-1:], 4, 0)])
    N = np.zeros_like(P)
    v = np.array(up if up is not None else ((0, 0, 1) if abs(T[0][2]) < .8 else (0, 1, 0)), float)
    for i in range(len(P)):
        v = (np.array(up, float) if up is not None else v)
        v = v - T[i] * (v @ T[i])
        v /= max(np.linalg.norm(v), 1e-9)
        N[i] = v
    Bn = np.cross(T, N)
    a = TAU * np.arange(seg) / seg
    V = P[:, None] + R[:, None, None] * (np.cos(a)[None, :, None] * N[:, None] * flat + np.sin(a)[None, :, None] * Bn[:, None])
    F = grid_faces(len(P), seg)
    if closed:
        j = np.arange(seg)
        m = (len(P) - 1) * seg
        F = np.vstack([F, np.stack([m + j, m + (j + 1) % seg, (j + 1) % seg, j], -1)])
    return Part(V.reshape(-1, 3), F, mat, bone)


def flower(c, r, mat, bone="chest", n=10, m=5, turn=0.0):
    i, j = np.meshgrid(np.arange(m + 1), np.arange(n), indexing="ij")
    th, a = math.pi * (.06 + .88 * i / m), TAU * j / n + turn
    q = r * np.where((i + j) % 2, 1.16, .90)
    V = np.stack([q * np.sin(th) * np.cos(a), q * np.sin(th) * np.sin(a), q * .8 * np.cos(th)], -1).reshape(-1, 3) + c
    return Part(V, grid_faces(m + 1, n, flip=True), mat, bone)


# ---------------------------------------------------------------- head
class Face:
    """Shape choices that give each head its personality. Lengths are for a head about 0.30 tall."""
    wide, long, jaw, nose, eye, lid, brow, smile, mouth, open, chin = 1, 1, 1, 1, .031, 30, .007, .010, .034, .009, 1
    moustache, beard, hair, tilak, female, veil, ears = None, False, "short", False, False, False, 1
    hair_mat = None

    def __init__(s, **kw):
        s.__dict__.update(kw)


def head_volume(f):
    w, l = f.wide, f.long
    ez, ex = .166, .044

    def core(p):
        q = np.stack([np.abs(p[..., 0]), p[..., 1], p[..., 2]], -1)       # mirror
        d = ell(q, (0, .014, .188), (.114 * w, .122, .118))
        d = smin(d, ell(q, (0, -.016, .150 - .040 * l), (.100 * w * f.jaw, .098, .098 * l)), .05)
        d = smin(d, ell(q, (.054 * w * f.jaw, -.066, .106), (.043, .037, .038)), .035)
        return smin(d, ell(q, (0, -.082, .080 - .036 * l), (.036 * f.jaw, .030 * f.chin, .024)), .035)

    def face(p):
        q = np.stack([np.abs(p[..., 0]), p[..., 1], p[..., 2]], -1)
        d = core(p)
        d = smin(d, ell(q, (0, -.086, .080), (.044, .030, .027)), .03)
        d = smin(d, cap(q, (0, -.098, .206), (.052, -.088, .206), .013, .010), .03)          # brow ridge
        d = smax(d, -ell(q, (ex, -.100, ez), (f.eye * 1.12, f.eye * .98, f.eye * 1.08)), .014)   # eye sockets
        n = f.nose
        nose = cap(q, (0, -.106, .170), (0, -.126 - .012 * n, .124), .009, .015 * n)
        nose = smin(nose, ell(q, (0, -.130 - .013 * n, .117), (.021 * n, .020 * n, .017 * n)), .012)
        nose = smin(nose, ell(q, (.017 * n, -.119 - .006 * n, .111), (.012 * n, .014 * n, .010 * n)), .010)
        d = smin(d, nose, .014)
        e = ell(q, (.119 * w, .016, .148), (.018, .029 * f.ears, .039 * f.ears))
        e = smax(e, -ell(q, (.137 * w, .008, .151), (.012, .017 * f.ears, .024 * f.ears)), .006)
        d = smin(d, e, .012)
        return smin(d, cap(p, (0, .018, -.075), (0, .012, .08), .056, .052), .03)
    return core, face, np.array([ex, -.100 + f.eye * .70, ez])


HAIRLINE = ([-.14, -.09, -.05, -.02, .0, .03, .055, .14], [.262, .246, .226, .175, .172, .165, .075, .030])


def make_head(f, skin_mat, vox=.0045, detail=True):
    core, face, E = head_volume(f)
    hair_mat = f.hair_mat or K.hair
    lo, hi = (-.17, -.18, -.075), (.17, .16, .33)
    V, F = sculpt(face, lo, hi, vox)
    x, y, z = V.T
    g = lambda c, s: np.exp(-(((V * (1, 1, 1) - c) / s) ** 2).sum(1))
    bl = .85 * sum(g((s * .066 * f.wide, -.095, .108), (.030, .05, .024)) for s in (-1, 1))
    bl += .55 * g((0, -.145, .117), (.024, .03, .02)) + .45 * st(.108 * f.wide, .125 * f.wide, np.abs(x))
    jaw = st(.092, .066, z) * st(.0, -.05, y) * .8
    parts = [Part(V, F, skin_mat, W=weights(len(V), head=0, chest=st(.03, -.045, z), jaw=jaw), blush=np.clip(bl, 0, 1))]
    ns = 28 if detail else 16
    for s, side in ((-1, "r"), (1, "l")):
        c = E * (s, 1, 1)
        # glossy eyeball, axis along the gaze
        i, j = np.meshgrid(np.arange(ns // 2 + 1), np.arange(ns), indexing="ij")
        th, a = np.maximum(math.pi * i / (ns // 2), 1e-3), TAU * j / ns
        d = np.stack([np.sin(th) * np.cos(a), -np.cos(th), np.sin(th) * np.sin(a)], -1).reshape(-1, 3)
        r = np.minimum(th / (math.pi / 2), 1).ravel()
        uv = np.stack([.5 + .5 * r * np.cos(a).ravel(), .5 + .5 * r * np.sin(a).ravel(), 0 * r], -1)
        parts.append(Part(c + f.eye * d, grid_faces(ns // 2 + 1, ns), K.eye, f"eye_{side}", iris=uv))
        # rounded lids: shells hinged on the line through the eye corners
        R = f.eye * 1.075
        tilt = math.radians(5) * s

        def lid(b0, b1, bone):
            m, n = 14, ns
            i, j = np.meshgrid(np.linspace(0, 1, m), np.linspace(.02, math.pi - .02, n), indexing="ij")
            b = np.radians(b0 + (b1 - b0) * i)
            q = np.stack([np.cos(j), -np.sin(j) * np.cos(b), np.sin(j) * np.sin(b)], -1).reshape(-1, 3) * R
            q = q @ np.array([[math.cos(tilt), 0, math.sin(tilt)], [0, 1, 0], [-math.sin(tilt), 0, math.cos(tilt)]])
            edge = q[:n]
            up = b1 > b0
            out = [Part(c + q, grid_faces(m, n, False, up), skin_mat, bone, blush=np.full(len(q), .12)),
                   tube(c + edge * 1.004, [.0012, .0026, .0028, .0026, .0012], skin_mat, seg=6, bone=bone, resample=False)]
            if up:
                lash = c + edge * 1.045 + np.array([0, 0, -.0012])
                k = 1.5 if f.female else 1
                out.append(tube(lash, [.0006, .0021 * k, .0024 * k, .0021 * k, .0008], K.lash, seg=6, bone=bone, resample=False))
                if f.female:
                    tip = lash[0 if s > 0 else -1]
                    out.append(tube([tip, tip + (s * .006, .002, .004)], [.0024, .0005], K.lash, 5, 6, bone))
            return out
        parts += lid(f.lid, f.lid + 150, f"lid_{side}")
        parts += lid(-42, -170, "head")
        # arched brow that follows the forehead
        zb = E[2] + f.eye + .018
        q = front(face, [(s * .015, zb - .004), (s * .034, zb + .007), (s * .056, zb + .007), (s * .078, zb - .008)], .0015)
        parts.append(tube(q, [.55 * f.brow, f.brow, .9 * f.brow, .25 * f.brow], hair_mat, 18, 8, "brow", .75, (0, -1, 0)))
    # mouth: dark opening, upper teeth, two lips; the lower half rides the jaw
    u = np.linspace(-1, 1, 21)
    mz = .080
    mid = mz + f.smile * u ** 2
    lz = mid - f.open * (1 - u ** 2)
    uz = mid + .0018 * np.cos(u * math.pi) * (1 - u ** 2) + .001
    v = np.linspace(0, 1, 7)
    opening = np.stack([np.broadcast_to(u * f.mouth, (7, 21)), uz * (1 - v[:, None]) + lz * v[:, None]], -1)
    Vm = front(face, opening, .0009).reshape(-1, 3)
    drop = (np.repeat(v, 21) * np.tile(1 - u ** 2, 7))
    parts.append(Part(Vm, grid_faces(7, 21, False), K.mouth, W=weights(len(Vm), head=0, jaw=drop)))
    ut = u[3:-3]
    tz = np.stack([uz[3:-3] * (1 - k) + (lz * .55 + uz * .45)[3:-3] * k for k in (0, .5, 1)])
    Vt = front(face, np.stack([np.broadcast_to(ut * f.mouth, tz.shape), tz], -1), .0022).reshape(-1, 3)
    parts.append(Part(Vt, grid_faces(3, len(ut), False), K.teeth, "head"))
    k = 1.35 if f.female else 1
    lipmat = K.lip
    parts.append(tube(front(face, np.stack([u * f.mouth, uz + .001], -1), .001), np.array([.0012, .0036, .0046, .0036, .0012]) * k, lipmat, seg=8, bone="head", flat=.8, up=(0, -1, 0), resample=False))
    lo_ = tube(front(face, np.stack([u * f.mouth * .97, lz - .0015], -1), .001), np.array([.0012, .0045, .0060, .0045, .0012]) * k, lipmat, seg=8, flat=.8, up=(0, -1, 0), resample=False)
    lo_.W = weights(len(lo_.V), head=0, jaw=np.clip(1 - (lo_.V[:, 0] / f.mouth) ** 2, 0, 1))
    parts.append(lo_)
    if f.moustache:
        shape, r = dict(bushy=([(.002, .0985), (.020, .098), (.042, .089), (.058, .078)], [.008, .0125, .010, .002]),
                        curl=([(.002, .098), (.022, .0965), (.045, .091), (.062, .096), (.067, .108)], [.005, .0085, .0065, .0035, .001]),
                        pencil=([(.003, .0975), (.018, .0965), (.036, .090)], [.0025, .0038, .001]))[f.moustache]
        for s in (-1, 1):
            parts.append(tube(front(face, np.array(shape) * (s, 1), r[1] * .35), r, hair_mat, 20, 10, "head", .8, (0, -1, 0)))
    # hair: a combed shell around the skull, cut at the hairline
    hz = lambda p: np.interp(p[..., 1], *HAIRLINE)
    comb = lambda p: np.arctan2(p[..., 0], p[..., 2] - .13)

    def hair(p):
        a = comb(p)
        t = .013 + (.0022 if detail else .0014) * np.sin(a * (34 if detail else 20) + 45 * p[..., 1]) + .0012 * detail * np.sin(a * 71 + 2)
        if f.female:
            t = t - .011 * np.exp(-(p[..., 0] / .006) ** 2) * st(.05, -.02, p[..., 1])      # centre parting
        if f.hair == "full":
            t = t + .016 * st(.20, .27, p[..., 2]) * (1 + .3 * np.sin(a * 9))
        d = core(p) - t
        lim = (hz(p) - p[..., 2]) * .75
        if f.hair == "rim":
            lim = np.maximum(lim, (p[..., 2] - .205 + .25 * p[..., 1]) * .9)
        d = smax(d, lim, .012)
        q = np.stack([np.abs(p[..., 0]), p[..., 1], p[..., 2]], -1)
        d = smax(d, -ell(q, (.126 * f.wide, .012, .146), (.034, .036 * f.ears, .046 * f.ears)), .010)      # leaves the ears free
        if f.hair == "bun":
            d = smin(d, ell(p, (0, .150, .150), (.056, .046, .052)) + .0016 * np.sin(a * 0 + 40 * np.arctan2(p[..., 0], p[..., 2] - .15)), .015)
        return d
    if f.hair and f.hair != "bald":
        Vh, Fh = sculpt(hair, (-.16, -.16, -.02), (.16, .22, .35), vox)
        parts.append(Part(Vh, Fh, hair_mat, "head"))
    if f.hair == "bun" and not f.veil:
        for j in range(16):
            a = TAU * j / 16
            parts.append(flower(np.array([.060 * math.cos(a), .132 + .012 * math.sin(a), .150 + .056 * math.sin(a)]), .0115, K.jasmine, "head", 7, 3, a))
    if f.hair == "rim" or f.tilak:                             # shikha, the priest's tuft
        for k_, dx in enumerate((-.008, .0, .009)):
            parts.append(tube([(dx * .4, .085, .292), (dx, .125, .300), (dx * 2, .158, .262), (dx * 2.6, .160, .205 - .01 * k_)], [.006, .012, .010, .001], hair_mat, 18, 10, "head"))
    if f.beard:
        def beard(p):
            a = np.arctan2(p[..., 0], -p[..., 1])
            d = smin(core(p) - .014 - .003 * np.sin(a * 26 + 60 * p[..., 2]), ell(p, (0, -.085, .012), (.045, .034, .060)) - .003 * np.sin(p[..., 0] * 300 + 40 * p[..., 2]), .03)
            up = np.interp(np.abs(p[..., 0]), [0, .028, .05, .09, .12], [.060, .064, .082, .13, .175])
            return smax(smax(d, (p[..., 2] - up) * .8, .010), p[..., 1] - .005, .01)
        Vb, Fb = sculpt(beard, (-.15, -.17, -.07), (.15, .04, .2), vox)
        parts.append(Part(Vb, Fb, hair_mat, W=weights(len(Vb), head=0, jaw=.6 * st(.07, .03, Vb[:, 2]))))
    if f.tilak:                                                # tripundra and a red dot
        for dz in (0, .0115, .023):
            q = front(face, [(t_ * .034, .213 + dz + .003 * (1 - t_ * t_)) for t_ in np.linspace(-1, 1, 9)], .0)
            parts.append(tube(q, [.0015, .0036, .0036, .0015], K.ash, 16, 6, "head", .45, (0, -1, 0)))
        q = front(face, [(0, .224), (0, .226)], .0005)
        parts.append(tube(q, [.0075, .0075], K.red, 4, 12, "head", .45, (0, -1, 0)))
    if f.female:
        parts.append(tube(front(face, [(0, .211), (0, .213)], .0003), [.0062, .0062], K.red, 4, 10, "head", .45, (0, -1, 0)))
        for s in (-1, 1):
            parts.append(flower(np.array([s * .118 * f.wide, -.002, .106]), .010, K.zari, "head", 8, 4))
    if f.veil:                                                 # sari or dupatta drawn over the head
        def veil(p):
            a = comb(p)
            d = core(p) - .026 - .003 * np.sin(a * 7 + 22 * p[..., 1])
            d = smin(d, cap(p, (0, .060, .13), (0, .055, -.05), .105, .135), .05)
            return smax(d, (-.052 + .30 * np.clip(.20 - p[..., 2], 0, 1) - p[..., 1]) * .85, .012)
        Vv, Fv = sculpt(veil, (-.2, -.13, -.075), (.2, .22, .37), vox * 1.4)
        parts.append(Part(Vv, Fv, K.drape, W=weights(len(Vv), head=0, chest=st(.08, -.05, Vv[:, 2]))))
    return parts, E


def place_head(parts, at, s, tilt=0.0):
    for p in parts:
        p.V = p.V * s + at
    return parts


# ---------------------------------------------------------------- hands, arms
def fist(axis, back, side, r=.0145, s=1.0):
    """Hand closed round an upright handle. back: direction the forearm comes from; side: -1 right hand, 1 left."""
    ax = np.asarray(axis, float)
    th = math.atan2(back[1], back[0])
    back = np.asarray(back, float) / np.linalg.norm(back)
    sg = -side
    at = lambda a, rad, z: ax + np.array([rad * math.cos(a), rad * math.sin(a), z])
    fr = .0125 * s
    shapes = []
    for k, z in enumerate((.034, .012, -.010, -.031)):
        L = (3.55, 3.9, 3.8, 3.3)[k]
        pts = [at(th + sg * (.35 + L * t), r + fr * (1.75 - .85 * min(1, t * 2.2)), z * s + .006 * t) for t in np.linspace(0, 1, 9)]
        shapes.append((pts, np.linspace(fr * 1.12, fr * .92, 9)))
    pts = [at(th - sg * (.25 + 1.9 * t), r + fr * (2.0 - 1.0 * min(1, 1.6 * t)), (.018 + .040 * t) * s) for t in np.linspace(0, 1, 7)]
    shapes.append((pts, np.linspace(fr * 1.35, fr * 1.0, 7)))
    c = at(th, r + .021 * s, 0)
    heel = at(th, r + .022, -.008)

    def f(p):
        d = smin(ell(p, c, (.030 * s, .030 * s, .046 * s)), cap(p, heel, heel + back * .055, .029 * s, .0285), .025)
        for q, rad in shapes:
            d = smin(d, chain(p, q, rad), .007)
        return smax(d, -(np.hypot(p[..., 0] - ax[0], p[..., 1] - ax[1]) - r + .001), .003)
    return f, ax - .10, ax + .10, heel + back * .030


def open_hand(wrist, tip, palm, s=1.0, spread=.10, curl=.0):
    """Relaxed or praying hand. wrist to tip gives the direction; palm is the way the palm faces."""
    w, t = np.asarray(wrist, float), np.asarray(tip, float)
    d = (t - w) / np.linalg.norm(t - w)
    n = np.asarray(palm, float)
    n = n - d * (n @ d)
    n /= np.linalg.norm(n)
    x = np.cross(d, n)
    pts = []
    for k in range(4):
        o = (k - 1.5)
        a = w + s * (d * .058 + x * o * .0165)
        L = (.050, .060, .057, .044)[k]
        b = a + s * (d * L * .55 + x * o * L * spread + n * curl * .012)
        pts.append(([a, b, b + s * (d * L * .5 + x * o * L * spread * .6 + n * curl * .026)], [.0110 * s, .0105 * s, .0088 * s]))
    pts.append(([w + s * (d * .018 - x * .024), w + s * (d * .045 - x * .040 + n * .006), w + s * (d * .072 - x * .042 + n * .010)], [.014 * s, .0115 * s, .0095 * s]))

    def f(p):
        q = p - (w + d * .038 * s)
        q = np.stack([q @ x, q @ n, q @ d], -1)
        v = smin(ell(q, (0, 0, 0), (.037 * s, .0185 * s, .046 * s)), cap(p, w - d * .03, w + d * .015, .026 * s, .025 * s), .02)
        for a, r in pts:
            v = smin(v, chain(p, a, r), .008)
        return v
    return f, np.minimum(w, t) - .09 * s, np.maximum(w, t) + .09 * s


def arm_path(S, E, H, n=40):
    """Shoulder, softly rounded elbow, wrist."""
    S, E, H = (np.asarray(v, float) for v in (S, E, H))
    e = E * .86 + (S + H) * .07
    return catmull([S, S * .45 + E * .55, e, E * .5 + H * .5, H], n)


def along(path, V):
    """Nearest position (0..1) of each vertex along a path."""
    out = np.empty(len(V))
    for i in range(0, len(V), 4000):
        out[i:i + 4000] = np.argmin(((V[i:i + 4000, None] - path[None]) ** 2).sum(-1), 1)
    return out / (len(path) - 1)


# ---------------------------------------------------------------- assembling a mesh
def assemble(name, parts, coll=None):
    V = np.vstack([p.V for p in parts])
    W = np.vstack([p.W for p in parts])
    mats, F, M, k = [], [], [], 0
    for p in parts:
        if p.mat not in mats:
            mats.append(p.mat)
        f = np.asarray(p.F) + k
        F += f.tolist()
        M += [mats.index(p.mat)] * len(f)
        k += len(p.V)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", M)
    me.polygons.foreach_set("use_smooth", [True] * len(F))
    me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", V.ravel())
    me.attributes.new("iris", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.vstack([p.iris for p in parts]).ravel())
    me.attributes.new("blush", "FLOAT", "POINT").data.foreach_set("value", np.concatenate([p.blush for p in parts]))
    me.update()
    o = bpy.data.objects.new(name, me)
    if coll is not False:
        (coll or bpy.context.scene.collection).objects.link(o)
    for b, i in B.items():
        g = o.vertex_groups.new(name=b)
        w = np.round(W[:, i], 2)
        for x in np.unique(w[w > 0]):
            g.add(np.nonzero(w == x)[0].tolist(), float(x), "REPLACE")
    o.visible_shadow = True                                    # casts and receives like everything else in the scene
    return o


def rig(name, pivots):
    """Flat skeleton: each bone lies along +Y, so its pose channels are plain offset, rotation and scale about its pivot."""
    a = bpy.data.armatures.new(name)
    o = bpy.data.objects.new(name, a)
    bpy.context.scene.collection.objects.link(o)
    vl = bpy.context.view_layer
    vl.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    for b in BONES:
        e = a.edit_bones.new(b)
        e.head = Vector(pivots.get(b, (0, 0, 0)))
        e.tail = e.head + Vector((0, .1, 0))
        e.roll = 0
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in o.pose.bones:
        p.rotation_mode = "QUATERNION"
    o.hide_render = True
    return o


def bind(mesh, arm):
    m = mesh.modifiers.new("skin", "ARMATURE")
    m.object, m.use_deform_preserve_volume = arm, True


def bake(arm, tracks, first=1):
    """tracks[bone] = (offset Nx3, quaternion Nx4, scale Nx3), written straight into f-curves."""
    act = bpy.data.actions.new(arm.name)
    arm.animation_data_create().action = act
    for b, ch in tracks.items():
        for path, arr in zip(("location", "rotation_quaternion", "scale"), ch):
            if arr is None:
                continue
            arr = np.array(arr, float)
            if path == "rotation_quaternion":
                for i in range(1, len(arr)):
                    if arr[i] @ arr[i - 1] < 0:
                        arr[i] *= -1
            for i in range(arr.shape[1]):
                fc = act.fcurve_ensure_for_datablock(arm, f'pose.bones["{b}"].{path}', index=i)
                n = len(arr)
                fc.keyframe_points.add(n)
                fc.keyframe_points.foreach_set("co", np.c_[np.arange(first, first + n), arr[:, i]].ravel())
                fc.keyframe_points.foreach_set("interpolation", [1] * n)       # linear between frames
                fc.update()


def blinks(n, fps, seed):
    """Lid closure 0..1: a quick close and a softer opening every two to five seconds, sometimes twice in a row."""
    r = np.random.default_rng(seed)
    c, t = np.zeros(n), .4 + r.random() * 2.5
    s = np.arange(n) / fps
    while t < n / fps:
        for k in range(2 if r.random() < .18 else 1):
            q = s - t - k * .30
            c = np.maximum(c, np.where(q < .08, st(0, .08, q), 1 - st(.11, .27, q)) * (q > 0))
        t += 1.9 + r.random() * 3.0
    return c


# ---------------------------------------------------------------- clothes
def cloth_body(prof, fold=0.0, n_fold=11):
    """Lathed torso: elliptical sections (z, rx, ry, centre y), softened, with folds below the belt."""
    from scipy.interpolate import PchipInterpolator
    P = np.array(prof, float)
    fx, fy, fc = (PchipInterpolator(P[:, 0], P[:, i], extrapolate=True) for i in (1, 2, 3))
    z0, z1 = P[0, 0], P[-1, 0]
    tab = np.linspace(z0, z1, 400)
    X, Y, C = fx(tab), fy(tab), fc(tab)

    def f(p):
        z = np.clip(p[..., 2], z0, z1)
        rx, ry, cy = np.interp(z, tab, X), np.interp(z, tab, Y), np.interp(z, tab, C)
        x, y = p[..., 0], p[..., 1] - cy
        a = np.arctan2(y, x)
        w = fold * st(P[0, 0] + .34, P[0, 0], p[..., 2]) if fold else 0
        k = w * np.sin(n_fold * a + 1.3 * np.sin(2 * a)) if fold else 0
        d = (np.sqrt((x / rx) ** 2 + (y / ry) ** 2) - 1) * np.minimum(rx, ry) - k
        return smax(d * .9, np.maximum(z0 - p[..., 2], p[..., 2] - z1), .012)
    return f, (lambda z: (np.interp(z, tab, X), np.interp(z, tab, Y), np.interp(z, tab, C)))


def ring_on(f, z, off, n=72, cy=0.0, wave=None):
    """Closed loop of points on f at height z (a number or one per angle)."""
    a = TAU * np.arange(n) / n
    d = np.stack([np.cos(a), np.sin(a), 0 * a], -1)
    zz = np.broadcast_to(z, (n,)) + (wave(a) if wave else 0)
    o = np.stack([.6 * d[:, 0], cy + .6 * d[:, 1], zz], -1)
    return hit(f, o, -d, off, .6)


def ribbon(f, guide, width, mat, edge, off=.008, waves=3, hang=None, wfn=None, nu=17, nv=56):
    """Stole or sari end: laid on the body, hanging free below the points in 'hang' (front z, back z)."""
    G = catmull(guide, nv)
    u = np.linspace(-.5, .5, nu)
    w = np.broadcast_to(width, (nv,)) if np.ndim(width) < 1 else np.interp(np.linspace(0, 1, nv), np.linspace(0, 1, len(width)), width)
    P = G[:, None] + np.stack([u[None] * w[:, None], 0 * u[None] * w[:, None], 0 * u[None] * w[:, None]], -1)
    P = snap(f, P, off).astype(float)
    if hang:                                                   # cloth falls straight from the fullest point of the body
        top = np.argmax(P[:, nu // 2, 2])
        for i in range(top - 1, -1, -1):
            if G[i, 2] < hang[0]:
                P[i, :, 1] = np.minimum(P[i, :, 1], P[i + 1, :, 1] + .002)
                P[i, :, 0], P[i, :, 2] = P[i + 1, :, 0], G[i, 2]
        for i in range(top + 1, nv):
            if G[i, 2] < hang[1]:
                P[i, :, 1] = np.maximum(P[i, :, 1], P[i - 1, :, 1] - .002)
                P[i, :, 0], P[i, :, 2] = P[i - 1, :, 0], G[i, 2]
    n = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    c = P.mean((0, 1)) * (0, 0, 1)
    n *= np.sign((n * (P - c) * (1, 1, .2)).sum(-1, keepdims=True) + 1e-9)
    P += n * (.0045 * (1 + np.sin(u * TAU * waves)))[None, :, None]
    parts = [Part(P.reshape(-1, 3), grid_faces(nv, nu, False), mat)]
    under = P - n * .005
    parts.append(Part(under.reshape(-1, 3), grid_faces(nv, nu, False, True), mat))
    for k in (0, -1):
        parts.append(tube(P[:, k] - n[:, k] * .002, [.0052, .0052], edge, seg=8, resample=False))
        parts.append(tube(P[k] - n[k] * .002, [.0058, .0058], edge, seg=8, resample=False))
        for q in P[k][::2]:                                    # tassels
            parts.append(tube([q, q + (0, 0, -.022), q + (.002, 0, -.045)], [.0028, .0038, .0012], edge, 7, 6))
    return parts


# ---------------------------------------------------------------- priests
BODY = {   # z, half width, half depth, centre y
    "round": [(.64, .222, .196, -.020), (.78, .222, .204, -.028), (.92, .226, .214, -.040), (1.05, .222, .208, -.044), (1.17, .204, .176, -.024),
              (1.27, .182, .138, -.004), (1.335, .145, .102, .004), (1.385, .085, .070, .008), (1.42, .060, .056, .008)],
    "slim": [(.62, .176, .140, 0), (.78, .162, .126, 0), (.92, .146, .112, 0), (1.05, .144, .112, -.002), (1.17, .156, .118, -.004),
             (1.27, .158, .110, 0), (1.335, .130, .088, .004), (1.385, .078, .066, .008), (1.42, .056, .054, .008)],
    "young": [(.63, .192, .160, -.004), (.78, .182, .150, -.006), (.92, .172, .140, -.010), (1.05, .172, .142, -.012), (1.17, .176, .136, -.010),
              (1.27, .170, .120, -.002), (1.335, .138, .094, .004), (1.385, .082, .068, .008), (1.42, .058, .055, .008)]}
FACES = {
    "round": dict(wide=1.10, long=.94, jaw=1.14, nose=1.22, eye=.032, lid=29, brow=.0085, smile=.013, mouth=.038, open=.011, moustache="bushy", hair="rim", tilak=True),
    "slim": dict(wide=.93, long=1.16, jaw=.86, nose=1.10, eye=.0315, lid=31, brow=.0065, smile=.009, mouth=.031, open=.008, moustache="curl", hair="full", tilak=True, chin=1.15),
    "elder": dict(wide=.97, long=1.06, jaw=.92, nose=1.18, eye=.0295, lid=26, brow=.0095, smile=.011, mouth=.030, open=.008, moustache="bushy", beard=True, hair="short", tilak=True, ears=1.12),
    "young": dict(wide=1.0, long=1.0, jaw=.97, nose=.95, eye=.034, lid=35, brow=.0068, smile=.013, mouth=.034, open=.010, hair="short", tilak=True)}
CAST = ["elder", "round", "slim", "young", "elder", "round", "slim"]        # left to right along the ghat
SHOULDER = {"round": .178, "slim": .152, "young": .166, "elder": .152}
SY, SZ, NECK, HEAD = 0.0, 1.318, 1.405, 1.22
L1, L2 = .285, .265
POLE_R, POLE_L = np.array([-.75, .25, -.9]), np.array([.7, .3, -1])


def elbow(S, H, pole, l1=L1, l2=L2):
    """Two-link reach; both links stretch a little instead of locking straight."""
    d = H - S
    L = np.linalg.norm(d)
    k = max(1, L / ((l1 + l2) * .985))
    l1, l2, u = l1 * k, l2 * k, d / L
    a = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = math.sqrt(max(0, l1 * l1 - a * a))
    p = pole - u * (pole @ u)
    return S + u * a + p / np.linalg.norm(p) * h, k


def make_priest(kind, HR, HL):
    """HR, HL: rest positions of the right and left hand grips."""
    P = []
    body = BODY["slim" if kind == "elder" else kind]
    tors, sect = cloth_body(body, .011, 13)
    smat = dict(round=K.skin_a, slim=K.skin_b, elder=K.skin_c, young=K.skin_a)[kind]
    sx = SHOULDER[kind]
    hm = K.grey if kind == "elder" else K.hair
    hd, eye = make_head(Face(hair_mat=hm, **FACES[kind]), smat)
    # arms: one spline each, sleeve modelled into the kurta, forearm and fist in skin
    arms, sleeves = {}, []
    for side, s, H, pole in (("r", -1, HR, POLE_R), ("l", 1, HL, POLE_L)):
        S = np.array([s * sx, SY, SZ])
        E, _ = elbow(S, H, pole)
        ax = H + (np.array([0, -.022, .01]) if s < 0 else np.array([0, -.02, -.002]))
        f, lo, hi, wrist = fist(ax, E - H, s)
        path = arm_path(S, E, wrist)
        arms[side] = (S, E, H, path)
        V, F = sculpt(f, lo, hi, .0032)
        P.append(Part(V, F, smat, W=weights(len(V), **{f"hand_{side}": 0}), blush=.18 * np.ones(len(V))))
        a = tube(path[13:], [.043, .044, .046, .043, .037, .031, .0285], smat, seg=22, resample=False)
        a.W = arm_weights(a.V, path, side)
        P.append(a)
        k = 23                                                  # sleeve ends just past the elbow
        fat = 1.12 if kind == "round" else 1
        sleeves.append((path[:k], np.interp(np.linspace(0, 1, k), [0, .3, .7, 1], [.066, .064, .060, .066]) * fat, side))
        t = path[k - 1] - path[k - 3]
        t /= np.linalg.norm(t)
        n1 = np.cross(t, (0, 0, 1.0))
        n1 /= np.linalg.norm(n1)
        n2, a_ = np.cross(t, n1), TAU * np.arange(36) / 36
        r_ = sleeves[-1][1][-1]
        for q, rr, m in ((0, .0075, K.zari), (-.016, .0045, K.stole)):
            c = path[k - 1] + t * (r_ * .30 + q)
            rg = tube(c + (np.cos(a_)[:, None] * n1 + np.sin(a_)[:, None] * n2) * r_ * (.985 + (0 if q == 0 else .03)), [rr, rr], m, seg=10, closed=True, resample=False)
            rg.W = arm_weights(rg.V, path, side)
            P.append(rg)

    def one(p, sl):
        path, r, _ = sl
        d = chain(p, path[::2], r[::2])
        t = path[-1] - path[-3]
        t = t / np.linalg.norm(t)
        d = d - .0028 * np.sin(95 * ((p - path[0]) @ t) + 9 * p[..., 0])          # soft creases round the arm
        return smax(d, (p - path[-1]) @ t - r[-1] * .30, .008)

    def kurta(p):
        d = tors(p) - .0022 * np.sin(26 * p[..., 2] + 14 * np.abs(p[..., 0]) + 9 * p[..., 1]) * st(1.0, 1.2, p[..., 2])
        for sl in sleeves:
            d = smin(d, one(p, sl), .038)
        return d
    lo = np.min([a[3][:24].min(0) for a in arms.values()] + [np.array([-.26, -.29, .60])], 0) - .09
    hi = np.max([a[3][:24].max(0) for a in arms.values()] + [np.array([.26, .23, 1.42])], 0) + .09
    V, F = sculpt(kurta, lo, hi, .0068)
    W = trunk_weights(V)
    dt = tors(V.astype(np.float32))
    for sl in sleeves:
        side = sl[2]
        S, E, H, path = arms[side]
        g = st(-.004, .045, dt) * st(0, .05, (V[:, 0] - S[0] * .72) * np.sign(S[0])) * (one(V.astype(np.float32), sl) < .03)
        A = arm_weights(V, path, side)
        W = W * (1 - g[:, None]) + A * g[:, None]
    P.append(Part(V, F, K.kurta, W=W))
    add = lambda part, w=None: (setattr(part, "W", trunk_weights(part.V) if w is None else w), P.append(part))
    # collar, placket and buttons
    a = TAU * np.arange(60) / 60
    rx, ry, cy = sect(1.40)
    for z, r in ((1.402, .0085), (1.389, .0050)):
        q = ring_on(tors, z, .001, 60, cy, lambda a: -.010 * np.maximum(0, -np.sin(a)) ** 2)
        add(tube(q, [r, r], K.zari if r > .006 else K.stole, seg=10, closed=True, resample=False))
    zs = np.linspace(1.385, 1.16, 16)
    for dx in (-.013, .013):
        add(tube(front(tors, np.c_[np.full(16, dx), zs], .001), [.0030, .0030], K.zari, seg=8, resample=False))
    for z in (1.345, 1.285, 1.225):
        add(tube(front(tors, [(0, z), (0, z + .002)], .003), [.0065, .0065], K.zari, 4, 10, flat=.6, up=(0, -1, 0)))
    # hem of the kurta
    a_hem = body[0][0]
    for z, r, m in ((a_hem + .006, .0065, K.zari), (a_hem + .028, .0042, K.stole)):
        add(tube(ring_on(tors, z, .0, 110, sect(z)[2]), [r, r], m, seg=8, closed=True, resample=False))
    # dhoti: lathed, with knife pleats that deepen towards the ankle and a dip between the legs
    m, n = 46, 220
    t = np.linspace(0, 1, m)[:, None]
    a = (TAU * np.arange(n) / n)[None]
    z = .90 - .835 * t
    bx, by, bc = sect(.80)
    out = st(a_hem + .03, a_hem - .16, z)
    rx = bx * (.80 + .13 * out) * (1 - .10 * t) + .042 * t ** 2 * out
    ry = by * (.80 + .13 * out) * (1 - .20 * t) + .040 * t ** 2 * out
    k1 = np.arcsin(np.sin(23 * a + 1.5 * np.sin(2 * a) + .7 * t)) / (math.pi / 2)
    pl = (.003 + .013 * t * out) * k1 + .004 * t * np.sin(5 * a + 3 * t)
    dip = 1 - .20 * st(.25, 1, t) * (np.exp(-((a - 1.5 * math.pi) / .30) ** 2) + .8 * np.exp(-((a - .5 * math.pi) / .34) ** 2))
    V = np.stack([(rx + pl) * dip * np.cos(a), bc * (1 - t) + (ry + pl) * dip * np.sin(a), z + (.010 * np.sin(5 * a + 1) + .006 * k1) * t], -1).reshape(-1, 3)
    F = grid_faces(m, n, flip=True)
    row = np.repeat(np.arange(m - 1), n)
    add(Part(V, F[row < m - 5], K.dhoti))
    add(Part(V, F[(row >= m - 5) & (row != m - 2)], K.zari))
    add(Part(V, F[row == m - 2], K.stole))
    dh = V.reshape(m, n, 3)
    # pleated front fan
    nu = 45
    uu = np.linspace(-1, 1, nu)[None]
    tt = np.linspace(0, 1, 30)[:, None]
    zz = a_hem + .03 - (a_hem - .085) * tt
    yy = np.interp(-zz[:, 0], -dh[:, 0, 2], dh[..., 1].min(1))[:, None]
    fan = np.stack([(.042 + .062 * tt) * uu, yy - .010 * st(0, .25, tt) + .012 * (1 - st(0, .25, tt)) + .030 * uu ** 2 - .009 * np.arcsin(np.sin(uu * 17)) / 1.57 * (.4 + tt), zz + .035 * uu ** 2 * tt], -1)
    ff = grid_faces(30, nu, False)
    r_ = np.repeat(np.arange(29), nu - 1)
    add(Part(fan.reshape(-1, 3), ff[r_ < 26], K.dhoti))
    add(Part(fan.reshape(-1, 3), ff[r_ >= 26], K.zari))
    # waist sash: three soft twisted bands, a knot and two tails
    zb = .915 if kind == "round" else .955
    for j, dz in enumerate((-.022, 0, .022)):
        q = ring_on(tors, zb + dz, .008, 90, sect(zb)[2], lambda a, j=j: .010 * np.sin(2 * a + j * 2.1) - (.018 * np.maximum(0, -np.sin(a)) if kind == "round" else 0))
        add(tube(q, [.0165, .0165], K.stole, seg=12, closed=True, resample=False))
    kn = front(tors, [(-.085, zb - .012)], .022)[0]
    fk = lambda p: smin(ell(p, kn, (.034, .024, .028)), ell(p, kn + (.012, -.008, .004), (.018, .022, .030)), .012)
    V, F = sculpt(fk, kn - .06, kn + .06, .005)
    add(Part(V, F, K.stole))
    for dx, L in ((-.018, .24), (.020, .20)):
        q = np.array([kn + (dx * u_, -.006 - .012 * u_, -L * u_) for u_ in np.linspace(0, 1, 5)])
        add(tube(q, [.012, .020, .024, .027, .029], K.stole, 20, 14, flat=.30, up=(0, -1, 0)))
        add(tube(q[-1] + np.array([(-.028, 0, 0), (0, 0, -.002), (.028, 0, 0)]), [.006, .006], K.zari, 8, 8))
    # stole over the left shoulder
    def shell(p):
        return smin(kurta(p), cap(p, (0, .012, 1.36), (0, .012, 1.46), .066, .064), .02)
    by_ = body[3][2] + .10
    guide = [(.085, -by_, .70), (.088, -by_, .84), (.092, -by_, .98), (.096, -by_, 1.12), (.100, -.20, 1.25), (.104, -.12, 1.36), (.108, .0, 1.42),
             (.106, .12, 1.36), (.102, .20, 1.24), (.100, .24, 1.10), (.098, .25, .94), (.096, .25, .78)]
    for q in ribbon(shell, guide, [.150, .150, .145, .125, .115, .125, .145, .150], K.stole, K.zari, .009, 3, (1.10, 1.15)):
        add(q)
    # marigold mala
    m_ = 46
    a = TAU * np.arange(m_) / m_
    up = np.cos(a)
    chest = lambda p: smin(tors(p), cap(p, (0, .012, 1.36), (0, .012, 1.46), .066, .064), .02)
    q = np.stack([.108 * np.sin(a) * (1 + .1 * up), np.where(up > .55, .12 * (up - .55) / .45, -.30), 1.245 + .165 * up], -1)
    q = snap(chest, q, .028)
    for j, c in enumerate(q):
        add(flower(c, .0225 if j % 4 else .025, K.petal if j % 4 else K.red, turn=j * 1.7))
    c = q[m_ // 2]
    for dz, r in ((-.036, .030), (-.076, .024)):
        add(flower(c + (0, -.004, dz), r, K.petal if r > .025 else K.red, n=14, m=7))
    # bare feet with toes
    for s, side in ((-1, "r"), (1, "l")):
        x0 = s * (.092 if kind != "round" else .104)
        def foot(p, s=s, x0=x0):
            q = np.stack([(p[..., 0] - x0) * s, p[..., 1], p[..., 2]], -1)
            d = smin(ell(q, (0, .045, .036), (.040, .050, .040)), ell(q, (.006, -.075, .026), (.052, .070, .030)), .05)
            d = smin(d, cap(q, (0, .035, .05), (0, .030, .24), .040, .046), .03)
            for k_, (tx, ty, tr) in enumerate(((-.030, -.142, .0195), (-.004, -.148, .0145), (.018, -.141, .0135), (.037, -.130, .0125), (.053, -.115, .0115))):
                d = smin(d, ell(q, (tx, ty, tr * .92), (tr, tr * 1.35, tr * .95)), .008)
            return smax(d, .002 - p[..., 2], .004)
        V, F = sculpt(foot, (x0 - .09, -.19, -.01), (x0 + .09, .12, .23), .0045)
        P.append(Part(V, F, smat, f"foot_{side}"))
    at = np.array([0, -.004, NECK])
    P += place_head(hd, at, HEAD)
    piv = dict(root=(0, 0, 0), hips=(0, 0, .92), chest=(0, 0, 1.08), head=at + (0, .015, .02), jaw=at + np.array([0, 0, .1]) * HEAD, brow=at + np.array([0, -.1, .21]) * HEAD,
               foot_r=(-.095, -.10, 0), foot_l=(.095, -.10, 0))
    for side, s in (("r", -1), ("l", 1)):
        piv[f"eye_{side}"] = piv[f"lid_{side}"] = at + eye * (s, 1, 1) * HEAD
        S, E, H, _ = arms[side]
        piv[f"upper_{side}"], piv[f"fore_{side}"], piv[f"hand_{side}"] = S, E, H
    piv = {k: np.asarray(v, float) for k, v in piv.items()}
    return P, piv


def arm_weights(V, path, side):
    u = along(path, V)
    e = st(.36, .60, u)                                        # wide, soft elbow
    h = st(.90, 1.0, u) * .7
    return weights(len(V), **{f"upper_{side}": 0, f"fore_{side}": e * (1 - h), f"hand_{side}": h})


def trunk_weights(V):
    z = V[:, 2]
    chest = st(.94, 1.16, z)
    root = st(.82, .06, z)                                     # cloth follows the hips less and less towards the planted feet
    return weights(len(V), hips=0, chest=chest, root=root)


def qa(axis, a):
    return Quaternion(axis, a)


def frame_of(d, pole):
    d = d / np.linalg.norm(d)
    n = np.cross(d, pole)
    n /= np.linalg.norm(n)
    return np.stack([d, n, np.cross(d, n)], 1)


def animate_priest(arm, piv, hands, w, ts, seed, fps):
    """hands[side] = [(position, quaternion)] per frame; w = phase of the aarti circle; ts = seconds."""
    n = len(ts)
    T = {b: ([], [], []) for b in BONES if b != "root"}

    def put(b, pos, q, s=(1, 1, 1)):
        T[b][0].append(np.asarray(pos) - piv[b])
        T[b][1].append(list(q))
        T[b][2].append(s)
    r = np.random.default_rng(seed)
    p1, p2, p3 = r.random(3) * TAU
    bl = blinks(n, fps, seed + 90)
    f = lambda q, v: np.array(q @ Vector(v))
    rest = {}
    for side, pole in (("r", POLE_R), ("l", POLE_L)):
        S, E, H = (piv[f"{b}_{side}"] for b in ("upper", "fore", "hand"))
        rest[side] = (frame_of(E - S, H - S), frame_of(H - E, H - S), pole)
    for i in range(n):
        t, a = ts[i], w[i]
        lag = a - .55                                          # the upper body trails the hands a little
        sh = math.sin(a - .25)                                 # weight moves from foot to foot with the circle
        # squash as the weight lands, stretch as the lamp rises
        sq = .012 * math.cos(2 * (a - .25)) + .006 * math.cos(a)
        hp = piv["hips"] + (.030 * sh, .006 * math.sin(2 * a + p1), .007 * math.cos(2 * (a - .25)) - .007)
        hq = qa((0, 0, 1), .07 * math.sin(lag)) @ qa((0, 1, 0), -.030 * sh)
        put("hips", hp, hq, (1 - .6 * sq, 1 - .6 * sq, 1 + sq))
        br = math.sin(TAU * t / 3.7 + p2)                      # breath
        cq = hq @ qa((0, 0, 1), .06 * math.sin(lag - .2)) @ qa((0, 1, 0), .052 * math.sin(lag)) @ qa((1, 0, 0), .035 + .012 * br)
        cp = hp + f(hq, piv["chest"] - piv["hips"]) + (0, 0, .16 * sq)
        put("chest", cp, cq, (1 + .010 * br - .4 * sq, 1 + .022 * br - .4 * sq, 1 + .006 * br + .5 * sq))
        # the head follows the flame, late and softly, with a small bob on every bell stroke
        hpv = cp + f(cq, piv["head"] - piv["chest"]) + (0, 0, .003 * br + .08 * sq)
        bob = .5 * math.sin(TAU * 3.1 * t / 2 - .6)
        hdq = (qa((0, 0, 1), -.10 + .13 * math.sin(lag - .15)) @ qa((1, 0, 0), .02 + .045 * math.cos(lag) + .014 * bob)
               @ qa((0, 1, 0), .045 * math.sin(lag - .7) + .012 * math.sin(t * .9 + p3)))
        put("head", hpv, hdq, (1 - .4 * sq, 1 - .4 * sq, 1 + .8 * sq))
        on = lambda b: hpv + f(hdq, piv[b] - piv["head"])
        sing = max(0, math.sin(t * 5.1 + p1) * .6 + math.sin(t * 8.3 + p2) * .5) * st(-.2, .5, math.sin(t * .8 + p3))   # chanting
        put("jaw", on("jaw") + f(hdq, (0, .002 * sing, -.0085 * sing)), hdq)
        put("brow", on("brow") + f(hdq, (0, 0, .0035 * math.sin(t * .8 + p3) + .002 * sing - .004 * bl[i])), hdq)
        for side in "rl":
            gz = hdq @ qa((0, 0, 1), -.10 + .10 * math.sin(a)) @ qa((1, 0, 0), -.03 - .06 * math.cos(a))
            put(f"eye_{side}", on(f"eye_{side}"), gz)
            put(f"lid_{side}", on(f"lid_{side}"), hdq @ qa((1, 0, 0), math.radians(74) * bl[i] - .05 * math.cos(a) * (1 - bl[i])))
            S = cp + f(cq, piv[f"upper_{side}"] - piv["chest"])
            H, q = hands[side][i]
            H = np.asarray(H)
            R1, R2, pole = rest[side]
            E, k = elbow(S, H, pole)
            put(f"upper_{side}", S, Matrix((frame_of(E - S, H - S) @ R1.T).tolist()).to_quaternion(), (k,) * 3)
            put(f"fore_{side}", E, Matrix((frame_of(H - E, H - S) @ R2.T).tolist()).to_quaternion(), (k,) * 3)
            put(f"hand_{side}", H, q)
            s = -1 if side == "r" else 1
            lift = max(0, -s * sh - .35)                       # the unloaded heel comes up
            put(f"foot_{side}", piv[f"foot_{side}"], qa((1, 0, 0), .16 * lift))
    bake(arm, T)


# ---------------------------------------------------------------- crowd
def crowd_person(v, sit, pose, female, veil, face, body, hair):
    """One seated or standing figure in the plain colours that the instancer varies."""
    P = []
    f = Face(female=female, veil=veil, hair=hair, hair_mat=K.hairs, **face)
    hd, eye = make_head(f, K.skins, .0085, False)
    w, bel = body
    z0 = .06 if sit else .80
    if sit:
        prof = [(.05, .175 * w, .150 * bel, 0), (.16, .172 * w, .150 * bel, -.010), (.28, .152 * w, .136 * bel, -.012), (.40, .158 * w, .122, -.004),
                (.475, .152 * w, .104, 0), (.525, .105, .080, .004), (.565, .058, .056, .006)]
        nz, sz, sx = .560, .468, .152 * w
    else:
        prof = [(.62, .182 * w, .148 * bel, 0), (.80, .176 * w, .148 * bel, -.006), (.98, .158 * w, .138 * bel, -.010), (1.12, .158 * w, .122, -.004),
                (1.24, .158 * w, .108, 0), (1.30, .110, .082, .004), (1.345, .058, .056, .006)]
        nz, sz, sx = 1.335, 1.235, .154 * w
    tors, sect = cloth_body(prof, .006, 10)
    y0 = nz - .56                                              # poses are written for the seated figure
    arms = []
    for s, side in ((-1, "r"), (1, "l")):
        S = np.array([s * sx, 0, sz])
        if pose == "pray":
            Wr, tip, palm, E = (s * .016, -.232, .385 + y0), (s * .012, -.262, .49 + y0), (-s, 0, 0), (s * .235 * w, -.100, .285 + y0)
        elif pose == "clap":
            Wr, tip, palm, E = (s * .070, -.235, .40 + y0), (s * .045, -.285, .49 + y0), (-s, 0, .1), (s * .245 * w, -.095, .295 + y0)
        elif pose == "phone" and s > 0:
            Wr, tip, palm, E = (.085, -.285, .52 + y0), (.080, -.300, .62 + y0), (-.3, -1, 0), (.215 * w, -.165, .355 + y0)
        elif sit:
            Wr, tip, palm, E = (s * .185, -.195, .185), (s * .165, -.285, .165), (0, 0, -1), (s * .250 * w, -.055, .265)
        else:
            Wr, tip, palm, E = (s * .205 * w, -.075, .83), (s * .200 * w, -.090, .73), (-s, 0, 0), (s * .238 * w, -.005, 1.03)
        path = arm_path(S, E, Wr, 28)
        arms.append((side, path))
        fh, lo, hi = open_hand(Wr, tip, palm, 1.12, .10, .3 if pose != "pray" else 0)
        V, F = sculpt(fh, lo, hi, .0075)
        P.append(Part(V, F, K.skins, "chest"))
        q = tube(path[9:], [.040, .040, .036, .031, .028], K.skins, seg=12, resample=False, bone="chest")
        P.append(q)
        if female:                                             # bangles
            t = path[-1] - path[-3]
            t /= np.linalg.norm(t)
            n1 = np.cross(t, (.3, .2, 1.0))
            n1 /= np.linalg.norm(n1)
            n2, a = np.cross(t, n1), TAU * np.arange(14) / 14
            for k in (3, 4):
                P.append(tube(path[-k] + (np.cos(a)[:, None] * n1 + np.sin(a)[:, None] * n2) * .034, [.0045, .0045], K.zari, seg=6, closed=True, resample=False, bone="chest"))
        t = path[13] - path[11]
        t /= np.linalg.norm(t)
        n1 = np.cross(t, (.3, .2, 1.0))
        n1 /= np.linalg.norm(n1)
        n2, a = np.cross(t, n1), TAU * np.arange(18) / 18
        P.append(tube(path[12] + t * .014 + (np.cos(a)[:, None] * n1 + np.sin(a)[:, None] * n2) * .054, [.0062, .0062], K.drape, seg=6, closed=True, resample=False, bone="chest"))

    def shape(p):
        d = tors(p)
        for _, path in arms:
            q = chain(p, path[:13:2], np.interp(np.linspace(0, 1, 7), [0, 1], [.058, .055]))
            t = path[12] - path[10]
            t = t / np.linalg.norm(t)
            d = smin(d, smax(q, (p - path[12]) @ t - .018, .008), .035)
        if sit:
            q = np.stack([np.abs(p[..., 0]), p[..., 1], p[..., 2]], -1)
            g = smin(cap(q, (.085, .0, .105), (.262, -.125, .088), .108, .082), cap(q, (.262, -.125, .082), (.02, -.235, .062), .080, .060), .04)
            g = smin(g, ell(p, (0, .02, .07), (.21 * w, .165 * bel, .085)), .05)
            if female:
                g = smin(g, ell(p, (0, -.105, .045), (.325, .215, .072)), .06)
            g = g - .0045 * np.sin(48 * p[..., 0] + 30 * p[..., 1] * np.sign(p[..., 0]) + 3 * np.sin(20 * p[..., 1])) * st(.24, .10, p[..., 2])
            d = smin(d, g, .045)
            d = smax(d, .002 - p[..., 2], .006)
        return d
    lo, hi = ((-.40, -.36, -.01), (.40, .24, .60)) if sit else ((-.34, -.30, .58), (.34, .24, 1.38))
    V, F = sculpt(shape, lo, hi, .0125)
    up = lambda z: st(.12, .36, z) if sit else st(.85, 1.10, z)
    P.append(Part(V, F, K.cloth, W=weights(len(V), root=0, chest=up(V[:, 2]))))
    add = lambda q: (setattr(q, "W", weights(len(q.V), root=0, chest=up(q.V[:, 2]))), P.append(q))
    if sit:                                                    # toes peeping out of the folded legs
        for s in (-1, 1):
            V, F = sculpt(lambda p: smin(ell(p, (s * .085, -.262, .040), (.066, .034, .030)), ell(p, (s * .145, -.272, .036), (.022, .024, .020)), .02),
                          (s * .085 - .11, -.33, -.005), (s * .085 + .11, -.2, .1), .010)
            P.append(Part(V, F, K.skins, "root"))
    else:
        m, n = 26, 84
        t, a = np.linspace(0, 1, m)[:, None], (TAU * np.arange(n) / n)[None]
        bx, by, _ = sect(.72)
        k1 = np.arcsin(np.sin(15 * a + 1.2 * np.sin(2 * a))) / (math.pi / 2)
        fl = .035 if female else .004
        r = 1 + (.004 + .014 * t) * k1 / .15
        dip = 1 - (.06 if female else .24) * st(.15, 1, t) * (np.exp(-((a - 1.5 * math.pi) / .32) ** 2) + np.exp(-((a - .5 * math.pi) / .32) ** 2))
        V = np.stack([(bx * .93 + fl * t) * r * dip * np.cos(a), (by * .93 * (1 - .12 * t) + fl * t) * r * dip * np.sin(a), np.broadcast_to(.84 - .775 * t, (m, n))], -1).reshape(-1, 3)
        F = grid_faces(m, n, flip=True)
        row = np.repeat(np.arange(m - 1), n)
        add(Part(V, F[row < m - 3], K.cloth if female else K.dhoti))
        add(Part(V, F[row >= m - 3], K.drape))
        for s in (-1, 1):
            V, F = sculpt(lambda p: smin(ell(p, (s * .085, -.055, .032), (.046, .095, .034)), cap(p, (s * .085, .02, .04), (s * .085, .02, .16), .036, .040), .03),
                          (s * .085 - .07, -.17, -.005), (s * .085 + .07, .08, .17), .010)
            P.append(Part(V, F, K.skins, "root"))
    shell = lambda p: smin(shape(p), cap(p, (0, .010, nz - .03), (0, .010, nz + .05), .064, .062), .02)
    # sari end across the chest, or a gamchha round the neck
    base = nz - .56
    if female:
        guide = [(-.10, -.24, .22 + base), (-.04, -.25, .33 + base), (.05, -.22, .44 + base), (.10, -.10, .53 + base), (.105, .02, .57 + base), (.10, .13, .50 + base), (.09, .20, .36 + base), (.085, .22, .20 + base)]
        for q in ribbon(shell, guide, [.14, .15, .14, .11, .12, .15, .17], K.drape, K.zari, .008, 2, None, nu=11, nv=30):
            add(q)
    elif v % 2 == 0:
        for s in (-1, 1):
            guide = [(s * .070, -.24, .22 + base), (s * .074, -.24, .34 + base), (s * .078, -.18, .46 + base), (s * .080, -.06, .555 + base), (s * .060, .06, .575 + base), (s * .012, .11, .555 + base)]
            for q in ribbon(shell, guide, [.075, .075, .065, .06, .05], K.drape, K.zari, .008, 1, (.36 + base, -9), nu=7, nv=26):
                add(q)
    else:
        q = ring_on(tors, nz - .018, .001, 30, .006, lambda a: -.010 * np.maximum(0, -np.sin(a)) ** 2)
        add(tube(q, [.0075, .0075], K.drape, seg=8, closed=True, resample=False))
    if pose == "phone":
        c = np.array([.082, -.318, .60 + y0])
        for h_, mat_ in (((.040, .0055, .078), K.dark), ((.036, .0012, .070), K.phone)):
            off = 0 if mat_ is K.dark else .0062
            V = np.array([(x, y + off, z) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)], float)
            V = np.array([(x * h_[0], (y - off) * h_[1] + off, z * h_[2]) for x, y, z in V]) + c
            P.append(Part(V, np.array([(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]), mat_, "chest"))
    at, hs = np.array([0, -.006, nz]), 1.22
    P += place_head(hd, at, hs)
    piv = dict(chest=(0, 0, .12 if sit else .9), head=at + (0, .015, .02), jaw=at + np.array([0, 0, .1]) * hs, brow=at + np.array([0, -.1, .21]) * hs)
    for side, s in (("r", -1), ("l", 1)):
        piv[f"eye_{side}"] = piv[f"lid_{side}"] = at + eye * (s, 1, 1) * hs
    return P, {k: np.asarray(q, float) for k, q in piv.items()}


def animate_crowd(arm, piv, n, fps, seed):
    """Breathing, a soft sway to the chant, head bob and blinks. The instancer adds a different slow lean for every person."""
    r = np.random.default_rng(seed)
    p = r.random(6) * TAU
    bl = blinks(n, fps, seed + 40)
    T = {b: ([], [], []) for b in piv}
    f = lambda q, v: np.array(q @ Vector(v))

    def put(b, pos, q, s=(1, 1, 1)):
        T[b][0].append(np.asarray(pos) - piv[b])
        T[b][1].append(list(q))
        T[b][2].append(s)
    for i in range(n):
        t = i / fps
        br, sw = math.sin(TAU * t / 3.9 + p[0]), math.sin(TAU * t / 3.2 + p[1])
        sq = .008 * math.cos(2 * (TAU * t / 3.2 + p[1]))
        cq = qa((0, 1, 0), .035 * sw) @ qa((1, 0, 0), .015 * br)
        cp = piv["chest"] + (.008 * sw, 0, 0)
        put("chest", cp, cq, (1 + .012 * br - .5 * sq, 1 + .026 * br - .5 * sq, 1 + .006 * br + sq))
        hq = cq @ qa((0, 0, 1), .16 * math.sin(t * .55 + p[2])) @ qa((1, 0, 0), .05 * math.sin(TAU * t / 1.6 + p[3])) @ qa((0, 1, 0), -.05 * sw)
        hp = cp + f(cq, piv["head"] - piv["chest"]) + (0, 0, .003 * br + .4 * sq)
        put("head", hp, hq)
        on = lambda b: hp + f(hq, piv[b] - piv["head"])
        sing = max(0, math.sin(t * 5.0 + p[4])) * .8
        put("jaw", on("jaw") + f(hq, (0, 0, -.007 * sing)), hq)
        put("brow", on("brow") + f(hq, (0, 0, .003 * math.sin(t * .7 + p[5]))), hq)
        for s in "rl":
            put(f"eye_{s}", on(f"eye_{s}"), hq @ qa((0, 0, 1), .16 * math.sin(t * .4 + p[5])))
            put(f"lid_{s}", on(f"lid_{s}"), hq @ qa((1, 0, 0), math.radians(74) * bl[i]))
    bake(arm, T)


def crowd_protos(sit, stand, frames, fps):
    """Two people for every pose the scene places: 8 seated, 6 standing."""
    A = dict(wide=1.06, jaw=1.08, nose=1.12, smile=.012, moustache="bushy", brow=.008)
    A2 = dict(wide=.96, long=1.10, jaw=.90, nose=1.05, lid=31, moustache="pencil")
    A3 = dict(nose=.95, eye=.033, lid=34, smile=.013)
    G = dict(wide=.97, jaw=.90, nose=.80, eye=.034, lid=34, brow=.005, mouth=.029, smile=.012, open=.007)
    G2 = dict(wide=1.05, jaw=1.02, nose=.88, eye=.033, lid=32, brow=.0055, mouth=.031, smile=.013, open=.009)
    seated = [("lap", 0, 0, A, (1.12, 1.22), "short"), ("lap", 1, 0, G, (.92, 1.0), "bun"), ("pray", 1, 0, G2, (1.05, 1.12), "bun"), ("pray", 0, 0, A2, (.95, .95), "full"),
              ("lap", 1, 1, G2, (1.02, 1.1), "bun"), ("pray", 1, 1, G, (.92, 1.0), "bun"), ("phone", 0, 0, A3, (1.0, 1.0), "full"), ("clap", 0, 0, A, (1.06, 1.15), "rim")]
    upright = [("side", 0, 0, A2, (.96, .95), "short"), ("clap", 0, 0, A, (1.12, 1.2), "rim"), ("pray", 1, 1, G, (.92, 1.0), "bun"), ("pray", 1, 0, G2, (1.02, 1.1), "bun"),
               ("side", 0, 0, A3, (1.02, 1.05), "full"), ("pray", 0, 0, A, (1.05, 1.1), "short")]
    for lst, coll, s in ((seated, sit, True), (upright, stand, False)):
        for v, (pose, fem, veil, face, body, hair) in enumerate(lst):
            nm = f"{v:02d}_{'sit' if s else 'stand'}"
            P, piv = crowd_person(v, s, pose, bool(fem), bool(veil), face, body, hair)
            o = assemble(nm, P, coll)
            a = rig("rig_" + nm, piv)
            bind(o, a)
            animate_crowd(a, piv, frames, fps, 300 + v + 50 * s)


def pick(old):
    """Two looks for each pose that the scene chose."""
    old = np.asarray(old)
    return 2 * old + rng.integers(0, 2, old.shape)
