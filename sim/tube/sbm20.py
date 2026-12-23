"""SBM-20 tube: one set of dimensions, written out as Geant4 GDML and as SolidCraft steps.

  python3 sbm20.py gdml OUT.gdml [petg_mm] [gas_mm] [gas_density]   tube, optionally inside a PETG sleeve
  python3 sbm20.py cad OUT.json                                     SolidCraft batch, tube along X, + end at +X
  python3 sbm20.py mass                                             mass check against the leaflet (10 g max)

Every part is a stack of (z, r_inner, r_outer) planes about the tube axis, mm. Where each number comes from is in README.md.
"""
import json, math, sys

LEN, CAP_L, CAP_R = 108.0, 8.5, 3.25          # leaflet: 108 +/-3.5, cap 8.5 max, cap dia 6.5 -0.2
R, WALL, RIB_R = 5.0, 0.05, 5.5               # leaflet dia 10 and 11; datasheet wall 0.05 mm
RIBS, RIB_W = [-19.5, -9.75, 0, 9.75, 19.5], 2.6   # scaled from the leaflet drawing
SHELL, GAS = 78.0, 70.0                       # shell: scaled from photos (+/-4). gas: Rad Lab
ROD_R, ROD_FREE = 0.75, 4.0                   # anode rod, held at the + end only, 4 mm short of the - end
COLLAR_R, SEAL = 5.2, 0.5
RHO = dict(steel=8.0, gas=0.224e-3, bakelite=1.3, brass=8.5, glass=2.3, air=1.2e-3, petg=1.27)
RGB = dict(steel="#b08d57", bakelite="#7a2e1d", brass="#d4b24c", glass="#bfe3ea", gas="#f28c6a")


def parts(gas=GAS):
    g, s, e = gas / 2, SHELL / 2, LEN / 2 - CAP_L
    out = [(-s, 0)]
    for c in RIBS:
        w = RIB_W / 2
        out += [(c - w, 0), (c - w * .6, .35), (c, .5), (c + w * .6, .35), (c + w, 0)]
    out += [(s, 0)]
    shell = [(z, R - WALL + d, R + d) for z, d in out]
    ri = R - WALL
    rod0 = -g + ROD_FREE
    gasv = [(-g, 0, ri), (rod0, 0, ri), (rod0, ROD_R, ri)] + [(z, ROD_R, ri + d) for z, d in out[1:-1]] + [(g, ROD_R, ri)]
    cap = lambda t: [(e, 0, CAP_R), (e + CAP_L - 1.5, 0, CAP_R), (e + CAP_L - .5, 0, 2.3), (e + CAP_L, 0, 1.0)] if t > 0 else \
        [(-e - CAP_L, 0, 1.0), (-e - CAP_L + .5, 0, 2.3), (-e - CAP_L + 1.5, 0, CAP_R), (-e, 0, CAP_R)]
    capp = [(e, ROD_R, CAP_R), (e + 1.5, ROD_R, CAP_R), (e + 1.5, 0, CAP_R)] + cap(1)[1:]
    return [
        ("Shell", "steel", shell),
        ("Gas", "gas", gasv),
        ("Anode", "steel", [(rod0, 0, ROD_R), (e + 1.5, 0, ROD_R)]),
        ("SealPlus", "steel", [(g, 2.0, ri), (g + SEAL, 2.0, ri)]),
        ("GlassPlus", "glass", [(g, ROD_R, 2.0), (g + 2.0, ROD_R, 2.0)]),
        ("SealMinus", "steel", [(-g - SEAL, 2.0, ri), (-g, 2.0, ri)]),
        ("GlassMinus", "glass", [(-s - 3.0, 0, 2.0), (-g, 0, 2.0)]),
        ("CollarPlus", "bakelite", [(g, R, COLLAR_R), (s, R, COLLAR_R), (s, 2.2, COLLAR_R), (s + 3.5, 2.2, COLLAR_R), (s + 3.5, ROD_R, COLLAR_R), (e - .5, ROD_R, COLLAR_R), (e, ROD_R, COLLAR_R - .5)]),
        ("CollarMinus", "bakelite", [(-e, 0, COLLAR_R - .5), (-e + .5, 0, COLLAR_R), (-s - 3.5, 0, COLLAR_R), (-s - 3.5, 2.2, COLLAR_R), (-s, 2.2, COLLAR_R), (-s, R, COLLAR_R), (-g, R, COLLAR_R)]),
        ("CapPlus", "brass", capp),
        ("CapMinus", "brass", cap(-1)),
    ]


def volume(p):
    f = lambda a, b, c, d: math.pi * (d - c) / 3 * (a * a + a * b + b * b)
    return sum(f(a[2], b[2], a[0], b[0]) - f(a[1], b[1], a[0], b[0]) for a, b in zip(p, p[1:]))


