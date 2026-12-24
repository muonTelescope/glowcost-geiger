"""How the case spreads the lights: path traces the sliced plastic, bead by bead, and records every light on its own.   blender -b --factory-startup --python light.py -- NAME LEDS.json [samples] [seed]
Reads NAME.npz (beads.py). LEDS.json: [[x, y], ...] in mm, y positive = low voltage side. Three square-on views: front (low voltage side, 35 degrees up), top, back. Prints evenness, dark area and control; writes NAME_light.json (brightness per 1 mm slice, tuned brightness per light) and NAME_light.png.
Assumes a Lambertian 1.0 x 0.8 mm emitter, plastic of index 1.57 that absorbs nothing, with open hairline gaps between the beads and rough gap walls (ROUGH, chosen by eye), an outer skin sanded matte (SAND, roughness .55, a guess; .1 = as printed), a glossy black board and a steel tube. How cloudy a real print is was not measured, so treat results as comparisons between shapes."""
import bpy, json, math, os, sys, time, numpy as np, OpenImageIO as oiio
a = sys.argv[sys.argv.index("--") + 1:]; NAME, LEDS = a[0], json.load(open(a[1])); SAMP = int(a[2]) if len(a) > 2 else 512; SEED = int(a[3]) if len(a) > 3 else 0; mm = .001; AX = 6.9; T0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
for d in pr.devices: d.use = True
c = sc.cycles; c.device = "GPU"; c.samples = SAMP; c.seed = SEED; c.use_denoising = False; c.use_adaptive_sampling = False; FAST = os.environ.get("FAST") == "1"; c.max_bounces = c.transmission_bounces = c.glossy_bounces = 32 if FAST else 96; c.diffuse_bounces = 6 if FAST else 16; c.sample_clamp_indirect = c.sample_clamp_direct = 0; c.blur_glossy = 0; c.caustics_refractive = c.caustics_reflective = True
def mat(n, col, r, metal=0, trans=0):
    x = bpy.data.materials.new(n); x.use_nodes = True; b = x.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (col, col, col, 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = metal; b.inputs["Transmission Weight"].default_value = trans; b.inputs["IOR"].default_value = 1.57 if trans else 1.5; return x
def cube(n, x, y, z, m): bpy.ops.mesh.primitive_cube_add(size=1, location=[sum(q) / 2 * mm for q in (x, y, z)]); o = bpy.context.object; o.scale = [(q[1] - q[0]) * mm for q in (x, y, z)]; o.data.materials.append(m); return o
BLACK, STEEL, GREY = mat("mask", .02, .25), mat("steel", .6, .26, 1), mat("part", .25, .5)
d = np.load(NAME + ".npz"); v = d["v"] - np.float32([0, 0, 0]); f = d["f"]; w = v * mm; p, q, r, s = (w[f[:, i]] for i in range(4))
if (np.einsum("ij,ij->i", p, np.cross(q, r)) + np.einsum("ij,ij->i", p, np.cross(r, s))).sum() < 0: f = f[:, ::-1]
me = bpy.data.meshes.new("case"); n = len(f); me.vertices.add(len(w)); me.vertices.foreach_set("co", w.astype(np.float32).ravel()); me.loops.add(4 * n); me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel()); me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, 4 * n, 4, dtype=np.int32)); me.polygons.foreach_set("use_smooth", np.ones(n, bool))
M_ = mat("petg", 1, float(os.environ.get("ROUGH", .4)), 0, 1); SKIN = mat("skin", 1, float(os.environ.get("SAND", .55)), 0, 1); SC = float(os.environ.get("SCATTER", 0))      # SCATTER: scattering events per mm inside the plastic, 0 = clear, about 0.5 = milky translucent (a guess, not a data sheet value)
if SC: nt = M_.node_tree; q = nt.nodes.new("ShaderNodeVolumeScatter"); q.inputs["Color"].default_value = (.995, .995, .995, 1); q.inputs["Density"].default_value = SC / mm; q.inputs["Anisotropy"].default_value = .7; nt.links.new(q.outputs[0], nt.nodes["Material Output"].inputs["Volume"]); c.volume_bounces = 64
AB = float(os.environ.get("ABSORB", 0))      # loss per mm inside the plastic at the lights' own red. Transparent red PETG passes red; how much it keeps is a guess, 0 to .05
for m_ in (M_, SKIN) if AB else ():
    nt = m_.node_tree; q = nt.nodes.new("ShaderNodeVolumeAbsorption"); q.inputs["Color"].default_value = (0, 0, 0, 1); q.inputs["Density"].default_value = AB / mm; nt.links.new(q.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
me.materials.append(M_); me.materials.append(SKIN); me.polygons.foreach_set("material_index", d["outer"].astype(np.int32)); me.update(calc_edges=True); sc.collection.objects.link(bpy.data.objects.new("case", me))
cube("board", (-59.5, 59.5), (-15.7, 15.7), (-1.6, 0), BLACK); cube("base", (-60, 60), (-16, 16), (-6.8, -5.6), SKIN); bpy.ops.mesh.primitive_cylinder_add(radius=5 * mm, depth=88 * mm, location=(0, 0, AX * mm), rotation=(0, math.pi / 2, 0), vertices=96); bpy.context.object.data.materials.append(STEEL); bpy.ops.object.shade_smooth()
for s_ in (1, -1): bpy.ops.mesh.primitive_cylinder_add(radius=4.6 * mm, depth=9 * mm, location=(s_ * 49.5 * mm, 0, AX * mm), rotation=(0, math.pi / 2, 0), vertices=64); bpy.context.object.data.materials.append(STEEL); [cube("clip", tuple(sorted((47.4 * s_, 54 * s_))), tuple(sorted((3.4 * q_, 3.8 * q_))), (0, 11), STEEL) for q_ in (1, -1)]
for x, y, h in ((-30, 13.1, 4.25), (30, 13.1, 4.25)): cube("port", (x - 3, x + 3), (y - 1.1, y + 1.9), (0, h), GREY)
cube("usb", (-57.8, -48.8), (9.3, 16.6), (0, 3.2), STEEL); vl = sc.view_layers[0]
for i, (x, y) in enumerate(LEDS):
    vl.lightgroups.add(name=f"L{i:02d}"); cube("body", (x - .8, x + .8), (y - .4, y + .4), (.02, .6), GREY); bpy.ops.mesh.primitive_plane_add(size=1, location=(x * mm, y * mm, .62 * mm)); o = bpy.context.object; o.scale = (1.0 * mm, .8 * mm, 1); m = bpy.data.materials.new("e"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); e = nt.nodes.new("ShaderNodeEmission"); e.inputs[1].default_value = 100; nt.links.new(e.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0]); o.data.materials.append(m); o.lightgroup = f"L{i:02d}"
