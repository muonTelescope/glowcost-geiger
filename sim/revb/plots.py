"""Draws docs/images/revb/sim-*.png from the saved results. Needs matplotlib; ./plots.sh runs it on chimera."""
import json, csv, re, sys, os
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
OUT = sys.argv[1]; B, O, A = "#257de0", "#f47230", "#00b894"; INK, MUTE, GRID = "#191919", "#666666", "#e4e4e4"; RAMP = ["#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTE, "xtick.color": MUTE, "ytick.color": MUTE, "text.color": INK, "axes.grid": True, "grid.color": GRID, "grid.linewidth": .8, "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2, "lines.solid_capstyle": "round", "axes.titlesize": 11, "axes.titlelocation": "left", "axes.titleweight": "bold", "legend.frameon": False, "xtick.major.size": 0, "ytick.major.size": 0})
def fig(n=1, w=9, h=3.9, **k): return plt.subplots(1, n, figsize=(w, h), **k)
def save(f, name): f.tight_layout(); f.savefig(f"{OUT}/sim-{name}.png", dpi=160, facecolor="white"); plt.close(f)
def limit(a, y, t, x=.99, ha="right", dy=3): a.axhline(y, color=MUTE, lw=1, ls=(0, (4, 3))); a.annotate(t, (x, y), xycoords=("axes fraction", "data"), xytext=(0, dy), textcoords="offset points", ha=ha, va="bottom" if dy > 0 else "top", color=MUTE, fontsize=9)
def end(a, x, y, t, dy=0, dx=5): a.annotate(t, (x, y), xytext=(dx, dy), textcoords="offset points", va="center", fontsize=9)
W = json.load(open("waves.json")); wave = lambda k: np.array(W[k]["wave"]).T

# which circuit
R = [r for r in csv.DictReader(open("sweep.csv")) if r["diode"] == "BAV21" and r["inductor"] == "FNR6045"]; f, (a, b) = fig(2)
for n, c in ((2, O), (3, B), (4, A)):
    q = [r for r in R if r["levels"] == str(n)]; x = [float(r["ton_us"]) for r in q]; y = [max(0, float(r["iout_uA"])) for r in q]; z = [float(r["vsw_V"]) for r in q]; lab = f"{n} levels" + (" (chosen)" if n == 3 else "")
    a.plot(x, y, "-o", color=c, ms=6, label=lab); b.plot(x, z, "-o", color=c, ms=6, label=lab)
limit(a, 20, "needed: 20 µA", .01, "left"); a.set(title="Current delivered at 400 V", xlabel="switch on-time (µs)", ylabel="µA", ylim=(0, 80)); b.set(title="Highest voltage on the switch", xlabel="switch on-time (µs)", ylabel="V", ylim=(0, 230)); a.legend(loc="upper left", bbox_to_anchor=(0, .98)); save(f, "topology")

# start and switch-off
f, (a, b) = fig(2); t, v = wave("start"); a.plot(t, v, color=B); limit(a, 400, "400 V"); a.set(title=f"Start-up: 380 V after {W['start']['t380']*1e3:.0f} ms", xlabel="ms", ylabel="tube voltage (V)", ylim=(0, 450), xlim=(0, 90))
for k, c, l in (("off, one", O, "one resistor chain broken"), ("off, both", B, "both chains working")): t, v = wave(k); b.plot(t / 1e3, v, color=c, label=l)
limit(b, 50, "50 V"); b.set(title="Voltage left after power-off", xlabel="s", ylabel="tube voltage (V)", ylim=(0, 450), xlim=(0, 1.5)); b.legend(); save(f, "start-stop")

# one switching cycle
f, ax = plt.subplots(3, 1, figsize=(9, 5.6), sharex=True); w = wave("cycle"); t = (w[0] - w[0][0]) * 1e3
for a, y, n, c in zip(ax, (w[1], w[2] * 1e3, w[3]), ("Controller pin (V)", "Inductor current (mA)", "Switch voltage (V)"), (A, O, B)): a.plot(t, y, color=c); a.set_title(n)
ax[2].set_xlabel("µs"); ax[2].set_xlim(0, t[-1]); save(f, "switching")

