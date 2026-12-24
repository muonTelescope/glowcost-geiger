"""Current and charge through a person (2 kohm) touching a high-voltage node, supply driven flat out. python3 touch.py"""
from multiprocessing import Pool
from stress import *
K = dict(rb=1000, reset="BAV21", rbe=5100, cc=100e-9, dcr=5.85 + 1.6, c=10e-9, vbr=447)
def go(j):
    node, ohm, vdd = j
    n = power(3, hv=400, **K) + LOAD + f"Dz 0 hv DTVS\nVs vp 0 {vdd}\nRt {node} t {ohm}\nVi t 0 0\nRk {node} 0 1g\n" + pulse(20e-6, 2e4)
    return j, run(n, "100n 24m 0 200n", ["iend avg i(vi) from=16m to=24m", "ipk max i(vi)", "q integ i(vi) from=0 to=1m", "vend avg v(%s) from=16m to=24m" % node])[0]
if __name__ == "__main__":
    J = [(n, 2000, 3.465) for n in ("hv", "p3", "s2", "p2", "s1", "sw")] + [("hv", 2000, 3.0), ("hv", 10000, 3.465), ("hv", 50000, 3.465), ("hv", 5.1e6 + 2000, 3.465)]
    with Pool(8) as P:
        for j, r in P.map(go, J): print(j, {k: (f"{x*1e3:.3f} mA" if k[0] == "i" else f"{x*1e6:.2f} uC" if k == "q" else round(x, 1)) if isinstance(x, float) else x for k, x in r.items()})
