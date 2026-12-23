"""Rev B 400 V supply models for ngspice. Topology: boost, then N-1 multiplier stages on the same switch node.
N levels need 2N-1 diodes and 2N-1 capacitors; each level carries about HV/N."""
import os, subprocess, tempfile, re, shutil
import numpy as np
NG = os.environ.get("NGSPICE") or shutil.which("ngspice") or os.path.expanduser("~/muon3/mamba/envs/spice/bin/ngspice")
# Typical-device models. The BJT card is the published MPSA42 one; its breakdown is NOT modelled, so peaks must be checked against ratings.
MODELS = """
.model QHV NPN(Is=34.9f Xti=3 Eg=1.11 Vaf=100 Bf={bf} Ne=1.708 Ise=16.32p Ikf=23.79m Xtb=1.5 Br=9.769 Nc=2 Rc=7 Cjc=14.23p Mjc=.5489 Vjc=.75 Fc=.5 Cje=49.62p Mje=.4136 Vje=.75 Tr=934.3p Tf=1.69n Itf=5 Vtf=20 Xtf=150 Rb=10)
.model BAV21 D(Is=4n N=1.95 Rs=.6 Cjo=1.5p M=.3 Tt=50n Bv=250 Ibv=100u)
.model ES1J D(Is=10n N=1.9 Rs=.05 Cjo=18p M=.4 Vj=.6 Tt=35n Bv=600 Ibv=5u)
.model D4148 D(Is=4.35n N=1.906 Rs=.65 Cjo=.7p Tt=3.5n)
.model DTVS D(Is=1f Rs=200 Bv={vbr} Ibv=1m Cjo=20p)
"""
def bias(c0, v): return c0 * (1 - .5 * min(v / 400, 1))      # X7R 1 kV 1206: assumed 50 % loss at 400 V, 25 % at 200 V
def power(N, diode="BAV21", L=1e-3, dcr=5.85, cl=25e-12, rb=680, cc=100e-9, c=10e-9, out="hv", hv=400., bf=2650., vbr=1e4, reset="D4148", rbe=1e4):
    s = [MODELS.format(bf=bf, vbr=vbr), f"L1 vp lx {L} ic=0", f"Rl lx sw {dcr}", f"Cl vp sw {cl}", "Cpcb sw 0 5p", "Q1 sw b 0 QHV",
         f"Cc drv dc {cc} ic=0", f"Rb dc b {rb}", f"Dr 0 b {reset}", f"Rbe b 0 {rbe}"]
    v = hv / N; lv = lambda k: "0" if k == 0 else out if k == N else f"s{k}"
    s += [f"D1 sw {lv(1)} {diode}", f"C1 {lv(1)} 0 {bias(c, v)} ic={v}"]
    for k in range(2, N + 1):
        s += [f"Cp{k} p{k} {'sw' if k == 2 else f'p{k-1}'} {bias(c, v)} ic={v}", f"Da{k} {lv(k-1)} p{k} {diode}", f"Db{k} p{k} {lv(k)} {diode}", f"Cs{k} {lv(k)} {lv(k-1)} {bias(c, v)} ic={v}"]
    return "\n".join(s) + "\n"
def run(net, tran, meas, temp=25, timeout=170, wave=None):
    d = tempfile.mkdtemp(); f = d + "/a.cir"; w = f"wrdata {d}/w {' '.join(wave)}\n" if wave else ""
    keep = ".save " + " ".join(wave) + "\n" if wave else ""
    open(f, "w").write(f"* rev b\n{net}\n{keep}.temp {temp}\n.options reltol=1e-3 method=gear itl4=100\n.control\nset wr_singlescale\ntran {tran} uic\n" + "\n".join("meas tran " + m for m in meas) + f"\n{w}quit\n.endc\n.end\n")
    try: o = subprocess.run([NG, "-b", f], capture_output=True, text=True, timeout=timeout); t = o.stdout + o.stderr
    except subprocess.TimeoutExpired: shutil.rmtree(d); return {"error": "timeout"}, None
    r = {m.group(1): float(m.group(2)) for m in re.finditer(r"^(\w+)\s*=\s*([-+\d.eE]+)", t, re.M)}
    if len(r) < len(meas): r["error"] = t[-400:]
    a = np.loadtxt(d + "/w") if wave and os.path.exists(d + "/w") else None
    shutil.rmtree(d); return r, a
