"""Capacitance per mm from a 134 V switching trace on the board to the tube's metal shell above it (2D field solve, ground plane under the board).
Columns: tube axis height above the board, trace centre sideways offset, trace width -> pF per mm of trace. Dielectrics: FR4 4.4, print and air 1."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
h = .2; X = np.arange(-16, 16 + h / 2, h); Z = np.arange(-1.6, 22 + h / 2, h); nx, nz = len(X), len(Z); XX, ZZ = np.meshgrid(X, Z, indexing="ij")
def solve(axis, off, w):
    shell = XX ** 2 + (ZZ - axis) ** 2 <= 25; tr = (abs(XX - off) <= w / 2 + 1e-6) & (abs(ZZ) < h / 2); gnd = ZZ <= -1.6 + 1e-6; fix = shell | tr | gnd; v = np.where(tr, 1., 0.)
    ez = np.where(Z[:-1] + h / 2 < 0, 4.4, 1.); idx = np.arange(nx * nz).reshape(nx, nz); r, c, d = [], [], []; diag = np.zeros((nx, nz))
    ex = np.where(Z < -h / 2, 4.4, np.where(abs(Z) < h / 2, 2.7, 1.)); ex = np.broadcast_to(ex, (nx - 1, nz)); ezz = np.broadcast_to(ez, (nx, nz - 1))
    for a, b, e in ((idx[:-1], idx[1:], ex), (idx[:, :-1], idx[:, 1:], ezz)): r += [a.ravel(), b.ravel()]; c += [b.ravel(), a.ravel()]; d += [-e.ravel()] * 2; np.add.at(diag.reshape(-1), a.ravel(), e.ravel()); np.add.at(diag.reshape(-1), b.ravel(), e.ravel())
    M = coo_matrix((np.concatenate(d + [diag.ravel()]), (np.concatenate(r + [idx.ravel()]), np.concatenate(c + [idx.ravel()])))).tocsr(); f = fix.ravel(); V = v.ravel().copy(); V[~f] = spsolve(M[~f][:, ~f], -(M[~f][:, f] @ V[f])); q = M @ V
    return -q[shell.ravel()].sum() * 8.854e-3 
if __name__ == "__main__":
    from multiprocessing import Pool
    J = [(a, o, w) for a in (6.2, 8., 10., 12.) for o in (0, 4, 6, 9, 12) for w in (1., 2.)]
    with Pool(8) as p:
        for j, c in zip(J, p.starmap(solve, J)): print(*j, f"{c:.4f}")
