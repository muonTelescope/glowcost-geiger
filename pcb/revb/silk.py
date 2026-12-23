"""Everything printed on the board. Own block letters (4 x 6 grid, cut corners), drawn as lines, so no font has to be installed.
Coordinates: u to the right and v down from the middle of the board, as seen by someone looking at that side."""
import json, os
import pcbnew as K
REV, DATE, WHO, LAB = "0v1", "2026-12", "SAWAIZ", "GSU NPG"
O = 50.0; mm = K.FromMM; F, B = K.F_SilkS, K.B_SilkS
G = {"A": "06 02 20 40 42 46|03 43", "B": "00 30 41 42 33 44 45 36 06 00|03 33", "C": "41 30 10 01 05 16 36 45", "D": "00 30 41 45 36 06 00", "E": "40 00 06 46|03 33", "F": "40 00 06|03 33", "G": "41 30 10 01 05 16 36 45 43 23",
     "H": "00 06|40 46|03 43", "I": "10 30|20 26|16 36", "J": "40 45 36 16 05", "K": "00 06|40 13 46|03 13", "L": "00 06 46", "M": "06 00 23 40 46", "N": "06 00 46 40", "O": "10 30 41 45 36 16 05 01 10", "P": "06 00 30 41 42 33 03", "Q": "10 30 41 45 36 16 05 01 10|24 46",
     "R": "06 00 30 41 42 33 03|23 46", "S": "41 30 10 01 02 13 33 44 45 36 16 05", "T": "00 40|20 26", "U": "00 05 16 36 45 40", "V": "00 03 26 43 40", "W": "00 06 23 46 40", "X": "00 46|40 06", "Y": "00 23 40|23 26", "Z": "00 40 06 46",
     "0": "10 30 41 45 36 16 05 01 10", "1": "11 20 26|16 36", "2": "01 10 30 41 42 06 46", "3": "00 40 23 33 44 45 36 16 05", "4": "36 30 04 44", "5": "40 00 02 32 43 45 36 16 05", "6": "40 20 02 05 16 36 45 44 33 03", "7": "00 40 41 16", "8": "10 30 41 42 33 13 02 01 10|13 04 05 16 36 45 44 33", "9": "06 26 44 41 30 10 01 02 13 43",
     "v": "02 26 42", "x": "02 46|42 06", "-": "13 33", "+": "13 33|22 24", "/": "06 40", ".": "26 26", ":": "22 22|25 25", " ": ""}
