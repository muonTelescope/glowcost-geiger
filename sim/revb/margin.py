"""Follow-up: same 40 random boards at a higher on-time or frequency, runaway at those settings, shorted switch, tube short, startup. python3 margin.py > margin.json"""
import json, sys
from multiprocessing import Pool
import stress
from stress import *
SET = {"24us 20kHz": (24e-6, 2e4), "20us 25kHz": (20e-6, 2.5e4)}
def qshort(): return run("L1 vp lx 1m ic=0\nRl lx sw 5.85\nRq sw 0 1\nRf v0 vp 10\nCb vp 0 13u ic=3.3\nVs v0 0 3.3\n", "1u 20m 0 1u", ["irail find i(l1) at=19.9m"])[0]
def tubeshort(): return run(power(3, cc=22e-9) + LOAD + "Rt hv 0 5.1meg\nVs vp 0 3.3\n" + pulse(20e-6, 2e4), "200n 60m 0 200n", ["hvend find v(hv) at=59.9m", "vsw max v(sw)"])[0]
def cap(t, f): return run(power(3, hv=440, vbr=494, cc=22e-9) + LOAD + "Dz 0 hv DTVS\nVs vp 0 3.3\n" + pulse(t, f), "200n 40m 0 200n", ["hvmax max v(hv)", "vsw max v(sw)", "iin avg i(l1) from=30m to=40m"])[0]
def go(j): n, f, a = j; return n, globals()[f](*a)
if __name__ == "__main__":
    J = [("startup", "startup", ()), ("tube short", "tubeshort", ()), ("switch short", "qshort", ())] + [(f"limiter {k}", "cap", v) for k, v in SET.items()]
    J += [(f"{k} mc{i}", "mc", (i, *v)) for k, v in SET.items() for i in range(40)]
    with Pool(8) as P: json.dump(dict(P.imap_unordered(go, J)), sys.stdout)