# stuck at full drive
f, a = fig(); t, v = wave("open, no limiter"); a.plot(t, v, color=O, label="without the limiter diode"); end(a, t[-1], v[-1], "still rising"); t, v = wave("open, limiter"); a.plot(t, v, color=B, label="with it (worst-case part)"); end(a, t[-1], v[-1], f"{v[-1]:.0f} V")
limit(a, 500, "limit set for the design: 500 V", .72, "right"); a.set(title="Voltage sense broken, firmware stuck at full drive", xlabel="ms", ylabel="tube voltage (V)", xlim=(0, 112), ylim=(380, 600)); a.legend(loc="upper left"); save(f, "runaway")

# tolerance
D = json.load(open("flat.json")); f, a = fig(); g = np.random.default_rng(1)
for i, u in enumerate((16, 20, 24)):
    y = np.array([D[f"{u}us {k}"]["iout"] * 1e6 for k in range(40)]); a.scatter(i + g.uniform(-.13, .13, 40), y, s=36, color=B, edgecolor="white", linewidth=.8, zorder=3); a.plot([i - .22, i + .22], [np.median(y)] * 2, color=INK, lw=2, zorder=4); end(a, i + .22, np.median(y), f"median {np.median(y):.0f}"); end(a, i + .16, y.min(), f"weakest {y.min():.0f}", dx=8, dy=7 if i == 0 else 0)
limit(a, 20, "needed: 20 µA", .01, "left"); a.set(title="Current from 40 random boards (part, supply and temperature spread)", ylabel="µA at 400 V", xlim=(-.75, 2.6), ylim=(0, None)); a.set_xticks(range(3), ["16 µs", "20 µs (firmware's cap)", "24 µs"]); a.grid(axis="x", visible=False); save(f, "tolerance")

# pulses
f, a = fig()
for q, c in zip((.2, .5, 1, 2), RAMP): t, v = wave(f"pulse {q}")[:, :] if 0 else np.array(W[f"pulse {q}"]["wave"]).T; a.plot(t, v, color=c, label=f"{q:g} nC")
limit(a, 1.7, "pin switches at about 1.7 V"); a.annotate("switching noise", (5.5, .57), xytext=(4, 26), textcoords="offset points", fontsize=9, color=MUTE, arrowprops=dict(arrowstyle="-", color=MUTE, lw=.8)); a.set(title="Tube pulses at the controller pin", xlabel="µs", ylabel="V", xlim=(0, 100), ylim=(-.6, 4.2)); a.legend(title="charge in the pulse", loc="upper left", alignment="left"); save(f, "pulse")

# noise on the 3.3 V rail
D = json.load(open("stress.json")); r = [1, 4.7, 10]; y = [D[f"rail Rf={x:g}"]["railpp"] * 1e3 for x in r]; f, a = fig(w=6.5, h=3.2); h = a.barh([f"{x:g} Ω" for x in r], y, color=B, height=.5)
for i, v in enumerate(y): end(a, v, i, f"{v:.1f} mV")
a.invert_yaxis(); a.grid(axis="y", visible=False); a.set(title="Ripple put on Muon3's 3.3 V rail (target: under 10 mV)", xlabel="mV peak to peak", ylabel="series resistance", xlim=(0, 2.4)); save(f, "rail")

# the firmware's loop
L = list(csv.DictReader(open("loop.csv"))); f, (a, b) = plt.subplots(2, 1, figsize=(9, 5.4), sharex=True)
for n, c in (("weakest", O), ("typical", B), ("strongest", A)): q = [r for r in L if r["board"] == n]; x = [int(r["ms"]) / 1e3 for r in q]; a.plot(x, [float(r["volts"]) for r in q], color=c, label=n + " board"); b.plot(x, [float(r["ontime_us"]) for r in q], color=c)
for p in (a, b): p.axvspan(3, 4, color="#f3f3f3", zorder=0)
a.annotate("tube draws 20 µA", (3.5, 30), ha="center", fontsize=9, color=MUTE); a.set(title="Tube voltage (V)", ylim=(0, 480)); a.legend(loc="lower right", bbox_to_anchor=(.58, 0)); limit(b, 20, "cap: 20 µs", .01, "left", -3); b.set(title="Switch on-time chosen by the firmware (µs)", xlabel="s", ylim=(0, 22), xlim=(0, 5)); save(f, "firmware-loop")

# beta particles through PETG
H = {}
for l in open("results.txt"):
    m = re.match(r"RESULT \[([\d.]+)\] e- ([\d.]+) .*hits=(\d+)", l)
    if m: H[float(m[2]), float(m[1])] = int(m[3])