def draw(b):
    def at(u, v, l): return K.VECTOR2I(mm(O + 59.5 + (u if l == F else -u)), mm(O + 15.7 + v))
    def put(ps, l):                                     # KiCad keeps one outline per shape
        ps.Fracture()
        for i in range(ps.OutlineCount()): s = K.PCB_SHAPE(b, K.SHAPE_T_POLY); s.SetPolyShape(K.SHAPE_POLY_SET(ps.Outline(i))); s.SetLayer(l); s.SetWidth(0); s.SetFilled(True); b.Add(s)
    def poly(P, l): p = K.SHAPE_POLY_SET(); p.NewOutline(); [p.Append(at(u, v, l)) for u, v in P]; return p
    def seg(p, a, c, w, l): s = K.PCB_SHAPE(b, K.SHAPE_T_SEGMENT); s.SetStart(at(*a, l)); s.SetEnd(at(*c, l)); s.SetWidth(mm(w)); s.TransformShapeToPolygon(p, l, 0, mm(.005), K.ERROR_INSIDE)
    def width(s, h): return len(s) * h - h / 3          # each letter is 2/3 h wide with 1/3 h between
    def word(s, u, v, h, l, w=None, al="l"):            # v is the middle of the letters
        p = K.SHAPE_POLY_SET(); w = w or max(.15, h * .14); u -= {"l": 0, "c": width(s, h) / 2, "r": width(s, h)}[al]
        for i, c in enumerate(s):
            for part in filter(None, G[c].split("|")):
                P = [(u + i * h + int(q[0]) * h / 6, v - h / 2 + int(q[1]) * h / 6) for q in part.split()]; [seg(p, a, c_, w, l) for a, c_ in zip(P, P[1:])]
        p.Simplify(); return p
    def text(s, u, v, h, l=F, **k): put(word(s, u, v, h, l, **k), l)
    def cut(u0, v0, u1, v1, c=0): return [(u0 + c, v0), (u1, v0), (u1, v1 - c), (u1 - c, v1), (u0, v1), (u0, v0 + c)]
    def line(u0, v0, u1, v1, l, w=.15): p = K.SHAPE_POLY_SET(); seg(p, (u0, v0), (u1, v1), w, l); put(p, l)
    def plate(box, l, holes=(), c=.7): p = poly(cut(*box, c), l); [p.BooleanSubtract(h) for h in holes]; p.Fracture(); put(p, l)      # solid block, text left unprinted
    def tri(u, v, k, l): p = poly([(u, v - 3 * k), (u + 3.4 * k, v + 2.7 * k), (u - 3.4 * k, v + 2.7 * k)], l); p.BooleanSubtract(poly([(u + .4 * k, v - 1.6 * k), (u - 1.1 * k, v + .8 * k), (u - .1 * k, v + .6 * k), (u - .5 * k, v + 2.3 * k), (u + 1.2 * k, v - .3 * k), (u + .2 * k, v - .1 * k)], l)); p.Fracture(); return p
    def cross(u, v, l, k=.9): line(u - k, v, u + k, v, l); line(u, v - k, u, v + k, l)
    # --- top, in the strip under the tube
    text("-", -43, 0, 1.8, F, w=.35, al="c"); text("+", 43, 0, 1.8, F, w=.35, al="c")
    text("GLOWCOST GEIGER", -39, -1.1, 2, F, w=.36); line(-39, 1.0, -9.7, 1.0, F); line(-39, 1.0, -35, 1.0, F, .5); text(f"REV {REV}", -39, 2.6, 1, F); text("SBM-20", -29, 2.6, 1, F); text("I2C", -20, 2.6, 1, F); text("USB", -14, 2.6, 1, F)
    put(tri(-2.5, -.1, .85, F), F); plate((2, -2.2, 39.5, 2.2), F, [word("400V", 4, 0, 2.4, F, w=.45), word("UNPLUG", 15.5, -.9, 1, F, w=.19), word("WAIT 5 S BEFORE OPENING", 15.5, .9, 1, F, w=.19)])
    # --- bottom
    L = json.load(open(os.path.dirname(os.path.abspath(__file__)) + "/logo.json")); k = 13.5; pt = lambda p: [(-40 + k * a, -8.9 + k * c) for a, c in p]
    f = poly(pt(L[0]), B); f.BooleanSubtract(poly(pt(L[1]), B)); f.Fracture(); put(f, B); [put(poly(pt(p), B), B) for p in L[2:]]      # muon telescope logo, outlines from the Muon3 board
    text("GLOWCOST", -22, -6.3, 3.4, B, w=.62); text("GEIGER", 39.9, -6.3, 3.4, B, w=.2, al="r"); line(-22, -3.2, 39.9, -3.2, B); line(-22, -3.2, -16, -3.2, B, .6)
    for u, a, c in ((-22, "REV", REV), (-8, "DATE", DATE), (9, "DESIGN", WHO), (25.5, "LAB", LAB)): text(a, u, -1.5, .9, B); text(c, u, .9, 1.9, B, w=.3)
    plate((-22, 3.4, 39.9, 7.4), B, [tri(-19, 5.45, .55, B), word("400V BOTH SIDES", -15.8, 5.4, 1.9, B, w=.38), word("UNPLUG", 15.4, 4.6, 1, B, w=.19), word("WAIT 5 S BEFORE OPENING", 15.4, 6.2, 1, B, w=.19)])
    text("I2C", -40, 10.6, 1.2, B, w=.2); text("ADDR", -40, 12.6, 1.2, B, w=.2); plate((-34, 8.9, -15.5, 14.4), B, [word("0x", -33, 11.7, 2.2, B, w=.3)])      # solid white: write on it
    text("S/N", -12.5, 11.6, 1.2, B, w=.2); plate((-8, 8.9, 18, 14.4), B)
    text("LINKS", 21, 9.5, .9, B); line(21, 10.6, 39.9, 10.6, B); [text(s, u, v, .9, B) for s, u, v in (("NONE  0x2F", 21, 12), ("+1    0x30", 21, 13.7), ("+2   0x31", 31.8, 12), ("BOTH 0x32", 31.8, 13.7))]
    for s, x in zip(("BOOT", "GND", "+1", "+2", "3V3", "PULSE", "DIO", "CLK"), (-27, -21, -15, -9, -3, 3, 8.5, 21)): text(s, -x, -10.8, .9, B, al="c")
    for x in (-30, 30): text("I2C", -x, -14.4, .9, B, al="c")
    plate((-55.2, 5.2, -46.2, 8), B, [word("+400V", -50.7, 6.6, 1.3, B, w=.24, al="c")], .5); put(tri(-50.7, -6, .8, B), B); text("0V", 50.7, 6.6, 1.3, B, w=.22, al="c")
    [cross(u, 12.6, B) for u in (-55.5, 55.5)]; cross(-55.5, -12.6, B)
def redraw(b): [b.RemoveNative(d) for d in list(b.GetDrawings()) if d.GetLayer() in (F, B)]; draw(b)
