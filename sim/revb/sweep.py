"""Current each circuit delivers into a fixed 400 V output, against on-time. python3 sweep.py > sweep.csv"""
from multiprocessing import Pool
from hv import *
def job(a):
    N, d, part, L, dcr, ton, f = a; T = 1 / f
    net = power(N, d, L, dcr) + f"Vs vp 0 3.3\nVd drv 0 pulse(0 3.3 1u 50n 50n {ton} {T})\nVo hv 0 400\n"
    r, _ = run(net, "200n 24m 0 200n", ["iout avg i(vo) from=16m to=24m", "iin avg i(vs) from=16m to=24m", "vsw max v(sw) from=16m to=24m", "idr avg i(vd) from=16m to=24m", "ipk min i(vs) from=16m to=24m"])
    if "error" in r: return a, r
    r["pin"] = 3.3 * -(r["iin"] + r["idr"]); r["eff"] = 400 * r["iout"] / r["pin"]; return a, r
if __name__ == "__main__":
    J = [(N, d, p, L, dcr, t * 1e-6, 2e4) for N, d in ((2, "BAV21"), (2, "ES1J"), (3, "BAV21"), (4, "BAV21")) for p, L, dcr in (("FNR6045", 1e-3, 5.85), ("CD43", 1e-3, 15.6)) for t in (6, 10, 15, 20)]
    print("levels,diode,inductor,ton_us,iout_uA,iin_mA,vsw_V,ipk_mA,eff_pct")
    with Pool(8) as P:
        for a, r in P.imap(job, J):
            print(f"{a[0]},{a[1]},{a[2]},{a[5]*1e6:.0f}," + (r["error"][-150:].replace("\n", " ") if "error" in r else f"{r['iout']*1e6:.1f},{r['pin']/3.3*1e3:.2f},{r['vsw']:.0f},{-r['ipk']*1e3:.0f},{r['eff']*100:.0f}"), flush=True)