im = sc.render.image_settings
try: im.media_type = "MULTI_LAYER_IMAGE"
except Exception: pass
im.file_format = "OPEN_EXR_MULTILAYER"; W, HH, PX = (310, 100, .4) if FAST else (620, 200, .2); sc.render.resolution_x, sc.render.resolution_y = W, HH
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = W * PX * mm; cam.data.clip_end = 10; resp, pics, masks = [], [], []
for name, az, el in (("front", 1, 35), ("top", 1, 89.9), ("back", -1, 35)):
    e = math.radians(el); D = np.array([0, az * math.cos(e), math.sin(e)]); up = np.array([0, -az * math.sin(e), math.cos(e)]); right = np.cross(up, D); C = np.array([0, 0, 5.]); cam.location = [float(t) for t in (C + D * 200) * mm]
    import mathutils; cam.rotation_euler = mathutils.Matrix([[right[i], up[i], D[i]] for i in range(3)]).to_euler()
    T1 = time.time(); sc.render.filepath = os.path.abspath(f"{NAME}_{name}.exr"); bpy.ops.render.render(write_still=True); print(f"light   {name} rendered in {time.time() - T1:.0f} s"); G = np.stack([np.asarray(oiio.ImageBuf(sc.render.filepath, k + 1, 0).get_pixels(oiio.FLOAT))[:, :, 0] for k in range(len(LEDS))], 2)
    u = v - C.astype(np.float32); M = np.zeros((HH, W), bool); cx = ((u @ right.astype(np.float32)) / PX + W / 2).astype(int); cy = (HH / 2 - (u @ up.astype(np.float32)) / PX).astype(int); M[np.clip(cy, 0, HH - 1), np.clip(cx, 0, W - 1)] = True
    X = (np.arange(W) + .5 - W / 2) * PX * right[0]; B = np.floor(X + 60).astype(int); R_ = np.zeros((len(LEDS), 120), np.float32)
    for k in range(120):
        t = M & (B == k)[None, :]
        if t.any(): R_[:, k] = G[t].mean(0)
    resp.append(R_); pics.append(G.sum(2)); masks.append(M); os.remove(sc.render.filepath)
