"""0v1 printed case: a smooth lofted pebble in two thin shells round the board and the SBM-20, as SolidCraft steps. Tube axis = X axis, + (anode) end at +X, board top at z = -AXIS, 400 V side towards -Y.
python3 cradle.py cradle OUT.json (the cover) | base OUT.json (the tray) | print OUT.json (both, ready to print) | parts OUT.json (board, clips, part bodies and connectors from the real layout, for the fit check) | hull OUT.json (the outside alone)
One loft makes the outside. It is split level with the top of the board, so both halves print standing on the split or the flat bottom, without supports. The board lies in the tray, the cover goes straight down over the tube and both clips and clamps the board. Four M3 x 10 screws go in from below, their heads sunk in the tray, through the board, and cut their own thread in the cover, so the top has no screw holes. The clip pins, which carry 400 V below the board, end inside the tray."""
import json, math, os, sys
AXIS = 6.9; CLIP = 50.7        # tube axis above the board (from the clip drawing); clip centres, for tubes 104.5 to 111.5 mm long
B = -AXIS; BORE = 5.9; U = B - 1.6      # ribs reach r 5.6; U = underside of the board, B = its top and the split line
E = lambda k, d: float(os.environ.get(k, d))      # settings the light study varies (light.sh)
BX, BY, GAP = 59.5, 15.7, .3; WALL = E("WALL", 1.7)      # half the board, room round it, wall over the parts
F = U - 5.2; P = F + 1.2      # bottom of the tray and its floor; the longest pin ends 2.4 mm below the board
POST = [(x, y) for x in (-44.6, 44.6) for y in (-9.6, 9.6)]      # the board is clamped here, between cover and tray, by a screw through each post
SEAT = F + 3.4      # the screw heads (3 mm) sit 0.4 mm inside the bottom; M3 x 10 ends 6.6 mm up in the cover, with 1.6 mm or more of plastic over it
KEY = (-25, 25)      # keyholes in the tray, 50 mm apart, slots in four directions so the case hangs along or upright
MAG = [(x, y) for x in (-36.5, -12, 12, 36.5) for y in (-10, 10)]; MZ = F + .6      # room for eight 5 x 3 mm disc magnets, three layers above the underside
R2 = 2 ** .5; IN = BORE * R2      # inside of the cover: the tube's bore, then a 45 degree roof y + z = IN that touches it and clears every part except the sockets
# the outside: half sections (y, z) from the top round to the bottom, one row per x (mirrored for -x): slim along the tube, fuller over the clips, screws and USB socket
def half(top, sh, w, low=-15.2): o = IN + WALL * R2 + sh; return [(0, top), (4.3, min(top - .9, o - 4.1)), (8.2, o - 8.2), (12.2, o - 12.0 - .1), (w - 1.5, max(o - w + 1.1, -5.4)), (w, -7.9), (w - 1.6, -12.2), (w * .62, low + .5), (0, low)]
HULL = [(0, half(7.4, 0, 17.8)), (22, half(7.5, 0, 17.9)), (38, half(7.9, .7, 18.3)), (48, half(8.2, 2.0, 18.7)), (56, half(7.5, 1.8, 18.6)), (60.3, half(4.6, -.9, 17.3))]
for x, k in ((62.0, .91), (63.5, .72), (64.3, .48)): HULL.append((x, [(y * k, -7.5 + (z + 7.5) * k) for y, z in HULL[5][1]]))      # the nose: the last section shrinks round a point near the split
S = []
def add(c, **p): S.append({"command": c, "params": p})
def prism(name, pts, x0, x1, op, body):
    add("sketch.create", plane={"origin": [x0, 0, 0], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]}, name=name + "S"); add("sketch.line", points=pts, closed=True); add("sketch.finish")
    add("solid.extrude", distance=x1 - x0, operation=op, name=name, **({"body_name": body} if op == "new" else {"targets": [body]}))
