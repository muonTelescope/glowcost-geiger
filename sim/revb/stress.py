"""Three-level supply: coupling capacitor, wrong PWM, shorted parts, runaway, noise, startup, discharge, tolerances. python3 stress.py > stress.json"""
import json, random, sys
from multiprocessing import Pool
from hv import *
MEAS = ["iout avg i(vo) from=16m to=24m", "vsw max v(sw)", "ipk max i(l1)", "iin avg i(l1) from=16m to=24m"]
def pulse(ton, f): return f"Vd drv 0 pulse(0 3.3 1u 50n 50n {ton} {1/f})\n"
def fixed(hv=400, ton=15e-6, f=2e4, vdd=3.3, temp=25, short=None, **k):       # output held at hv
    net = power(3, hv=hv, **k)
    if short: net = re.sub(rf"(?m)^{short} (\S+) (\S+) .*$", rf"R{short} \1 \2 1", net)
    return run(net + f"Vs vp 0 {vdd}\nVo hv 0 {hv}\n" + pulse(ton, f), "200n 24m 0 200n", MEAS, temp)[0]
def stuck(**k): return run(power(3, **k) + "Vs vp 0 3.3\nVo hv 0 400\nVd drv 0 pwl(0 0 1u 0 1.05u 3.3)\n", "200n 10m 0 200n", ["vsw max v(sw)", "ipk max i(l1)", "iend find i(l1) at=9.9m"])[0]
LOAD = "Ra hv 0 40.1meg\nRb2 hv 0 40meg\n"
def runaway(ton, vbr, hv0, f=2e4): return run(power(3, hv=hv0, vbr=vbr) + LOAD + "Dz 0 hv DTVS\nVs vp 0 3.3\n" + pulse(ton, f), "200n 50m 0 200n", ["hvmax max v(hv)", "hvend find v(hv) at=49.9m", "vsw max v(sw)", "ptvs avg i(l1) from=40m to=50m"])[0]
def rail(rf, cbulk=13e-6, ton=13e-6):                                          # source and cable values are assumptions: LDO 0.2 ohm + 10 uF, cable 0.1 ohm + 200 nH
    n = power(3) + LOAD + f"Vs v0 0 3.3\nRs v0 rail .2\nCr rail cr 10u ic=3.3\nRcr cr 0 10m\nRw rail w .1\nLw w in 200n\nRf in vp {rf}\nCb vp cb {cbulk} ic=3.3\nRcb cb 0 5m\nCh vp 0 90n ic=3.3\n" + pulse(ton, 2e4)
    return run(n, "100n 16m 0 100n", ["railpp pp v(rail) from=12m to=16m", "vppp pp v(vp) from=12m to=16m", "hv12 avg v(hv) from=12m to=13m", "hvpp pp v(hv) from=15m to=15.05m", "iavg avg i(vs) from=12m to=16m"])[0]
def startup():
    n = re.sub(r" ic=\d[\d.e-]*", " ic=0", power(3)) + LOAD + "Vs v0 0 3.3\nRf v0 vp 10\nCb vp 0 13u ic=3.3\nVd pw 0 pulse(0 3.3 1u 50n 50n 15u 50u)\nBd drv 0 v={v(pw)*(v(hv)<400)}\nRd drv 0 1meg\n"
    r, a = run(n, "200n 90m 0 500n", ["t380 when v(hv)=380 rise=1", "hvmax max v(hv)", "vsw max v(sw)", "ipk max i(l1)", "pp pp v(hv) from=80m to=90m"], wave=["v(hv)", "v(vp)", "v(sw)", "i(l1)"], timeout=100)
    if a is not None: s = max(1, len(a) // 1500); r["wave"] = [[round(x * 1e3, 3), round(y, 1)] for x, y in a[::s, :2]]
    return r
def discharge(chains): return run(power(3) + "Ra hv 0 40.1meg\n" * 1 + ("Rb2 hv 0 40meg\n" if chains == 2 else "") + "Vs vp 0 0\nVd drv 0 0\n", "20u 3 0 100u", ["t50 when v(hv)=50 fall=1"])[0]
def mc(i, ton=20e-6, f=2e4):
    g = random.Random(i); u = g.uniform
    p = dict(L=1e-3 * u(.8, 1.2), dcr=5.85 * u(.8, 1.2), cl=u(10e-12, 50e-12), c=10e-9 * u(.9, 1.1), cc=22e-9 * u(.9, 1.1), bf=u(600, 2650), vdd=u(3.135, 3.465), temp=u(-10, 60))
    return {**p, **fixed(ton=ton, f=f, **p)}
def go(j): name, fn, a, k = j; return name, globals()[fn](*a, **k)
def jobs():
    J = [("startup", "startup", (), {})]
    J += [(f"rail Rf={r}", "rail", (r,), {}) for r in (1, 4.7, 10)]
    J += [(f"discharge {n} chain", "discharge", (n,), {}) for n in (1, 2)]
    J += [(f"runaway ton={t}us vbr={v}", "runaway", (t * 1e-6, v, 440), {}) for t, v in ((20, 1e4), (25, 1e4), (25, 494), (25, 447))]
    J += [(f"normal cc={int(c*1e9)}n ton={t}us", "fixed", (), dict(cc=c, ton=t * 1e-6)) for c in (100e-9, 22e-9, 10e-9) for t in (15, 20)]
    J += [(f"half duty {f}Hz cc={int(c*1e9)}n at 494V", "fixed", (), dict(hv=494, cc=c, ton=.5 / f, f=f)) for c in (100e-9, 22e-9) for f in (20000, 5000, 1000)]
    J += [(f"stuck high cc={int(c*1e9)}n", "stuck", (), dict(cc=c)) for c in (100e-9, 22e-9)]
    J += [(f"short {s} at 400V", "fixed", (), dict(short=s, ton=20e-6, cc=22e-9)) for s in ("D1", "Da2", "Db2", "Da3", "Db3", "C1", "Cp2", "Cs2", "Cp3", "Cs3")]
    return J + [(f"mc{i}", "mc", (i,), {}) for i in range(40)]
if __name__ == "__main__":
    with Pool(8) as P: R = dict(P.imap_unordered(go, jobs()))
    json.dump(R, sys.stdout)
