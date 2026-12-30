"""Banaras ghat, evening aarti. Builds the whole scene procedurally in Blender (bpy)."""
import math
import numpy as np
import bpy
from mathutils import Matrix, Vector, Quaternion, noise as mnoise

FPS, FRAMES = 24, 480
SHOTS = [(1, 144), (145, 264), (265, 360), (361, 480)]
PRIESTS_X = [-12, -8, -4, 0, 4, 8, 12]
PY, PZ = 2.2, 1.0          # priest platform centre / top
rng = np.random.default_rng(11)
TAU = 2 * math.pi


# ---------------------------------------------------------------- node helpers
def link(nt, a, b):
    nt.links.new(a, b)


def new_mat(name):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return m, nt, out


def rgb(c):
    return (*c, 1)


def random_ramp(nt, colours):
    info = nt.nodes.new("ShaderNodeObjectInfo")
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = "CONSTANT"
    e = r.color_ramp.elements
    while len(e) < len(colours):
        e.new(0.5)
    for i, c in enumerate(colours):
        e[i].position = i / len(colours)
        e[i].color = rgb(c)
    link(nt, info.outputs["Random"], r.inputs[0])
    return r.outputs[0]


def pbr(name, tex, size, tint=(1, 1, 1), metal=0, bump=1.0, colours=None, rough=1.0, sheen=0):
    """Principled BSDF fed by albedo/roughness/normal maps, box-projected. size = metres per tile."""
    m, nt, out = new_mat(name)
    N = nt.nodes
    b = N.new("ShaderNodeBsdfPrincipled")
    tc, mp = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    link(nt, tc.outputs["Object"], mp.inputs[0])
    img = {}
    for k in ("albedo", "rough", "normal"):
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(f"{TEX}/{tex}_{k}.png", check_existing=True)
        if k != "albedo":
            t.image.colorspace_settings.name = "Non-Color"
        t.projection, t.projection_blend = "BOX", .25
        link(nt, mp.outputs[0], t.inputs[0])
        img[k] = t.outputs[0]
    mul = N.new("ShaderNodeVectorMath")
    mul.operation = "MULTIPLY"
    link(nt, img["albedo"], mul.inputs[0])
    if colours:
        link(nt, random_ramp(nt, colours), mul.inputs[1])
    else:
        mul.inputs[1].default_value = tint
    link(nt, mul.outputs[0], b.inputs["Base Color"])
    rm = N.new("ShaderNodeMath")
    rm.operation = "MULTIPLY"
    rm.inputs[1].default_value = rough
    link(nt, img["rough"], rm.inputs[0])
    link(nt, rm.outputs[0], b.inputs["Roughness"])
    nm = N.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = bump
    link(nt, img["normal"], nm.inputs["Color"])
    link(nt, nm.outputs[0], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = metal
    b.inputs["Sheen Weight"].default_value = sheen
    link(nt, b.outputs[0], out.inputs[0])
    return m


def plain(name, col, rough=.6, sss=0, colours=None):
    m, nt, out = new_mat(name)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = rgb(col)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Radius"].default_value = (.02, .008, .004)
    if colours:
        link(nt, random_ramp(nt, colours), b.inputs["Base Color"])
    link(nt, b.outputs[0], out.inputs[0])
    return m


def glow(name, col, strength, sample=False, colours=None):
    m, nt, out = new_mat(name)
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = rgb(col)
    e.inputs[1].default_value = strength
    if colours:
        link(nt, random_ramp(nt, colours), e.inputs[0])
    link(nt, e.outputs[0], out.inputs[0])
    m.cycles.emission_sampling = "AUTO" if sample else "NONE"
    return m


def flame_mat():
    m, nt, out = new_mat("flame")
    N = nt.nodes
    tc, sep = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeSeparateXYZ")
    link(nt, tc.outputs["Generated"], sep.inputs[0])
    r = N.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements
    e[0].position, e[0].color = 0, (.25, .12, .25, 1)
    e[1].position, e[1].color = 1, (1, .16, .01, 1)
    for p, c in ((.18, (1, .42, .08, 1)), (.42, (1, .66, .25, 1)), (.72, (1, .42, .07, 1))):
        x = e.new(p)
        x.color = c
    link(nt, sep.outputs[2], r.inputs[0])
    em, lw, mx = N.new("ShaderNodeEmission"), N.new("ShaderNodeLayerWeight"), N.new("ShaderNodeMix")
    em.inputs[1].default_value = 11
    mx.data_type = "RGBA"
    lw.inputs[0].default_value = .4
    link(nt, lw.outputs["Facing"], mx.inputs[0])
    link(nt, r.outputs[0], mx.inputs[6])
    mx.inputs[7].default_value = (.55, .10, .008, 1)
    link(nt, mx.outputs[2], em.inputs[0])
    link(nt, em.outputs[0], out.inputs[0])
    m.cycles.emission_sampling = "NONE"
    return m


def water_mat():
    m, nt, out = new_mat("ganga")
    N = nt.nodes
    b = N.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (.010, .017, .018, 1)
    b.inputs["Roughness"].default_value = .045
    b.inputs["IOR"].default_value = 1.33
    b.inputs["Specular IOR Level"].default_value = .8
    tc = N.new("ShaderNodeTexCoord")
    prev = None
    for scale, dist, speed, stretch in ((.55, .10, .22, (1, 1.7, 1)), (2.6, .022, .55, (1, 1.5, 1)), (9, .0045, 1.1, (1, 1, 1))):
        mp, n, bp = N.new("ShaderNodeMapping"), N.new("ShaderNodeTexNoise"), N.new("ShaderNodeBump")
        mp.inputs["Scale"].default_value = stretch
        link(nt, tc.outputs["Object"], mp.inputs[0])
        n.noise_dimensions = "4D"
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 1
        link(nt, mp.outputs[0], n.inputs["Vector"])
        animate_linear(n.inputs["W"], speed)
        bp.inputs["Strength"].default_value = 1
        bp.inputs["Distance"].default_value = dist
        link(nt, n.outputs[0], bp.inputs["Height"])
        if prev:
            link(nt, prev, bp.inputs["Normal"])
        prev = bp.outputs[0]
    link(nt, prev, b.inputs["Normal"])
    link(nt, b.outputs[0], out.inputs[0])
    return m


def animate_linear(sock, per_second):
    d = sock.driver_add("default_value").driver
    d.expression = f"frame*{per_second / FPS}"


def smoke_mat():
    m, nt, out = new_mat("dhoop_smoke")
    N = nt.nodes
    tc, mp, n = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeMapping"), N.new("ShaderNodeTexNoise")
    link(nt, tc.outputs["UV"], mp.inputs[0])
    d = mp.inputs["Location"].driver_add("default_value", 1).driver
    d.expression = f"-frame*{.32 / FPS}"
    mp.inputs["Scale"].default_value = (1.3, .9, 1)
    n.noise_dimensions = "4D"
    n.inputs["Scale"].default_value = 2.6
    n.inputs["Detail"].default_value = 4
    n.inputs["Distortion"].default_value = 1.3
    link(nt, mp.outputs[0], n.inputs["Vector"])
    animate_linear(n.inputs["W"], .25)
    sep = N.new("ShaderNodeSeparateXYZ")
    link(nt, tc.outputs["UV"], sep.inputs[0])

    def math_(op, a, b=None, c=None):
        x = N.new("ShaderNodeMath")
        x.operation = op
        x.use_clamp = op == "MULTIPLY_ADD"
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                x.inputs[i].default_value = v
            else:
                link(nt, v, x.inputs[i])
        return x.outputs[0]
    dens = math_("MULTIPLY_ADD", n.outputs[0], 3.2, -1.45)
    dx = math_("ABSOLUTE", math_("SUBTRACT", sep.outputs[0], .5))
    side = math_("MULTIPLY_ADD", dx, -2.4, 1.05)
    top = math_("MULTIPLY_ADD", sep.outputs[1], -1.05, 1.0)
    bot = math_("MULTIPLY_ADD", sep.outputs[1], 8, 0)
    a = dens
    for k in (side, side, top, bot, 1.0):
        a = math_("MULTIPLY", a, k)
    tr, df, tl, ad, mx = (N.new("ShaderNodeBsdf" + k) for k in ("Transparent", "Diffuse", "Translucent")).__iter__(), None, None, None, None
    tr, df, tl = list(tr)
    ad, mx = N.new("ShaderNodeMixShader"), N.new("ShaderNodeMixShader")
    for s in (df, tl):
        s.inputs[0].default_value = (.85, .82, .8, 1)
    link(nt, df.outputs[0], ad.inputs[1])
    link(nt, tl.outputs[0], ad.inputs[2])
    link(nt, a, mx.inputs[0])
    link(nt, tr.outputs[0], mx.inputs[1])
    link(nt, ad.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs[0])
    return m


# ---------------------------------------------------------------- mesh helpers
def mesh_obj(name, verts, faces, mats, coll=None, smooth=False, face_mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
        me.materials.append(m)
    if face_mat is not None:
        me.polygons.foreach_set("material_index", face_mat)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new(name, me)
    if coll is not False:
        (coll or bpy.context.scene.collection).objects.link(o)
    return o


def boxes(name, bs, mat, coll=None, bevel=.02):
    """bs = [(x0,x1,y0,y1,z0,z1)]"""
    V, F = [], []
    for x0, x1, y0, y1, z0, z1 in bs:
        k = len(V)
        V += [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        F += [[k + i for i in f] for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))]
    o = mesh_obj(name, V, F, mat, coll)
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width, b.segments = bevel, 2
    return o


def loft(name, rings, mat, coll=None, smooth=True, cap=True, closed=True):
    n = len(rings[0])
    V = [p for r in rings for p in r]
    F = []
    for i in range(len(rings) - 1):
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    if cap and closed:
        F += [list(range(n))[::-1], [(len(rings) - 1) * n + j for j in range(n)]]
    return mesh_obj(name, V, F, mat, coll, smooth)


def lathe(name, prof, mat, coll=None, n=24, at=(0, 0, 0), ribs=0, rib=0.0):
    rings = [[(at[0] + r * (1 + rib * math.cos(ribs * TAU * j / n)) * math.cos(TAU * j / n),
               at[1] + r * (1 + rib * math.cos(ribs * TAU * j / n)) * math.sin(TAU * j / n), at[2] + z)
              for j in range(n)] for r, z in prof]
    return loft(name, rings, mat, coll)


def evaluated(o, name, mat, coll):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    me.name = name
    me.materials.clear()
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    r = bpy.data.objects.new(name, me)
    if coll is not False:
        (coll or bpy.context.scene.collection).objects.link(r)
    bpy.data.objects.remove(o)
    return r


def blob(name, caps, mat, coll=None, voxel=.018, smooth=6):
    """Organic mesh: union of tapered capsules, voxel-remeshed and smoothed."""
    V, F = [], []
    nseg = 14
    for a, b, ra, rb in caps:
        a, b = Vector(a), Vector(b)
        d = b - a
        q = Vector((0, 0, 1)).rotation_difference(d) if d.length > 1e-6 else Quaternion()
        L = d.length
        prof = [(ra * math.sin(t), -ra * math.cos(t)) for t in np.linspace(.08, math.pi / 2, 6)]
        prof += [(rb * math.cos(t), L + rb * math.sin(t)) for t in np.linspace(0, math.pi / 2 - .08, 6)]
        k = len(V)
        for r, z in prof:
            V += [a + q @ Vector((r * math.cos(TAU * j / nseg), r * math.sin(TAU * j / nseg), z)) for j in range(nseg)]
        m = len(prof)
        F += [(k + i * nseg + j, k + i * nseg + (j + 1) % nseg, k + (i + 1) * nseg + (j + 1) % nseg, k + (i + 1) * nseg + j)
              for i in range(m - 1) for j in range(nseg)]
        F += [[k + j for j in range(nseg)][::-1], [k + (m - 1) * nseg + j for j in range(nseg)]]
    o = mesh_obj("tmp", V, F, mat)
    r = o.modifiers.new("r", "REMESH")
    r.mode, r.voxel_size = "VOXEL", voxel
    s = o.modifiers.new("s", "SMOOTH")
    s.iterations, s.factor = smooth, .5
    bpy.context.view_layer.update()
    return evaluated(o, name, mat, coll)


def join(name, objs, coll):
    """Merge objects (keeping materials) into one mesh object."""
    V, F, M, S, mats = [], [], [], [], []
    for o in objs:
        dg_me = o.data
        k = len(V)
        mw = o.matrix_basis
        V += [mw @ v.co for v in dg_me.vertices]
        for m in dg_me.materials:
            if m not in mats:
                mats.append(m)
        for p in dg_me.polygons:
            F.append([k + i for i in p.vertices])
            M.append(mats.index(dg_me.materials[p.material_index]))
            S.append(p.use_smooth)
        bpy.data.objects.remove(o)
    r = mesh_obj(name, V, F, mats, coll, face_mat=M)
    r.data.polygons.foreach_set("use_smooth", S)
    return r


def proto(name):
    return bpy.data.collections.new(name)


# ---------------------------------------------------------------- procedural instancing (geometry nodes)
def instancer(name, coll, pts, rot=None, scale=None, idx=None, mode="static", parent=None):
    n = len(pts)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in pts], [], [])
    rot = np.zeros((n, 3)) if rot is None else np.asarray(rot, float)
    scale = np.ones(n) if scale is None else np.asarray(scale, float)
    idx = rng.integers(0, max(1, len(coll.objects)), n) if idx is None else np.asarray(idx)
    for nm, ty, key, d in (("rot", "FLOAT_VECTOR", "vector", rot), ("scl", "FLOAT", "value", scale),
                           ("idx", "INT", "value", idx), ("ph", "FLOAT", "value", rng.random(n) * 100)):
        me.attributes.new(nm, ty, "POINT").data.foreach_set(key, np.asarray(d).ravel())
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("G", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")

    def attr(nm, ty):
        a = N.new("GeometryNodeInputNamedAttribute")
        a.data_type = ty
        a.inputs[0].default_value = nm
        return a.outputs[0]

    def vm(op, a, b):
        x = N.new("ShaderNodeVectorMath")
        x.operation = op
        for i, v in enumerate((a, b)):
            sock = x.inputs["Scale"] if (op == "SCALE" and i) else x.inputs[i]
            if hasattr(v, "is_output"):
                link(ng, v, sock)
            else:
                sock.default_value = v
        return x.outputs[0]

    def fm(op, a, b=0.0, c=0.0):
        x = N.new("ShaderNodeMath")
        x.operation = op
        for i, v in enumerate((a, b, c)):
            if hasattr(v, "is_output"):
                link(ng, v, x.inputs[i])
            else:
                x.inputs[i].default_value = v
        return x.outputs[0]

    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = coll
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    inst = N.new("GeometryNodeInstanceOnPoints")
    inst.inputs["Pick Instance"].default_value = True
    e2r = N.new("FunctionNodeEulerToRotation")
    geo, r, s, ph = gi.outputs[0], attr("rot", "FLOAT_VECTOR"), attr("scl", "FLOAT"), attr("ph", "FLOAT")
    sc = vm("SCALE", (1, 1, 1), s)
    if mode != "static":
        t = N.new("GeometryNodeInputSceneTime").outputs["Seconds"]
        speed, amp = {"flame": (3.4, .75), "float": (.5, .22), "crowd": (.45, .16)}[mode]
        nz = N.new("ShaderNodeTexNoise")
        nz.noise_dimensions = "4D"
        nz.inputs["Scale"].default_value = 1
        nz.inputs["Detail"].default_value = 1
        cv = N.new("ShaderNodeCombineXYZ")
        link(ng, fm("MULTIPLY", ph, 7.31), cv.inputs[0])
        link(ng, cv.outputs[0], nz.inputs["Vector"])
        link(ng, fm("MULTIPLY", t, speed), nz.inputs["W"])
        jig = vm("SCALE", vm("SUBTRACT", nz.outputs["Color"], (.5, .5, .5)), amp)
        r = vm("ADD", r, jig)
        if mode == "flame":
            c2 = N.new("ShaderNodeCombineXYZ")
            c2.inputs[0].default_value = c2.inputs[1].default_value = 1
            link(ng, fm("MULTIPLY_ADD", nz.outputs[0], 1.3, .35), c2.inputs[2])
            sc = vm("MULTIPLY", sc, c2.outputs[0])
        if mode == "float":
            sp, c3 = N.new("GeometryNodeSetPosition"), N.new("ShaderNodeCombineXYZ")
            link(ng, fm("MULTIPLY", t, .11), c3.inputs[0])
            link(ng, fm("MULTIPLY", fm("SINE", fm("MULTIPLY_ADD", t, 1.5, ph)), .012), c3.inputs[2])
            link(ng, geo, sp.inputs["Geometry"])
            link(ng, c3.outputs[0], sp.inputs["Offset"])
            geo = sp.outputs[0]
    link(ng, r, e2r.inputs[0])
    link(ng, geo, inst.inputs["Points"])
    link(ng, ci.outputs[0], inst.inputs["Instance"])
    link(ng, attr("idx", "INT"), inst.inputs["Instance Index"])
    link(ng, e2r.outputs[0], inst.inputs["Rotation"])
    link(ng, sc, inst.inputs["Scale"])
    link(ng, inst.outputs[0], go.inputs[0])
    o.modifiers.new("inst", "NODES").node_group = ng
    return o


def light(name, kind, loc, power, col, size=.1, coll=None, target=None, **kw):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = power, col
    if kind == "AREA":
        d.size = size
    else:
        d.shadow_soft_size = size
    for k, v in kw.items():
        setattr(d, k, v)
    o = bpy.data.objects.new(name, d)
    o.location = loc
    if target:
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
    if coll is not False:
        (coll or bpy.context.scene.collection).objects.link(o)
    return o


WARM, AMBER, COOL = (1, .60, .28), (1, .45, .15), (.42, .60, 1)
# flood beams from the terrace: x, target x, colour, watts
BEAM_Y, BEAM_Z, BEAM_TY, BEAM_ANGLE = 23.6, 15.2, -3.5, .30
BEAMS = [(-13.8, -10, WARM, 26040), (-6, -4, AMBER, 26040), (.8, 0, WARM, 28520), (6.6, 4, AMBER, 26040), (14, 10, WARM, 26040),
         (-22, -17, COOL, 21080), (22, 17, COOL, 21080)]


# ---------------------------------------------------------------- materials and prototypes
class M:
    pass


def materials():
    M.stone = pbr("stone", "stone", 2.4, bump=1.0, rough=.75)
    M.step = pbr("step", "stone", 1.6, (.95, .9, .85), bump=.9, rough=.6)
    M.plaster = pbr("plaster", "plaster", 6)
    M.ochre = pbr("ochre", "plaster", 5, (1.1, .75, .45))
    M.sindoor = pbr("sindoor", "plaster", 5, (1.0, .32, .20))
    M.cream = pbr("cream", "plaster", 7, (1.1, 1.15, 1.2))
    M.brass = pbr("brass", "brass", .5, metal=1, bump=.5)
    M.gold = pbr("gold", "brass", 1.5, metal=1, bump=.3)
    M.wood = pbr("wood", "wood", 1.4)
    M.redcloth = pbr("redcloth", "silk", .7, (.55, .03, .02), sheen=.4)
    M.saffron = pbr("saffron", "silk", .45, (.95, .30, .03), sheen=.4)
    M.dhoti = pbr("dhoti", "silk", .45, (.95, .80, .52), sheen=.3)
    M.sash = pbr("sash", "silk", .3, (.70, .04, .03), sheen=.4)
    M.cloth = pbr("cloth", "silk", .5, sheen=.3, colours=[
        (.62, .08, .05), (.80, .36, .05), (.75, .70, .60), (.10, .16, .36), (.55, .10, .28), (.10, .28, .20),
        (.85, .60, .12), (.45, .40, .38), (.28, .10, .30), (.70, .22, .10)])
    M.umbrella = pbr("umbrella", "silk", 1.1, colours=[(.95, .42, .08), (.80, .10, .04), (.90, .72, .35)], sheen=.2)
    M.skin = plain("skin", (.36, .185, .105), .48, .12)
    M.skins = plain("skins", (.3, .16, .1), .5, 0, [(.36, .19, .11), (.27, .135, .08), (.42, .24, .15), (.20, .10, .06)])
    M.hair = plain("hair", (.012, .009, .008), .62)
    M.eye = plain("eye", (.02, .012, .01), .55)
    M.lip = plain("lip", (.20, .06, .045), .45)
    M.white = plain("white", (.75, .72, .68), .3)
    M.tilak = plain("tilak", (.75, .06, .02), .5)
    M.clay = plain("clay", (.40, .13, .055), .75)
    M.leaf = plain("leaf", (.06, .11, .025), .5)
    M.marigold = plain("marigold", (1, .3, .01), .6, 0, [(1, .22, .008), (1, .42, .015), (.95, .30, .01)])
    M.rose = plain("rose", (.45, .01, .02), .6)
    M.dark = plain("dark", (.02, .014, .01), .8)
    M.flame = flame_mat()
    M.bulb = glow("bulb", (1, .50, .16), 4.5)
    M.colbulb = glow("colbulb", (1, .5, .2), 5, colours=[(1, .5, .16), (1, .28, .05), (1, .62, .25), (1, .5, .16), (.95, .1, .05), (.25, .9, .25)])
    M.window = glow("window", (1, .5, .17), .8, colours=[(1, .5, .17), (.9, .38, .1), (.55, .25, .08), (1, .62, .3)])
    M.phone = glow("phone", (.6, .75, 1), 1.6)


def flower(name, r, mat, coll, n=12, m=6):
    """Ruffled marigold head: alternating in/out vertices read as petals."""
    V, F = [], []
    for i in range(m + 1):
        th = math.pi * (.06 + .88 * i / m)
        for j in range(n):
            q = r * (1 + (.16 if (i + j) % 2 else -.10))
            a = TAU * j / n
            V.append((q * math.sin(th) * math.cos(a), q * math.sin(th) * math.sin(a), q * .8 * math.cos(th)))
    F = [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(m) for j in range(n)]
    F += [list(range(n)), [m * n + j for j in range(n)][::-1]]
    return mesh_obj(name, V, F, mat, coll)


def prototypes():
    P = M
    P.c_flame = proto("p_flame")
    prof = [(.001, 0), (.0085, .006), (.0125, .016), (.012, .028), (.0085, .042), (.0042, .056), (.0004, .070)]
    lathe("flame", prof, M.flame, P.c_flame, 14)

    P.c_flower = proto("p_flower")
    flower("fl0", .038, M.marigold, P.c_flower)

    P.c_bulb = proto("p_bulb")
    lathe("bulb", [(.002, -.028), (.015, -.014), (.019, 0), (.012, .02), (.002, .03)], M.bulb, P.c_bulb, 8)
    P.c_cbulb = proto("p_cbulb")
    lathe("cbulb", [(.002, -.045), (.03, -.02), (.034, 0), (.02, .02), (.002, .035)], M.colbulb, P.c_cbulb, 8)

    clay = [(.018, 0), (.034, .004), (.048, .02), (.052, .032), (.046, .031), (.036, .02), (.002, .014)]
    # clay diya with its own flame and light
    P.c_diya = proto("p_diya")
    d = lathe("d", clay, M.clay, False, 18)
    f = lathe("f", [(r * 1.15, z * 1.05 + .022) for r, z in prof], M.flame, False, 10)
    f.matrix_basis = Matrix.Translation((0, -.03, 0))
    join("diya", [d, f], P.c_diya)

    # leaf bowl offering that floats on the river
    P.c_float = proto("p_float")
    for v in range(2):
        parts = []
        n = 40
        rings = []
        for r, z in ((.02, .012), (.085, .010), (.13, .035), (.165, .075), (.158, .075), (.12, .042), (.02, .03)):
            rings.append([(r * (1 + .09 * abs(math.cos(4 * TAU * j / n / 2 + v)) * (r > .1)) * math.cos(TAU * j / n),
                           r * (1 + .09 * abs(math.cos(4 * TAU * j / n / 2 + v)) * (r > .1)) * math.sin(TAU * j / n), z) for j in range(n)])
        parts.append(loft("b", rings, M.leaf, False))
        for j in range(9):
            a = TAU * j / 9 + v
            fl = flower("x", .031 + .006 * (j % 2), M.rose if j % 3 == v else M.marigold, False, 30, 15)
            fl.matrix_basis = Matrix.Translation((.098 * math.cos(a), .098 * math.sin(a), .068))
            parts.append(fl)
        c = lathe("c", clay, M.clay, False, 18)
        c.matrix_basis = Matrix.Translation((0, 0, .042))
        f = lathe("f", [(r * 1.5, z * 1.45 + .068) for r, z in prof], M.flame, False, 14)
        parts += [c, f]
        join(f"float{v}", parts, P.c_float)

    # the light carried by diyas (instanced lamps, so every flame really lights its surroundings)
    P.c_glow = proto("p_glow")
    light("glow0", "POINT", (0, 0, 0), .8, AMBER, .02, P.c_glow)
    light("glow1", "POINT", (0, 0, 0), 5, AMBER, .08, P.c_glow)
    crowd_protos()
    window_protos()


def head(coll=False, skin=None, dz=0, detail=False, hairstyle=0):
    """Head centred on the neck joint at origin+dz, facing -y."""
    skin = skin or M.skins
    vx = .007 if detail else .014
    z = dz
    caps = [((0, .012, .155 + z), (0, -.012, .15 + z), .088, .084), ((0, -.035, .10 + z), (0, -.05, .065 + z), .062, .042),
            ((0, 0, -.03 + z), (0, .005, .07 + z), .052, .05),
            ((0, -.088, .140 + z), (0, -.106, .100 + z), .011, .016),
            ((-.084, .01, .115 + z), (-.086, .012, .14 + z), .013, .017), ((.084, .01, .115 + z), (.086, .012, .14 + z), .013, .017),
            ((-.028, -.082, .158 + z), (.028, -.082, .158 + z), .014, .014), ((-.02, -.088, .073 + z), (.02, -.088, .073 + z), .011, .011),
            ((-.045, -.055, .11 + z), (-.045, -.05, .12 + z), .028, .028), ((.045, -.055, .11 + z), (.045, -.05, .12 + z), .028, .028)]
    parts = [blob("head", caps, skin, False, vx, 4 if detail else 2)]
    if hairstyle < 2:
        h = [((0, .02, .175 + z), (0, .025, .165 + z), .094, .092), ((0, .045, .13 + z), (0, .05, .10 + z), .075, .055)]
        if hairstyle == 1:
            h.append(((0, .11, .12 + z), (0, .12, .10 + z), .042, .042))
        if detail:                          # shikha tuft
            h.append(((0, .088, .20 + z), (.006, .118, .12 + z), .015, .008))
        parts.append(blob("hair", h, M.hair, False, vx * 1.3, 3))
    if detail:
        for s in (-1, 1):
            parts.append(blob("eye", [((s * .032, -.088, .140 + z), (s * .038, -.086, .140 + z), .0085, .0085)], M.eye, False, .003, 1))
            parts.append(blob("brow", [((s * .018, -.0965, .167 + z), (s * .05, -.084, .163 + z), .003, .002)], M.hair, False, .002, 1))
        for dz_, w_ in ((.064, .016), (.072, .020)):
            parts.append(blob("lip", [((-w_, -.093, dz_ + z), (w_, -.093, dz_ + z), .0062, .0062)], M.lip, False, .003, 1))
        parts.append(blob("tilak", [((0, -.094, .165 + z), (0, -.081, .205 + z), .006, .005)], M.tilak, False, .002, 1))
    return parts


def crowd_protos():
    M.c_sit, M.c_stand = proto("p_sit"), proto("p_stand")
    sway = [(-.05, 0), (.04, .02), (0, -.03), (.02, .03)]
    for v, (lx, ly) in enumerate(sway):
        t = (lx, ly - .02, .50)
        c = [((-.24, -.16, .09), (.02, -.24, .08), .085, .07), ((.24, -.16, .09), (-.02, -.24, .08), .085, .07),
             ((-.10, 0, .10), (-.25, -.16, .10), .11, .085), ((.10, 0, .10), (.25, -.16, .10), .11, .085),
             ((0, .03, .12), (lx * .5, .02, .32), .15, .125), ((lx * .5, .02, .32), t, .13, .115),
             ((lx - .15, ly, .50), (lx + .15, ly, .50), .062, .062)]
        up = v == 1
        arms = []
        for s in (-1, 1):
            sh = (lx + s * .18, ly, .49)
            el = (lx + s * .22, ly - .10, .28) if not up else (lx + s * .17, ly - .16, .33)
            ha = (lx + s * .10, -.24, .20) if not up else (lx + s * .012, ly - .25, .50)
            if v == 3 and s == 1:
                el, ha = (lx + .22, ly - .20, .45), (lx + .10, ly - .32, .62)
            c.append((sh, el, .055, .045))
            c.append((el, tuple(np.array(el) * .4 + np.array(ha) * .6), .046, .038))
            arms.append((el, ha, .032, .028))
        parts = [blob("robe", c, M.cloth, False, .024, 4), blob("arms", arms, M.skins, False, .014, 2)]
        if v == 3:
            ph = boxes("ph", [(-.036, .036, -.004, .004, 0, .14)], M.dark, False, 0)
            sc = boxes("sc", [(-.032, .032, .0045, .006, .006, .134)], M.phone, False, 0)
            for q in (ph, sc):
                q.matrix_basis = Matrix.Translation((lx + .08, ly - .34, .60))
                parts.append(q)
        hd = head(dz=0, hairstyle=v % 2 if v != 2 else 0)
        for q in hd:
            q.matrix_basis = Matrix.Translation((lx, ly - .02, .585))
        parts += hd
        if v == 2:      # sari drawn over the head
            parts.append(blob("veil", [((lx, .03, .77), (lx, .06, .62), .108, .115), ((lx, .05, .62), (lx, .04, .42), .12, .15)], M.cloth, False, .02, 4))
        join(f"{v}_sit", parts, M.c_sit)
    for v in range(3):
        c = [((-.09, 0, .10), (-.08, 0, .85), .095 if v == 1 else .075, .12), ((.09, 0, .10), (.08, 0, .85), .095 if v == 1 else .075, .12),
             ((0, 0, .85), (0, 0, 1.12), .15, .14), ((0, 0, 1.12), (0, 0, 1.33), .145, .12), ((-.15, 0, 1.36), (.15, 0, 1.36), .065, .065)]
        if v == 1:
            c.append(((0, 0, .15), (0, 0, .8), .17, .15))
        arms = []
        for s in (-1, 1):
            sh, el = (s * .19, 0, 1.35), (s * .25, -.03, 1.08)
            ha = (s * .02, -.24, 1.24) if v == 1 else (s * .20, -.16, .92)
            c += [(sh, el, .058, .048)]
            arms.append((el, ha, .038, .03))
        parts = [blob("robe", c, M.cloth, False, .026, 4), blob("arms", arms, M.skins, False, .015, 2)]
        hd = head(hairstyle=v % 2)
        for q in hd:
            q.matrix_basis = Matrix.Translation((0, -.01, 1.45))
        parts += hd
        if v == 1:
            parts.append(blob("veil", [((0, .035, 1.635), (0, .06, 1.48), .108, .115), ((0, .05, 1.48), (0, .05, 1.0), .13, .15)], M.cloth, False, .022, 4))
        join(f"{v}_stand", parts, M.c_stand)


def arch_profile(w, h, n=14, foil=0.0):
    """Pointed cusped arch outline, starting bottom-left."""
    pts = [(-w / 2, 0)]
    spring = h - w * .62
    for i in range(n + 1):
        t = i / n
        a = math.pi * (1 - t)
        x = w / 2 * math.cos(a)
        z = spring + w * .62 * math.sin(a) ** .8 * (1 - .16 * abs(math.cos(a)))
        k = 1 - foil * abs(math.sin(5 * a))
        pts.append((x * k, spring + (z - spring) * k))
    pts.append((w / 2, 0))
    return pts


def window_protos():
    M.c_win = proto("p_win")
    for v, inner in enumerate((M.window, M.dark)):
        w, h = .9, 1.7
        o, i = arch_profile(w + .32, h + .2), arch_profile(w, h, foil=.07)
        n = len(o)
        V = [(x, -.16, z) for x, z in o] + [(x, -.16, z) for x, z in i] + [(x, .02, z) for x, z in o] + [(x, .02, z) for x, z in i]
        F = [(j, j + 1, n + j + 1, n + j) for j in range(n - 1)] + [(n + j, n + j + 1, 3 * n + j + 1, 3 * n + j) for j in range(n - 1)]
        F += [(j + 1, j, 2 * n + j, 2 * n + j + 1) for j in range(n - 1)]
        fr = mesh_obj("fr", V, F, M.cream, False)
        pane = mesh_obj("pane", [(x, -.03, z) for x, z in i], [list(range(n))], inner, False)
        bars = boxes("bars", [(-.02, .02, -.06, -.03, 0, h * .95), (-w / 2, w / 2, -.06, -.03, h * .48, h * .51)], M.wood, False, 0)
        sill = boxes("sill", [(-.72, .72, -.30, .02, -.14, 0), (-.72, .72, -.30, -.24, 0, .10)], M.cream, False, 0)
        join(f"{v}_win", [fr, pane, bars, sill], M.c_win)


# ---------------------------------------------------------------- architecture
def facade(name, x0, x1, y, z, floors, mat, lit=.5, fh=3.0, depth=8):
    top = z + floors * fh
    boxes(name, [(x0, x1, y, y + depth, z - 3, top)], mat, bevel=.05)
    trim = []
    for f in range(floors + 1):
        trim += [(x0 - .15, x1 + .15, y - .28, y, z + f * fh - .16, z + f * fh), (x0 - .08, x1 + .08, y - .16, y, z + f * fh - .30, z + f * fh - .16)]
    trim.append((x0, x1, y - .1, y + .1, top, top + .55))
    n = max(1, int((x1 - x0) / 2.1))
    bay = (x1 - x0) / n
    for i in range(n + 1):
        trim.append((x0 + i * bay - .11, x0 + i * bay + .11, y - .13, y, z - 3, top))
    boxes(name + "_trim", trim, M.cream, bevel=.025)
    pts = [(x0 + (i + .5) * bay, y, z + f * fh + .45) for f in range(floors) for i in range(n)]
    instancer(name + "_win", M.c_win, pts, scale=np.full(len(pts), 1.1), idx=(rng.random(len(pts)) > lit).astype(int))
    return top


def chhatri(x, y, z, s=1.0):
    boxes("chh", [(x - s, x + s, y - s, y + s, z, z + .15 * s), (x - 1.05 * s, x + 1.05 * s, y - 1.05 * s, y + 1.05 * s, z + 1.7 * s, z + 1.85 * s)], M.cream)
    for a in (-1, 1):
        for b in (-1, 1):
            lathe("col", [(.13 * s, 0), (.09 * s, .15 * s), (.08 * s, 1.4 * s), (.15 * s, 1.6 * s)], M.cream, at=(x + a * .8 * s, y + b * .8 * s, z + .12 * s), n=12)
    lathe("dome", [(1.0 * s, 0), (1.02 * s, .2 * s), (.92 * s, .55 * s), (.62 * s, .92 * s), (.2 * s, 1.15 * s), (.06 * s, 1.3 * s), (.09 * s, 1.4 * s), (.01, 1.7 * s)],
          M.plaster, at=(x, y, z + 1.85 * s), n=48, ribs=16, rib=.02)


def spire(x, y, z, w, h, mat, crown=True):
    """Nagara shikhara: stepped-square plan, curvilinear profile, horizontal courses."""
    rings = []
    half = [(1, 0), (1, .28), (.9, .30), (.9, .58), (.78, .60), (.78, .78)]
    half = half + [(b, a) for a, b in half[::-1]]
    plan = []
    for q in range(4):
        c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][q]
        plan += [(c * a - s * b, s * a + c * b) for a, b in half[:-1]]
    for i in range(121):
        t = i / 120
        k = (1 - .80 * t ** 2.1) * (1 + (.035 if (i // 2) % 3 == 0 else 0))
        rings.append([(x + px * w / 2 * k, y + py * w / 2 * k, z + h * t) for px, py in plan])
    loft("shikhara", rings, mat, smooth=False)
    if crown:
        r = w * .17
        lathe("amalaka", [(r * .7, 0), (r * 1.25, r * .25), (r * 1.4, r * .55), (r * 1.2, r * .85), (r * .5, r * 1.0)], mat, at=(x, y, z + h), n=64, ribs=16, rib=.06)
        lathe("kalash", [(r * .35, 0), (r * .6, r * .4), (r * .55, r * .8), (r * .2, r * 1.1), (r * .32, r * 1.3), (.01, r * 2.3)], M.gold, at=(x, y, z + h + r), n=20)


def temple(x, y, z, w, h, mat, flag=True):
    b = w * .62
    boxes("t_base", [(x - b, x + b, y - b, y + b, z - 3, z + h * .22), (x - b * 1.12, x + b * 1.12, y - b * 1.12, y + b * 1.12, z + h * .20, z + h * .235)], mat)
    instancer("t_win", M.c_win, [(x, y - b, z + .3), (x - b * .62, y - b, z + .3), (x + b * .62, y - b, z + .3)], scale=[1.3, .8, .8], idx=[0, 1, 1])
    spire(x, y, z + h * .235, w, h * .765, mat)
    for a, c in ((-1, -1), (1, -1), (0, -1.12), (-1.12, 0), (1.12, 0)):
        spire(x + a * w * .43, y + c * w * .43, z + h * .235, w * .42, h * .36, mat, crown=True)
    if flag:
        zt = z + h + w * .3
        lathe("pole", [(.025, 0), (.02, 1.8)], M.gold, at=(x + .1, y, zt), n=8)
        V, F = [], []
        for i in range(11):
            t = i / 10
            for s in (1, -1):
                V.append((x + .1 + t * 1.5, y + .12 * math.sin(t * 7), zt + 1.45 + s * .33 * (1 - t) - .15 * t))
        F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(10)]
        mesh_obj("flag", V, F, M.saffron, smooth=True)


def umbrella(x, y, z, tilt, r=1.5):
    c = proto(f"u{x:.1f}")
    n = 48
    rings = [[(r * t * (1 + .03 * math.cos(12 * TAU * j / n) * t) * math.cos(TAU * j / n), r * t * math.sin(TAU * j / n),
               2.75 - .62 * t ** 1.35 + .02 * math.cos(12 * TAU * j / n) * t) for j in range(n)] for t in (.02, .2, .4, .6, .8, .97, 1.0)]
    rings.append([(px, py, pz - .16) for px, py, pz in rings[-1]])
    root = bpy.data.objects.new("umb", None)
    bpy.context.scene.collection.objects.link(root)
    root.location, root.rotation_euler = (x, y, z), tilt
    a = loft("canopy", rings, M.umbrella, cap=False)
    b = lathe("staff", [(.035, 0), (.03, 2.95)], M.wood, n=8)
    a.parent = b.parent = root


def catenary(a, b, sag, step):
    a, b = np.array(a, float), np.array(b, float)
    n = max(2, int(np.linalg.norm(b - a) / step))
    t = np.linspace(0, 1, n + 1)[:, None]
    p = a * (1 - t) + b * t
    p[:, 2] -= sag * 4 * (t * (1 - t))[:, 0]
    return p


def architecture():
    boxes("landing", [(-60, 60, 0, 7.2, -2, .5), (-60, 60, -.55, 0, -2, .27), (-60, 60, -1.1, -.55, -2, .04)], M.stone, bevel=.03)
    steps, y, z = [], 7.0, .5
    for i in range(20):
        steps.append((-60, 60, y + i * .6, 24, z + i * .25 - .1, z + (i + 1) * .25))
    boxes("steps", steps, M.step, bevel=.018)
    # stone bastions that break up the staircase
    b = []
    for x in (-19, 19):
        b += [(x - 1.7, x + 1.7, 5.5, 20, -1, 4.0), (x - 1.85, x + 1.85, 5.35, 20, 4.0, 4.22)]
    boxes("bastion", b, M.stone, bevel=.04)
    for x in (-19, 19):
        chhatri(x, 7.3, 4.22, 1.35)
    zt = 5.5
    facade("palace", -13.5, -1.5, 25, zt, 3, M.ochre, .55)
    chhatri(-12.3, 26.3, zt + 9, 1.0)
    chhatri(-2.7, 26.3, zt + 9, 1.0)
    chhatri(-7.5, 26.6, zt + 9, 1.35)
    facade("house1", 9, 17, 25.6, zt, 4, M.plaster, .45, 2.8)
    facade("house2", 17.3, 26, 24.6, zt, 3, M.cream, .5)
    facade("house3", -24.5, -18.6, 25.4, zt, 4, M.cream, .45, 2.8)
    facade("house4", -37, -25, 24.4, zt, 3, M.plaster, .5)
    facade("house5", 26.4, 39, 25.8, zt, 4, M.ochre, .4, 2.9)
    facade("back1", -30, 0, 38, zt + 3, 4, M.plaster, .3)
    facade("back2", 6, 36, 39, zt + 4, 4, M.cream, .3)
    temple(3.8, 25.5, zt, 5.4, 16.5, M.sindoor)
    temple(-16, 26.5, zt, 3.5, 11, M.stone)
    temple(-41, 27, zt, 4.6, 15, M.sindoor)
    temple(29, 22.6, zt, 3.2, 9, M.stone)
    # priest platforms
    pl, cl, tr = [], [], []
    for x in PRIESTS_X:
        pl.append((x - 1.1, x + 1.1, PY - 1.1, PY + 1.1, .5, PZ - .04))
        cl.append((x - 1.13, x + 1.13, PY - 1.13, PY + 1.13, .62, PZ))
        tr.append((x - 1.14, x + 1.14, PY - 1.14, PY + 1.14, .62, .68))
    boxes("chowki", pl, M.wood)
    boxes("chowki_cloth", cl, M.redcloth, bevel=.03)
    boxes("chowki_trim", tr, M.gold, bevel=.005)
    for x, y, r in ((-15, 4.6, .25), (15, 4.4, -.2), (-22, 3, .3), (22.5, 3.2, -.3), (-27, 4.5, .2), (28, 4, -.15)):
        umbrella(x, y, .5, (.12, r, rng.random() * 6), 1.45 + rng.random() * .4)


def decoration():
    fl, bl, cb = [], [], []
    for x in PRIESTS_X:
        e, z = 1.15, PZ - .02
        c = [(x - e, PY - e), (x + e, PY - e), (x + e, PY + e), (x - e, PY + e)]
        for i in range(4):
            a, b = np.array(c[i]), np.array(c[(i + 1) % 4])
            for k in range(3):
                p, q = a + (b - a) * k / 3, a + (b - a) * (k + 1) / 3
                fl.append(catenary((*p, z), (*q, z), .19, .058))
        # flower and bulb arch behind each priest
        th = np.linspace(0, math.pi, 64)
        w = 1.25
        up = np.linspace(.5, 2.6, 36)
        for s in (-1, 1):
            fl.append(np.c_[np.full(36, x + s * w), np.full(36, PY + 1.25), up])
        fl.append(np.c_[x + w * np.cos(th), np.full(64, PY + 1.25), 2.6 + 1.0 * np.sin(th)])
        bl.append(np.c_[x + (w + .10) * np.cos(th[::2]), np.full(32, PY + 1.2), 2.6 + 1.10 * np.sin(th[::2])])
        for s in (-1, 1):
            bl.append(np.c_[np.full(18, x + s * (w + .10)), np.full(18, PY + 1.2), up[::2]])
        for k in range(7):
            a = math.pi * (k + 1) / 8
            q = (x + w * math.cos(a), PY + 1.25, 2.6 + math.sin(a))
            ln = .22 + .14 * math.sin(a)
            fl.append(np.c_[np.full(6, q[0]), np.full(6, q[1]), q[2] - np.linspace(.05, ln, 6)])
    for a, b in zip(PRIESTS_X[:-1], PRIESTS_X[1:]):
        fl.append(catenary((a + 1.25, PY + 1.25, 2.5), (b - 1.25, PY + 1.25, 2.5), .42, .06))
    # festoon lights from the landing up to the palace roofs
    poles = []
    for x in (-24, -14, -6, 6, 14, 24):
        poles.append((x - .05, x + .05, 6.75, 6.85, .5, 6.6))
        for dx in (-5, 0, 5):
            cb.append(catenary((x, 6.8, 6.5), (x + dx, 24.6, 12.8), 1.5, .34))
    xs = (-24, -14, -6, 6, 14, 24)
    for a, b in zip(xs[:-1], xs[1:]):
        cb.append(catenary((a, 6.8, 6.5), (b, 6.8, 6.5), .9, .26))
    boxes("poles", poles, M.wood, bevel=0)
    for x0, x1, y, z in ((-13.5, -1.5, 24.7, 14.9), (9, 17, 25.3, 17.0), (17.3, 26, 24.3, 14.8), (-24.5, -18.6, 25.1, 17), (-37, -25, 24.1, 14.8), (26.4, 39, 25.5, 17.4)):
        cb.append(np.c_[np.arange(x0, x1, .22), np.full(len(np.arange(x0, x1, .22)), y - .05), np.full(len(np.arange(x0, x1, .22)), z)])
        for k in np.arange(x0 + .3, x1, 1.05):     # curtain of lights on the facades
            h = np.arange(0, 2.2 + 1.2 * rng.random(), .24)
            cb.append(np.c_[np.full(len(h), k), np.full(len(h), y - .08), z - h])
    fl, bl, cb = map(np.vstack, (fl, bl, cb))
    instancer("garlands", M.c_flower, fl + rng.normal(0, .006, fl.shape), rng.random((len(fl), 3)) * 6, .8 + .4 * rng.random(len(fl)))
    instancer("arch_bulbs", M.c_bulb, bl)
    instancer("festoons", M.c_cbulb, cb)
    # rows of clay diyas on platform corners, landing edge and stair edges
    d = [(x, .12, .5) for x in np.arange(-26, 26, .36)]
    d += [(x, -.30, .27) for x in np.arange(-25.8, 26, .72)]
    for x in PRIESTS_X:
        d += [(x + s, PY - 1.0, PZ) for s in (-1, -.72, .72, 1)] + [(x + s, PY + k, PZ) for s in (-1, 1) for k in (-.6, -.1, .4, .9)]
    for i in (3, 7, 12, 17):
        d += [(x, 7.12 + i * .6, .75 + i * .25) for x in np.arange(-17, 17, .5)]
    d = np.array(d) + np.c_[rng.normal(0, .025, (len(d), 2)), np.zeros(len(d))]
    rz = np.c_[np.zeros((len(d), 2)), rng.random(len(d)) * TAU]
    instancer("diyas", M.c_diya, d, rz, 1.1 + .25 * rng.random(len(d)))
    k = d[(rng.random(len(d)) < .11) & (np.abs(d[:, 0]) < 20)]
    instancer("diya_lights", M.c_glow, k + [0, -.03, .10], scale=np.ones(len(k)), idx=np.ones(len(k), int))
    print("instances: flowers", len(fl), "bulbs", len(bl) + len(cb), "diyas", len(d))


def crowd():
    P, R, S = [], [], []
    for i in range(20):
        n = int(56 - i)
        for x in np.linspace(-17, 17, n) + rng.normal(0, .12, n):
            if rng.random() < .84:
                P.append((x, 7.33 + i * .6, .75 + i * .25))
    for r in range(3):
        for x in np.arange(-17, 17, .72):
            if abs(((x + 2) % 4) - 2) < 1.35 or r > 0:
                if rng.random() < .85:
                    P.append((x + rng.normal(0, .08), 4.75 + r * .75, .5))
    P = np.array(P)
    R = np.c_[np.zeros((len(P), 2)), rng.normal(0, .28, len(P)) + np.arctan2(P[:, 0], 30) * -1]
    instancer("crowd_sitting", M.c_sit, P, R, .92 + .2 * rng.random(len(P)), mode="crowd", idx=rng.choice(4, len(P), p=[.36, .24, .28, .12]))
    Q = [(x, 19.6 + rng.random() * 3, 5.5) for x in np.arange(-34, 34, .42)]
    Q += [(s * (20.8 + rng.random() * 13), .9 + rng.random() * 5, .5) for s in (-1, 1) for _ in range(34)]
    Q += [(s * (21.2 + rng.random() * 12), 7.3 + .6 * j, .75 + .25 * j) for s in (-1, 1) for j in range(20) for _ in range(4)]
    Q = np.array(Q)
    rz = np.where(Q[:, 1] < 19, -np.sign(Q[:, 0]) * .8 * (Q[:, 1] < 7), 0) + rng.normal(0, .35, len(Q))
    instancer("crowd_standing", M.c_stand, Q, np.c_[np.zeros((len(Q), 2)), rz], .93 + .16 * rng.random(len(Q)), mode="crowd")
    print("people", len(P) + len(Q))


# ---------------------------------------------------------------- priests
def limb(name, L, r0, r1, mat):
    return blob(name, [((0, 0, 0), (0, 0, L), r0, r1)], mat, False, .012, 3)


def lamp_mesh():
    """Five-tier brass aarti lamp; origin at the grip."""
    tiers = [(.150, .13, 14), (.120, .205, 11), (.092, .275, 8), (.064, .34, 6), (.022, .40, 1)]
    prof = [(.004, -.075), (.016, -.07), (.013, -.03), (.014, .05), (.022, .08), (.012, .10)]
    for r, z, n in tiers:
        prof += [(.012, z - .02), (r * .8, z - .008), (r * 1.06, z + .012), (r * 1.02, z + .014), (r * .78, z + .001), (.012, z + .002)]
    prof.append((.001, .405))
    pts = []
    for r, z, n in tiers:
        for j in range(n):
            a = TAU * j / n + z * 9
            pts.append((r * .97 * math.cos(a) * (n > 1), r * .97 * math.sin(a) * (n > 1), z + .008))
    return lathe("aarti_lamp", prof, M.brass, False, 40), pts


def priest_statics():
    parts = []
    c = [((0, 0, .93), (0, .005, 1.12), .145, .135), ((0, .005, 1.12), (0, -.005, 1.30), .14, .15), ((-.09, 0, 1.36), (.09, 0, 1.36), .095, .095),
         ((-.17, 0, 1.385), (.17, 0, 1.385), .06, .06), ((-.05, 0, .90), (.05, 0, .90), .10, .10)]
    parts.append(blob("kurta", c, M.saffron, False, .012, 5))
    rings, n = [], 96
    for i in range(29):
        t = i / 28
        z = 1.0 - .93 * t
        rings.append([])
        for j in range(n):
            a = TAU * j / n
            front = max(0, -math.sin(a)) ** 2
            pl = (.008 + .020 * t) * math.sin(15 * a + 1.2 * math.sin(3 * a) + t * .7) + front * .012 * math.sin(38 * a)
            rx, ry = .150 + .085 * t ** .8, .142 + .045 * t ** .8
            rings[-1].append(((rx + pl) * math.cos(a), (ry + pl) * math.sin(a), z + .012 * math.sin(5 * a) * t))
    parts.append(loft("dhoti", rings, M.dhoti, False))
    for s in (-1, 1):
        parts.append(blob("foot", [((s * .09, .05, .035), (s * .10, -.13, .025), .042, .034)], M.skin, False, .012, 3))
    # silk stole over the left shoulder, falling front and back
    path = [(.17, -.17, .82), (.165, -.172, .95), (.155, -.170, 1.08), (.145, -.168, 1.22), (.13, -.135, 1.36), (.125, -.03, 1.462), (.125, .06, 1.455),
            (.13, .13, 1.36), (.13, .165, 1.2), (.135, .175, 1.0), (.14, .185, .8), (.14, .19, .62)]
    rib = []
    for p in path:
        rib.append([(p[0] + (u - .5) * .15, p[1] + (.010 * math.sin(u * 22) - .004) * (1 if p[1] < 0 else -1), p[2]) for u in np.linspace(0, 1, 15)])
    s = loft("stole", rib, M.sash, False, closed=False, cap=False)
    parts.append(s)
    # waistband and marigold mala
    parts.append(lathe("belt", [(.158, .95), (.166, .965), (.166, 1.02), (.158, 1.035)], M.sash, False, 40))
    for k in range(34):
        a = TAU * k / 34
        x, up = .115 * math.sin(a), math.cos(a)
        z = 1.29 + .165 * up
        y = -.165 - .012 * (1 - up) if up < .45 else -.165 + (up - .45) * .32
        f = flower("m", .02, M.marigold, False)
        f.matrix_basis = Matrix.Translation((x, y, z))
        parts.append(f)
    hd = head(skin=M.skin, detail=True)
    for q in hd:
        q.matrix_basis = Matrix.Translation((0, -.012, 1.465))
    return join("priest_body", parts + hd, False)


def aim(a, b):
    return Vector((0, 0, 1)).rotation_difference(Vector(b) - Vector(a))


def ik(S, T, l1, l2, pole):
    S, T, pole = Vector(S), Vector(T), Vector(pole)
    d = T - S
    L = min(d.length, (l1 + l2) * .995)
    u = d.normalized()
    a = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = math.sqrt(max(0, l1 * l1 - a * a))
    p = (pole - u * pole.dot(u)).normalized()
    return S + u * a + p * h, S + u * L


def key(o, f, loc=None, q=None):
    if loc is not None:
        o.location = loc
        o.keyframe_insert("location", frame=f)
    if q is not None:
        if f > 1 and o.rotation_quaternion.dot(q) < 0:
            q = -q
        o.rotation_quaternion = q
        o.keyframe_insert("rotation_quaternion", frame=f)


def priests():
    body = priest_statics()
    L1, L2 = .30, .28
    me = dict(body=body.data, up=limb("upper", L1, .058, .05, M.saffron).data, fo=limb("fore", L2, .040, .029, M.skin).data,
              hand=blob("hand", [((0, -.01, -.035), (0, -.01, .035), .030, .030), ((.02, -.03, -.02), (.02, -.03, .03), .014, .014), ((-.012, .01, .02), (-.02, -.02, .045), .013, .011)], M.skin, False, .008, 3).data)
    lm, flames = lamp_mesh()
    bell = lathe("bell", [(.004, .10), (.012, .09), (.010, .02), (.013, .0), (.026, -.012), (.036, -.05), (.052, -.085), (.049, -.085), (.03, -.05), (.004, -.02)], M.brass, False, 28)
    scene = bpy.context.scene.collection
    M.lamps = []
    sm = smoke_mat()
    for i, x in enumerate(PRIESTS_X):
        root = bpy.data.objects.new(f"priest{i}", None)
        scene.objects.link(root)
        root.rotation_mode = "QUATERNION"

        def part(nm, data):
            o = bpy.data.objects.new(f"{nm}{i}", data)
            scene.objects.link(o)
            o.parent = root
            o.rotation_mode = "QUATERNION"
            return o
        part("body", me["body"])
        ur, fr, hr, ul, fl_, hl = (part(n, me[k]) for n, k in (("ur", "up"), ("fr", "fo"), ("hr", "hand"), ("ul", "up"), ("fl", "fo"), ("hl", "hand")))
        lamp, bl = part("lamp", lm.data), part("bell", bell.data)
        fo = instancer(f"lamp_flames{i}", M.c_flame, flames, mode="flame", parent=lamp, scale=.85 + .3 * rng.random(len(flames)))
        gl = light(f"lamp_light{i}", "POINT", (0, 0, .47), 26, AMBER, .09)
        gl.parent = lamp
        M.lamps.append(lamp)
        lag = rng.normal(0, .035)
        for f in range(1, FRAMES + 2):
            t = f / FPS + lag
            w = TAU * t / 3.2
            tc = lambda t_: Vector((-.10 + .20 * math.sin(TAU * t_ / 3.2), -.41 - .03 * math.sin(TAU * t_ / 6.4), 1.38 + .17 * math.cos(TAU * t_ / 3.2)))
            T = tc(t)
            vel = (tc(t + .02) - tc(t - .02)) / .04
            sway = .035 * math.sin(w)
            key(root, f, (x + .02 * math.sin(w), PY, PZ), Quaternion((0, 0, 1), .12 * math.sin(w)) @ Quaternion((0, 1, 0), sway * .6))
            e, h = ik((-.20, -.01, 1.385), T, L1, L2, (-.75, .25, -.9))
            key(ur, f, (-.20, -.01, 1.385), aim((-.20, -.01, 1.385), e))
            key(fr, f, e, aim(e, h))
            key(hr, f, h, Quaternion((0, 0, 1), .3))
            lean = Quaternion((0, 1, 0), vel.x * .28) @ Quaternion((1, 0, 0), .08)
            key(lamp, f, h + Vector((0, -.022, .01)), lean)
            ring = .32 * math.sin(TAU * 3.1 * t)
            B = Vector((.27 + .02 * ring, -.33, 1.27 + .03 * math.sin(w * 2)))
            e, h = ik((.20, -.01, 1.385), B, L1, L2, (.7, .3, -1))
            key(ul, f, (.20, -.01, 1.385), aim((.20, -.01, 1.385), e))
            key(fl_, f, e, aim(e, h))
            q = Quaternion((0, 1, 0), ring)
            key(hl, f, h, q)
            key(bl, f, h + q @ Vector((0, -.02, -.045)), q)
            if f % 2 == 1:
                gl.data.energy = 26 * (.86 + .28 * mnoise.noise((i * 9.1, t * 5, 0)) + .06)
                gl.data.keyframe_insert("energy", frame=f)
        # incense burner with rising smoke
        for s in (-1, 1):
            px, py = x + s * .78, PY + .1
            lathe("dhoop", [(.06, 0), (.03, .03), (.035, .08), (.085, .12), (.095, .17), (.08, .165), (.002, .14)], M.brass, at=(px, py, PZ), n=24)
            W, H = .55, 1.9
            c = mesh_obj("smoke", [(-W, 0, 0), (W, 0, 0), (W, 0, H), (-W, 0, H)], [(0, 1, 2, 3)], sm)
            uv = c.data.uv_layers.new(name="UV")
            for li, u in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
                uv.data[li].uv = (u[0], u[1])
            c.location = (px, py, PZ + .15)
            c.visible_shadow = False
            M.smoke.append(c)


# ---------------------------------------------------------------- river
def boat(i, x, y, rz, L=5.6):
    root = bpy.data.objects.new(f"boat{i}", None)
    bpy.context.scene.collection.objects.link(root)
    root.location, root.rotation_euler = (x, y, 0), (0, 0, rz)
    for f in range(1, FRAMES + 2, 8):
        t = f / FPS
        root.location = (x + .05 * t * (1 if i % 2 else -1), y, .02 * math.sin(t * 1.1 + i * 2))
        root.rotation_euler = (.03 * math.sin(t * 1.3 + i), .012 * math.sin(t + i), rz)
        root.keyframe_insert("location", frame=f)
        root.keyframe_insert("rotation_euler", frame=f)
    out, inn = [], []
    for k in range(25):
        u = k / 24 * 2 - 1
        w = .78 * (1 - abs(u) ** 2.6) + .03
        sh = .46 + .42 * abs(u) ** 2.5
        kd = -.20 + .45 * abs(u) ** 3
        sec = [(w * math.sin(a), kd + (sh - kd) * (1 - math.cos(a) ** .8) if math.cos(a) > 0 else sh) for a in np.linspace(-math.pi / 2, math.pi / 2, 13)]
        out.append([(u * L / 2, a, b) for a, b in sec])
        inn.append([(u * L / 2 * .97, a * .9, max(b, .10) + .02) for a, b in sec])
    for nm, r in (("hull", out), ("in", inn)):
        o = loft(nm, r, M.wood, closed=False, cap=False)
        o.parent = root
        o.modifiers.new("s", "SOLIDIFY").thickness = .035
    th = boxes("thwart", [(u - .14, u + .14, -.66, .66, .34, .38) for u in (-1.5, -.6, .3, 1.2)], M.wood)
    th.parent = root
    pts = [(u + rng.normal(0, .05), s * .32, .37) for u in (-1.5, -.6, .3, 1.2) for s in (-1, 1) if rng.random() < .85]
    face = math.pi - rz                     # everyone looks toward the ghat
    instancer(f"boat_people{i}", M.c_sit, pts, [(0, 0, face + rng.normal(0, .25)) for _ in pts], np.full(len(pts), .95), mode="crowd", parent=root)
    instancer(f"boatman{i}", M.c_stand, [(-2.15, 0, .42)], [(0, 0, face)], mode="crowd", parent=root)
    lantern = instancer(f"lantern{i}", M.c_bulb, [(2.45, 0, .98)], scale=[2.4], parent=root)
    g = light(f"boatlight{i}", "POINT", (2.35, 0, 1.0), 9, WARM, .05)
    g.parent = root


BOATS = [(-9.5, -7.5, .10), (9.6, -8.6, -.14), (16.5, -5.2, .05), (-18, -11.5, .2), (21, -14, -.3), (-24, -5, 0)]


def river():
    mesh_obj("ganga", [(-90, -90, 0), (90, -90, 0), (90, .1, 0), (-90, .1, 0)], [(0, 1, 2, 3)], water_mat())
    # far bank: a dark line of trees with a few village lights
    x = np.linspace(-150, 150, 601)
    top = np.array([1.6 + 1.5 * mnoise.noise((a * .11, 0, 0)) + .7 * mnoise.noise((a * .6, 3, 0)) for a in x])
    V = [(a, -89, -.2) for a in x] + [(a, -89, max(.5, b)) for a, b in zip(x, top)]
    mesh_obj("far_bank", V, [(i, i + 1, 602 + i, 601 + i) for i in range(600)], M.dark)
    k = np.sort(rng.uniform(-90, 90, 46))
    instancer("far_lights", M.c_bulb, np.c_[k, np.full(46, -88.5), rng.uniform(.3, 1.1, 46)], scale=2.5 + 2 * rng.random(46))
    for i, b in enumerate(BOATS):
        boat(i, *b)
    pts = [(-1.28, -8.62), (-2.05, -7.7), (-.35, -7.1)]       # hero offerings for the last shot
    tries = 0
    while len(pts) < 300 and tries < 60000:
        tries += 1
        x, y = rng.uniform(-24, 24), -1.4 - 26 * rng.random() ** 1.5
        if abs(x) < 3.2 and -24.5 < y < -15.5:              # keep the camera lane clear
            continue
        if abs(x + 1.25) < 1.35 and -11 < y < -7:
            continue
        if any(abs(x - bx) < 3.6 and abs(y - by) < 1.7 for bx, by, _ in BOATS):
            continue
        if min((x - a) ** 2 + (y - b) ** 2 for a, b in pts) < .30:
            continue
        pts.append((x, y))
    p = np.c_[np.array(pts), np.full(len(pts), -.012)]
    rz = np.c_[np.zeros((len(p), 2)), rng.random(len(p)) * TAU]
    s = 1.0 + .25 * rng.random(len(p))
    bowls = instancer("floating_diyas", M.c_float, p, rz, s, mode="float")
    # only bowls that come near a camera need a real light; the phase attribute is copied so they ride together
    near = (np.abs(p[:, 0]) < 5) & (p[:, 1] > -19)
    fl = instancer("floating_lights", M.c_glow, p[near] + [0, 0, .19], None, np.ones(near.sum()), mode="float", idx=np.zeros(near.sum(), int))
    ph = np.zeros(len(p), np.float32)
    bowls.data.attributes["ph"].data.foreach_get("value", ph)
    fl.data.attributes["ph"].data.foreach_set("value", ph[near])
    print("floating diyas", len(p))


# ---------------------------------------------------------------- light, air, sky, cameras
def atmosphere():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("dusk")
    sc.world = w
    if w.node_tree is None:
        w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N = nt.nodes
    out, bg, tc, sep, r = (N.new(k) for k in ("ShaderNodeOutputWorld", "ShaderNodeBackground", "ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    link(nt, tc.outputs["Generated"], sep.inputs[0])
    ad = N.new("ShaderNodeMath")            # elevation, pushed bluer away from the sunset (+y)
    ad.operation = "MULTIPLY_ADD"
    ad.inputs[1].default_value, ad.inputs[2].default_value = -.30, .30
    link(nt, sep.outputs[1], ad.inputs[0])
    su = N.new("ShaderNodeMath")
    link(nt, ad.outputs[0], su.inputs[0])
    link(nt, sep.outputs[2], su.inputs[1])
    link(nt, su.outputs[0], r.inputs[0])
    e = r.color_ramp.elements
    e[0].position, e[0].color = 0, (.55, .20, .10, 1)
    e[1].position, e[1].color = 1, (.010, .018, .055, 1)
    for p, c in ((.16, (.42, .15, .13, 1)), (.34, (.15, .09, .17, 1)), (.58, (.038, .046, .125, 1))):
        e.new(p).color = c
    link(nt, r.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = .75
    link(nt, bg.outputs[0], out.inputs[0])
    # flood beams from the terrace over priests and river
    for x, tx, col, pw in BEAMS:
        light("beam", "SPOT", (x, BEAM_Y, BEAM_Z), pw, col, .12, target=(tx, BEAM_TY, 0), spot_size=BEAM_ANGLE, spot_blend=.35)
    # architectural uplights
    for x, y, z, tx, ty, tz, pw, col in ((3.8, 19.8, 5.7, 3.8, 25.5, 17, 4500, AMBER), (-7.5, 20.4, 5.7, -7.5, 26, 12, 5000, WARM), (13, 20.6, 5.7, 13, 26, 13, 3600, WARM),
                                       (21.5, 20, 5.7, 21.5, 25, 12, 4200, AMBER), (-16, 21.5, 5.7, -16, 26, 13, 4200, AMBER), (-22, 20.6, 5.7, -22, 26, 12, 3000, WARM),
                                       (-31, 20, 5.7, -31, 26, 11, 3600, WARM), (32, 20.6, 5.7, 32, 26, 12, 3600, WARM), (-41, 21, 5.7, -41, 27, 16, 6000, AMBER)):
        light("uplight", "SPOT", (x, y + 1.2, z + 2.3), pw * .3, col, .3, target=(tx, ty, tz), spot_size=1.9, spot_blend=.8)
    # soft glow the festoon bulbs give the crowd, and a cool dusk rim from the sky
    for x in (-13, -4.5, 4.5, 13):
        a = light("festoon_fill", "AREA", (x, 11, 9.5), 800, WARM, 6, target=(x, 9.5, 0))
        a.visible_glossy = False
    for x in PRIESTS_X:
        light("arch_glow", "POINT", (x, PY + 1.0, 3.3), 24, WARM, .35)
    fill = light("front_fill", "AREA", (0, -13, 7), 800, (1, .66, .42), 12, target=(0, 3, 1.5))
    fill.visible_glossy = False             # must not show up as a panel in the river


def smoothstep(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def cameras():
    sc = bpy.context.scene
    cams = []
    lampw = lambda f: Vector((PRIESTS_X[3] - .10 + .20 * math.sin(TAU * f / FPS / 3.2), PY - .43, PZ + 1.65 + .17 * math.cos(TAU * f / FPS / 3.2)))
    lerp = lambda a, b, t: Vector(a).lerp(Vector(b), t)
    spec = [
        (26, 2.8, lambda f, t: (lerp((2.6, -25, 1.75), (-.4, -17.5, 2.1), .5 * t + .5 * smoothstep(t)), lerp((.6, 6, 6.0), (0, 6, 5.0), t), Vector((0, 1, 2)))),
        (52, 2.0, lambda f, t: (lerp((-15.6, -1.0, 2.15), (-13.9, -.55, 2.45), t), lerp((-6, 2.35, 2.15), (-6, 2.4, 2.35), t), Vector((-8, 1.9, 2.4)))),
        (42, 1.6, lambda f, t: (lerp((-1.0, 3.32, 2.78), (-.66, 3.38, 2.92), t), lampw(f).lerp(Vector((.02, 1.77, 2.62)), .75), lampw(f))),
        (29, 2.0, lambda f, t: (lerp((.55, -9.75, .34), (0, -19.5, 6.4), smoothstep((t - .16) / .84)), lerp((.40, -6.0, .16), (0, 8, 6.3), smoothstep((t - .08) / .80)),
                               lerp((.5, -8.62, .1), (0, 3, 2), smoothstep((t - .22) / .5)))),
    ]
    for i, ((a, b), (lens, fst, fn)) in enumerate(zip(SHOTS, spec)):
        d = bpy.data.cameras.new(f"cam{i + 1}")
        d.lens, d.dof.use_dof, d.dof.aperture_fstop = lens, True, fst
        d.clip_start = .02
        c = bpy.data.objects.new(f"cam{i + 1}", d)
        sc.collection.objects.link(c)
        c.rotation_mode = "QUATERNION"
        for f in range(a - 1, b + 2):
            p, tgt, foc = fn(f, (f - a) / (b - a))
            s = f / FPS
            p = p + Vector((.008 * math.sin(s * 1.7), 0, .008 * math.sin(s * 2.1 + 1)))
            key(c, f, p, (tgt - p).to_track_quat("-Z", "Y"))
            d.dof.focus_distance = max(.3, (foc - p).dot((tgt - p).normalized()))
            d.dof.keyframe_insert("focus_distance", frame=f)
        cams.append(c)
    return cams


def build(tex):
    global TEX
    TEX = tex
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 1, FRAMES
    M.smoke = []
    materials()
    prototypes()
    architecture()
    decoration()
    crowd()
    priests()
    river()
    atmosphere()
    return cameras()