def box(name, x, y, z, op, body): add("solid.box", length=x[1] - x[0], width=y[1] - y[0], height=z[1] - z[0], corner=[x[0], y[0], z[0]], operation=op, name=name, **({"body_name": body} if op == "new" else {"targets": [body]}))
def cyl(name, d, h, base, op, body, axis="Z"): add("solid.cylinder", diameter=d, height=h, base=base, axis=axis, operation=op, name=name, **({"body_name": body} if op == "new" else {"targets": [body]}))
def rrect(x0, x1, y0, y1, r, n=6): return [[cx + r * math.cos(a), cy + r * math.sin(a)] for cx, cy, q in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 1), (x0 + r, y0 + r, 2), (x1 - r, y0 + r, 3)) for a in (math.pi / 2 * (q + i / n) for i in range(n + 1))]
def slot(name, pts, z0, z1, op, body): add("sketch.create", plane={"origin": [0, 0, z0], "x_dir": [1, 0, 0], "y_dir": [0, 1, 0]}, name=name + "S"); add("sketch.line", points=pts, closed=True); add("sketch.finish"); add("solid.extrude", distance=z1 - z0, operation=op, name=name, **({"body_name": body} if op == "new" else {"targets": [body]}))
def hull(body):
    rows = [(-x, h) for x, h in HULL[:0:-1]] + HULL; names = []
    for t, (x, h) in enumerate(rows):
        n = f"{body}Section{t}"; names.append({"sketch": n}); add("sketch.create", plane={"origin": [x, 0, 0], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]}, name=n); add("sketch.spline.fit_point", points=[list(p) for p in h] + [[-y, z] for y, z in h[-2:0:-1]], periodic=True); add("sketch.finish")
    add("solid.loft", sections=names, operation="new", name=body + "Hull", body_name=body)
if sys.argv[1] == "hull": hull("Hull")
if sys.argv[1] in ("cradle", "print"):
    C = "Cover"; hull(C); box("Split", (-90, 90), (-40, 40), (-40, B), "cut", C)
    H = "Cavity"; q = IN / 2; low = [[IN - B - .3, B + .3], [IN - B - .3, B - 1]]; prism("Roof", [[q, q], *low, *[[-y, z] for y, z in low[::-1]], [-q, q]], -55.5, 55.5, "new", H)      # the inside, open to the board, so the cover drops over the tube
    for s in (-1, 1): box(f"EndRoom{s}", tuple(sorted((55 * s, 59 * s))), (-11.5, 11.5), (B - 1, B + 3), "join", H)
    for i, (x, y) in enumerate(POST): cyl(f"Post{i}", 6.8, 5, [x, y, B], "cut", H); cyl(f"Collar{i}", 8.6, 30, [x, y, B + 2.2], "cut", H)      # solid round every screw, right up to the skin
    add("solid.combine", target=C, tools=[H], operation="cut", name="Hollow")
    for s in (-1, 1): box(f"ClipRoom{s}", tuple(sorted((46.5 * s, 56.6 * s))), (-4.5, 4.5), (B - 1, B + 11.7), "cut", C)      # both clips are closed in at the end, the sides and the top
    cyl("Bore", 2 * BORE, 97, [-48.5, 0, 0], "cut", C, "X"); box("Channel", (-48.5, 48.5), (-BORE, BORE), (B - 1, 0), "cut", C)
    for i, (x, y) in enumerate(POST): cyl(f"Thread{i}", 2.5, SEAT + 10.6 - B + 1, [x, y, B - 1], "cut", C); cyl(f"Lead{i}", 3.2, 1.6, [x, y, B - 1], "cut", C)      # blind holes: the screws cut their own thread
    for i, x in enumerate((-30, 30)): slot(f"Port{i}", rrect(x - 4.2, x + 4.2, 10.6, 30, 1.5), B - 1, 20, "cut", C)      # the I2C plugs drop in from above
    box("Usb", (-58.1, -48.3), (7.3, BY + .1), (B - 1, B + 3.5), "cut", C); add("solid.box", length=13.2, width=8, height=8.2, corner=[-59.9, BY - .2, B - 3], operation="cut", name="UsbPlug", targets=[C])      # the socket, and room for the plug's body (up to 12.4 x 6.5 mm)
    slot("OpenTop", rrect(-34.5, 34.5, -5.2, 5.2, 5.19, 12), 1.5, 20, "cut", C)      # the tube's metal shell is open to the air; both ends stay covered
