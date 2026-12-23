"""Rev B printed cover over the SBM-20 and the electronics beside it, as SolidCraft steps. Tube axis = X axis, + (anode) end at +X, board top at z = -AXIS, 400 V side towards -Y.
python3 cradle.py cradle OUT.json (the cover) | base OUT.json (tray under the board) | print OUT.json (both, ready to print) | parts OUT.json (board, clips, part bodies and connectors from the real layout, for the fit check)
The tube presses into two fuse clips on the board, the cover goes straight down over both, and the tray hides the clip pins, which carry 400 V below the board. Four M3 x 8 screws hold all three."""
import json, math, os, sys
AXIS = 6.9; CLIP = 50.7        # tube axis above the board (from the clip drawing); clip centres, for tubes 104.5 to 111.5 mm long
B = -AXIS; TOP = 7.3; HY = 7.2; BORE = 5.9      # ribs reach r 5.6
E = lambda k, d: float(os.environ.get(k, d))      # settings the light study varies (light.sh); the defaults are the chosen design
TH = E("TH", 1.2)      # height of the pockets over the outer row of lights
X0, X1 = -59.5, 59.5; YW = 15.7; YH, YL = -YW, YW      # the cover is the size of the board
ROOF = B + 3.4; GLOW = B + E("CEIL", 1.8)  # outer edges of the low part (400 V side, low voltage side), ceiling of the 400 V bay and of the light bay; low over the LEDs, so 2 to 3 mm of infill spreads their light
SCREW = [(-44.6, 9.6), (44.6, 9.6), (-44.6, -9.6), (44.6, -9.6)]; SEAT = B + 4.0; G = B + 4.6      # M3 x 8 from above through the nuts soldered on the board (2 mm high) and 2.4 mm into the tray
MAG = [(x, y) for y in (14.15, -14.15) for x in (-44.6, 44.6)]      # 4 x 2 mm disc magnets, axis across the case, all with the north pole towards the USB-C side, so any case pulls any other
S = []
def add(c, **p): S.append({"command": c, "params": p})
def prism(name, pts, x0, x1, op, body):
    add("sketch.create", plane={"origin": [x0, 0, 0], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]}, name=name + "S"); add("sketch.line", points=pts, closed=True); add("sketch.finish")
    add("solid.extrude", distance=x1 - x0, operation=op, name=name, **({"body_name": body} if op == "new" else {"targets": [body]}))
