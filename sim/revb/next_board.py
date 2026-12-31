"""Candidates for the next board, with the first board's 48 ohm loss either staying or gone. Current at 400 V in uA; two chains of 40 M need 20, a tube a few more. python3 next_board.py"""
from board1_fit import *
D = [("0v1: 1 mH, 14 ohm", 1e-3, 14, 30, 20), ("1 mH, 6 ohm", 1e-3, 6, 30, 20), ("680 uH, 4 ohm", 680e-6, 4, 30, 16), ("470 uH, 3 ohm", 470e-6, 3, 30, 14), ("470 uH, 3 ohm", 470e-6, 3, 40, 14), ("330 uH, 2 ohm", 330e-6, 2, 40, 12)]
C = [(48, 3.25), (48, 3.0), (24, 3.0), (0, 3.0)]
def cand(d, c):
    _, L, r, f, t = d
    n = power(3, hv=400, L=L, dcr=8 + r + c[0], cl=25e-12, **K)
    o = run(n + f"Vs vp 0 {c[1]}\nVo hv 0 400\n" + pulse(t * 1e-6, f * 1e3), "400n 8m 0 200n", ["iout avg i(vo) from=5m to=8m", "ipk max i(l1)"], timeout=30)[0]
    return o.get("iout", float("nan")) * 1e6, o.get("ipk", float("nan")) * 1e3
if __name__ == "__main__":
    with Pool(8) as P: r = P.starmap(cand, [(d, c) for d in D for c in C], chunksize=1)
    print("inductor, rate, on-time".ljust(34) + " ".join(f"{a} ohm {v} V".rjust(18) for a, v in C))
    for i, d in enumerate(D): print(f"{d[0]}, {d[3]} kHz, {d[4]} us".ljust(34) + " ".join(f"{x:6.1f} uA {y:4.0f} mA".rjust(18) for x, y in r[i * 4:i * 4 + 4]))
