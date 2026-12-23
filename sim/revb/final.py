"""The circuit as drawn in pcb/revb: resettable fuse (1.6 to 15 ohm) in series, 1k base resistor, BAV21 reset diode, 5.1k pull-down, 47 nF or 100 nF drive. python3 final.py > final.json"""
import json, random, sys
from multiprocessing import Pool
from stress import *
K = dict(rb=1000, reset="BAV21", rbe=5100)
def mcf(i, ton, cc):
    g = random.Random(i); u = g.uniform
    p = dict(L=1e-3 * u(.8, 1.2), dcr=5.85 * u(.8, 1.2) + u(1.6, 15), cl=u(10e-12, 50e-12), c=10e-9 * u(.9, 1.1), cc=cc * u(.9, 1.1), bf=u(600, 2650), vdd=u(3.0, 3.465), temp=u(-10, 60))
    return {**p, **fixed(ton=ton, **K, **p)}
def stuckf(cc): return run(power(3, cc=cc, dcr=5.85 + 1.6, **K) + "Vs vp 0 3.3\nVo hv 0 400\nVd drv 0 pwl(0 0 1u 0 1.05u 3.3)\n", "200n 10m 0 200n", ["vsw max v(sw)", "ipk max i(l1)", "iend find i(l1) at=9.9m"])[0]
def runf(cc): return run(power(3, hv=440, vbr=494, cc=cc, dcr=5.85 + 1.6, **K) + LOAD + "Dz 0 hv DTVS\nVs vp 0 3.465\n" + pulse(20e-6, 2e4), "200n 30m 0 200n", ["hvmax max v(hv)", "vsw max v(sw)"])[0]
def go(j): return j[0], globals()[j[1]](*j[2])
if __name__ == "__main__":
    J = [(f"{int(c*1e9)}n {t}us {i}", "mcf", (i, t * 1e-6, c)) for c in (47e-9, 100e-9) for t in (16, 20) for i in range(40)]
    J += [(f"{n} {int(c*1e9)}n", f, (c,)) for c in (47e-9, 100e-9) for n, f in (("stuck", "stuckf"), ("runaway", "runf"))]
    with Pool(8) as P: json.dump(dict(P.imap_unordered(go, J)), sys.stdout)
