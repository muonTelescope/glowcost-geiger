# Cycles renders of the Rev B Geiger board (run on chimera through render.sh):
#   blender -b --factory-startup --python render.py -- DIR OUT VIEW [scale] [samples]        views: hero, tiled, open, exploded, section, infill, board, detail, bottom, underside (studio light), ionize, ionpairs, magfield (simulation results), glow, glowside, glowtop, glowlevels, glowend (dim light, LEDs lit), gallery, galleryroom, galleryclose (64 of them as a wall piece)
# DIR: board.glb (kicad-cli, origin on the tube axis), beads.npz and beads_cut.npz (the sliced case, beads.py), t_*.stl (tube parts). Millimetres in, metres in Blender. x along the tube, + end at +x, 400 V side at -y, board underside at z = 0.
import bpy, bmesh, json, math, os, sys, time
T0 = time.time()
from mathutils import Matrix, Vector
a = sys.argv[sys.argv.index("--") + 1:]; DIR, OUT, VIEW = os.path.abspath(a[0]), os.path.abspath(a[1]), a[2]; SCALE = float(a[3]) if len(a) > 3 else 1; SAMP = int(a[4]) if len(a) > 4 else 160; FROST = float(a[5]) if len(a) > 5 else 0; mm = .001; ZB = 1.64; ZT = ZB + 6.9
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences
for t in ("OPTIX", "CUDA", "METAL"):
    try: pr.compute_device_type = t; pr.get_devices(); [setattr(d, "use", True) for d in pr.devices]; sc.cycles.device = "GPU"; break
    except Exception as e: print(t, e)
ART = VIEW.startswith("gallery"); GLOW = ART or VIEW.startswith("glow"); DIM = GLOW or VIEW in ("ionize", "ionpairs", "magfield"); sc.cycles.max_bounces = 64; sc.cycles.transmission_bounces = 64; sc.cycles.transparent_max_bounces = 32; sc.cycles.sample_clamp_indirect = 8; sc.cycles.samples = SAMP; sc.cycles.use_denoising = True; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
def mat(n, c, r=.5, m=0., al=1., coat=0., trans=0., emit=0.):
    x = bpy.data.materials.new(n); x.use_nodes = True; b = x.node_tree.nodes["Principled BSDF"]
    for k, v in (("Base Color", (*c, 1)), ("Roughness", r), ("Metallic", m), ("Alpha", al), ("Coat Weight", coat), ("Transmission Weight", trans)): b.inputs[k].default_value = v
    if emit: b.inputs["Emission Color"].default_value = (*c, 1); b.inputs["Emission Strength"].default_value = emit
    return x
STEEL = mat("steel", (.60, .61, .62), .26, 1); NICKEL = mat("nickel", (.78, .77, .74), .22, 1); BROWN = mat("bakelite", (.13, .035, .012), .32, 0, 1, .4); GLASS = mat("glass", (.75, .85, .82), .08, 0, 1, 0, .8); GAS = mat("gas", (.95, .55, .30), .5, 0, .10)
PETG = mat("petg", (.965, .98, .985), .06, 0, 1, 0, 1); PETG.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.57      # clear plastic; the haze comes from the real beads and air gaps, not from this material
SANDED = mat("sanded", (.965, .98, .985), max(FROST, .06), 0, 1, 0, 1); SANDED.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.57      # FROST: roughness of the outside faces only, as if sanded; 0 = as printed
SCREW = mat("screw", (.55, .55, .56), .25, 1); TIN = mat("solder", (.80, .81, .82), .28, 1)
def mesh(n, V, F, m, smooth=True):
    me = bpy.data.meshes.new(n); me.from_pydata([[c * mm for c in v] for v in V], [], F); me.materials.append(m); me.validate(); o = bpy.data.objects.new(n, me); sc.collection.objects.link(o)
    if smooth: [setattr(p, "use_smooth", True) for p in me.polygons]
    return o
def stl(n, m, dz=0):
    bpy.ops.wm.stl_import(filepath=f"{DIR}/{n}.stl", global_scale=mm); o = bpy.context.selected_objects[0]; o.name = n; o.data.materials.clear(); o.data.materials.append(m); o.location.z = (ZT + dz) * mm; bpy.context.view_layer.objects.active = o
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35)); return o
def printed(dz=0, cut=False):      # the sliced case, bead by bead (beads.py), as printed: board side down
    import numpy as np
    d = np.load(f"{DIR}/beads{'_cut' if cut else ''}.npz"); v = d["v"] * mm; f = d["f"]; a, b, c = (v[f[:, i]] for i in range(3)); e = v[f[:, 3]]; vol = (np.einsum("ij,ij->i", a, np.cross(b, c)) + np.einsum("ij,ij->i", a, np.cross(c, e))).sum() / 6
    if vol < 0: f = f[:, ::-1]
    me = bpy.data.meshes.new("case"); n = len(f); me.vertices.add(len(v)); me.vertices.foreach_set("co", v.astype(np.float32).ravel()); me.loops.add(4 * n); me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel()); me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, 4 * n, 4, dtype=np.int32)); me.polygons.foreach_set("use_smooth", np.ones(n, bool)); me.materials.append(PETG); me.materials.append(SANDED); me.polygons.foreach_set("material_index", (d["outer"] & (FROST > 0)).astype(np.int32)); me.update(calc_edges=True)
    o = bpy.data.objects.new("case", me); o.location.z = (ZB + dz) * mm; sc.collection.objects.link(o); print("case", n, "quads", round(abs(vol) * 1e9), "mm3"); return o
