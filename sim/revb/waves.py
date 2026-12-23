"""Waveforms of the supply as drawn (flat 13 ohm inductor, 100 nF drive, resettable fuse), for the charts. ./ch.sh waves.py > waves.json"""
import json, sys
from multiprocessing import Pool
from stress import *
from final import K
from flat import DCR
import pulse as P
SUP = dict(cc=100e-9, dcr=DCR + 1.6, **K)
def thin(a, n=700): return [[round(float(x) * 1e3, 6)] + [round(float(y), 5) for y in r] for x, *r in a[::max(1, len(a) // n)]]
def zero(s): return re.sub(r" ic=\d[\d.e-]*", " ic=0", s)
def start():            # fixed 15 us, stopped by an ideal comparator at 400 V: shows the circuit, not the firmware
    n = zero(power(3, **SUP)) + LOAD + "Vs vp 0 3.3\nVd pw 0 pulse(0 3.3 1u 50n 50n 15u 50u)\nBd drv 0 v={v(pw)*(v(hv)<400)}\nRd drv 0 1meg\n"
    r, a = run(n, "200n 90m 0 500n", ["t380 when v(hv)=380 rise=1"], wave=["v(hv)"]); return {**r, "wave": thin(a)}
def cycle():
    r, a = run(power(3, **SUP) + "Vs vp 0 3.3\nVo hv 0 400\n" + pulse(15e-6, 2e4), "50n 20.1m 20m 50n", ["vsw max v(sw)", "ipk max i(l1)"], wave=["v(drv)", "i(l1)", "v(sw)"]); return {**r, "wave": thin(a, 1500)}
def open_sense(vbr):    # stuck at the longest on-time the firmware allows, 20 us
    r, a = run(power(3, hv=400, vbr=vbr, **SUP) + LOAD + "Dz 0 hv DTVS\nVs vp 0 3.465\n" + pulse(20e-6, 2e4), "200n 100m 0 500n", ["hvmax max v(hv)"], wave=["v(hv)"]); return {**r, "wave": thin(a)}
def off(chains):
    r, a = run(power(3, **SUP) + "Ra hv 0 40.1meg\n" + ("Rb2 hv 0 40meg\n" if chains == 2 else "") + "Vs vp 0 0\nVd drv 0 0\n", "20u 1.5 0 100u", ["t50 when v(hv)=50 fall=1"], wave=["v(hv)"]); return {**r, "wave": thin(a)}
def tube(q): return P.run(q, .2e-12, wave=True)
def go(j): return j[0], globals()[j[1]](*j[2])
if __name__ == "__main__":
    J = [("start", "start", ()), ("cycle", "cycle", ()), ("open, no limiter", "open_sense", (1e4,)), ("open, limiter", "open_sense", (494,)), ("off, both", "off", (2,)), ("off, one", "off", (1,))]
    J += [(f"pulse {q}", "tube", (q * 1e-9,)) for q in (.2, .5, 1, 2)]
    with Pool(6) as p: json.dump(dict(p.imap_unordered(go, J)), sys.stdout)
