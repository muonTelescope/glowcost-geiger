"""Which loss explains the first board? Fits one or two changed values to 10 of its steady states, before and after R15 was removed (measured/board1-*/curves.csv). python3 board1_fit.py
F1 and L1 are fixed at the measured 8 + 14 ohm. The score is the rms error in uA; the readings themselves are good to about 0.5 uA."""
import re
from multiprocessing import Pool
from hv import *
from stress import pulse
PTS = [(300, 20, 15.33, 1), (340, 20, 19.62, 1), (360, 30, 18.53, 1), (300, 40, 11.65, 1), (340, 40, 14.42, 1),        # as built: two chains
       (300, 20, 13.0, 2), (370, 20, 18.9, 2), (400, 30, 18.75, 2), (300, 40, 10.21, 2), (370, 40, 14.31, 2)]          # R15 removed: one chain
NEED = [p[0] / 20 / p[3] for p in PTS]
K = dict(rb=1000, reset="BAV21", rbe=5100, cc=100e-9)
def net(h, hv):
    n = power(3, hv=hv, dcr=22 + h.get("rs", 0), cl=25e-12 + h.get("cn", 0) * 1e-12, **K)
    for k, a, b in (("tt", "Tt=50n", "Tt={}n"), ("tf", "Tf=1.69n Itf=5", "Tf={}n Itf=50"), ("cjc", "Cjc=14.23p", "Cjc={}p"), ("bf", "Bf=2650.0", "Bf={}")):
        if k in h: assert a in n or k == "bf", (k, n[:600]); n = n.replace(a, b.format(h[k])) if a in n else n.replace("Bf=2650", b.format(h[k]))
    if "rp" in h: n += f"Rcore vp lx {h['rp']*1e3}\n"          # hysteresis and eddy loss as a resistor across the winding
    return n
def one(a):
    h, (hv, f, t, _) = a
    return run(net(h, hv) + f"Vs vp 0 3.25\nVo hv 0 {hv}\n" + pulse(t * 1e-6, f * 1e3), "400n 8m 0 200n", ["iout avg i(vo) from=5m to=8m"], timeout=30)[0].get("iout", float("nan")) * 1e6
H = [{}, {"rs": 48}, {"rs": 55}, {"tt": 600}, {"tt": 900}, {"tf": 30}, {"rp": 8}, {"cn": 60}, {"bf": 100}] + [{"rs": x, k: y} for k, V in (("cn", (10, 20)), ("tt", (150, 300)), ("cjc", (22, 30))) for y in V for x in (25, 40)]
if __name__ == "__main__":
    with Pool(8) as P: r = P.map(one, [(h, p) for h in H for p in PTS], chunksize=1)
    R = [(np.sqrt(np.mean([(x - y) ** 2 for x, y in zip(r[i * 10:i * 10 + 10], NEED)])), h, r[i * 10:i * 10 + 10]) for i, h in enumerate(H)]
    print("rms uA  change".ljust(36) + " ".join(f"{p[0]}V/{p[1]}k".rjust(8) for p in PTS)); print("real board".ljust(36) + " ".join(f"{y:8.1f}" for y in NEED))
    for e, h, x in sorted(R, key=lambda z: np.nan_to_num(z[0], nan=1e9)): print(f"{e:6.1f}  {h}".ljust(36) + " ".join(f"{v:8.1f}" for v in x))