def sheet(n, prof, x0, x1, t, m):      # bent sheet metal: profile in (y, z), extruded along x
    o = mesh(n, [(x, y, z) for y, z in prof for x in (x0, x1)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)], m); s = o.modifiers.new("s", "SOLIDIFY"); s.thickness = t * mm; s.offset = 0; return o
def tubecurve(n, P, r, m):
    cu = bpy.data.curves.new(n, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r * mm; cu.bevel_resolution = 6; s = cu.splines.new("POLY"); s.points.add(len(P) - 1); [setattr(q, "co", (*(c * mm for c in p), 1)) for q, p in zip(s.points, P)]; cu.use_fill_caps = True; o = bpy.data.objects.new(n, cu); sc.collection.objects.link(o); cu.materials.append(m); return o
def clip(s):      # LS-601 fuse clip: base strip, two leaf springs that hold the tube's end cap, two pins through the board. Shape after the drawing
    c = s * 50.7; prof = [(0, .25), (2.9, .25), (3.55, .7), (3.75, 1.8), (3.75, 4.0), (3.5, 5.6), (3.38, 6.9), (3.3, 8.2), (2.75, 9.3), (3.1, 10.2), (3.7, 10.9)]
    J = [sheet("leaf", [(q * y, ZB + z) for y, z in prof], c - 3.3, c + 3.3, .4, NICKEL) for q in (1, -1)]
    for q in (1, -1): bpy.ops.mesh.primitive_cube_add(size=1, location=((c + 3.5 * q) * mm, 0, (ZB - 1.6) * mm)); o = bpy.context.object; o.scale = (.5 * mm, 1.4 * mm, 3.8 * mm); o.data.materials.append(NICKEL); J.append(o)
    return J
def tray(dz=0): return stl("base", PETG, dz)
def board():
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=DIR + "/board.glb"); new = [o for o in bpy.data.objects if o not in old]
    MK = dict(mask=mat("mask", (.006, .006, .007), .30, 0, .84, .25), silk=mat("silk", (.88, .88, .85), .6), copper=mat("cu", (.95, .55, .35), .3, 1), pad=mat("tin", (.80, .81, .82), .28, 1), via=mat("viacu", (.95, .55, .35), .3, 1), body=mat("fr4", (.40, .42, .20), .7))
    for o in new:
        if o.type != "MESH": continue
        n = (o.data.name + " " + o.name).lower()
        if n.startswith("revb"): k = "mask" if "soldermask" in n else "silk" if "silk" in n else "pad" if "_pad" in n else "copper" if "copper" in n else "via" if "_via" in n else "body"; o.data.materials.clear(); o.data.materials.append(MK[k])
        else:
            for s in o.material_slots:
                b = s.material and s.material.use_nodes and s.material.node_tree.nodes.get("Principled BSDF")
                if b: r, g, bl, _ = b.inputs["Base Color"].default_value; metal = abs(r - g) < .06 and abs(g - bl) < .06 and r > .45; b.inputs["Metallic"].default_value = .9 if metal else 0; b.inputs["Roughness"].default_value = .28 if metal else .45
    print("board meshes", sorted({o.data.name for o in new if o.type == "MESH"})[:60])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-5.4 * mm, 12.1 * mm, (ZB + .42) * mm)); o = bpy.context.object; o.scale = (3 * mm, 3 * mm, .75 * mm); o.data.materials.append(mat("epoxy", (.018, .018, .019), .55)); new.append(o)      # controller: KiCad ships no model for this package
    bpy.ops.mesh.primitive_cylinder_add(radius=.16 * mm, depth=.02 * mm, location=(-6.45 * mm, 13.15 * mm, (ZB + .80) * mm)); bpy.context.object.data.materials.append(mat("mark", (.45, .45, .45), .6)); new.append(bpy.context.object)
    for i, t in enumerate(("CH32X035", "F8U6")):
        cu = bpy.data.curves.new("t", "FONT"); cu.body = t; cu.size = .5 * mm; cu.align_x = "CENTER"; o = bpy.data.objects.new("t", cu); o.location = (-5.4 * mm, (12.05 - .6 * i) * mm, (ZB + .805) * mm); sc.collection.objects.link(o); cu.materials.append(mat("mark2", (.45, .45, .45), .6)); new.append(o)
    c = (1., .035, .01); LED = json.load(open(DIR + "/leds.json"))
    for i, (x, y) in enumerate(() if ART else LED):      # the 42 red lights; "glowlevels" sets each to its own brightness (a comet running round the case), the rest show them all alike
        d = (26 - i) % len(LED); on = 0. if VIEW == "magfield" else .008 + .992 * math.exp(-d / 5) if VIEW == "glowlevels" else (1. if GLOW else .4)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x * mm, y * mm, (ZB + .45) * mm)); o = bpy.context.object; o.scale = (1.06 * mm, .82 * mm, .62 * mm); o.data.materials.append(mat("led", c, .3, 0, 1, 0, 0, (60 if GLOW else 5) * on)); new.append(o)
        l = bpy.data.lights.new("led", "POINT"); l.color = c; l.energy = (.03 if GLOW else .0006) * on; l.shadow_soft_size = .4 * mm; q = bpy.data.objects.new("led", l); q.location = (x * mm, y * mm, (ZB + 1.1) * mm); sc.collection.objects.link(q)
    return new
