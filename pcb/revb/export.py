"""revb.kicad_pcb -> production/: gerbers zip, bom.csv and cpl.csv for JLCPCB. Run with KiCad's Python: ./export.sh
Every part's rotation and position is found by laying JLCPCB's own footprint (jlc_pads.json, read from EasyEDA once per part) over ours."""
import csv, glob, json, math, os, shutil, subprocess, sys, zipfile
import pcbnew as K
import circuit as C
H = os.path.dirname(os.path.abspath(__file__)); OUT = H + "/production"; G = OUT + "/gerber"; CLI = os.environ.get("KICAD_CLI", "kicad-cli"); PCB = H + "/revb.kicad_pcb"
P = {p["ref"]: p for p in C.PARTS}; J = json.load(open(H + "/jlc_pads.json")); mm = lambda v: v / 1e6; X0, Y0, W, HH = 50, 50, 119.0, 31.4
xy = lambda p: (mm(p.x) - X0, mm(p.y) - Y0); cen = lambda L: ((min(q[1] for q in L) + max(q[1] for q in L)) / 2, (min(q[2] for q in L) + max(q[2] for q in L)) / 2)
def place(f, p):
    if p["lcsc"] not in J: return *xy(f.GetPosition()), f.GetOrientationDegrees(), None      # not compared yet: check it in JLCPCB's preview
    j = J[p["lcsc"]]; e = [(q[0], q[1], q[2]) for q in j["pads"]]; mine = [(q.GetNumber(), *xy(q.GetPosition())) for q in f.Pads() if q.GetNumber()]; pins = j["pins"]; fp = p["fp"].split(":")[1]
    if p["sym"].startswith("Diode") or p["sym"] == "Device:LED" or fp.startswith("D_"):      # match diodes by what the pin does, not its number
        fn = {n: ("1" if v.upper() in ("K", "C", "CATHODE", "-") else "2" if v.upper() in ("A", "ANODE", "+") else None) for n, v in pins.items()}
        if None not in fn.values() and len(fn) == 2: e = [(fn[n], x, y) for n, x, y in e]
        else: return *xy(f.GetPosition()), f.GetOrientationDegrees(), None
    if p["lcsc"] == "C7430453": e = [({"1": "4", "2": "3", "3": "2", "4": "1"}.get(n, n), x, y) for n, x, y in e]      # its drawing counts the pins from the other end; matched to the JST part by shape
    if fp.startswith("JST"): e = [(n if n in ("1", "2", "3", "4") else "MP", x, y) for n, x, y in e]
    names = {m[0] for m in mine} & {q[0] for q in e}
    if len(names) < 2 or fp.startswith("USB"): names = None; mine = [("", x, y) for _, x, y in mine]; e = [("", x, y) for _, x, y in e]
    else: mine = [m for m in mine if m[0] in names]; e = [q for q in e if q[0] in names]
    (ax, ay), (bx, by), best = cen(mine), cen(e), []
    for r in (0, 90, 180, 270):
        c, s = round(math.cos(math.radians(r))), round(math.sin(math.radians(r))); R = lambda x, y: (x * c + y * s, -x * s + y * c); E = [(n, *R(x - bx, y - by)) for n, x, y in e]
        best.append((round(sum(min(math.hypot(x - ax - ex, y - ay - ey) for m, ex, ey in E if m == n) for n, x, y in mine) / len(mine), 3), abs((r - f.GetOrientationDegrees() + 180) % 360 - 180), r, ax - R(bx, by)[0], ay - R(bx, by)[1]))
    err, _, r, x, y = min(best); return x, y, r, err
def main():
    b = K.LoadBoard(PCB); shutil.rmtree(OUT, ignore_errors=True); os.makedirs(G)
    subprocess.run([CLI, "pcb", "export", "gerbers", "--no-x2", "--subtract-soldermask", "-l", "F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.SilkS,B.SilkS,Edge.Cuts", "-o", G, PCB], check=True, capture_output=True)
    subprocess.run([CLI, "pcb", "export", "drill", "--excellon-separate-th", "--excellon-oval-format", "alternate", "-o", G + "/", PCB], check=True, capture_output=True)
    with zipfile.ZipFile(OUT + "/geiger-0v1-gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z: [z.write(f, os.path.basename(f)) for f in sorted(glob.glob(G + "/*")) if not f.endswith(".gbrjob")]
    lines, cpl, bad = {}, [], []
    for f in b.GetFootprints():
        p = P.get(f.GetReference())
        if not p or not p["lcsc"]: continue
        lines.setdefault(p["lcsc"], (p["val"], f.GetFPID().GetUniStringLibItemName(), []))[2].append(p["ref"]); x, y, r, err = place(f, p); cpl.append([p["ref"], f"{x + X0:.3f}mm", f"{-(y + Y0):.3f}mm", "Top", int(round(r)) % 360])
        if err is None or err > .3: bad.append((p["ref"], p["lcsc"], err))
    key = lambda s: (s.rstrip("0123456789"), int("0" + s.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ")))
    with open(OUT + "/bom.csv", "w") as o: w = csv.writer(o); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"]); [w.writerow([v, ",".join(sorted(R, key=key)), fp, lc]) for lc, (v, fp, R) in lines.items()]
    with open(OUT + "/cpl.csv", "w") as o: w = csv.writer(o); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]); w.writerows(sorted(cpl, key=lambda c: key(c[0])))
    print(len(lines), "BOM lines,", len(cpl), "placed parts; pads off by more than 0.3 mm or unchecked:", bad)
if __name__ == "__main__": main()
