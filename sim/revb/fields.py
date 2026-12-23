"""Electric field across the board and tube, and board temperature. ./fields.sh runs it on chimera -> fields.npz (charts) and fields.txt.
Both are estimates from simple models; the assumptions are in the comments."""
import json, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
S = {}; txt = []; say = lambda *a: txt.append(" ".join(map(str, a)))
def solve(k, fixed, value, src=None, sink=None):      # div(k grad u) = sink u - src on a square grid; k per cell, harmonic mean between cells
    n = k.size; idx = np.arange(n).reshape(k.shape); r, c, d = [], [], []; dg = np.zeros(n) if sink is None else sink.ravel().astype(float).copy()
    for a, b, p, q in ((idx[:-1], idx[1:], k[:-1], k[1:]), (idx[:, :-1], idx[:, 1:], k[:, :-1], k[:, 1:])): w = (2 * p * q / (p + q)).ravel(); a, b = a.ravel(), b.ravel(); r += [a, b]; c += [b, a]; d += [-w, -w]; np.add.at(dg, a, w); np.add.at(dg, b, w)
    M = coo_matrix((np.concatenate(d + [dg]), (np.concatenate(r + [idx.ravel()]), np.concatenate(c + [idx.ravel()])))).tocsr(); u = value.astype(float).ravel(); fr = ~fixed.ravel(); rhs = (np.zeros(n) if src is None else src.ravel()) - (M[:, ~fr] @ u[~fr] if (~fr).any() else 0); u[fr] = spsolve(M[fr][:, fr], rhs[fr]); return u.reshape(k.shape)

# --- electric field, cross-section where the 400 V diode sits (x = +3): long conductors assumed, so real fields at corners are higher
h = .1; y, z = np.arange(-15.7, 15.7 + h / 2, h), np.arange(-9, 19, h); Y, Z = np.meshgrid(y, z, indexing="ij"); rr = np.hypot(Y, Z - 6.9); eps = np.where((Z < 0) & (Z >= -1.6), 4.4, 1.)
V, fx = np.zeros(Y.shape), np.zeros(Y.shape, bool)
def metal(m, v): V[m] = v; fx[m] = True
metal((rr >= 4.95) & (rr <= 5.12), 0); metal(rr <= .75, 400); metal((abs(Z) < h / 2) & (Y > -3.2), 0); metal((abs(Z + 1.6) < h / 2), 0); metal((Y > -8.5) & (Y < -6.0) & (Z >= 0) & (Z < .35), 400)      # shell, anode, ground on top and underneath, 400 V pads of the limiter diode
edge = np.zeros_like(fx); edge[[0, -1]] = edge[:, [0, -1]] = True; metal(edge & ~fx, 0); eps = np.where((Z > 14.2) | (Z < -6.8), 1., eps)      # grounded box round the case: slightly pessimistic
u = solve(eps, fx, V); Ey, Ez = np.gradient(u, h); E = np.hypot(Ey, Ez); E[fx] = np.nan; gas = rr < 4.85; air = (rr > 5.3) & (Z > .5)
S.update(el_y=y, el_z=z, el_u=u, el_e=E); out = lambda m: np.nanmax(np.where(m, E, np.nan))
say(f"electric field: at the anode {400/np.log(4.95/.75)/.75:.0f} V/mm (cylinder formula; grid {out(gas):.0f}); highest in the air above the board {out(air):.0f} V/mm; between the 400 V pads and the shell about {np.nanmax(np.where((Y>-6)&(Y<-3)&(Z>1)&(Z<4)&(rr>5.3),E,np.nan)):.0f} V/mm; air breaks down near 3000 V/mm")

# --- temperature: board as a sheet, 0.5 mm grid, copper spreading plus loss to the room through the case
h = .5; x, y = np.arange(-59.5, 59.6, h), np.arange(-15.5, 15.6, h); X, Yb = np.meshgrid(x, y, indexing="ij"); cu, fr = 390 * 35e-6, .3 * 1.6e-3      # W/K; copper derated to 60 % because tracks cut it up
kt = fr + cu * .6 * (.85 + .8 * ~((Yb < -3.2) & (X > -26) | (X > 39.5)))      # no ground pour on top round the 400 V parts
U = 1 / (1 / 7.5 + .01 + 1 / 9) + 1 / (1 / 7.2 + .006 + 1 / 9)               # W/m2K up through air and the 2 mm thin cover, and down through 4 mm of air and the 1.2 mm base: still air, no fan
U1 = json.load(open("bodies.json")); box = {r[0]: r[1:5] for r in U1}
box = {k: (a, b, -d, -c) for k, (a, b, c, d) in box.items()}
def heat(src):
    q_ = np.zeros(X.shape)
    for ref, w in src.items():
        refs = [r for r in box if r.rstrip("0123456789") == ref] if ref == "LED" else ref.split("+")
        for r in refs: a, b, c, d = box[r]; m = (X >= a - .3) & (X <= b + .3) & (Yb >= c - .3) & (Yb <= d + .3); q_[m] += w / len(refs) / m.sum()
    return solve(kt, np.zeros(X.shape, bool), np.zeros(X.shape), q_, np.full(X.shape, U * (h * 1e-3) ** 2)), sum(src.values())
# watts. Controller: 48 MHz run current from the data sheet. Supply: 4 mA at 3.3 V in, of which 8 mW ends in the two resistor chains. Lights: 7 lines of 6 through 100 ohm each way, 1.86 mA each, 90 % duty.
MCU = float(sys.argv[1]) * 3.3e-3; chain = "+".join(f"R{i}" for i in (*range(10, 14), *range(15, 24))); led, res = .010 * 2.0, .010 * 1.3; hvs = {"Q1": .0026, "L1": .0026, chain: .008}
A = {"U1": MCU, **hvs}; ic = MCU / 3.3 + .004 + .010; Bc = {"U1": MCU, **hvs, "LED": led, "R1+R2+R3+R4+R5+R6+R30": res, "U2": 1.7 * ic}      # on USB the regulator drops 5 V to 3.3 V
Fc = {"U1": MCU, "Q1": .012, "L1": .012, chain: .012, "D9": .038}             # sense broken and firmware ignoring it: full drive into the limiter diode
for n, src in (("muon3", A), ("usb", Bc), ("fault", Fc)): t, w = heat(src); S["t_" + n] = t; i = np.unravel_index(t.argmax(), t.shape); say(f"heat, {n}: {w*1e3:.0f} mW, hottest {t.max():.1f} K above the room at x {x[i[0]]:.0f} y {y[i[1]]:.0f}, average {t.mean():.1f} K; energy check {t.sum()*U*(h*1e-3)**2/w:.3f}")
S.update(t_x=x, t_y=y); np.savez_compressed("fields.npz", **S); open("fields.txt", "w").write("\n".join(txt) + "\n"); print("\n".join(txt), file=sys.stderr)