if sys.argv[1] in ("base", "print"):
    D = "Base"; hull(D); box("SplitTray", (-90, 90), (-40, 40), (B, 40), "cut", D); box("Flat", (-90, 90), (-40, 40), (-40, F), "cut", D)
    slot("BoardRoom", rrect(-BX - GAP, BX + GAP, -BY - GAP, BY + GAP, 2.6), U, B + 1, "cut", D); slot("Hollow", rrect(-BX + 1.3, BX - 1.3, -BY + 1.4, BY - 1.4, 3.5), P, U + .1, "cut", D)      # the board rests on a ledge all round
    for i, (x, y) in enumerate(POST + [(-30, 12.6), (30, 12.6)]): cyl(f"Post{i}", 7 if i < 4 else 4, U - P + .5, [x, y, P - .5], "join", D)      # under the clamps, and where the I2C plugs are pushed in
    for i, x in enumerate(KEY):      # the screw head slides into a closed pocket, 0.8 mm of plastic keeps it from the board
        [slot(f"KeyBlock{n}{i}", rrect(x - a, x + a, -b, b, 1.5), P - .5, U - .2, "join", D) for n, a, b in (("A", 9.5, 5), ("B", 5, 9.5))]
        for n, a, b in (("A", 8.3, 3.8), ("B", 3.8, 8.3)): box(f"KeyRoom{n}{i}", (x - a, x + a), (-b, b), (F + 1.5, U - 1.0), "cut", D); box(f"KeySlot{n}{i}", (x - (6.5 if a > b else 2), x + (6.5 if a > b else 2)), ((-6.5, 6.5) if b > a else (-2, 2)), (F - 1, F + 2), "cut", D)
        cyl(f"KeyIn{i}", 7.6, 3, [x, 0, F - 1], "cut", D)
    for i, (x, y) in enumerate(MAG): cyl(f"MagnetBlock{i}", 7.6, 4.6 - (P - F) + .5, [x, y, P - .5], "join", D); cyl(f"MagnetRoom{i}", 5.2, 3.2, [x, y, MZ], "cut", D)      # closed all round: the print pauses at 3.8 mm to drop them in; without magnets they print shut, empty
    for i, (x, y) in enumerate(POST):
        cyl(f"HeadBlock{i}", 9.4, SEAT + .6 - P + .5, [x, y, P - .5], "join", D); cyl(f"HeadSpace{i}", 6.2, SEAT - F + 1, [x, y, F - 1], "cut", D); cyl(f"ScrewHole{i}", 3.4, U - SEAT + 1, [x, y, SEAT], "cut", D)
        box(f"BridgeA{i}", (x - 2.55, x + 2.55), (y - 1.7, y + 1.7), (SEAT - .1, SEAT + .2), "cut", D); box(f"BridgeB{i}", (x - 1.7, x + 1.7), (y - 1.7, y + 1.7), (SEAT, SEAT + .4), "cut", D)      # two layers of straight bridges, so the ledge over the head prints without support
    add("solid.box", length=13.2, width=8, height=2.2, corner=[-59.9, BY - .1, B - 2], operation="cut", name="UsbPlug", targets=[D])
if sys.argv[1] == "print": add("solid.move", bodies=[D], translate=[0, 42, -F]); add("solid.move", bodies=[C], translate=[0, 0, -B])      # both stand as they are used; nothing needs support
if sys.argv[1] not in ("parts", "hull"): add("appearance.assign", bodies=[x for x, k in (("Cover", "cradle"), ("Base", "base")) if sys.argv[1] in (k, "print")], color="#d0101c")
elif sys.argv[1] == "parts":
    slot("Board", rrect(-BX, BX, -BY, BY, 2.5), U, B, "new", "Board")
    for x in (-CLIP - 3.5, -CLIP + 3.5, CLIP - 3.5, CLIP + 3.5): box(f"Slot{x}", (x - .55, x + .55), (-.95, .95), (B - 2, B + 1), "cut", "Board")
    for i, (x, y) in enumerate(POST): cyl(f"Hole{i}", 3.5, 3, [x, y, B - 2], "cut", "Board"); cyl(f"Screw{i}", 5.6, 3, [x, y, SEAT - 3], "new", f"Screw{i}"); cyl(f"Shank{i}", 2.98, B - SEAT, [x, y, SEAT], "join", f"Screw{i}"); cyl(f"Tip{i}", 2.45, 9.8, [x, y, SEAT + .2], "join", f"Screw{i}")      # in the cover only the core: the thread bites
    for i, (x, y) in enumerate(MAG): cyl(f"Magnet{i}", 5, 3, [x, y, MZ + .1], "new", f"Magnet{i}")
    add("appearance.assign", bodies=["Board"], color="#16171a")
    for s, n in ((1, "P"), (-1, "M")):
        d = "Clip" + n; c = s * CLIP; box(d + "Base", (c - 3.3, c + 3.3), (-3.95, 3.95), (B, B + .5), "new", d)
        for q in (1, -1): box(d + f"Jaw{q}", (c - 3.3, c + 3.3), tuple(sorted((q * 3.45, q * 3.95))), (B, B + 11.2), "join", d); box(d + f"Pin{q}", (c + 3.5 * q - .25, c + 3.5 * q + .25), (-.7, .7), (B - 4, B + .2), "join", d)      # widest and tallest the drawing allows
        add("appearance.assign", bodies=[d], color="#c8ccd0")
    for r, x0, x1, y0, y1, h in json.load(open(os.path.dirname(os.path.abspath(__file__)) + "/../../pcb/revb/bodies.json")):
        box(r, (x0, x1), (-y1, -y0), (B, B + h), "new", r)
json.dump({"commands": S}, open(sys.argv[2], "w"))
