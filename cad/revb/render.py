# Cycles renders of the Rev B Geiger board (run on chimera through render.sh):
#   blender -b --factory-startup --python render.py -- DIR OUT VIEW [scale] [samples]        views: hero, tiled, open, exploded, section, infill, board, detail, bottom (studio light), glow, glowside, glowtop, glowlevels, glowend (dim light, LEDs lit)
# DIR: board.glb (kicad-cli, origin on the tube axis), beads.npz and beads_cut.npz (the sliced case, beads.py), t_*.stl (tube parts). Millimetres in, metres in Blender. x along the tube, + end at +x, 400 V side at -y, board underside at z = 0.
import bpy, bmesh, json, math, os, sys, time
T0 = time.time()
from mathutils import Matrix, Vector
a = sys.argv[sys.argv.index("--") + 1:]; DIR, OUT, VIEW = os.path.abspath(a[0]), os.path.abspath(a[1]), a[2]; SCALE = float(a[3]) if len(a) > 3 else 1; SAMP = int(a[4]) if len(a) > 4 else 160; FROST = float(a[5]) if len(a) > 5 else 0; mm = .001; ZB = 1.64; ZT = ZB + 6.9
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences
for t in ("OPTIX", "CUDA", "METAL"):
    try: pr.compute_device_type = t; pr.get_devices(); [setattr(d, "use", True) for d in pr.devices]; sc.cycles.device = "GPU"; break
    except Exception as e: print(t, e)
GLOW = VIEW.startswith("glow"); sc.cycles.max_bounces = 64; sc.cycles.transmission_bounces = 64; sc.cycles.transparent_max_bounces = 32; sc.cycles.sample_clamp_indirect = 8; sc.cycles.samples = SAMP; sc.cycles.use_denoising = True; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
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
    for i, (x, y) in enumerate(LED):      # the 42 red lights; "glowlevels" sets each to its own brightness (a comet running round the case), the rest show them all alike
        d = (26 - i) % len(LED); on = .008 + .992 * math.exp(-d / 5) if VIEW == "glowlevels" else (1. if GLOW else .4)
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
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (.80, .84, .90, 1); b.inputs[1].default_value = .035 if GLOW else .4; c = Vector(c) * mm
    bpy.ops.mesh.primitive_plane_add(size=30 * s, location=(c.x, c.y, floor * mm)); bpy.context.object.data.materials.append(mat("floor", (.10, .10, .11) if GLOW else (.55, .56, .58), .35 if GLOW else .5))
    for loc, e, z, col in (((-1.1, -1.3, 1.9), 42, 1.2, (1, .97, .92)), ((1.7, -.6, 1.1), 16, 1.6, (.9, .95, 1)), ((.2, 1.7, 1.2), 24, 1, (1, 1, 1))):
        l = bpy.data.lights.new("a", "AREA"); l.energy = e * s * s * (.07 if GLOW else 1); l.size = z * s; l.color = col; o = bpy.data.objects.new("a", l); o.location = c + Vector(loc) * s; sc.collection.objects.link(o); o.rotation_euler = (c - o.location).to_track_quat("-Z", "Y").to_euler()
def shoot(tgt, az, el, dist, lens=60, res=(2200, 1200), ortho=None):      # az 180 = from the 400 V side (-y), 270 = from the - end
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; t = Vector(tgt) * mm; e, z = math.radians(el), math.radians(az); cam.location = t + Vector((math.cos(e) * math.sin(z), math.cos(e) * math.cos(z), math.sin(e))) * dist
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens; cam.data.clip_start = .002
    if ortho: cam.data.type = "ORTHO"; cam.data.ortho_scale = ortho
    sc.render.resolution_x, sc.render.resolution_y = (int(v * SCALE) for v in res); sc.render.filepath = f"{OUT}/{VIEW}.png"; t1 = time.time(); bpy.ops.render.render(write_still=True); print("wrote", sc.render.filepath, f"scene {t1-T0:.0f} s, render {time.time()-t1:.0f} s, device {sc.cycles.device}")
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
if VIEW == "exploded":
    board(); clip(1); clip(-1); tube(26); tray(-16); printed(48); screws(64); magnets(26); studio((0, 0, 26), .26, -22.4); shoot((0, 0, 28), 205, 20, .39, 60, (2200, 1500))
else:
    board(); clip(1); clip(-1); screws(bolts=VIEW not in ("board", "open", "detail", "bottom"))
    if VIEW not in ("board", "detail", "bottom", "open"): magnets()
    if VIEW not in ("board", "detail", "bottom"): tube(gas=VIEW == "section")
    if GLOW or VIEW in ("hero", "infill", "tiled"): printed(); tray()
    if VIEW == "hero": studio((0, 0, 5), .19, -4.2); shoot((-1, 0, 4), 216, 30, .235)
    if GLOW: studio((0, 0, 5), .19, -4.2)
    if VIEW == "tiled":      # three cases side by side, the USB-C nose of each in the notch of the next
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
    if VIEW == "bottom":
        for o in list(sc.objects):
            if o.parent is None: o.matrix_world = Matrix.Rotation(math.pi, 4, "X") @ o.matrix_world
        studio((0, 0, 0), .19, -14); shoot((0, 0, 0), 180, 66, .27, 60, (2200, 900))
    if VIEW == "open": studio((0, 0, 5), .19, -2.3); shoot((0, 0, 4), 180, 38, .27)
    if VIEW == "board": studio((0, 0, 5), .19, -2.3); shoot((-2, 0, 1), 180, 62, .27, 60, (2200, 900))
    if VIEW == "section": cut(-12.2); printed(cut=True); studio((-11, 0, 7), .06, -1.4); shoot((-12.2, 0, 7.0), 270, 4, .2, 60, (1800, 1300), .031)
