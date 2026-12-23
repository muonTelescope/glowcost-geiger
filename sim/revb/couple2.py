"""Coupling from the switching nodes, as laid out on the narrow board, to the tube shell. Each piece: sideways offset, width, height above the board, length (mm). The tube axis is 6.9 mm above the board, with no plastic between it and the parts. Then the noise it makes at the pulse pin."""
import numpy as np, subprocess, sys
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
h = .15; X = np.arange(-14, 16 + h / 2, h); Z = np.arange(-1.65, 18 + h / 2, h); nx, nz = len(X), len(Z); XX, ZZ = np.meshgrid(X, Z, indexing="ij"); idx = np.arange(nx * nz).reshape(nx, nz); r2 = XX ** 2 + (ZZ - 6.9) ** 2
EPS = np.where(ZZ < 0, 4.4, 1.); ex = (EPS[1:] + EPS[:-1]) / 2; ez = (EPS[:, 1:] + EPS[:, :-1]) / 2
def per_mm(p):
    off, w, t = p; shell = r2 <= 25; tr = (abs(XX - off) <= w / 2 + 1e-6) & (ZZ > -h / 2) & (ZZ <= t + h / 2); fix = (shell | tr | (ZZ <= -1.6)).ravel(); v = np.where(tr, 1., 0.).ravel(); r, c, d = [], [], []; dg = np.zeros(nx * nz)
    for a, b, e in ((idx[:-1].ravel(), idx[1:].ravel(), ex.ravel()), (idx[:, :-1].ravel(), idx[:, 1:].ravel(), ez.ravel())): r += [a, b]; c += [b, a]; d += [-e, -e]; np.add.at(dg, a, e); np.add.at(dg, b, e)
    M = coo_matrix((np.concatenate(d + [dg]), (np.concatenate(r + [idx.ravel()]), np.concatenate(c + [idx.ravel()])))).tocsr(); v[~fix] = spsolve(M[~fix][:, ~fix], -(M[~fix][:, fix] @ v[fix])); return -(M @ v)[shell.ravel()].sum() * 8.854e-3
P = [("L1 switching half", 7.2, 2.5, 2.7, 1.8), ("SW track round Q1", 9.55, .8, 0, 3), ("Q1 collector", 7.5, 1, 1, 3), ("D4 anode", 7.55, .8, .8, 2.5), ("C6 SW end", 9.4, 1.2, 1.3, 2.5), ("P2", 9.53, 1.2, 1.3, 8.5), ("P2 at diodes", 7.6, .6, .8, 2.5), ("P3", 9.53, 1.2, 1.3, 4.5), ("P3 at diodes", 7.6, .6, .8, 2.5)]
if __name__ == "__main__":
    from multiprocessing import Pool
    with Pool(8) as p: C = p.map(per_mm, [q[1:4] for q in P])
    tot = 0
    for q, c in zip(P, C): tot += c * q[4]; print(f"{q[0]:20s} {c*q[4]:.4f} pF")
    print(f"total {tot:.3f} pF"); from pulse import run
    for k in (1, 2, 4): r = run(.5e-9, tot * k * 1e-12); print(f"coupling x{k}: noise {r['noise']:.2f} V at the pin, 0.5 nC pulse {r['vpin']:.2f} V")
