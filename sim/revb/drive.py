"""47 nF drive capacitor: the same 40 random boards at two on-times, plus wrong-PWM and stuck-pin faults. python3 drive.py > drive.json"""
import json, sys, random
from multiprocessing import Pool
from stress import *
def mc47(i, ton):
    g = random.Random(i); u = g.uniform
    p = dict(L=1e-3 * u(.8, 1.2), dcr=5.85 * u(.8, 1.2), cl=u(10e-12, 50e-12), c=10e-9 * u(.9, 1.1), cc=47e-9 * u(.9, 1.1), bf=u(600, 2650), vdd=u(3.135, 3.465), temp=u(-10, 60))
    return {**p, **fixed(ton=ton, **p)}
def go(j): n, f, a, k = j; return n, globals()[f](*a, **k)
if __name__ == "__main__":
    J = [("stuck high", "stuck", (), dict(cc=47e-9))] + [(f"half duty {f}Hz at 494V", "fixed", (), dict(hv=494, cc=47e-9, ton=.5 / f, f=f)) for f in (20000, 5000)]
    J += [(f"{t}us mc{i}", "mc47", (i, t * 1e-6), {}) for t in (20, 24) for i in range(40)]
    with Pool(8) as P: json.dump(dict(P.imap_unordered(go, J)), sys.stdout)
