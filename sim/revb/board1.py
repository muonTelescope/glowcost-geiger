"""Fit of the supply model to the first real board, which reaches 343 V at 20 kHz and 370 V at 30 kHz (31 Dec 2026). python3 board1.py
Each point is a steady state seen on the board; the two resistor chains then take V/20 M. A cause fits when every column matches the first row."""
import re
from multiprocessing import Pool
from hv import *
from stress import pulse
K = dict(rb=1000, reset="BAV21", rbe=5100, dcr=18, cc=100e-9)
P1 = [(300, 20, 15.3), (300, 30, 13.0), (300, 50, 10.5), (340, 20, 19.5), (340, 30, 16.3), (340, 40, 14.4), (370, 30, 19.9)]
TR = lambda t: [(r"Tr=934.3p", f"Tr={t}")]; DT = lambda t: [(r"Tt=50n", f"Tt={t}")]; RP = lambda r: [(r"(?m)^(L1 .*)$", rf"\1\nRcore vp lx {r}")]
C = {"as designed": ({}, []), "70 ohm in series": (dict(dcr=70), []), "weak transistor, gain 100": (dict(bf=100), []), "node +90 pF": (dict(cl=115e-12), []),
     "slow turn-off 0.3 us": ({}, TR("300n")), "slow turn-off 1 us": ({}, TR("1u")), "slow turn-off 3 us": ({}, TR("3u")), "diodes 200 ns": ({}, DT("200n")), "diodes 500 ns": ({}, DT("500n")), "diodes 1 us": ({}, DT("1u")),
     "inductor loss 20k": ({}, RP(2e4)), "inductor loss 10k": ({}, RP(1e4)), "inductor loss 6k": ({}, RP(6e3)), "inductance 2.2 mH": (dict(L=2.2e-3), [])}
def one(j, kw={}, vdd=3.25):
    c, (hv, f, t) = j; n = 9; net = power(3, hv=hv, **{**K, **C[c][0], **kw})
    for a, b in C[c][1]: net, k = re.subn(a, b, net); assert k
    return run(net + f"Vs vp 0 {vdd}\nVo hv 0 {hv}\n" + pulse(t * 1e-6, f * 1e3), f"400n {n}m 0 200n", [f"iout avg i(vo) from=6m to={n}m"], timeout=40)[0].get("iout", float("nan")) * 1e6
if __name__ == "__main__":
    print(" " * 26 + " ".join(f"{h}V{f}k{t:g}".rjust(10) for h, f, t in P1)); print(f"{'real board, uA':26s}" + " ".join(f"{h/20:10.1f}" for h, f, t in P1))
    with Pool(8) as P: r = P.map(one, [(c, p) for c in C for p in P1], chunksize=1)
    for i, c in enumerate(C): print(f"{c:26s}" + " ".join(f"{x:10.1f}" for x in r[i * len(P1):(i + 1) * len(P1)]))