resp, pics, masks = np.array(resp), np.array(pics), np.array(masks); L = np.array(LEDS); mid = np.abs(np.arange(120) - 59.5) <= 58; R = resp[:, :, mid]      # view, light, slice
def even(P): return f"{P.std() / P.mean():.2f}/{P.min() / P.mean():.2f}"      # spread over mean / darkest slice over mean
S = np.concatenate([R[k] / R[k].sum(0).mean() for k in range(3)], 1); w_ = np.ones(len(LEDS))      # brightness per light that flattens all three views, none negative, brightest = 1
for _ in range(4000): w_ = np.clip(w_ - .5 * (S @ (w_ @ S - 1)) / np.linalg.norm(S @ S.T, 2), 0.02, None)
Kb = 5 if FAST else 10; Ka = Kb // 2
def blur(I): q = np.cumsum(np.cumsum(np.pad(I, ((Kb - Ka + 1, Ka), (Kb - Ka + 1, Ka))), 0), 1); return (q[Kb:, Kb:] - q[:-Kb, Kb:] - q[Kb:, :-Kb] + q[:-Kb, :-Kb])[:I.shape[0], :I.shape[1]] / Kb ** 2
def dark(P, M): P = blur(P * M) / np.maximum(blur(M * 1.), .05); q = P[M]; return (q < .25 * q.mean()).mean()
def hot(P, M): P = blur(P * M) / np.maximum(blur(M * 1.), .05); q = P[M]; return np.percentile(q, 99) / q.mean()      # brightest 1 % (2 mm patches) over the mean
print(f"light {NAME} {len(LEDS)} lights {time.time() - T0:.0f} s")
for k, n in enumerate(("front", "top", "back")): P = R[k].sum(0); print(f"light   {n}: brightness {P.mean():.4f}  equal lights {even(P)}  tuned {even(w_ @ R[k])}  dark area {dark(pics[k], masks[k]):.0%}  hot spots {hot(pics[k], masks[k]):.1f}x")
x = np.arange(120)[mid] - 59.5; reach = [R[:, i][:, np.abs(x - L[i, 0]) <= 8].sum() / R[:, i].sum() for i in range(len(LEDS))]; print(f"light   control: {np.median(reach):.0%} of a light's glow lands within 8 mm of it (least {min(reach):.0%}); tuned brightness {(w_ / w_.max()).min():.2f} to 1, mean {(w_ / w_.max()).mean():.2f}")
json.dump(dict(leds=LEDS, tuned=(w_ / w_.max()).round(3).tolist(), front=(w_ @ resp[0]).round(5).tolist(), top=(w_ @ resp[1]).round(5).tolist(), back=(w_ @ resp[2]).round(5).tolist(), equal=[resp[k].sum(0).round(5).tolist() for k in range(3)]), open(NAME + "_light.json", "w"))
I = np.concatenate(pics, 0); I = np.clip(I / (np.percentile(I[np.concatenate(masks, 0)], 97)), 0, 1) ** (1 / 2.2); b = oiio.ImageBuf(oiio.ImageSpec(W, 3 * HH, 1, oiio.UINT8)); b.set_pixels(b.roi, I[:, :, None].astype(np.float32)); b.write(NAME + "_light.png")
