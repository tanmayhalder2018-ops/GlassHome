"""Render frames to linear EXR.  python render.py TEX_DIR OUT_DIR WIDTH SAMPLES FRAMES(e.g. 1-480:2 or 40,200) [--save f.blend]"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import scene

tex, out, width, spp, spec = sys.argv[1:6]
t0 = time.time()
cams = scene.build(os.path.abspath(tex))
print("built in %.1fs" % (time.time() - t0), flush=True)
frames = []
for part in spec.split(","):
    rng, _, st = part.partition(":")
    a, _, b = rng.partition("-")
    frames += range(int(a), int(b or a) + 1, int(st or 1))

sc = bpy.context.scene
r, c = sc.render, sc.cycles
r.engine = "CYCLES"
r.resolution_x, r.resolution_y = int(width), int(width) * 9 // 16
r.use_persistent_data = True
r.use_motion_blur, r.motion_blur_shutter = True, .45
r.image_settings.media_type = "MULTI_LAYER_IMAGE"
r.image_settings.file_format = "OPEN_EXR_MULTILAYER"
sc.view_layers[0].use_pass_z = True
r.image_settings.exr_codec = "DWAA"
r.image_settings.color_depth = "16"
r.threads_mode, r.threads = "FIXED", int(os.environ.get("THREADS", os.cpu_count()))
c.samples, c.use_adaptive_sampling, c.adaptive_threshold = int(spp), True, .03
c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
c.denoising_input_passes, c.denoising_prefilter = "RGB_ALBEDO_NORMAL", "FAST"
c.use_light_tree = True
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 3, 1, 2, 1
c.transparent_max_bounces = 10
c.caustics_reflective = c.caustics_refractive = False
c.sample_clamp_indirect, c.sample_clamp_direct = 3, 0
c.seed = 0
os.makedirs(out, exist_ok=True)
for f in frames:
    path = f"{out}/f{f:04d}.exr"
    if os.path.exists(path):            # resumable
        continue
    sc.frame_set(f)
    shot = next(i for i, (a, b) in enumerate(scene.SHOTS) if a <= f <= b)
    sc.camera = cams[shot]
    cp = sc.camera.matrix_world.translation
    for s in scene.M.smoke:             # smoke sheets turn to the camera
        d = cp - s.location
        s.rotation_euler = (0, 0, scene.math.atan2(d.y, d.x) + scene.math.pi / 2)
    cam = sc.camera
    json.dump(dict(cam=[list(v) for v in cam.matrix_world], lens=cam.data.lens, lamps=[
        [*l.matrix_world.translation, l.data.energy] for l in sc.objects if l.name.startswith("lamp_light")]), open(f"{out}/f{f:04d}.json", "w"))
    r.filepath = path + ".tmp.exr"
    t = time.time()
    bpy.ops.render.render(write_still=True)
    os.replace(r.filepath, path)
    print("frame %d %.1fs" % (f, time.time() - t), flush=True)