def tube(dz=0, gas=False): return [stl("t_" + n, m, dz) for n, m in (("Shell", STEEL), ("Anode", NICKEL), ("SealPlus", STEEL), ("SealMinus", STEEL), ("GlassPlus", GLASS), ("GlassMinus", GLASS), ("CollarPlus", BROWN), ("CollarMinus", BROWN), ("CapPlus", NICKEL), ("CapMinus", NICKEL)) + ((("Gas", GAS),) if gas else ())]
def lathe(n, rows, x, y, z, m, close=True, seg=96):      # rows: (radius or f(angle), height), swept round z
    V = [(x + r_ * math.cos(t), y + r_ * math.sin(t), z + (h(t) if callable(h) else h)) for r, h in rows for t in (2 * math.pi * i / seg for i in range(seg)) for r_ in ((r(t) if callable(r) else r),)]; k = len(rows)
    F = [(seg * a + i, seg * a + (i + 1) % seg, seg * ((a + 1) % k) + (i + 1) % seg, seg * ((a + 1) % k) + i) for a in range(k if close else k - 1) for i in range(seg)]; o = mesh(n, V, F, m); o.data.shade_smooth()
    bpy.context.view_layer.objects.active = o; [q.select_set(q == o) for q in sc.objects]; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode="OBJECT"); bpy.ops.object.shade_auto_smooth(angle=math.radians(32)); return o
def thread(z0, z1, rmin, rmax, step=.5 / 12):      # M3 x 0.5: one row every twelfth of a turn's rise, radius follows the 60 degree profile
    def r(z): return lambda t: rmin + (rmax - rmin) * min(1, max(0, 1.25 * (1 - abs(2 * (((z / .5) - t / (2 * math.pi)) % 1) - 1)) - .1))
    return [(r(z0 + step * i), z0 + step * i) for i in range(int(round((z1 - z0) / step)) + 1)]
def screws(dz=0, nuts=True, bolts=True):      # M3 x 8 socket head screws (DIN 912) into the solder nuts; dz lifts the screws
    for x, y in ((-44.6, 9.6), (44.6, 9.6), (-44.6, -9.6), (44.6, -9.6)):
        if bolts:
            zs = ZB + 4.0 + dz; knurl = lambda b: lambda t: b - .07 * abs(math.sin(24 * t)); hexa = lambda k: lambda t: k * 1.25 / math.cos((t % (math.pi / 3)) - math.pi / 6)
            lathe("screw", [(.02, -8), (1.05, -8), (1.22, -7.8)] + thread(-7.75, -.35, 1.2, 1.47) + [(1.47, -.3), (1.47, 0), (2.55, 0), (2.72, .12), (knurl(2.75), .3), (knurl(2.75), 2.55), (2.72, 2.7), (2.5, 3.0), (1.62, 3.0), (hexa(1.0), 2.82), (hexa(1.0), 1.5), (.02, 1.15)], x, y, zs, SCREW, False, 192)
        if nuts:
            lathe("nut", [(2.0, -1.35), (2.05, -1.2), (2.05, 0), (2.7, 0), (2.8, .1), (2.8, 1.88), (2.68, 2.0), (1.68, 2.0)] + thread(-1.2, 1.85, 1.25, 1.52)[::-1] + [(1.65, -1.35)], x, y, ZB + .06, NICKEL, True, 144)
            lathe("fillet", [(2.78, 0), (2.98, .02), (2.88, .07), (2.82, .16), (2.79, .32)], x, y, ZB + .05, TIN, False)
def magnets(dz=0):      # four 4 x 2 mm discs beside the screws
    for x in (-44.6, 44.6):
        for y in (-14.15, 14.15): bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=2 * mm, depth=2 * mm, location=(x * mm, y * mm, (ZB + 2.1 + dz) * mm), rotation=(math.pi / 2, 0, 0)); bpy.context.object.data.materials.append(NICKEL)
