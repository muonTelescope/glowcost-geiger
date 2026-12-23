"""The narrow board's supply: CBC3225T102KR 1 mH in a 1210 case (13 ohm, 100 mA) and 0805 capacitors, otherwise as final.py. python3 flat.py > flat.json"""
import json, random, sys
from multiprocessing import Pool
from stress import *
from final import K
DCR = 13.
def mc(i, ton):
    g = random.Random(i); u = g.uniform
    p = dict(L=1e-3 * u(.8, 1.1), dcr=DCR * u(.8, 1.25) + u(1.6, 15), cl=u(5e-12, 30e-12), c=10e-9 * u(.7, 1.1), cc=100e-9 * u(.9, 1.1), bf=u(600, 2650), vdd=u(3.0, 3.465), temp=u(-10, 60)); return {**p, **fixed(ton=ton, **K, **p)}
def stuck(): return run(power(3, cc=100e-9, dcr=DCR + 1.6, **K) + "Vs vp 0 3.3\nVo hv 0 400\nVd drv 0 pwl(0 0 1u 0 1.05u 3.3)\n", "200n 10m 0 200n", ["vsw max v(sw)", "ipk max i(l1)", "iend find i(l1) at=9.9m"])[0]
def runaway(): return run(power(3, hv=440, vbr=494, cc=100e-9, dcr=DCR + 1.6, **K) + LOAD + "Dz 0 hv DTVS\nVs vp 0 3.465\n" + pulse(20e-6, 2e4), "200n 30m 0 200n", ["hvmax max v(hv)", "vsw max v(sw)"])[0]
def go(j): return j[0], globals()[j[1]](*j[2])
if __name__ == "__main__":
    J = [(f"{t}us {i}", "mc", (i, t * 1e-6)) for t in (16, 20, 24) for i in range(40)] + [("stuck", "stuck", ()), ("runaway", "runaway", ())]
    with Pool(8) as P: json.dump(dict(P.imap_unordered(go, J)), sys.stdout)