f, a = fig()
for (e, c), dy in zip(zip((.5, .8, 1.2, 2.), RAMP), (0, 0, 0, 5)): x = [0, .8, 1.2, 1.6, 2.4]; y = [100 * H[e, k] / H[e, 0] for k in x]; a.plot(x, y, "-o", color=c, ms=6, label=f"{e:g} MeV"); end(a, 2.4, y[-1], f"{e:g} MeV", dy + (6 if e == .8 else -4 if e == .5 else 0), 8)
a.set(title="Beta particles still counted behind a PETG wall (Geant4)", xlabel="wall thickness (mm)", ylabel="% of a bare tube", ylim=(-6, 112), xlim=(-.05, 2.75)); save(f, "beta")

# light
J = {k: json.load(open(f"{k}_light.json")) for k in ("base", "final5")}; V = ("front", "top", "back"); sp = lambda p: np.std(p[2:-2]) / np.mean(p[2:-2])      # the same middle 116 mm as light.py
f, ax = plt.subplots(1, 3, figsize=(10, 3.5), sharey=True)
for a, k, n in zip(ax, range(3), V):
    for p, c, l in ((J["final5"]["equal"][k], O, "all lights equal"), (J["final5"][n], B, "tuned per light")): p = np.array(p); a.plot(np.arange(len(p)) - (len(p) - 1) / 2, p / p.mean(), color=c, label=f"{l}")
    a.set(title=n.capitalize(), xlabel="mm along the case", ylim=(0, 2.5))
ax[0].set_ylabel("brightness / average"); ax[0].legend(fontsize=9); save(f, "light-profile")
f, a = fig(w=8, h=3.6); G = [("First case, 28 lights", [sp(p) for p in J["base"]["equal"]], O), ("Gem case, 42 lights", [sp(p) for p in J["final5"]["equal"]], B), ("The same, tuned per light", [sp(J["final5"][n]) for n in V], A)]
for i, (l, y, c) in enumerate(G):
    x = np.arange(3) + (i - 1) * .26; a.bar(x, y, .24, color=c, label=l)
    for u, v in zip(x, y): a.annotate(f"{v:.2f}", (u, v), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=9)
print("spread", [(g[0], [round(float(v), 2) for v in g[1]]) for g in G]); a.set_xticks(range(3), [v.capitalize() for v in V]); a.grid(axis="x", visible=False); a.set(title="Unevenness along the case (lower is better)", ylabel="spread / average", ylim=(0, 1.05)); a.legend(loc="upper right", ncol=1, fontsize=9, bbox_to_anchor=(1.0, 1.02)); a.set_xlim(-.5, 3.3); save(f, "light-evenness")

# how many ion pairs start a count
from matplotlib.colors import LinearSegmentedColormap, LogNorm
TR = json.load(open("tracks.json")); W_ION = 36.; f, a = fig(); bins = np.logspace(0, 3, 28)
for (k, l), c in zip((("gamma", "Cs-137 gamma"), ("beta", "1.2 MeV beta"), ("muon", "4 GeV muon")), (B, O, A)):
    n = np.array(TR[k]["ev"]) / W_ION; h, _ = np.histogram(np.clip(n, 1, 999), bins); a.stairs(100 * h / len(n), bins, color=c, lw=2, label=f"{l}: half of counts start with {np.median(n):.0f} pairs or fewer")
a.set_xscale("log"); a.set(title="Ion pairs left in the gas by one count (Geant4)", xlabel="ion pairs", ylabel="% of counts", xlim=(1, 1000), ylim=(0, None)); a.set_xticks([1, 10, 100, 1000], ["1", "10", "100", "1000"]); a.legend(loc="upper right", fontsize=9); save(f, "ion-pairs")