def studio(c, s, floor):
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (.80, .84, .90, 1); b.inputs[1].default_value = .035 if DIM else .4; c = Vector(c) * mm
    bpy.ops.mesh.primitive_plane_add(size=30 * s, location=(c.x, c.y, floor * mm)); bpy.context.object.data.materials.append(mat("floor", (.10, .10, .11) if DIM else (.55, .56, .58), .35 if DIM else .5))
    for loc, e, z, col in (((-1.1, -1.3, 1.9), 42, 1.2, (1, .97, .92)), ((1.7, -.6, 1.1), 16, 1.6, (.9, .95, 1)), ((.2, 1.7, 1.2), 24, 1, (1, 1, 1))):
        l = bpy.data.lights.new("a", "AREA"); l.energy = e * s * s * (.07 if GLOW else .16 if DIM else 1); l.size = z * s; l.color = col; o = bpy.data.objects.new("a", l); o.location = c + Vector(loc) * s; sc.collection.objects.link(o); o.rotation_euler = (c - o.location).to_track_quat("-Z", "Y").to_euler()
def shoot(tgt, az, el, dist, lens=60, res=(2200, 1200), ortho=None):      # az 180 = from the 400 V side (-y), 270 = from the - end
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; t = Vector(tgt) * mm; e, z = math.radians(el), math.radians(az); cam.location = t + Vector((math.cos(e) * math.sin(z), math.cos(e) * math.cos(z), math.sin(e))) * dist
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens; cam.data.clip_start = .002
    if ortho: cam.data.type = "ORTHO"; cam.data.ortho_scale = ortho
    sc.render.resolution_x, sc.render.resolution_y = (int(v * SCALE) for v in res); sc.render.filepath = f"{OUT}/{VIEW}.png"; t1 = time.time(); bpy.ops.render.render(write_still=True); print("wrote", sc.render.filepath, f"scene {t1-T0:.0f} s, render {time.time()-t1:.0f} s, device {sc.cycles.device}")
def lines(n, P, r, c, e):      # many glowing polylines in one curve object
    cu = bpy.data.curves.new(n, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r * mm; cu.bevel_resolution = 2
    for p in P: s = cu.splines.new("POLY"); s.points.add(len(p) - 1); s.points.foreach_set("co", [v for q in p for v in (q[0] * mm, q[1] * mm, q[2] * mm, 1)])
    o = bpy.data.objects.new(n, cu); sc.collection.objects.link(o); cu.materials.append(mat(n, c, .5, 0, 1, 0, 0, e)); return o
def ionisation(picks):      # Geant4 steps of whole counted events (sim/tube/tracks.sh): paths, one dot per ion pair (36 eV each) along the steps that lost energy in the gas, and each freed electron's way in to the rod
    import random; random.seed(3); T = json.load(open(DIR + "/tracks.json")); G = lambda a: (a[2], a[0], a[1] + ZT)      # Geant4 has the tube along z and the beam coming down y
    paths, dots, drift = {}, [], []
    for k, idx in picks:
        for i in idx:
            for t, p, *q in T[k]["events"][i]["steps"]:
                a, b, e = q[:3], q[3:6], q[6]; paths.setdefault({"gamma": "gamma", "mu-": "muon"}.get(p, "electron"), []).append([G(a), G(b)])
                n = int(e / 36) + (random.random() < e / 36 % 1)
                for _ in range(n): f = random.random(); c = [u + (v - u) * f for u, v in zip(a, b)]; d = math.hypot(c[0], c[1]); dots.append(G(c)); drift.append([G(c), G([c[0] * .75 / d, c[1] * .75 / d, c[2]])])
    one = VIEW == "ionize"
    for k, r, c, e in (("gamma", .10, (.02, .25, 1.), 2.6), ("electron", .07, (1., .30, .01), 2.4), ("muon", .12, (.01, .8, .22), 2.0)):
        if k in paths and one: lines(k, paths[k], r, c, e)
    r = .26 if one else .10; bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2 if one else 1, radius=r); v0 = [tuple(v.co) for v in bm.verts]; bm.verts.index_update(); f0 = [[v.index for v in f.verts] for f in bm.faces]; bm.free(); n = len(v0)
    me = bpy.data.meshes.new("pairs"); me.from_pydata([[(d[i] + v[i]) * mm for i in range(3)] for d in dots for v in v0], [], [[i + n * k for i in f] for k in range(len(dots)) for f in f0]); me.materials.append(mat("pair", (1., .85, .75), .5, 0, 1, 0, 0, 14)); o = bpy.data.objects.new("pairs", me); sc.collection.objects.link(o)
    if one: lines("drift", drift, .035, (1., .08, .35), 2.2)
    print("ion pairs", len(dots))
