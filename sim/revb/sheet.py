"""Transistor and diode set to their datasheets (hFE 190, 110 mV at 50 mA, 50 MHz; 50 ns): does the first board's loss follow from the parts as specified? python3 sheet.py"""
import board1_fit as B
from board1_fit import *
def fix(n, loss):
    n = n.replace("Bf=2650", "Bf=190").replace("Ise=16.32p", "Ise=0").replace("Ikf=23.79m", "Ikf=70m").replace("Rc=7", "Rc=1").replace("Tf=1.69n", "Tf=3.2n")
    return n.replace("Rl lx sw 22", f"Rl lx sw {22 + loss}")
def two(a):
    loss, (hv, f, t, _) = a; n = fix(net({}, hv), loss); assert "Bf=190" in n
    return run(n + f"Vs vp 0 3.25\nVo hv 0 {hv}\n" + pulse(t * 1e-6, f * 1e3), "400n 8m 0 200n", ["iout avg i(vo) from=5m to=8m"], timeout=30)[0].get("iout", float("nan")) * 1e6
if __name__ == "__main__":
    L = (0, 30, 48, 60)
    with Pool(8) as P: r = P.map(two, [(l, p) for l in L for p in PTS], chunksize=1)
    print("extra ohm  rms   " + " ".join(f"{p[0]}V/{p[1]}k".rjust(8) for p in PTS)); print("real board       " + " ".join(f"{y:8.1f}" for y in NEED))
    for i, l in enumerate(L): x = r[i * 10:i * 10 + 10]; print(f"{l:8d} {np.sqrt(np.mean([(v - y) ** 2 for v, y in zip(x, NEED)])):5.1f}   " + " ".join(f"{v:8.1f}" for v in x))
