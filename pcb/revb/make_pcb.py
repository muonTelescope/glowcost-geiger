"""circuit.py -> revb.kicad_pcb.   Run with KiCad's Python: make_pcb.py place | dsn FILE | ses FILE     (route.sh runs all three and the checks)
Board frame: mm, origin top left, y down. Positions below are X along the tube from its middle, Y sideways from its axis (positive = 400 V side), then board x = XC + X, y = YC + Y.
Parts sit under the curve of the tube, so each height sets how close to the axis it may be (see fit()). Every net above 60 V stays on the top copper, under the case. Only the pins of the plus clip go through the board; the printed base covers them."""
import math, os, shutil, sys
import pcbnew as K
import circuit as C
from make_sch import U
H = os.path.dirname(os.path.abspath(__file__)); PCB = H + "/revb.kicad_pcb"; FP = os.environ.get("KICAD_FOOTPRINTS", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
O = 50.0; W, HH, R = 119.0, 31.4, 2.5; XC, YC = 59.5, 15.7; mm = K.FromMM; V = lambda x, y: K.VECTOR2I(mm(x + O), mm(y + O)); NN = lambda n: n if n == "GND" else "/" + n
A = -17.4; SI, DI, PO = 5.57, 7.55, 9.53          # multiplier: first diode, then the rows of smoothing capacitors, diodes, switching capacitors
RING = {f"LED{i + 1}": p for i, p in enumerate([*[(4.95 * i - 39.6, -8.3, 180) for i in range(17)], (49.8, -10.6, 180), (54.8, -10.6, 180), (54.8, 10.6, 0), (49.8, 10.6, 0), *[(39.6 - 4.95 * i, 12.3, 0) for i in range(17)], (-49.8, 10.6, 0), (-54.8, 10.6, 0), (-54.8, -6.15, 180), (-49.8, -6.15, 180)])}      # 42 lights clockwise: low voltage row, + end, 400 V row, - end. Chosen with cad/revb/light.sh
def leds(): import json; json.dump([[round(x, 3), -y] for x, y, a in RING.values()], open(H + "/../../cad/revb/leds.json", "w"))      # for the renders and the light study, y towards the low voltage side
def rails():         # the seven light lines: nested U on the back copper under both rows, and a front stub and via from every joint between two lights to its own line
    P = [k for _, k in C.LEDS]; out = []
    for j, k in enumerate(C.CP):
        ya, yb, x = -8.9 + .5 * j, 15.1 - .5 * j, 41.1 - .5 * j; q = .4; row = lambda o, g: [g * (4.95 * i - 37.125) for i in range(16) if P[o + i] == k]; A_, B_ = row(0, 1), row(21, -1)
        L = [(min(A_), ya), (x - q, ya), (x, ya + q), (x, yb - q), (x - q, yb), (min(B_), yb)] if B_ else [(min(A_), ya), (max(A_), ya)]; out += [(k, K.B_Cu, a, b) for a, b in zip(L, L[1:])]
        for i in range(16):
            for n, X, Y, y in ((i, 4.95 * i - 37.125, -8.3, ya), (21 + i, 37.125 - 4.95 * i, 12.3, yb)):
                if P[n] == k: out += [(k, K.F_Cu, (X - 1.8, Y), (X + 1.8, Y)), (k, K.F_Cu, (X, Y), (X, y)), (k, None, (X, y), None)]
    return [(f"CP_{k}", l, *[p and (XC + p[0], YC + p[1]) for p in (a, b)]) for k, l, a, b in out]
AT = {"J1": (-30, -13.1, 0), "J2": (30, -13.1, 0), "J3": (-53.3, -10.7, 180), "J6": (14.5, -13.25, 0), "Q2": (-37.6, -12.2, 0), "U2": (-19.55, -12.2, 0), "D10": (-24.4, -12.2, 90), "C11": (-15.5, -12.2, 90), "C12": (-14.2, -12.2, 90), "R26": (-40.2, -9.9, 0), "R27": (-38, -9.9, 0), "R28": (-35.8, -9.9, 0), "R29": (-12.9, -12.4, 90), "J5": (-50.7, 0, 180), "J4": (50.7, 0, 0),
      **RING, **{C.RL[C.LEDS[i - 1][1]]: (round(4.95 * i - 42.075, 3), -10.15, 270) for i in range(13, 3, -1)},      # each light line's resistor stands at a light it feeds
      "R24": (-41.4, -4.6, 0), "R25": (-38.6, -4.6, 0), "U1": (-5.4, -12.1, 0), "C1": (-9.7, -12.1, 90), "C2": (-8.5, -12.1, 90), "C10": (-9, -4.6, 0), "R7": (.6, -12.6, 90),
      **{k: (x, -13, 0) for x, k in zip((-27, -21, -15, -9, -3, 3, 8.5, 21), ("JP3", "TP2", "JP1", "JP2", "TP5", "TP1", "TP3", "TP4"))},
      "C3": (A - 21.4, 7.2, 90), "F1": (A - 17.6, 7.2, 0), "D3": (A - 13, 7.4, 270), "L1": (A - 9.5, 7.2, 0), "Q1": (A - 4.5, 7.2, 0), "C4": (A - 11.2, 4.5, 0), "R8": (A - 8.6, 4.5, 0), "R9": (A - 5.7, 4.5, 0),
      **{f"D{4 + i}": (A + 3.5 * i, DI, 180) for i in range(5)}, "C5": (A - 1, SI, 180), "C7": (A + 5.25, SI, 180), "C9": (A + 12.25, SI, 180), "C6": (A + 1.75, PO, 180), "C8": (A + 8.75, PO, 180), "D9": (A + 19.4, 7.25, 0),
      **{f"R{10 + i}": (A + 26 + 3.5 * i, 5.0, 0) for i in range(4)}, **{f"R{15 + i}": (A + 26 + 3.5 * i, 8.0, 0) for i in range(4)}, "R14": (A + 40.2, 4.6, 0), **{f"R{19 + i}": (A + 42.2 + 3.5 * i, 8.0, 0) for i in range(5)}}
AT = {k: (round(XC + x, 3), round(YC + y, 3), a) for k, (x, y, a) in AT.items()}; UNDER = {f"{k}{i}" for k in ("TP", "JP") for i in range(1, 6)}
# high voltage copper, by hand: net -> list of (width, points), in tube coordinates relative to A
_ = lambda *P: [(XC + A + x, YC + y) for x, y in P]; mid = lambda i, y: _((26.91 + 3.5 * i, y), (28.59 + 3.5 * i, y))
HV = {"HV_SW": [(.8, _((-8.22, 7.2), (-8.22, 8.6), (-7.3, 9.55), (-4.2, 9.55), (-3.0, 8.2), (-3.0, DI), (-1.05, DI))), (.8, _((-3.56, 7.2), (-3.0, DI))), (.6, _((-1.05, DI), (-1.05, 8.9), (-.4, PO), (.8, PO)))],
      "HV_S1": [(.6, _((-.05, SI), (4.3, SI))), (.4, _((1.05, DI), (2.45, DI))), (.4, _((1.75, DI), (1.75, SI)))], "HV_S2": [(.6, _((6.2, SI), (11.3, SI))), (.4, _((8.05, DI), (9.45, DI))), (.4, _((8.75, DI), (8.75, SI)))],
      "HV_P2": [(.6, _((2.7, PO), (7.8, PO))), (.4, _((4.55, DI), (5.95, DI))), (.4, _((5.25, DI), (5.25, PO)))], "HV_P3": [(.6, _((9.7, PO), (12.25, PO))), (.4, _((11.55, DI), (12.95, DI))), (.4, _((12.25, DI), (12.25, PO)))],
      "HV": [(.5, _((13.2, SI), (14.4, SI), (15.05, 6.4), (15.05, DI))), (.5, _((15.05, DI), (17.4, 7.25))), (.3, _((15.05, DI), (15.05, 8.7), (16.2, 9.85), (40.2, 9.85), (41.29, 8.8), (41.29, 8.0))), (.3, _((25.09, 9.85), (25.09, 5.0)))],
      **{f"HV_M{i + 1}": [(.4, mid(i, 5.0))] for i in range(3)}, **{f"HV_B4_{i + 1}": [(.4, mid(i, 8.0))] for i in range(3)}, **{f"HV_A{i + 1}": [(.4, _((43.11 + 3.5 * i, 8), (44.79 + 3.5 * i, 8)))] for i in range(4)},
      "HV_ANODE": [(.4, _((57.11, 8), (57.11, 7), (64.11, 0), (71.6, 0)))]}
LOW = {"GND": [(.5, _((-1.95, SI), (-1.95, 4.2))), (.4, _((-5.44, 8.15), (-6.7, 8.0))), (.5, _((21.4, 7.25), (21.4, 5.2))), (.4, _((37.41, 8.0), (38.9, 8.0))), (.25, _((40.71, 4.6), (41.6, 4.6)))], "HV_SENSE": [(.25, _((37.41, 5.0), (39.2, 4.6), (39.69, 4.6))), (.25, _((39.2, 4.6), (39.2, 3.6)))]}
VIA = {"GND": _((-1.95, 4.2), (-6.7, 8.0), (21.4, 5.2), (38.9, 8.0), (41.6, 4.6)), "HV_SENSE": _((39.2, 3.6))}
KEEP = [(XC + A - 7.8, YC + 3.2, W - .2, HH - .2), (XC + 40, .2, W - .2, HH - .2)]      # no ground pour on top around the bare high voltage parts
TALL = {"C_0402": .6, "R_0402": .4, "R_0805": .6, "C_0603": 1.0, "C_0805": 1.45, "D_SOD-323": 1.1, "D_SMA": 2.4, "SOT-23": 1.3, "USB_C": 3.26, "WQFN-20-1EP_3x3mm_P0.4mm_EP1.7x1.7mm": .8, "Fuse_1206": 1.1, "L_3225": 2.7, "JST_SH": 4.25, "LED_0603": .7}
def fit(b):          # every part under the tube must stay 1.5 mm from its metal shell (radius 5.6 mm over the ribs, axis 6.9 mm above the board)
    import json; box, n, worst = [], 0, (9, "")
    for f in b.GetFootprints():
        h = next((v for k, v in TALL.items() if f.GetFPID().GetUniStringLibItemName().startswith(k)), None)
        if h is None: continue
        f.BuildCourtyardCaches(); q = [g for g in f.GraphicalItems() if g.GetLayer() == K.F_Fab and not isinstance(g, K.PCB_TEXT) and g.GetClass() == "PCB_SHAPE"]; y0, y1 = min(g.GetBoundingBox().GetTop() for g in q) / 1e6 - O - YC, max(g.GetBoundingBox().GetBottom() for g in q) / 1e6 - O - YC
        near = 0 if y0 < 0 < y1 else min(abs(y0), abs(y1)); gap = 9 if f.GetReference() in ("J1", "J2", "J3") else math.hypot(near, 6.9 - h) - 5.6; box.append((f.GetReference(), round(min(g.GetBoundingBox().GetLeft() for g in q) / 1e6 - O - XC, 2), round(max(g.GetBoundingBox().GetRight() for g in q) / 1e6 - O - XC, 2), round(y0, 2), round(y1, 2), h)); n += 1; worst = min(worst, (gap, f.GetReference())); gap < 1.5 and print(f"too close to the tube: {f.GetReference()} {h} mm at {near:.2f}, gap {gap:.2f}")
    json.dump(box, open(H + "/bodies.json", "w")); print(f"{n} parts under the tube, smallest gap to the tube {worst[0]:.2f} mm at {worst[1]}")
def netlist():
    import subprocess, tempfile, xml.etree.ElementTree as E; f = tempfile.mktemp(suffix=".xml"); subprocess.run([os.environ["KICAD_CLI"], "sch", "export", "netlist", "--format", "kicadxml", "-o", f, H + "/revb.kicad_sch"], check=True, capture_output=True)
    out = {(n.get("ref"), n.get("pin")): x.get("name").replace("/", "{slash}") if x.get("name").startswith("unconnected") else x.get("name") for x in E.parse(f).iter("net") for n in x.iter("node")}; os.remove(f); return out
def zone(b, net, layer, pts, name, clr=.25):
    z = K.ZONE(b); z.SetLayer(layer); ol = z.Outline(); ol.NewOutline(); [ol.Append(V(*p)) for p in pts]; z.SetZoneName(name); b.Add(z)
    if net: z.SetNet(b.FindNet(NN(net))); z.SetLocalClearance(mm(clr)); z.SetMinThickness(mm(.2)); z.SetThermalReliefGap(mm(.25)); z.SetThermalReliefSpokeWidth(mm(.4)); z.SetPadConnection(K.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(K.ISLAND_REMOVAL_MODE_ALWAYS)
    else: z.SetIsRuleArea(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(True)
    return z
rect = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
def via(b, net, x, y, d=.6): v = K.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(mm(d)); v.SetDrill(mm(.3)); v.SetNet(b.FindNet(NN(net))); b.Add(v); return v
def holes(b):        # four plain M3 clearance holes for the case screws, no copper; on the board only, not in the schematic
    for i, (x, y) in enumerate(((-44.6, -9.6), (44.6, -9.6), (-44.6, 9.6), (44.6, 9.6))):
        f = K.FootprintLoad(H + "/revb.pretty", "ScrewHole-M3"); f.SetFPID(K.LIB_ID("revb", "ScrewHole-M3")); f.SetReference(f"H{i + 1}"); f.SetValue("M3"); b.Add(f); f.SetPosition(V(XC + x, YC + y))
        f.SetAttributes(K.FP_BOARD_ONLY | K.FP_EXCLUDE_FROM_BOM | K.FP_EXCLUDE_FROM_POS_FILES); f.Reference().SetLayer(K.F_Fab); f.Value().SetVisible(False)
def place():
    NL = netlist()
    if os.path.exists(PCB): os.remove(PCB)
    shutil.copy(H + "/revb.kicad_pro", H + "/.pro"); b = K.NewBoard(PCB); shutil.move(H + "/.pro", H + "/revb.kicad_pro"); b.SetCopperLayerCount(2); b.GetDesignSettings().SetBoardThickness(mm(1.6))
    for n in sorted(set(NL.values())): b.Add(K.NETINFO_ITEM(b, n))
    assert set(AT) == {p["ref"] for p in C.PARTS}, set(AT) ^ {p["ref"] for p in C.PARTS}
    for p in C.PARTS:
        l, n = p["fp"].split(":"); f = K.FootprintLoad(H + "/revb.pretty" if l == "revb" else f"{FP}/{l}.pretty", n); r = p["ref"]; x, y, a = AT[r]
        f.SetFPID(K.LIB_ID(l, n)); f.SetReference(r); f.SetValue(p["val"]); b.Add(f); f.SetPosition(V(x, y)); f.SetOrientationDegrees(a); r in UNDER and f.Flip(V(x, y), K.FLIP_DIRECTION_LEFT_RIGHT); f.SetPath(K.KIID_PATH(f"/{U('s', r)}")); f.SetSheetname("/"); f.SetSheetfile("revb.kicad_sch")
        if p["lcsc"]: f.SetField("LCSC", p["lcsc"]); [q.SetVisible(False) for q in f.GetFields() if q.GetName() == "LCSC"]
        f.Reference().SetLayer(K.B_Fab if r in UNDER else K.F_Fab); f.Value().SetVisible(False)
        if C.bare(r): f.SetAttributes(f.GetAttributes() | K.FP_EXCLUDE_FROM_BOM | K.FP_EXCLUDE_FROM_POS_FILES)
        for q in f.Pads():
            if (r, q.GetNumber()) in NL: q.SetNet(b.FindNet(NL[r, q.GetNumber()]))
    holes(b)
    def edge(s): s.SetLayer(K.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)
    for a, c in (((R, 0), (W - R, 0)), ((W, R), (W, HH - R)), ((W - R, HH), (R, HH)), ((0, HH - R), (0, R))): s = K.PCB_SHAPE(b, K.SHAPE_T_SEGMENT); s.SetStart(V(*a)); s.SetEnd(V(*c)); edge(s)
    q = R * (1 - math.sqrt(.5))
    for a, m, c in (((0, R), (q, q), (R, 0)), ((W - R, 0), (W - q, q), (W, R)), ((W, HH - R), (W - q, HH - q), (W - R, HH)), ((R, HH), (q, HH - q), (0, HH - R))): s = K.PCB_SHAPE(b, K.SHAPE_T_ARC); s.SetArcGeometry(V(*a), V(*m), V(*c)); edge(s)
    for net, L in [*HV.items(), *LOW.items()]:
        for w, P in L:
            for a, c in zip(P, P[1:]): t = K.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(mm(w)); t.SetLayer(K.F_Cu); t.SetNet(b.FindNet(NN(net))); t.SetLocked(True); b.Add(t)
    for net, P in VIA.items():
        for x, y in P: via(b, net, x, y).SetLocked(True)
    for net, l, p, q in rails():
        if l is None: via(b, net, *p).SetLocked(True); continue
        if math.dist(p, q) > .01: t = K.PCB_TRACK(b); t.SetStart(V(*p)); t.SetEnd(V(*q)); t.SetWidth(mm(.13)); t.SetLayer(l); t.SetNet(b.FindNet(NN(net))); t.SetLocked(True); b.Add(t)
    zone(b, "GND", K.B_Cu, rect(.4, .4, W - .4, HH - .4), "pour B"); [zone(b, None, K.F_Cu, rect(*k), f"no pour {i}") for i, k in enumerate(KEEP)]
    z = zone(b, None, K.F_Cu, rect(XC + 28, YC + 9.25, XC + 43.5, YC + 11.3), "no low voltage beside the 400 V resistors"); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    for i, (r, l) in enumerate([(k, l) for l in (K.F_Cu, K.B_Cu) for k in (rect(0, 0, W, .18), rect(0, HH - .18, W, HH), rect(0, 0, .18, HH), rect(W - .18, 0, W, HH))] + [(rect(104.0, YC - 3.1, 116.4, YC + 3.1), l) for l in (K.B_Cu,)] + [(rect(104.8, y, 115.4, y + .1), K.F_Cu) for y in (11.8, 19.5)]):      # the router does not know the edge and 400 V margins
        z = zone(b, None, l, r, f"margin {i}"); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(False)
    for q in (-.45, .45): via(b, "GND", XC - 5.4 + q, YC - 12.1).SetLocked(True)      # ground pad of the controller
    for (x0, y0), (x1, y1) in (((38.81, 2.55), (37.55, 2.1)), ((24.21, 5.8), (25.15, 5.8))):      # and two parts the ground pour cannot reach
        t = K.PCB_TRACK(b); t.SetStart(V(x0, y0)); t.SetEnd(V(x1, y1)); t.SetWidth(mm(.25)); t.SetLayer(K.F_Cu); t.SetNet(b.FindNet("GND")); t.SetLocked(True); b.Add(t); via(b, "GND", x1, y1, .5).SetLocked(True)
    P = [(XC - 4.95, YC - 12.1), (XC - 3.95, YC - 11.1), (XC + 4.95, YC - 11.1)]; via(b, "GND", *P[-1]).SetLocked(True)      # and a sure way from that pad into the wide ground beside it
    Q = [(XC - 9.65, YC - 13), (XC - 9.65, YC - 11.75), (XC - 6.2, YC - 11.75), (XC - 5.85, YC - 12.1)]      # the same for the ID link and the two capacitors beside it
    for a, c in [*zip(P, P[1:]), *zip(Q, Q[1:])]: t = K.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(mm(.4 if a in P else .3)); t.SetLayer(K.B_Cu); t.SetNet(b.FindNet("GND")); t.SetLocked(True); b.Add(t)
    b.GetDesignSettings().SetAuxOrigin(V(0, HH)); K.SaveBoard(PCB, b)
    F = [(f.GetReference(), f.GetCourtyard(K.F_CrtYd)) for f in b.GetFootprints() if not f.BuildCourtyardCaches()]
    for i, (r1, a) in enumerate(F):
        for r2, c in F[i + 1:]:
            x = K.SHAPE_POLY_SET(a); x.BooleanIntersection(c); x.Area() > 1e9 and print("overlap", r1, r2)
    fit(b); leds()
def orphans(b):
    """Take out ground scraps the router left that touch no pad and no pour."""
    b.BuildConnectivity(); c = b.GetConnectivity(); seen = set(); out = []
    for t in [t for t in b.GetTracks() if t.GetNetname() == "GND"]:
        if t.m_Uuid.AsString() in seen: continue
        q, grp, keep = [t], [], False
        while q:
            i = q.pop(); u = i.m_Uuid.AsString()
            if u in seen: continue
            seen.add(u); grp.append(i)
            for n in c.GetConnectedItems(i):
                if n.Type() in (K.PCB_PAD_T, K.PCB_ZONE_T): keep = True
                elif n.m_Uuid.AsString() not in seen: q.append(n)
        if not keep: out += grp
    [b.RemoveNative(t) for t in out]; print(len(out), "orphan ground pieces removed")


def bridge(b, vias):
    """Ground patches can form groups that reach each other nowhere: join each group to the largest one, through vias where two patches lie over each other."""
    for n in range(20):
        N = []
        for z in b.Zones():
            if not z.GetIsRuleArea(): Q = z.GetFilledPolysList(z.GetLayer()); N += [(z.GetLayer(), K.SHAPE_POLY_SET(Q.Outline(i))) for i in range(Q.OutlineCount())]
        P = list(range(len(N)))
        def root(i):
            while P[i] != i: i = P[i]
            return i
        join = lambda h: [P.__setitem__(root(i), root(h[0])) for i in h[1:]]
        for t in vias + [p.GetPosition() for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == "GND" and p.HasHole()]: join([i for i, (l, q) in enumerate(N) if q.Collide(t, mm(.32))])
        for t in b.GetTracks():
            if t.Type() != K.PCB_VIA_T and t.GetNetname() == "GND": join([i for i, (l, q) in enumerate(N) if l == t.GetLayer() and (q.Collide(t.GetStart(), 1000) or q.Collide(t.GetEnd(), 1000))])
        area = {}
        for i, (l, q) in enumerate(N): area[root(i)] = area.get(root(i), 0) + q.Area() / 1e12
        main = max(area, key=area.get); hit = None
        for i, (l, q) in enumerate(N):
            if root(i) == main: continue
            bb = q.BBox()
            for k in range(60 * 60):
                p = K.VECTOR2I(bb.GetLeft() + bb.GetWidth() * (k % 60) // 60, bb.GetTop() + bb.GetHeight() * (k // 60) // 60); ring = [p] + [K.VECTOR2I(int(p.x + mm(.32) * math.cos(j * math.pi / 4)), int(p.y + mm(.32) * math.sin(j * math.pi / 4))) for j in range(8)]
                if not all(q.Contains(r) for r in ring) or any(math.hypot(p.x - v.x, p.y - v.y) < mm(.9) for v in vias): continue
                if any(m != l and root(j) != root(i) and all(o.Contains(r) for r in ring) for j, (m, o) in enumerate(N)): hit = p; break
            if hit: break
        if not hit: [print("ground group still apart", round(a_, 1), "mm2") for r_, a_ in area.items() if r_ != main]; return n
        via(b, "GND", hit.x / 1e6 - O, hit.y / 1e6 - O); vias.append(hit); print("bridge via", round(hit.x / 1e6 - O, 2), round(hit.y / 1e6 - O, 2))
    return n


def finish(b):
    for t in list(b.GetTracks()):        # the router leaves a few necks a hundredth of a millimetre long
        if t.Type() != K.PCB_VIA_T and t.GetWidth() < mm(.13): t.SetWidth(mm(.13))
        if t.Type() != K.PCB_VIA_T:      # or run a hair too close to the edge
            e = min(min(p.y / 1e6 - O, HH + O - p.y / 1e6, p.x / 1e6 - O, W + O - p.x / 1e6) for p in (t.GetStart(), t.GetEnd()))
            if e - t.GetWidth() / 2e6 < .305: t.SetWidth(mm(2 * (e - .305)))
    [b.RemoveNative(t) for t in [t for t in b.GetTracks() if t.Type() != K.PCB_VIA_T and t.GetLength() < mm(.01)]]
    for t in b.GetTracks():              # vias too close to the edge, by a hair as well
        if t.Type() == K.PCB_VIA_T: p = t.GetPosition(); r = t.GetWidth(K.F_Cu) / 2e6 + .305; q = K.VECTOR2I(min(max(p.x, mm(O + r)), mm(O + W - r)), min(max(p.y, mm(O + r)), mm(O + HH - r))); (p.x != q.x or p.y != q.y) and t.SetPosition(q)
    for _i in range(3):                  # and sometimes the hand-drawn sense stub, once it has found a better way
        b.BuildConnectivity()
        bad = [t for t in b.GetTracks() if t.Type() != K.PCB_VIA_T and t.GetLength() < mm(1.2 if t.GetNetname() == "/HV_SENSE" else .3) and b.GetConnectivity().TestTrackEndpointDangling(t, False)]; [b.RemoveNative(t) for t in bad]
    zone(b, "GND", K.F_Cu, rect(.4, .4, W - .4, HH - .4), "pour F"); K.ZONE_FILLER(b).Fill(b.Zones()); gnd = [z for z in b.Zones() if not z.GetIsRuleArea()]; P = [z.GetFilledPolysList(z.GetLayer()) for z in gnd]; vias = [t.GetPosition() for t in b.GetTracks() if t.Type() == K.PCB_VIA_T]; n = 0
    for i in range(1, int(W / 3)):         # stitching vias wherever both pours are free
        for j in range(1, int(HH / 3) + 1):
            p = V(3 * i, 3 * j - 1); ring = [p] + [K.VECTOR2I(int(p.x + mm(.55) * math.cos(k * math.pi / 4)), int(p.y + mm(.55) * math.sin(k * math.pi / 4))) for k in range(8)]
            if all(f.Contains(q) for f in P for q in ring) and all(math.hypot(p.x - q.x, p.y - q.y) > mm(2) for q in vias): via(b, "GND", 3 * i, 3 * j - 1); vias.append(p); n += 1
    for z, o in ((gnd[0], P[1]), (gnd[1], P[0])):      # then one via for every patch of ground the grid missed
        L = z.GetLayer(); Q = z.GetFilledPolysList(L)
        for i in range(Q.OutlineCount()):
            q = K.SHAPE_POLY_SET(Q.Outline(i)); bb = q.BBox()
            if any(q.Contains(v) for v in vias): continue
            for k in range(40 * 40):
                p = K.VECTOR2I(bb.GetLeft() + bb.GetWidth() * (k % 40) // 40, bb.GetTop() + bb.GetHeight() * (k // 40) // 40); ring = [p] + [K.VECTOR2I(int(p.x + mm(.45) * math.cos(j * math.pi / 4)), int(p.y + mm(.45) * math.sin(j * math.pi / 4))) for j in range(8)]
                if all(q.Contains(r) and o.Contains(r) for r in ring): via(b, "GND", p.x / 1e6 - O, p.y / 1e6 - O); vias.append(p); n += 1; print("patch via", round(p.x / 1e6 - O, 2), round(p.y / 1e6 - O, 2)); break
            else: print("no room for a via in a patch at", bb.GetCenter().x / 1e6 - O, bb.GetCenter().y / 1e6 - O, round(q.Area() / 1e12, 2), "mm2")
    n += bridge(b, vias); print(n, "stitching vias"); import silk; silk.draw(b); K.ZONE_FILLER(b).Fill(b.Zones())
if __name__ == "__main__":
    a = sys.argv[1]
    if a == "place": place()
    if a == "holes": b = K.LoadBoard(PCB); [b.RemoveNative(f) for f in list(b.GetFootprints()) if f.GetReference() in ("H1", "H2", "H3", "H4")]; holes(b); K.ZONE_FILLER(b).Fill(b.Zones()); K.SaveBoard(PCB, b)      # only the holes, routing untouched
    if a == "dsn": b = K.LoadBoard(PCB); K.ZONE_FILLER(b).Fill(b.Zones()); print("dsn", K.ExportSpecctraDSN(b, sys.argv[2]))
    if a == "finish": b = K.LoadBoard(PCB); finish(b); b.GetDesignSettings().SetAuxOrigin(V(0, HH)); K.SaveBoard(PCB, b)      # pours, vias and print again on a board whose routing is already in
    if a == "silk": import silk; b = K.LoadBoard(PCB); silk.redraw(b); t = b.GetTitleBlock(); t.SetTitle("gLowCost Geiger"); t.SetRevision(silk.REV); t.SetDate(silk.DATE); b.SetTitleBlock(t); K.SaveBoard(PCB, b)      # print only, routing untouched
    if a == "orphans": b = K.LoadBoard(PCB); orphans(b); K.SaveBoard(PCB, b)      # run once the pours are filled
    if a == "ses": b = K.LoadBoard(PCB); print("ses", K.ImportSpecctraSES(b, sys.argv[2])); K.SaveBoard(PCB, b); b = K.LoadBoard(PCB); finish(b); b.GetDesignSettings().SetAuxOrigin(V(0, HH)); K.SaveBoard(PCB, b)