def fieldlines():      # sim/revb/fields.py: lines from the north face of every magnet, coloured by strength; the file holds the + end, the - end is its mirror image
    L = json.load(open(DIR + "/maglines.json")); K = [(1, (.10, .03, .55), 1.2), (3, (.02, .10, .9), 1.5), (10, (.0, .35, 1.), 1.5), (30, (.0, .75, .55), 1.3), (100, (.85, .75, .05), 1.4), (1e9, (1., .22, .02), 1.8)]      # up to mT, colour, glow
    B_ = [[] for _ in K]
    for l in L:
        for s_ in (1, -1):
            run, k0 = [], None
            for x, y, z, b in l:
                k = next(i for i, q in enumerate(K) if b * 1e3 <= q[0]); p = (s_ * x, y, z + ZB); run.append(p)
                if k != k0 and k0 is not None: B_[k0].append(run); run = [p]
                k0 = k
            if len(run) > 1: B_[k0].append(run)
    [lines(f"B{i}", [p for p in P if len(p) > 1], .055, K[i][1], K[i][2]) for i, P in enumerate(B_)]
def gallery():      # 64 counters on a wall: 4 x 4 blocks of four, 125.6 mm square, turned a quarter from block to block and wired port to port in one chain
    N, U, P = 4, 31.4, 125.6 + 4; S = N * P - 4; ZC = 1500; col = bpy.data.collections.new("one"); [(col.objects.link(o), sc.collection.objects.unlink(o)) for o in list(sc.collection.objects)]
    wall = Matrix.Translation((0, 0, ZC * mm)) @ Matrix.Rotation(math.pi / 2, 4, "X"); TOP = ZB + 4.25; YP = 13.55; cells = [(c if r % 2 == 0 else N - 1 - c, r) for r in range(N) for c in range(N)]      # local x right, y up, z out of the wall
    def block(c, r, turn, up, side):      # the four counters of a block in chain order, and the ports they come in and go out by
        R_ = Matrix.Translation(((c - (N - 1) / 2) * P, ((N - 1) / 2 - r) * P, 0)) @ Matrix.Rotation(turn * math.pi / 2, 4, "Z"); K = [R_ @ Matrix.Translation((0, (k - 1.5) * U * up, 0)) for k in range(4)]; ports, s_ = [], side
        for m in K: ports.append((m @ Vector((30 * s_, YP, TOP)), m @ Vector((-30 * s_, YP, TOP)))); s_ = -s_
        return K, ports
    best = {None: (0, [])}      # shortest chain over every way of turning and entering the blocks
    for c, r in cells:
        nxt = {}
        for turn in ((0, 2) if (c + r) % 2 == 0 else (1, 3)):
            for up in (1, -1):
                for side in (1, -1):
                    b = block(c, r, turn, up, side); f = lambda v: v[0] + ((v[1][-1][1][-1][1] - b[1][0][0]).length if v[1] else (b[1][0][0] - Vector((-S / 2, S / 2, 0))).length); v = min(best.values(), key=f); nxt[turn, up, side] = (f(v), v[1] + [b])
        best = nxt
    chain = min(best.values(), key=lambda v: v[0])[1]; M = [m for K, _ in chain for m in K]; PT = [p for _, q in chain for p in q]; print("counters", len(M), "square mm", round(S, 1))
    for m in M: e = bpy.data.objects.new("unit", None); e.instance_type = "COLLECTION"; e.instance_collection = col; e.matrix_world = wall @ Matrix.Translation([c * mm for c in m.translation]) @ m.to_3x3().to_4x4(); sc.collection.objects.link(e)
    WIRE = [mat("w" + n, c, .42) for n, c in (("gnd", (.012, .012, .013)), ("3v3", (.55, .02, .015)), ("sda", (.02, .10, .55)), ("scl", (.70, .45, .02)))]; PLUG = mat("plug", (.80, .78, .72), .45); L = []
    def cable(a, b, da, db, sag=0):      # four wires in a flat ribbon: straight out of each plug, over the case tops, a little slack hanging down
        d = (b - a).length; h = 17 + min(d, 170) * .06; q = [a, a + Vector((0, 0, h * .75)), a.lerp(b, .22) + Vector((0, -sag, h * 1.25)), a.lerp(b, .78) + Vector((0, -sag, h * 1.25)), b + Vector((0, 0, h * .75)), b]; Q = []; k = [q[0]] + q + [q[-1]]
        for i in range(1, len(k) - 2):
            for t in (j / 14 for j in range(14)): Q.append(.5 * (2 * k[i] + (k[i + 1] - k[i - 1]) * t + (2 * k[i - 1] - 5 * k[i] + 4 * k[i + 1] - k[i + 2]) * t * t + (3 * k[i] - k[i - 1] - 3 * k[i + 1] + k[i + 2]) * t ** 3))
        Q.append(q[-1]); L.append(sum((v - u).length for u, v in zip(Q, Q[1:])))
        for w in range(4):
            o = tubecurve("wire", [p + (da if da.dot(db) >= 0 or i < len(Q) / 2 else da).lerp(db if da.dot(db) >= 0 else -db, i / (len(Q) - 1)) * (w - 1.5) for i, p in enumerate(Q)], .43, WIRE[w]); o.matrix_world = wall
    def plug(p, d):
        bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.matrix_world = wall @ Matrix.Translation(((p.x) * mm, p.y * mm, (p.z + .4) * mm)) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z") @ Matrix.Diagonal((5.0 * mm, 2.4 * mm, 3.2 * mm, 1)); o.data.materials.append(PLUG); b = o.modifiers.new("b", "BEVEL"); b.width = .06
    D = [(m.to_3x3() @ Vector((1, 0, 0))).normalized() for m in M]
    for (p, q), d in zip(PT, D): plug(p, d); plug(q, d) if q is not PT[-1][1] else None
    for i in range(len(M) - 1): cable(PT[i][1], PT[i + 1][0], D[i], D[i + 1], 3 if (PT[i][1] - PT[i + 1][0]).length > 40 else 0)
    print("cables", len(L), "lengths mm", sorted(round(v) for v in L)[::8], "longest", round(max(L)))
    a = PT[0][0]; x0 = -S / 2 - 16; run = [a, a + Vector((0, 0, 19)), Vector((x0, a.y - 10, 19)), Vector((x0, a.y - 34, -15)), Vector((x0, -ZC + 260, -15))]; Q = [run[0]]      # the lead to the Muon3 station: off the left edge and straight down the wall, corners rounded
    for p, q, r in zip(run, run[1:], run[2:]):
        k = min(9, (q - p).length / 2, (r - q).length / 2); u, v = q + (p - q).normalized() * k, q + (r - q).normalized() * k; Q += [u * (1 - t) ** 2 + q * 2 * t * (1 - t) + v * t * t for t in (n_ / 10 for n_ in range(11))]
    Q.append(run[-1])
    for w in range(4): o = tubecurve("lead", [p + D[0] * (w - 1.5) * max(0, 1 - i / 22) + Vector((1, 0, 0)) * (w - 1.5) * min(1, i / 22) for i, p in enumerate(Q)], .43, WIRE[w]); o.matrix_world = wall
    def box(n, x, y, z, sx, sy, sz, m, bev=0):      # world mm, centre and size
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x * mm, y * mm, z * mm)); o = bpy.context.object; o.name = n; o.scale = (sx * mm, sy * mm, sz * mm); o.data.materials.append(m)
        if bev: bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); b = o.modifiers.new("b", "BEVEL"); b.width = bev * mm; b.segments = 3
        return o
    BLACK = mat("panel", (.012, .012, .013), .5); PLASTER = mat("plaster", (.17, .165, .16), .85); nt = PLASTER.node_tree; tx = nt.nodes.new("ShaderNodeTexNoise"); tx.inputs["Scale"].default_value = 9; tx.inputs["Detail"].default_value = 9; bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .10; bp.inputs["Distance"].default_value = .004; co = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(co.outputs["Object"], tx.inputs["Vector"]); nt.links.new(tx.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    FLOOR = mat("concrete", (.075, .073, .07), .22, 0, 1, .15); nt = FLOOR.node_tree; tx = nt.nodes.new("ShaderNodeTexNoise"); tx.inputs["Scale"].default_value = 2.2; tx.inputs["Detail"].default_value = 8; rp = nt.nodes.new("ShaderNodeMapRange"); rp.inputs["To Min"].default_value = .12; rp.inputs["To Max"].default_value = .38; co = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(co.outputs["Object"], tx.inputs["Vector"]); nt.links.new(tx.outputs["Fac"], rp.inputs["Value"]); nt.links.new(rp.outputs["Result"], nt.nodes["Principled BSDF"].inputs["Roughness"])
    box("panel", 0, 8.3, ZC, S + 22, 8, S + 22, BLACK, 1.5); W = 31; plane = lambda n, loc, rot, m, s: (bpy.ops.mesh.primitive_plane_add(size=s, location=loc, rotation=rot), setattr(bpy.context.object, "name", n), bpy.context.object.data.materials.append(m))      # panel stands 18 mm off the wall
    plane("wall", (0, W * mm, 2.4), (math.pi / 2, 0, 0), PLASTER, 12); plane("floor", (0, 0, 0), (0, 0, 0), FLOOR, 16); plane("side", (-2.9, 0, 2.4), (math.pi / 2, 0, math.pi / 2), PLASTER, 12); box("skirting", 0, W - 6, 45, 12000, 12, 90, BLACK)
    WOOD = mat("oak", (.16, .085, .04), .45); box("seat", 520, -1150, 425, 1300, 380, 50, WOOD, 6); [box("leg", 520 + q * 520, -1150, 200, 40, 340, 400, BLACK, 2) for q in (-1, 1)]
    box("station", x0 + 1, W - 22, 250, 74, 44, 46, BLACK, 4); box("card", S / 2 + 210, W - 3, ZC - 150, 150, 5, 100, mat("card", (.62, .61, .58), .8), .6)
    for t, y, z in (("GLOWCOST GEIGER", 30, 9.5), ("64 Geiger counters, one I2C chain", 14, 6.0), ("Each light is a count.", 4, 6.0), ("GSU NPG   2026", -32, 5.0)):
        cu = bpy.data.curves.new("t", "FONT"); cu.body = t; cu.size = z * mm; o = bpy.data.objects.new("t", cu); o.location = ((S / 2 + 144) * mm, (W - 5.8) * mm, (ZC - 150 + y) * mm); o.rotation_euler = (math.pi / 2, 0, 0); sc.collection.objects.link(o); cu.materials.append(mat("ink", (.02, .02, .02), .7))
    LED = json.load(open(DIR + "/leds.json")); red = (1., .035, .01); bpy.ops.mesh.primitive_cube_add(size=1); cube = bpy.context.object; me0 = cube.data; bpy.data.objects.remove(cube); Q8 = []      # the lights draw one muon's track across the whole piece; every other light idles low
    for v in (.02, .04, .08, .16, .32, .6, 1.0):
        me = me0.copy(); me.materials.append(mat("led", red, .3, 0, 1, 0, 0, 500 * v)); me.materials[0].cycles.emission_sampling = "NONE"; l = bpy.data.lights.new("led", "POINT"); l.color = red; l.energy = 1.0 * v; l.shadow_soft_size = .4 * mm; Q8.append((v, me, l))
    n = Vector((math.sin(math.radians(33)), math.cos(math.radians(33)))); LC = bpy.data.collections.new("leds"); sc.collection.children.link(LC)
    for m in M:
        for x, y in LED:
            p = m @ Vector((x, y, ZB + .45)); d = abs(p.x * n.x + p.y * n.y - 12); b = max(.02, math.exp(-(d / 40) ** 2)); v, me, l = min(Q8, key=lambda q: abs(math.log(q[0] / b)))
            o = bpy.data.objects.new("led", me); o.matrix_world = wall @ Matrix.Translation([c * mm for c in p]) @ m.to_3x3().to_4x4() @ Matrix.Diagonal((1.06 * mm, .82 * mm, .62 * mm, 1)); LC.objects.link(o); q = bpy.data.objects.new("led", l); q.location = wall @ (Vector((p.x, p.y, ZB + 1.1)) * mm); LC.objects.link(q)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.5, .6, .8, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .004
    def spot(x, y, z, tx_, tz, e, ang, c, blend=.6, r=.03):
        l = bpy.data.lights.new("s", "SPOT"); l.energy = e; l.spot_size = math.radians(ang); l.spot_blend = blend; l.shadow_soft_size = r; l.color = c; o = bpy.data.objects.new("s", l); o.location = (x, y, z); o.rotation_euler = (Vector((tx_, 0, tz)) - o.location).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o)
    sc.view_settings.exposure = 2.3; sc.cycles.sample_clamp_indirect = 30; warm = (1, .80, .58);      # long exposure: the counters are the brightest thing in the room
    spot(.45, -1.5, 3.0, 0, 1.5, 17, 30, warm); spot(-1.7, -.8, 3.1, -1.7, 1.1, 8, 46, warm, .9); spot(1.9, -.8, 3.1, 1.9, 1.1, 8, 46, warm, .9); spot(.52, -1.7, 3.0, .52, -5, 13, 50, warm, .9)
