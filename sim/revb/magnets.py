"""Eight optional 5 x 3 mm N42 disc magnets in the base: field on the tube's axis and pull on a steel sheet.   ./ch.sh magnets.py
Discs as sheets of magnetic charge (Br 1.3 T); a thick flat steel sheet mirrors them. Neighbours alternate up and down."""
import numpy as np
Br, R, T = 1.3, 2.5, 3.0; AXIS = 13.7; GAP = .7      # mm: tube axis above the underside; plastic 0.6 + 0.1 play
n = 40; u = ((np.arange(n) + .5) / n - .5) * 2 * R; X, Y = np.meshgrid(u, u); k = X**2 + Y**2 < R * R; X, Y = X[k], Y[k]; q = Br * np.pi * R * R / k.sum() / (4 * np.pi)      # T mm2 a point
M = [(x, y, 1 if (i + j) % 2 else -1) for i, x in enumerate((-36.5, -12, 12, 36.5)) for j, y in enumerate((-10, 10))]
def field(P, steel):
    B = np.zeros_like(P)
    for x, y, s in M:
        S = [(GAP, -s), (GAP + T, s)]; S += [(-z, -c) for z, c in S] if steel else []
        for z, c in S: d = P[:, None] - np.stack([x + X, y + Y, np.full(X.shape, z)], -1); B += c * q * (d / np.linalg.norm(d, axis=-1)[..., None] ** 3).sum(1)
    return B
L = np.linspace(-45, 45, 181); A = np.stack([L, 0 * L, 0 * L + AXIS], -1)
for steel in (0, 1): b = np.linalg.norm(field(A, steel), axis=1) * 1e3; print("tube axis,", "on steel" if steel else "in air  ", f"highest {b.max():.2f} mT, mean {b.mean():.2f} mT")
f = 0      # pull: charge sheets on their mirror images
for a, sa in ((GAP, -1), (GAP + T, 1)):
    for b, sb in ((GAP, 1), (GAP + T, -1)): d = np.stack([X[:, None] - X, Y[:, None] - Y, np.full((X.size, X.size), a + b)], -1); f += -sa * sb * (d[..., 2] / np.linalg.norm(d, axis=-1) ** 3).sum() * q * q * 4 * np.pi / (4e-7 * np.pi) * 1e-6
print(f"pull on thick flat steel through {GAP} mm: {f:.2f} N a magnet, {8 * f:.1f} N for eight (the counter weighs about 0.5 N)")
v = 5e4; print(f"force on a drifting electron at {v:.0e} m/s in 10 mT is {v * .01:.0f} V/m, against 4.3e4 V/m at the tube wall and more further in, from the tube's own voltage")