def gdml(path, petg=0.0, gas=GAS, rho=None):
    ps = parts(gas)
    if petg: ps.append(("Sleeve", "petg", [(-57, 6.0, 6.0 + petg), (57, 6.0, 6.0 + petg)]))
    mats = {  # mass fractions, element names from the Geant4 NIST table
        "steel": dict(G4_Fe=.70, G4_Cr=.20, G4_Ni=.10), "gas": dict(G4_Ne=.993, G4_Ar=.005, G4_Br=.002),
        "bakelite": dict(G4_C=.792, G4_O=.151, G4_H=.057), "brass": dict(G4_Cu=.63, G4_Zn=.37),
        "glass": dict(G4_Si=.377, G4_O=.539, G4_B=.040, G4_Na=.028, G4_Al=.016), "petg": dict(G4_C=.625, G4_O=.333, G4_H=.042)}
    Z = dict(Fe=(26, 55.845), Cr=(24, 51.996), Ni=(28, 58.693), Ne=(10, 20.18), Ar=(18, 39.948), Br=(35, 79.904), C=(6, 12.011), O=(8, 15.999), H=(1, 1.008),
             Cu=(29, 63.546), Zn=(30, 65.38), Si=(14, 28.085), B=(5, 10.81), Na=(11, 22.99), Al=(13, 26.982), N=(7, 14.007))
    x = ['<?xml version="1.0"?>', '<gdml xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">', "<define/>", "<materials>"]
    x += [f'<element name="{e}" formula="{e}" Z="{z}"><atom value="{a}"/></element>' for e, (z, a) in Z.items()]
    mats["air"] = dict(G4_N=.767, G4_O=.233)
    for m, c in mats.items():
        d = rho if (m == "gas" and rho) else RHO[m]
        assert abs(sum(c.values()) - 1) < 1e-6, m
        x.append(f'<material name="{m}"' + (' state="gas"' if m in ("gas", "air") else "") + f'><D unit="g/cm3" value="{d}"/>' + "".join(f'<fraction n="{v}" ref="{k[3:]}"/>' for k, v in c.items()) + "</material>")
    x += ["</materials>", "<solids>", '<box name="WorldS" x="400" y="400" z="400" lunit="mm"/>']
    for n, m, p in ps:
        x.append(f'<polycone name="{n}S" startphi="0" deltaphi="360" aunit="deg" lunit="mm">' + "".join(f'<zplane rmin="{a:.4f}" rmax="{b:.4f}" z="{z:.4f}"/>' for z, a, b in p) + "</polycone>")
    x += ["</solids>", "<structure>"]
    x += [f'<volume name="{n}"><materialref ref="{m}"/><solidref ref="{n}S"/></volume>' for n, m, p in ps]
    x += ['<volume name="World"><materialref ref="air"/><solidref ref="WorldS"/>'] + [f'<physvol name="{n}P"><volumeref ref="{n}"/></physvol>' for n, m, p in ps] + ["</volume>", "</structure>"]
    x += ['<setup name="Default" version="1.0"><world ref="World"/></setup>', "</gdml>"]
    open(path, "w").write("\n".join(x))


def cad(path):
    steps, ps = [], parts()
    for n, m, p in ps:
        pts = [[z, ro] for z, ri, ro in p] + [[z, ri] for z, ri, ro in reversed(p)]
        q = []
        for a in pts:
            if not q or max(abs(a[0] - q[-1][0]), abs(a[1] - q[-1][1])) > 1e-9: q.append(a)
        if max(abs(q[0][0] - q[-1][0]), abs(q[0][1] - q[-1][1])) < 1e-9: q.pop()
        steps += [{"command": "sketch.create", "params": {"plane": "XY", "name": n + "Profile"}},
                  {"command": "sketch.line", "params": {"points": q, "closed": True}},
                  {"command": "sketch.finish", "params": {}},
                  {"command": "solid.revolve", "params": {"axis": "X", "angle": 360, "operation": "new", "name": n, "body_name": n}}]
        steps.append({"command": "appearance.assign", "params": {"bodies": [n], "color": RGB[m]}})
    json.dump({"commands": steps}, open(path, "w"))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "gdml": gdml(a[1], *map(float, a[2:]))
    if a[0] == "cad": cad(a[1])
    tot = 0
    for n, m, p in parts():
        g = volume(p) * RHO[m] / 1000; tot += g
        if a[0] != "gdml": print(f"{n:12s} {m:9s} {volume(p):8.2f} mm3 {g:6.3f} g")
    if a[0] != "gdml": print(f"total {tot:.2f} g")
