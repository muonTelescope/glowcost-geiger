"""Print stress.json and the spread of the regulated voltage. Standard library only."""
import json, random, statistics as S
R = json.load(open("stress.json"))
for k in sorted(R):
    if k[:2] != "mc": print(k, {a: float(f"{b:.4g}") if isinstance(b, float) else b for a, b in R[k].items() if a != "wave"})
M = [v for k, v in R.items() if k[:2] == "mc"]; ok = [m for m in M if "error" not in m]; i = sorted(m["iout"] * 1e6 for m in ok)
print(f"tolerance: {len(ok)}/{len(M)} ran; iout uA min {i[0]:.1f} median {S.median(i):.1f} max {i[-1]:.1f}; vsw max {max(m['vsw'] for m in ok):.0f}; ipk max {max(m['ipk'] for m in ok)*1e3:.0f} mA")
print("worst:", {a: float(f"{b:.4g}") for a, b in min(ok, key=lambda m: m["iout"]).items()})
g = random.Random(1); u = g.uniform
for n, t in (("3.3 V rail +-1 %", .01), ("3.3 V rail +-5 %", .05), ("internal reference +-2.5 % (assumed)", .025)):
    h = sorted(400 * (1 + u(-t, t)) * sum(u(.99, 1.01) for _ in range(4)) / 4 / u(.99, 1.01) + u(-2.2, 2.2) for _ in range(50000)); print(f"regulated, {n}: {h[50]:.0f} to {h[-51]:.0f} V (99.8 %)")