def cut(x):      # drop everything on the - side of x and close the cut faces
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    for o in [o for o in sc.objects if o.type in ("MESH", "CURVE")]:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; lo, hi = min(c.x for c in bb), max(c.x for c in bb)
        if hi < x * mm: o.hide_render = True; continue
        if lo >= x * mm: continue
        ev = o.evaluated_get(dg); src = bpy.data.meshes.new_from_object(ev, depsgraph=dg); bm = bmesh.new(); bm.from_mesh(src); bm.transform(o.matrix_world); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
        r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-8, plane_co=(x * mm + 1e-6, 0, 0), plane_no=(1, 0, 0), clear_inner=True); e = [g for g in r["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]
        if e: bmesh.ops.triangle_fill(bm, edges=e, use_beauty=True, use_dissolve=False, normal=(-1, 0, 0))
        me = bpy.data.meshes.new(o.name + " cut"); bm.to_mesh(me); [me.materials.append(s.material) for s in o.material_slots]; n = bpy.data.objects.new(o.name + " cut", me); sc.collection.objects.link(n); o.hide_render = True
if VIEW in ("ionize", "ionpairs"):
    tube(); bpy.context.view_layer.update(); o = sc.objects["t_Shell"]; bm = bmesh.new(); bm.from_mesh(o.data); inv = o.matrix_world.inverted()      # open the front of the shell
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-9, plane_co=inv @ Vector((0, .0003, 0)), plane_no=inv.to_3x3() @ Vector((0, 1, 0)), clear_inner=True); bm.to_mesh(o.data); bm.free()
    o.data.materials.clear(); o.data.materials.append(mat("inside", (.30, .30, .31), .55, 1)); ionisation((("gamma", [3]), ("beta", [0]), ("muon", [0])) if VIEW == "ionize" else tuple((k, range(60)) for k in ("gamma", "beta", "muon"))); studio((0, 0, 8), .14, -6)
    shoot((0, 0, 9.5), 180, 14, .165, 60, (2200, 1000)) if VIEW == "ionize" else shoot((0, 0, 8.5), 180, 20, .19, 60, (2200, 700))
elif VIEW == "magfield":
    board(); clip(1); clip(-1); screws(bolts=False); magnets(); tube(); col = bpy.data.collections.new("one"); [col.objects.link(o) for o in list(sc.collection.all_objects)]; e = bpy.data.objects.new("copy", None); e.instance_type = "COLLECTION"; e.instance_collection = col; e.location = (0, 31.4 * mm, 0); sc.collection.objects.link(e)
    fieldlines(); studio((30, 15, 4), .16, -4); shoot((36, 15.5, 4), 128, 34, .15, 60, (2200, 1300))
elif ART:
    board(); clip(1); clip(-1); screws(); tube(); printed(); tray(); gallery(); c = 1500
    for VIEW in VIEW.split(","):      # several pictures from one scene: it takes two minutes to build
        sc.view_settings.exposure = {"gallery": 2.1, "galleryroom": 2.6, "galleryclose": 1.5}[VIEW]
        shoot(*{"gallery": ((40, 0, c - 12), 188, 1, 1.42, 38, (2400, 1500)), "galleryroom": ((190, 0, c - 270), 207, 5, 2.3, 27, (2400, 1500)), "galleryclose": ((-70, -10, c + 40), 214, 24, .40, 45, (2200, 1400))}[VIEW])
elif VIEW == "exploded":
    board(); clip(1); clip(-1); tube(26); tray(-16); printed(48); screws(64); magnets(26); studio((0, 0, 26), .26, -22.4); shoot((0, 0, 28), 205, 20, .39, 60, (2200, 1500))
else:
    board(); clip(1); clip(-1); screws(bolts=VIEW not in ("board", "open", "detail", "bottom"))
    if VIEW not in ("board", "detail", "bottom", "open"): magnets()
    if VIEW not in ("board", "detail", "bottom"): tube(gas=VIEW == "section")
    if GLOW or VIEW in ("hero", "infill", "tiled", "underside"): printed(); tray()
    if VIEW == "hero": studio((0, 0, 5), .19, -4.2); shoot((-1, 0, 4), 216, 30, .235)
    if GLOW: studio((0, 0, 5), .19, -4.2)
    if VIEW == "tiled":      # three cases side by side; nothing stands proud of the long walls
        col = bpy.data.collections.new("one"); obs = list(sc.collection.all_objects); bpy.context.view_layer.update()
        for o in obs: col.objects.link(o)
        for dy in (-31.4, 31.4): e = bpy.data.objects.new("copy", None); e.instance_type = "COLLECTION"; e.instance_collection = col; e.location = (0, dy * mm, 0); sc.collection.objects.link(e)
        studio((0, 0, 5), .3, -4.2); shoot((-2, 6, 1), 322, 38, .37)
    if VIEW == "infill": studio((26, 7, 3), .07, -4.2); shoot((26, 7, 3), 350, 48, .085, 60, (2000, 1300))
    if VIEW == "glow": shoot((-1, 0, 4), 326, 30, .235)
    if VIEW == "glowside": shoot((0, 4, 3), 0, 14, .235, 60, (2200, 800))
    if VIEW in ("glowtop", "glowlevels"): shoot((0, 0, 4), 0, 62, .245, 60, (2200, 900))
    if VIEW == "glowend": shoot((-34, 3, 4), 312, 24, .115, 60, (2000, 1300))
    if VIEW == "detail": studio((-6, 5, 1), .08, -1.4); shoot((-8, 6.5, 1), 0, 55, .115, 60, (2200, 1300))
    if VIEW in ("bottom", "underside"):
        for o in list(sc.objects):
            if o.parent is None: o.matrix_world = Matrix.Rotation(math.pi, 4, "X") @ o.matrix_world
        studio((0, 0, 0), .19, -14 if VIEW == "bottom" else -18); shoot((0, 0, 0), 180, 66 if VIEW == "bottom" else 48, .27, 60, (2200, 900))
    if VIEW == "open": studio((0, 0, 5), .19, -2.3); shoot((0, 0, 4), 180, 38, .27)
    if VIEW == "board": studio((0, 0, 5), .19, -2.3); shoot((-2, 0, 1), 180, 62, .27, 60, (2200, 900))
    if VIEW == "section": cut(-12.2); printed(cut=True); studio((-11, 0, 7), .06, -1.4); shoot((-12.2, 0, 7.0), 270, 4, .2, 60, (1800, 1300), .031)