# fields and heat
Z = np.load("fields.npz"); BLUE = LinearSegmentedColormap.from_list("b", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]); HEAT = LinearSegmentedColormap.from_list("o", ["#fff4ec", "#fbc3a0", "#f47230", "#b8410c", "#6b2203"])
def bar(f, m, a, t, **k): c = f.colorbar(m, ax=a, shrink=.85, pad=.02, **k); c.set_label(t); c.outline.set_visible(False); return c
f, a = fig(h=4.6); y, z = Z["mag_y"], Z["mag_z"]; m = a.pcolormesh(y, z, Z["mag_b"] * 1e3, norm=LogNorm(1, 1000), cmap=BLUE, rasterized=True); a.streamplot(y, z, Z["mag_by"], Z["mag_bz"], color=INK, linewidth=.6, arrowsize=.7, density=1.3); a.axvline(15.7, color=O, lw=1.5, ls=(0, (4, 3))); a.annotate("where two cases meet", (15.7, 10.2), xytext=(6, 0), textcoords="offset points", fontsize=9, va="center", bbox=dict(fc="white", ec="none", pad=1.5))
for c in (14.15, 17.25): a.add_patch(plt.Rectangle((c - 1, .1), 2, 4, fc="none", ec=INK, lw=1.5))
c = bar(f, m, a, "mT"); c.set_ticks([1, 10, 100, 1000], labels=["1", "10", "100", "1000"]); a.set_aspect("equal"); a.grid(False); a.set(title="Magnetic field of two facing magnets (cut through their middle)", xlabel="mm across the cases", ylabel="mm above the board", xlim=(5, 26), ylim=(-6, 11)); save(f, "magnet-field")
f, a = fig(h=5.4); y, z = Z["el_y"], Z["el_z"]; m = a.pcolormesh(y, z, Z["el_e"].T, norm=LogNorm(1, 400), cmap=BLUE, rasterized=True); a.contour(y, z, Z["el_u"].T, levels=[50, 100, 150, 200, 250, 300, 350], colors=INK, linewidths=.5)
a.add_patch(plt.Rectangle((-15.7, -1.6), 31.4, 1.6, fc="none", ec=MUTE, lw=1)); a.add_patch(plt.Circle((0, 6.9), 5.05, fc="none", ec=INK, lw=2)); a.add_patch(plt.Circle((0, 6.9), .75, fc=INK)); a.add_patch(plt.Rectangle((-8.5, 0), 2.5, .4, fc=O, ec="none"))
for t, p, q in (("anode rod, 400 V", (0, 6.9), (6.5, 16)), ("tube shell, 0 V", (-3.6, 10.5), (-14, 16)), ("400 V pads", (-7.3, .3), (-14.8, 6)), ("board", (12, -.8), (11, -5.5))): a.annotate(t, p, xytext=q, fontsize=9, arrowprops=dict(arrowstyle="-", color=INK, lw=.8), bbox=dict(fc="white", ec="none", pad=1.5))
c = bar(f, m, a, "V per mm"); c.set_ticks([1, 10, 100], labels=["1", "10", "100"]); a.set_aspect("equal"); a.grid(False); a.set(title="Electric field across the tube and board (air breaks down near 3000 V per mm)", xlabel="mm across the board (400 V side on the left)", ylabel="mm above the board", ylim=(-8.9, 18.9)); save(f, "electric-field")
f, ax = plt.subplots(3, 1, figsize=(9, 7.6), sharex=True); top = max(Z["t_" + n].max() for n in ("muon3", "usb", "fault"))
for a, n, t in zip(ax, ("muon3", "usb", "fault"), ("Powered by Muon3, lights off", "On USB, all lights full", "Fault: full drive into the limiter diode")): T = Z["t_" + n]; m = a.pcolormesh(Z["t_x"], Z["t_y"], T.T, cmap=HEAT, vmin=0, vmax=top, rasterized=True); a.set_aspect("equal"); a.grid(False); a.set(title=f"{t}: {T.max():.1f} °C above the room at the hottest spot", ylabel="mm"); i = np.unravel_index(T.argmax(), T.shape); a.plot(Z["t_x"][i[0]], Z["t_y"][i[1]], "+", color=INK, ms=9)
ax[2].set_xlabel("mm along the board"); f.tight_layout(); c = f.colorbar(m, ax=ax, shrink=.7, pad=.02); c.set_label("°C above the room"); c.outline.set_visible(False); f.savefig(f"{OUT}/sim-heat.png", dpi=160, facecolor="white", bbox_inches="tight"); plt.close(f)

# harmonics of the switching
w = wave("cycle"); t = (w[0] - w[0][0]) * 1e-3; n = 4096; g = np.arange(n) / n * 50e-6; f, a = fig()
for y, c, l in ((w[3], B, "switch voltage (V)"), (w[2] * 1e3, O, "inductor current (mA)")): h = 2 * np.abs(np.fft.rfft(np.interp(g, t, y))) / n; k = np.arange(1, 251); a.plot(k * .02, h[k], color=c, lw=1.6, label=l)
a.set(title="Harmonics of the 20 kHz switching, up to 5 MHz", xlabel="MHz", ylabel="amplitude of each harmonic", xscale="log", yscale="log", xlim=(.02, 5)); a.set_xticks([.02, .1, 1, 5], ["0.02", "0.1", "1", "5"]); a.legend(); save(f, "harmonics")