def box(name, x, y, z, op, body): add("solid.box", length=x[1] - x[0], width=y[1] - y[0], height=z[1] - z[0], corner=[x[0], y[0], z[0]], operation=op, name=name, **({"body_name": body} if op == "new" else {"targets": [body]}))
def cyl(name, d, h, base, op, body, axis="Z"): add("solid.cylinder", diameter=d, height=h, base=base, axis=axis, operation=op, name=name, **({"body_name": body} if op == "new" else {"targets": [body]}))
DEEP = 4.2; U = B - 1.6      # tray height below the board: 2.4 mm for the longest pin, room, 1.2 mm of floor
if sys.argv[1] != "parts":
    C = "Cradle"
    box("Block", (X0, X1), (YH, YL), (B, TOP), "new", C)
    def facet(name, d, p, q, C=C):      # cuts everything outside the plane through p and q = (distance from the middle, height), facing sideways direction d
        n = math.hypot(*d); d = (d[0] / n, d[1] / n); a, b = p[0] - q[0], q[1] - p[1]; l = math.hypot(a, b); o = [d[0] * p[0], d[1] * p[0], p[1]]
        add("sketch.create", plane={"origin": o, "x_dir": [-d[1], d[0], 0], "y_dir": [-d[0] * a / l, -d[1] * a / l, b / l]}, name=name + "S"); add("sketch.line", points=[[-90, -30], [90, -30], [90, 40], [-90, 40]], closed=True); add("sketch.finish"); add("solid.extrude", distance=60, operation="cut", name=name, targets=[C])
    for s in (-1, 1):      # cut like a gem: flat table, two facets along each side, one at each end, and one across each corner
        facet(f"Side{s}Low", (0, s), (YW, G), (14.2, 3.2)); facet(f"Side{s}High", (0, s), (14.2, 3.2), (11.0, TOP)); facet(f"End{s}", (s, 0), (X1, 3.4), (56.9, TOP))
        for t in (-1, 1): K_ = (X1 + YW) / math.sqrt(2); facet(f"Corner{s}{t}Low", (s, t), (K_ - 1.03, B), (K_ - 1.03, TOP)); facet(f"Corner{s}{t}", (s, t), (K_ - 1.03, G), (K_ - 7.5, TOP))
    prism("BayHV", [[-11.6, B - 1], [0, B - 1], [0, ROOF], [-11.6, ROOF]], -46.6, 46.6, "cut", C); prism("BayLV", [[13.9, B - 1], [0, B - 1], [0, GLOW], [13.9, GLOW]], -46.6, 46.6, "cut", C)
    for i, (x, y) in enumerate(SCREW): cyl(f"Post{i}", 6.8, ROOF - B + .3, [x, y, B], "join", C)
    cyl("Bore", 2 * BORE, 97, [-48.5, 0, 0], "cut", C, "X"); box("Channel", (-48.5, 48.5), (-BORE, BORE), (B - 1, 0), "cut", C)      # open to the board, so the cover drops over the tube
    for n, x in (("M", (-56.6, -46.5)), ("P", (46.5, 56.6))): box("ClipPocket" + n, x, (-5.6, 5.6), (B - 1, B + 11.7), "cut", C)      # closed at the end, the sides and the top
    for i, (x, y) in enumerate(SCREW): cyl(f"NutPocket{i}", 6.2, 2.4, [x, y, B - .2], "cut", C); cyl(f"ScrewHole{i}", 3.4, 9, [x, y, B - .2], "cut", C); cyl(f"HeadSpace{i}", 6.2, 12, [x, y, SEAT], "cut", C)
    box("Trench", (-41.2, 41.2), (-13.1, -11.5), (B - 1, B + TH), "cut", C)
    for n, x, y in (("A", -1, -1), ("B", 1, -1), ("C", 1, 1)): box("Corner" + n, tuple(sorted((48.4 * x, 56.6 * x))), tuple(sorted((y * 9.6, y * 11.4))), (B - 1, B + TH), "cut", C)
    box("CornerD", (-56.6, -48.4), (6.1, 7.7), (B - 1, B + TH), "cut", C)      # the pair behind the USB socket
    for i, x in enumerate((-30, 30)): box(f"Port{i}", (x - 4.2, x + 4.2), (10.6, 17), (B - 1, TOP + 1), "cut", C)      # the I2C plugs drop in from above
    box("Usb", (-58.1, -48.3), (8.3, 17), (B - 1, B + 3.4), "cut", C)      # USB-C opens through the long wall
    prism("OpenTop", [[-6.2, 2], [6.2, 2], [8.4, TOP], [8.4, TOP + 1], [-8.4, TOP + 1], [-8.4, TOP]], -34.5, 34.5, "cut", C)      # the tube's metal shell is open to the air through a bevelled window in the table; both ends stay covered
    for i, (x, y) in enumerate(MAG):      # pockets open from below, 0.5 mm of wall outside; the board keeps the magnets in
        a, b = sorted((y - math.copysign(1.05, y), y + math.copysign(1.05, y))); w = sorted((math.copysign(12.6, y), math.copysign(15.7, y)))
        box(f"MagnetWall{i}", (x - 2.8, x + 2.8), tuple(w), (B, B + 2.5), "join", C); box(f"MagnetPocket{i}", (x - 2.1, x + 2.1), (a, b), (B - 1, B + 4.25), "cut", C)
    box("Notch", (-58.6, -48.0), (YH - 1, YH + 1.5), (B - 1, B + 4.0), "cut", C)      # takes the nose of a neighbour's USB-C socket, which stands 0.95 mm proud, so cases tile side by side
    if sys.argv[1] in ("base", "print"):
        if sys.argv[1] == "base": S.clear()
        D = "Tray"; box("TrayBlock", (X0, X1), (-YW, YW), (U - DEEP, U), "new", D); box("TrayRoom", (X0 + 1.6, X1 - 1.6), (-YW + 1.6, YW - 1.6), (U - DEEP + 1.2, U + 1), "cut", D)
        for i, (x, y) in enumerate(SCREW): cyl(f"Boss{i}", 7, DEEP, [x, y, U - DEEP], "join", D); cyl(f"BossHole{i}", 2.5, 2.9, [x, y, U - 2.9], "cut", D); cyl(f"BossTop{i}", 5, .4, [x, y, U - .3], "cut", D)      # the screws cut their own thread
        box("UsbLegs", (-58.4, -48.2), (13, 15.1), (U - 1.3, U + 1), "cut", D)
        for s in (-1, 1):
            for t in (-1, 1): facet(f"TrayCorner{s}{t}", (s, t), (K_ - 1.03, B), (K_ - 1.03, TOP), D)
        add("appearance.assign", bodies=[D], color="#dfe9ee")
    if sys.argv[1] == "print": add("solid.move", bodies=[D], translate=[0, -40, DEEP + 1.6])
    add("appearance.assign", bodies=[C], color="#dfe9ee") if sys.argv[1] != "base" else None
