"""F1 (8 ohm) and L1 (14 ohm) measured normal on the first board, so the missing 48 ohm may be a transistor that does not switch fully on.
Modelled as an extra drop R x (Ic - k x Ib) while that is positive; k = 0 is a plain resistor. Does it fit, does a smaller R8 help, and is that still safe? python3 board1_q.py"""
import re
from multiprocessing import Pool
from hv import *
from stress import pulse, LOAD
K = dict(reset="BAV21", rbe=5100, dcr=22, cc=100e-9)
F = [(300, 20, 15.3), (300, 50, 10.5), (340, 20, 19.5), (370, 30, 19.9)]; G = [(400, 20, 20), (400, 30, 20)]; RB = (1000, 500, 330)
Q = [(48, 0), (70, 3), (100, 5), (130, 5), (150, 8), (250, 8), (200, 11), (400, 11)]
def net(q, hv, rb, **k):
    n = power(3, hv=hv, rb=rb, **{**K, **k})
    if q: n, c = re.subn(r"(?m)^Q1 sw b 0 QHV$", f"Vqb b bq 0\nVqc sw cq 0\nBq cq cc v = {q[0]}*uramp(i(Vqc)-{q[1]}*max(i(Vqb),0))\nQ1 cc bq 0 QHV", n); assert c == 1
    return n
def one(q, hv, f, t, rb): return run(net(q, hv, rb) + f"Vs vp 0 3.25\nVo hv 0 {hv}\n" + pulse(t * 1e-6, f * 1e3), "400n 9m 0 200n", ["iout avg i(vo) from=6m to=9m"], timeout=30)[0].get("iout", float("nan")) * 1e6
def safe(rb, f, vbr):    # an ideal transistor and the highest rail: the worst case for the limiter
    r = run(net(None, 440, rb, vbr=vbr, dcr=8) + LOAD + "Vz hz 0 0\nDz hz hv DTVS\nVs vp 0 3.465\n" + pulse(20e-6, f * 1e3), "400n 14m 0 200n", ["hvmax max v(hv)", "vsw max v(sw)", "ipk max i(l1)", "itvs avg i(vz) from=11m to=14m"], timeout=40)[0]
    return f"R8 {rb} at {f} kHz, limiter {vbr} V: " + ", ".join(f"{k} {v:.4g}" if isinstance(v, float) else f"{k}: {v[-150:]}" for k, v in r.items())
def go(j): return globals()[j[0]](*j[1])
if __name__ == "__main__":
    A = [(p, 1000) for p in F] + [(p, rb) for rb in RB for p in G]; V = [None] + Q; S = [(rb, f, 494) for rb in RB for f in (20, 30)]
    print(" " * 14 + " ".join(f"{p[0]}V{p[1]}k{p[2]:g}/{rb}".rjust(15) for p, rb in A)); print("real board, uA" + " ".join(f"{p[0]/20:15.1f}" for p in F))
    with Pool(8) as P: r = P.map(go, [("one", (q, *p, rb)) for q in V for p, rb in A] + [("safe", s) for s in S], chunksize=1)
    for i, q in enumerate(V): print(f"{'ideal' if not q else f'{q[0]} ohm k={q[1]}':14s}" + " ".join(f"{x:15.1f}" for x in r[i * len(A):(i + 1) * len(A)]))
    print(*r[-len(S):], sep="\n")
