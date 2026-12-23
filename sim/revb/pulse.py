"""Tube pulse straight into a CH32 pin: cathode 100k to ground, 100k in series, pin clamps, no transistor. Charge per pulse and stray capacitances are assumptions."""
import subprocess, tempfile, re, shutil
from hv import NG
def run(q, cs, cc=20e-12, wave=False):
    n = f"""* pulse
.model DC D(Is=1n N=1 Rs=50)
Vdd vdd 0 3.3
Vhv hv 0 400
Ra hv a 5meg
Ca a 0 5p ic=400
Cak a k 4.2p ic=400
It a k pulse(0 {q/2e-6} 50u .2u .2u 1.8u 1)
Ck k 0 {cc}
Rk k 0 100k
Rs k pin 100k
Cp pin 0 8p
D1 pin vdd DC
D2 0 pin DC
Vsw sw 0 pulse(0 134 5u .5u 1u 5u 50u)
Cx sw k {cs}
.control
tran 20n 100u 0 20n uic
meas tran noise max v(pin) from=1u to=45u
meas tran vk max v(k) from=50u to=54u
meas tran vpin max v(pin) from=50u to=99u
meas tran inj max i(vdd) from=50u to=54u
meas tran t1 when v(pin)=2.2 rise=1 td=49.5u
meas tran t2 when v(pin)=1.0 fall=1 td=52u
set wr_singlescale
wrdata w v(pin)
quit
.endc
.end
"""
    d = tempfile.mkdtemp(); open(d + "/a.cir", "w").write(n); o = subprocess.run([NG, "-b", d + "/a.cir"], capture_output=True, text=True, cwd=d)
    a = [[round(float(t) * 1e6, 3), round(float(v), 4)] for t, v in (l.split() for l in open(d + "/w"))][::10] if wave else None; shutil.rmtree(d)
    r = {m[1]: float(m[2]) for m in re.finditer(r"^(\w+)\s*=\s*([-+\d.eE]+)", o.stdout + o.stderr, re.M)}
    return {**r, "wave": a} if wave else r
if __name__ == "__main__":
    print("charge_nC,coupling_pF,noise_V,cathode_V,pin_V,pin_current_mA,width_us")
    for q in (.2e-9, .5e-9, 1e-9, 2e-9):
        for cs in (.05e-12, .2e-12):
            r = run(q, cs); print(f"{q*1e9},{cs*1e12},{r['noise']:.2f},{r['vk']:.0f},{r['vpin']:.2f},{r['inj']*1e3:.2f}," + (f"{(r['t2']-r['t1'])*1e6:.1f}" if "t1" in r and "t2" in r else "none"))
