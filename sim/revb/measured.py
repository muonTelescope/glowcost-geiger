"""Draws docs/images/revb/board1-*.png from measured/board1-before and, once it exists, measured/board1-after. ./measured.sh runs it on chimera."""
import csv, os, sys
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
OUT = sys.argv[1]; INK, MUTE, GRID = "#191919", "#666666", "#e4e4e4"; RAMP = ["#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]; B, O = "#257de0", "#f47230"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTE, "xtick.color": MUTE, "ytick.color": MUTE, "text.color": INK, "axes.grid": True, "grid.color": GRID, "grid.linewidth": .8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left", "lines.linewidth": 2, "legend.frameon": False})
def rd(w, n):
    p = f"measured/board1-{w}/{n}.csv"
    if not os.path.exists(p): return None
    r = list(csv.reader(open(p))); return [dict(zip(r[0], [float(x) if x.replace(".", "").replace("-", "").isdigit() else x for x in q])) for q in r[1:]]
def col(R, k): return [r[k] for r in R]
def save(f, n): f.tight_layout(); f.savefig(f"{OUT}/board1-{n}.png", dpi=160, facecolor="white"); plt.close(f)
def limit(a, y, t, x=.99, ha="right", dy=3): a.axhline(y, color=MUTE, lw=1, ls=(0, (4, 3))); a.annotate(t, (x, y), xycoords=("axes fraction", "data"), xytext=(0, dy), textcoords="offset points", ha=ha, va="bottom" if dy > 0 else "top", color=MUTE, fontsize=9)
SETS = [(w, c, l) for w, c, l in (("before", B, "as built"), ("after", O, "R15 removed")) if rd(w, "rates")]; many = len(SETS) > 1

f, a = plt.subplots(figsize=(9, 3.9))
for w, c, l in SETS:
    R = rd(w, "rates"); y = col(R, "hv_mean"); a.plot(col(R, "kHz"), y, "-o", color=c, ms=7, label=l)
    k = max(range(len(y)), key=lambda i: y[i]); a.annotate(f"{y[k]:.0f} V at {R[k]['kHz']:.0f} kHz", (R[k]["kHz"], y[k]), xytext=(0, 9), textcoords="offset points", ha="center")
limit(a, 400, "400 V target; not driven higher"); a.axhspan(350, 420, color="#00b894", alpha=.08, lw=0); a.annotate("the tube's working range starts at 350 V", (.70, 351), xycoords=("axes fraction", "data"), ha="right", va="bottom", color=MUTE, fontsize=9)
a.set(title="Highest voltage the board holds, by switching rate", xlabel="switching rate (kHz); above 30 kHz the on-time limit drops from 20 µs to 60 % of the period", ylabel="V", ylim=(300, 420))
if many: a.legend(loc="lower left")
save(f, "rates")

f, ax = plt.subplots(1, len(SETS), figsize=(9, 3.9), sharey=True, squeeze=False)
for a, (w, c, l) in zip(ax[0], SETS):
    R = rd(w, "curves"); ks = sorted(set(col(R, "kHz")))
    for k, s in zip(ks, RAMP):
        q = [r for r in R if r["kHz"] == k]; a.plot(col(q, "hv"), col(q, "on_us"), "-o", ms=6, color=s, label=f"{k:.0f} kHz"); a.annotate(f"{k:.0f} kHz", (q[-1]["hv"], q[-1]["on_us"]), xytext=(0, 7), textcoords="offset points", ha="center", va="bottom", fontsize=9)
    limit(a, 20, "limit: 20 µs", .99, "right", 8); a.set(title=("On-time needed, " + l) if many else "On-time needed to hold each voltage", xlabel="V", xlim=(295, 425 if many else 385), ylim=(8, 22.5))
ax[0][0].set_ylabel("µs"); save(f, "ontime")

f, (a, b) = plt.subplots(1, 2, figsize=(9, 3.9))
for w, c, l in SETS:
    H = rd(w, "hold"); off = rd(w, "hold_marks")[-1]["s"]; v = max(r["hv"] for r in H)
    a.plot([r["s"] for r in H if r["s"] < 2.5], [r["hv"] for r in H if r["s"] < 2.5], color=c, label=l); q = [r for r in H if -.1 < r["s"] - off < 1.2]; b.plot([r["s"] - off for r in q], [r["hv"] for r in q], color=c, label=l)
limit(b, 50, "50 V"); a.set(title="Switching on", xlabel="s", ylabel="V", ylim=(0, 440)); b.set(title="Switching off", xlabel="s after off", ylabel="V", ylim=(0, 440))
if many: a.legend(loc="lower right"); b.legend(loc="upper right")
save(f, "start-stop")

n = len(SETS); f, ax = plt.subplots(n, 1, figsize=(9, .6 + 2.9 * n), sharex=True, squeeze=False)
for a, (w, c, l) in zip(ax[:, 0], SETS):
    H = rd(w, "hold"); M = rd(w, "hold_marks"); q = [r for r in H if 2.5 < r["s"] < M[-1]["s"]]; t = sorted(r["hv"] for r in q)[len(q) // 2]; a.plot(col(q, "s"), col(q, "hv"), color=c, lw=.7)
    a.axvspan(M[1]["s"], M[2]["s"], color=O if not many else MUTE, alpha=.12, lw=0); a.annotate("all 42 lights on", ((M[1]["s"] + M[2]["s"]) / 2, .97), xycoords=("data", "axes fraction"), ha="center", va="top", fontsize=9, color=MUTE)
    a.set(title=f"Holding {t:.0f} V" + (f", {l}" if many else "") + f": {q[-1]['count']:.0f} false counts, no tube fitted", ylabel="V", ylim=(t - 15, t + 15))
ax[-1, 0].set_xlabel("s"); save(f, "hold")