else:
    box("Board", (-59.5, 59.5), (-15.7, 15.7), (B - 1.6, B), "new", "Board")
    for i, (x, y) in enumerate(SCREW): cyl(f"Hole{i}", 4.2, 2, [x, y, B - 1.8], "cut", "Board")
    for x in (-CLIP - 3.5, -CLIP + 3.5, CLIP - 3.5, CLIP + 3.5): box(f"Slot{x}", (x - .55, x + .55), (-.95, .95), (B - 2, B + 1), "cut", "Board")
    add("appearance.assign", bodies=["Board"], color="#16171a")
    for s, n in ((1, "P"), (-1, "M")):
        d = "Clip" + n; c = s * CLIP; box(d + "Base", (c - 3.3, c + 3.3), (-3.95, 3.95), (B, B + .5), "new", d)
        for q in (1, -1): box(d + f"Jaw{q}", (c - 3.3, c + 3.3), tuple(sorted((q * 3.45, q * 3.95))), (B, B + 11.2), "join", d); box(d + f"Pin{q}", (c + 3.5 * q - .25, c + 3.5 * q + .25), (-.7, .7), (B - 4, B + .2), "join", d)      # widest and tallest the drawing allows
        add("appearance.assign", bodies=[d], color="#c8ccd0")
    for r, x0, x1, y0, y1, h in json.load(open(os.path.dirname(os.path.abspath(__file__)) + "/../../pcb/revb/bodies.json")):
        if r[0] == "H": cyl(r, 5.6, h, [(x0 + x1) / 2, -(y0 + y1) / 2, B], "new", r); cyl(r + "Thread", 3.0, h + 1, [(x0 + x1) / 2, -(y0 + y1) / 2, B - .5], "cut", r); continue
        box(r, (x0, x1), (-y1, -y0), (B, B + h), "new", r)
if sys.argv[1] == "parts":
    for i, (x, y) in enumerate(MAG): cyl(f"Magnet{i}", 4, 2, [x, y - 1, B + 2.1], "new", f"Magnet{i}", "Y")
    box("NeighbourUsb", (-57.8, -48.8), (9.28 - 31.4, 16.7 - 31.4), (B, B + 3.26), "new", "NeighbourUsb")      # the USB-C socket of a case tiled against this one
    for i, (x, y) in enumerate(SCREW): cyl(f"Screw{i}", 5.6, 2.4, [x, y, SEAT], "new", f"Screw{i}"); cyl(f"Shank{i}", 2.98, 5.8, [x, y, U], "join", f"Screw{i}"); cyl(f"Tip{i}", 2.45, 2.6, [x, y, SEAT - 8], "join", f"Screw{i}")      # below the board only the core: the thread bites into the tray
json.dump({"commands": S}, open(sys.argv[2], "w"))
