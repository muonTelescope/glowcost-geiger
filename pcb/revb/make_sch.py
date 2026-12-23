"""circuit.py -> revb.kicad_sch + revb.kicad_sym + revb.kicad_pro.   python3 make_sch.py   (KiCad 10 stock symbols, embedded)"""
import json, os, re, uuid
import circuit as C
H = os.path.dirname(os.path.abspath(__file__)); D = H; SYM = os.environ.get("KICAD_SYMBOLS", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols")
U = lambda *a: str(uuid.uuid5(uuid.NAMESPACE_URL, "glowcost/revb/" + "/".join(map(str, a)))); ROOT = U("root")
def parse(s):
    st, cur = [], []
    for t in re.finditer(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()"]+', s):
        t = t[0]
        if t == "(": st.append(cur); cur = []
        elif t == ")": x = cur; cur = st.pop(); cur.append(x)
        else: cur.append(t)
    return cur[0]
def dump(x, d=0): return x if isinstance(x, str) else "(" + " ".join(dump(y, d + 1) for y in x) + ")" + ("\n" if d < 4 else "")
q = lambda s: '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'; uq = lambda s: s.strip('"')
_libs = {}
def lib(n):
    if n not in _libs: _libs[n] = {uq(s[1]): s for s in parse(open(f"{SYM}/{n}.kicad_sym" if n != "revb" else f"{D}/revb.kicad_sym").read()) if s[0] == "symbol"}
    return _libs[n]
def box(name, left, right, ref="U"):     # simple rectangular symbol for parts KiCad has no symbol for: (number, name, type)
    h = max(len(left), len(right)) * 2.54; w = 17.78; o = [f'(symbol {q(name)} (pin_names (offset 1.016)) (in_bom yes) (on_board yes)']
    for k, v, y in (("Reference", ref, h / 2 + 2.54), ("Value", name, h / 2 + 5.08), ("Footprint", "", 0), ("Datasheet", "", 0)): o.append(f'(property "{k}" {q(v)} (at 0 {y} 0) {"(hide yes) " if not v else ""}(effects (font (size 1.27 1.27))))')
    o.append(f'(symbol {q(name + "_0_1")} (rectangle (start {-w} {h / 2 + 1.27}) (end {w} {-h / 2 - 1.27}) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol {q(name + "_1_1")}')
    for side, L in ((-1, left), (1, right)):
        for i, (n, nm, ty) in enumerate(L): o.append(f'(pin {ty} line (at {side * (w + 2.54)} {round((len(L) - 1) / 2 * 2.54 - i * 2.54 + (0 if len(L) % 2 else 1.27), 2)} {0 if side < 0 else 180}) (length 2.54) (name {q(nm)} (effects (font (size 1.27 1.27)))) (number {q(n)} (effects (font (size 1.27 1.27)))))')
    return "".join(o) + "))"
P, I, O, B, N = "power_in", "input", "output", "bidirectional", "no_connect"
P, B = "power_in", "bidirectional"
def box(name, left, right, ref="U"):     # simple rectangular symbol for a part KiCad has no symbol for: (number, name, type)
    h = max(len(left), len(right)) * 2.54; w = 17.78; o = [f'(symbol {q(name)} (pin_names (offset 1.016)) (in_bom yes) (on_board yes)']
    for k, v, y in (("Reference", ref, h / 2 + 2.54), ("Value", name, h / 2 + 5.08), ("Footprint", "", 0), ("Datasheet", "", 0)): o.append(f'(property "{k}" {q(v)} (at 0 {y} 0) {"(hide yes) " if not v else ""}(effects (font (size 1.27 1.27))))')
    o.append(f'(symbol {q(name + "_0_1")} (rectangle (start {-w} {h / 2 + 1.27}) (end {w} {-h / 2 - 1.27}) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol {q(name + "_1_1")}')
    for side, L in ((-1, left), (1, right)):
        for i, (n, nm, ty) in enumerate(L): o.append(f'(pin {ty} line (at {side * (w + 2.54)} {round((len(L) - 1) / 2 * 2.54 - i * 2.54 + (0 if len(L) % 2 else 1.27), 2)} {0 if side < 0 else 180}) (length 2.54) (name {q(nm)} (effects (font (size 1.27 1.27)))) (number {q(n)} (effects (font (size 1.27 1.27)))))')
    return "".join(o) + "))"
CUSTOM = [box("CH32X035F8U6", [("1", "VDD", P), ("2", "PA0/T2C1", B), ("3", "PA1", B), ("4", "PA2", B), ("5", "PA3/A3", B), ("6", "PA4/A4", B), ("7", "PA5/A5", B), ("8", "PA6/T3C1", B), ("9", "PA7/A7", B), ("10", "PB0", B), ("21", "GND", P)],
    [("11", "PB1", B), ("12", "PB3", B), ("13", "PB11", B), ("14", "PC18/SDA/DIO", B), ("15", "PB12", B), ("16", "PC19/SCL/DCK", B), ("17", "PC16/UDM", B), ("18", "PC17/UDP", B), ("19", "PC14/CC1", B), ("20", "PC15/CC2", B)])]
def resolve(lid):                        # flatten "extends" and rename to the library id
    n, s = lid.split(":"); L = lib(n); x = L[s]; e = next((y for y in x if y[0] == "extends"), None)
    if e:
        base = L[uq(e[1])]; own = {y[1]: y for y in x if y[0] == "property"}; b = uq(base[1])
        body = [own.pop(y[1], y) if y[0] == "property" else y for y in base[2:]]; x = ["symbol", x[1]] + body + list(own.values())
        x = [["symbol", q(uq(y[1]).replace(b, s, 1))] + y[2:] if isinstance(y, list) and y[0] == "symbol" else y for y in x]
    return ["symbol", q(lid)] + x[2:]
def pins(sym):
    out = []
    for u in sym:
        if isinstance(u, list) and u[0] == "symbol" and uq(u[1]).rsplit("_", 1)[1] in ("0", "1"):
            for p in u:
                if isinstance(p, list) and p[0] == "pin":
                    g = {y[0]: y for y in p if isinstance(y, list)}; out.append((uq(g["number"][1]), float(g["at"][1]), float(g["at"][2]), int(float(g["at"][3])) % 360 if len(g["at"]) > 3 else 0, p[1]))
    return out
def rng(sym): X = pins(sym); return min(p[1] for p in X), max(p[1] for p in X), min(p[2] for p in X), max(p[2] for p in X)
# Sheet positions, mm: ref -> (x, y, rotation). Wires are polylines. Any pin that no wire reaches gets a net label or a ground symbol.
AT = {"U1": (66.04, 60.96, 0), "C1": (25.4, 99.06, 0), "C2": (38.1, 99.06, 0), "JP1": (125.73, 35.56, 0), "JP2": (125.73, 45.72, 0),
      "R7": (110.49, 86.36, 90), "TP1": (127, 86.36, 0), "TP2": (144.78, 86.36, 0), "TP3": (127, 101.6, 0), "TP4": (144.78, 101.6, 0),
      **{r: (177.8 + 20.32 * i, 114.3, 90) for i, r in enumerate(("R1", "R2", "R3", "R4", "R5", "R6", "R30"))}, **{f"LED{1 + i}": (177.8 + 22.86 * (i % 6), 30.48 + 11.43 * (i // 6), 0) for i in range(42)}, "J1": (330.2, 60.96, 0), "J2": (330.2, 35.56, 0), "J6": (373.38, 60.96, 0), "JP3": (125.73, 55.88, 0), "TP5": (111.76, 101.6, 0),
      "J3": (226.06, 259.08, 0), **{f"R{26 + i}": (40.64, 251.46 + 8.89 * i, 90) for i in range(4)}, "D10": (76.2, 251.46, 0), "C11": (71.12, 269.24, 0), "Q2": (104.14, 261.62, 0), "U2": (149.86, 256.54, 0), "C12": (182.88, 264.16, 0), **{f"H{i + 1}": (320.04 + 17.78 * i, 101.6, 0) for i in range(4)},
      "F1": (30.48, 160.02, 90), "C3": (38.1, 167.64, 0), "L1": (46.99, 160.02, 90), "Q1": (55.88, 185.42, 0), "C4": (25.4, 185.42, 90), "R8": (35.56, 185.42, 90), "D3": (41.91, 191.77, 270), "R9": (48.26, 191.77, 0),
      "D4": (71.12, 170.18, 90), "D5": (86.36, 170.18, 270), "D6": (101.6, 170.18, 90), "D7": (116.84, 170.18, 270), "D8": (132.08, 170.18, 90),
      "C5": (78.74, 187.96, 0), "C6": (78.74, 160.02, 270), "C7": (93.98, 180.34, 270), "C8": (109.22, 160.02, 270), "C9": (124.46, 180.34, 270), "D9": (142.24, 187.96, 270),
      "R14": (185.42, 210.82, 0), "C10": (198.12, 210.82, 0), "J4": (320.04, 160.02, 180), "J5": (320.04, 185.42, 180), "R24": (294.64, 193.04, 0), "R25": (280.67, 185.42, 270)}
AT |= {f"R{10 + i}": (185.42, 167.64 + 10.16 * i, 0) for i in range(4)} | {f"R{15 + i}": (218.44, 167.64 + 10.16 * i, 0) for i in range(4)} | {f"R{19 + i}": (248.92 + 12.7 * i, 160.02, 90) for i in range(5)}
WIRES = [[(34.29, 160.02), (43.18, 160.02)], [(38.1, 160.02), (38.1, 163.83)], [(50.8, 160.02), (74.93, 160.02)], [(58.42, 160.02), (58.42, 180.34)], [(29.21, 185.42), (31.75, 185.42)], [(39.37, 185.42), (50.8, 185.42)],
         [(41.91, 185.42), (41.91, 187.96)], [(48.26, 185.42), (48.26, 187.96)], [(82.55, 160.02), (105.41, 160.02)], [(113.03, 160.02), (132.08, 160.02)],
         [(71.12, 180.34), (90.17, 180.34)], [(97.79, 180.34), (120.65, 180.34)], [(128.27, 180.34), (152.4, 180.34)], [(78.74, 180.34), (78.74, 184.15)], [(142.24, 180.34), (142.24, 184.15)],
         [(177.8, 160.02), (245.11, 160.02)], [(185.42, 160.02), (185.42, 163.83)], [(218.44, 160.02), (218.44, 163.83)], [(185.42, 201.93), (185.42, 207.01)], [(185.42, 204.47), (205.74, 204.47)], [(198.12, 204.47), (198.12, 207.01)],
         [(303.53, 160.02), (314.96, 160.02)], [(284.48, 185.42), (314.96, 185.42)], [(294.64, 185.42), (294.64, 189.23)],
         [(114.3, 86.36), (127, 86.36)]]
WIRES += [[(x, y), (x, y + 2.54)] for x in (71.12, 86.36, 101.6, 116.84, 132.08) for y in (160.02, 163.83)] and [[(x, a), (x, b)] for x in (71.12, 86.36, 101.6, 116.84, 132.08) for a, b in ((160.02, 166.37), (173.99, 180.34))]
WIRES += [[(x, 171.45 + 10.16 * i), (x, 173.99 + 10.16 * i)] for x in (185.42, 218.44) for i in range(3)] + [[(252.73 + 12.7 * i, 160.02), (257.81 + 12.7 * i, 160.02)] for i in range(4)]
AREAS = [("Controller: links set the I2C address", 15, 15, 155, 130), ("Lights and I2C in and out", 160, 15, 405, 130), ("USB-C, and the switch between USB and I2C power", 15, 237, 258, 285.5),
         ("400 V supply: 3-level boost, D9 limits it   HIGH VOLTAGE", 15, 135, 155, 235), ("Tube, voltage sense, discharge, pulse input   HIGH VOLTAGE", 160, 135, 405, 235)]
NOTES = [(323, 160.02, "SBM-20 anode (+), in an LS-601 fuse clip"), (323, 185.42, "SBM-20 cathode (-), the metal shell"), (165, 126, "42 red lights on 7 pins, charlieplexed: drive one line high, pull the others low or leave them floating"), (90, 118, "Links and test pads are on the underside."), (90, 123, "Bridge JP3 while plugging in to load over USB"),
         (18, 226, "D3 to D8 are BAV21WS. Drive is AC coupled: a stuck pin gives one pulse, then Q1 stays off"), (175, 226, "Sense 1.196 V at 400 V. R15 to R18 discharge the output if the sense chain opens")]
def main():
    os.makedirs(D, exist_ok=True); open(D + "/revb.kicad_sym", "w").write('(kicad_symbol_lib (version 20241209) (generator "revb")\n' + "\n".join(CUSTOM) + "\n)\n")
    used, body, npwr = {}, [], 0; k2 = lambda x, y: (round(x, 2), round(y, 2))
    def on(p, a, b): return min(a[0], b[0]) - .01 <= p[0] <= max(a[0], b[0]) + .01 and min(a[1], b[1]) - .01 <= p[1] <= max(a[1], b[1]) + .01
    def label(net, x, y, a, k): body.append(f'(label {q(net)} (at {x:g} {y:g} {a}) (effects (font (size 1.27 1.27)) (justify {"right" if a in (180, 270) else "left"} bottom)) (uuid "{U("l", k)}"))')
    def text(t, x, y, z, k, bold=""): body.append(f'(text {q(t)} (exclude_from_sim no) (at {x} {y} 0) (effects (font (size {z} {z}){bold}) (justify left)) (uuid "{U("t", k)}"))')
    def place(lid, ref, val, fp, x, y, rot=0, extra=(), power=False):
        used.setdefault(lid, resolve(lid)); s = used[lid]; X0, X1, Y0, Y1 = rng(s); c0, s0 = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[rot]; out = []
        for n, px, py, a, ty in pins(s): out.append((n, *k2(x + px * c0 - py * s0, y - (px * s0 + py * c0)), (a + rot) % 360, ty))
        small = len(out) <= 2; flat = small and abs(out[0][2] - out[-1][2]) < .1 and len(out) == 2
        if ref == "U1": rp, vp, j = (x + 3.81, y - 20.32), (x + 3.81, y + 20.32), "left"
        elif ref == "J3": rp, vp, j = (x - 13.97, y - 1.27), (x - 13.97, y + 1.27), "right"
        elif flat: rp, vp, j = (x, y - 5.08), (x, y - 2.79), ""
        elif ref in ("Q2",): rp, vp, j = (x + 6.35, y - 5.08), (x + 6.35, y - 2.54), "left"
        elif ref in ("U2",): rp, vp, j = (x, y - 6.35), (x, y - 3.81), ""
        elif ref in ("J1", "J2", "J6"): rp, vp, j = (x - 2.54, y - 7.62), (x + 3.81, y - 7.62), "left"
        elif ref in ("J4", "J5"): rp, vp, j = (x - 5.08, y - 3.81), (x + 1.27, y - 3.81), "right"
        else: rp, vp, j = (x + 3.81 + (1.27 if ref[0] == "Q" else 0), y - 1.27), (x + 3.81 + (1.27 if ref[0] == "Q" else 0), y + 1.27), "left"
        ta = 90 if rot in (90, 270) else 0
        ps = [("Reference", ref, rp, power), ("Value", val, vp, power or val == "BAV21WS" or ref == "TP1"), ("Footprint", fp, (x, y), True), ("Datasheet", "", (x, y), True)] + [(k, v, (x, y), True) for k, v in extra]
        body.append(f'(symbol (lib_id {q(lid)}) (at {x:g} {y:g} {rot}) (unit 1) (exclude_from_sim no) (in_bom {"no" if power or C.bare(ref) else "yes"}) (on_board yes) (dnp no) (uuid "{U("s", ref)}")' +
            "".join(f' (property {q(k)} {q(v)} (at {a:g} {b:g} {ta}) {"(hide yes) " if h else ""}(effects (font (size 1.27 1.27)){f" (justify {j})" if j else ""}))' for k, v, (a, b), h in ps) +
            "".join(f' (pin {q(p[0])} (uuid "{U("p", ref, p[0], i)}"))' for i, p in enumerate(out)) + f' (instances (project "revb" (path "/{ROOT}" (reference {q(ref)}) (unit 1)))))')
        return out
    segs = [(k2(*a), k2(*b)) for w in WIRES for a, b in zip(w, w[1:])]; group = list(range(len(segs))); touch = lambda s, t: any(on(p, *t) for p in s) or any(on(p, *s) for p in t)
    for i in range(len(segs)):
        for j in range(i):
            if touch(segs[i], segs[j]): g0, g1 = group[i], group[j]; group = [g1 if g == g0 else g for g in group]
    named = {}; assert set(AT) == {p["ref"] for p in C.PARTS}, set(AT) ^ {p["ref"] for p in C.PARTS}; ends = [e for s in segs for e in s]; joints = []
    for p in C.PARTS:
        x, y, rot = AT[p["ref"]]; seen = {}; PN = place(p["sym"], p["ref"], p["val"], p["fp"], x, y, rot, [("LCSC", p["lcsc"])] if p["lcsc"] else [])
        assert {n for n, *_ in PN} >= set(p["conn"]), p["ref"]
        for n, X, Y, a, ty in PN:
            net = p["conn"].get(n)
            if (X, Y) in seen: assert seen[X, Y] == net, (p["ref"], n); continue
            seen[X, Y] = net; hit = [group[i] for i, s in enumerate(segs) if on((X, Y), *s)]
            if hit: named.setdefault(hit[0], (net, p["ref"])); assert named[hit[0]][0] == net, (p["ref"], n, net, named[hit[0]]); joints.append((X, Y)); continue
            if net is None: ty == "no_connect" or body.append(f'(no_connect (at {X:g} {Y:g}) (uuid "{U("nc", p["ref"], n)}"))')
            elif net == "GND" and a in (90, 270): npwr += 1; place("power:GND", f"#PWR{npwr:03d}", "GND", "", X, Y, power=True)
            else: label(net, X, Y, {0: 180, 180: 0, 90: 270, 270: 90}[a], (p["ref"], n))
    for i, (a, b) in enumerate(segs): body.append(f'(wire (pts (xy {a[0]:g} {a[1]:g}) (xy {b[0]:g} {b[1]:g})) (stroke (width {0.25 if named.get(group[i], ("",))[0].startswith("HV") else 0}) (type default)) (uuid "{U("w", i)}"))')
    for e in sorted(set(ends + joints)):
        k = ends.count(e) + joints.count(e) + sum(2 for a, b in segs if on(e, a, b) and e not in (a, b))
        if k > 2: body.append(f'(junction (at {e[0]:g} {e[1]:g}) (diameter 0) (color 0 0 0 0) (uuid "{U("j", e)}"))')
    WHERE = {"HV_VIN": (34.29, 160.02), "HV_SW": (59.69, 160.02), "HV_DC": (29.21, 185.42), "HV_B": (42.545, 185.42), "HV_P2": (91.44, 160.02), "HV_P3": (121.92, 160.02), "HV_S1": (72.39, 180.34), "HV_S2": (106.68, 180.34), "LDO_IN": (241.3, 45.72), "3V3": (281.94, 45.72)}
    for g, (net, ref) in named.items():
        i = [i for i, h in enumerate(group) if h == g]; vert = all(segs[j][0][0] == segs[j][1][0] for j in i); far = max((segs[j][1] for j in i), key=lambda e: e[0])
        pos = [WHERE[net]] if net in WHERE else [(177.8, 160.02), (152.4, 180.34)] if net == "HV" else [far] if net == "HV_SENSE" else [(segs[i[0]][0][0], segs[i[0]][0][1] + 1.27)] if vert else [segs[i[0]][0]]
        for m, xy in enumerate(pos):
            if any(on(xy, *segs[j]) for j in i): label(net, *xy, 180 if (net == "HV" and m == 0) or (vert and net[-1].isdigit()) or net == "VBUS_SNS" else 0, ("w", net, m))
    for i, n in enumerate(["LDO_IN", "GND", "HV_VIN"]): x, y = 266.7 + 10.16 * i, 254; place("power:PWR_FLAG", f"#FLG{i + 1:02d}", "PWR_FLAG", "", x, y, power=True); label(n, x, y, 270, ("flag", n))
    text("Power flags for the rule check", 262, 246, 1.5, "fl")
    for t, x0, y0, x1, y1 in AREAS: body.append(f'(rectangle (start {x0} {y0}) (end {x1} {y1}) (stroke (width 0.2) (type dash)) (fill (type none)) (uuid "{U("r", t)}"))'); text(t, x0 + 2, y0 + 4, 1.9, t, " (bold yes)")
    for x, y, t in NOTES: text(t, x, y, 1.5, t)
    paper = '(paper "A3")'
    L = "".join(dump(used[k], 2) for k in used)
    open(D + "/revb.kicad_sch", "w").write(f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "{ROOT}") {paper}\n(title_block (title "gLowCost Geiger") (date "2026-12-23") (rev "0v1") (comment 1 "Generated by pcb/revb/make_sch.py from circuit.py"))\n(lib_symbols {L})\n' + "\n".join(body) + f'\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no))\n')
    hv = sorted({n for p in C.PARTS for n in p["conn"].values() if n.startswith("HV") and n not in ("HV_DRV", "HV_DC", "HV_B", "HV_VIN", "HV_SENSE")}); cls = lambda n, w, cl, vd=.6, vh=.3, pr=0: dict(name=n, clearance=cl, track_width=w, via_diameter=vd, via_drill=vh, microvia_diameter=.3, microvia_drill=.1, diff_pair_gap=.2, diff_pair_width=.2, diff_pair_via_gap=.25, bus_width=12, wire_width=6, line_style=0, pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)", priority=pr)
    pro = dict(meta=dict(filename="revb.kicad_pro", version=3), board=dict(design_settings=dict(rules=dict(min_clearance=.127, min_track_width=.127, min_via_diameter=.45, min_through_hole_diameter=.3, min_via_annular_width=.1, min_copper_edge_clearance=.3, min_hole_to_hole=.25, min_hole_clearance=.2, min_resolved_spokes=1))),
               net_settings=dict(meta=dict(version=4), classes=[cls("Default", .15, .13, .5, .3, 2147483647), cls("Power", .4, .15, .6, .3, 1), cls("HV", .25, .8, .6, .3, 0), cls("HV1", .25, .4, .6, .3, 0)], netclass_patterns=[dict(netclass="HV1" if n in ("HV_SW", "HV_S1", "HV_M3", "HV_B4_3") else "HV", pattern="/" + n) for n in hv] + [dict(netclass="Power", pattern="/" + n) for n in ("3V3", "HV_VIN", "VBUS", "LDO_IN", "3V3_MUON")]),
               schematic=dict(legacy_lib_dir="", legacy_lib_list=[]), libraries=dict(pinned_footprint_libs=[], pinned_symbol_libs=[]), text_variables={})
    json.dump(pro, open(D + "/revb.kicad_pro", "w"), indent=2)
    SL = sorted({p["sym"].split(":")[0] for p in C.PARTS} | {"power"}); FL = sorted({p["fp"].split(":")[0] for p in C.PARTS})
    for kind, names, env, ext in (("sym", SL, "KICAD10_SYMBOL_DIR", ".kicad_sym"), ("fp", FL, "KICAD10_FOOTPRINT_DIR", ".pretty")):
        open(D + f"/{kind}-lib-table", "w").write(f"({kind}_lib_table (version 7)\n" + "\n".join(f'(lib (name "{n}") (type "KiCad") (uri "${{{"KIPRJMOD" if n == "revb" else env}}}/{n}{ext}") (options "") (descr ""))' for n in names) + "\n)\n")
if __name__ == "__main__": main()
