"""Fewer part types: 1k base resistor (shared with the LED), BAV21 as the base reset diode, 5.1k base pull-down. Same 40 random boards. python3 cheap.py > cheap.json"""
import json, random, sys
from multiprocessing import Pool
from stress import *
def mcx(i, ton, rb):
    g = random.Random(i); u = g.uniform
    p = dict(L=1e-3 * u(.8, 1.2), dcr=5.85 * u(.8, 1.2) + 3.5, cl=u(10e-12, 50e-12), c=10e-9 * u(.9, 1.1), cc=47e-9 * u(.9, 1.1), bf=u(600, 2650), vdd=u(3.135, 3.465), temp=u(-10, 60))
    return {**p, **fixed(ton=ton, rb=rb, reset="BAV21", rbe=5100, **p)}
def go(j): return j[0], mcx(*j[1:])
if __name__ == "__main__":
    with Pool(8) as P: json.dump(dict(P.imap_unordered(go, [(f"{t}us mc{i}", i, t * 1e-6, 1000) for t in (16, 20) for i in range(40)])), sys.stdout)
