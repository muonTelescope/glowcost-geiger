"""G-code -> the printed plastic as a mesh. Every extrusion becomes a bead with its sliced width and height, all beads are merged on a fine grid, and the gaps between them stay as air.
blender -b --factory-startup --python beads.py -- cradle.gcode OUT.npz [grid xy] [grid z] [cut: keep only x above this]     vertices in mm: x along the tube, z above the underside of the cover
FUSE: how far each bead swells into its neighbours, mm. 0.012 leaves most of the hairline gaps between solid-infill beads open, which is what makes a real print cloudy; 0.03 closes them, as in clear cast plastic."""
import os, re, sys, time, numpy as np, openvdb      # both come with Blender
sys.argv = sys.argv[sys.argv.index("--"):]; T = time.time(); FUSE = float(os.environ.get("FUSE", .012)); SRC, OUT = sys.argv[1:3]; GX = float(sys.argv[3]) if len(sys.argv) > 3 else .1; GZ = float(sys.argv[4]) if len(sys.argv) > 4 else .0667
x = y = z = 0.; w, h, kind = .45, .2, ""; S = []; on = False; vol = 0
for l in open(SRC):
    if l[0] == ";":
        if l.startswith(";TYPE:"): kind = l[6:].strip(); on = kind != "Custom"
        elif l.startswith(";WIDTH:"): w = float(l[7:])
        elif l.startswith(";HEIGHT:"): h = float(l[8:])
        continue
    if l[:3] in ("G1 ", "G0 "):
        d = {m[0]: float(m[1]) for m in re.findall(r"([XYZEF])(-?[\d.]+)", l)}; nx, ny = d.get("X", x), d.get("Y", y); z = d.get("Z", z)
        if on and d.get("E", 0) > 0 and (nx, ny) != (x, y): S.append((x, y, nx, ny, z, w, h)); vol += d["E"] * np.pi * 1.75 ** 2 / 4
        x, y = nx, ny
S = np.array(S); S[:, [0, 2]] -= 125; S[:, [1, 3]] -= 110; lo = np.minimum(S[:, :2].min(0), S[:, 2:4].min(0)) - .6; hi = np.maximum(S[:, :2].max(0), S[:, 2:4].max(0)) + .6; print(len(S), "extrusions,", round(vol), "mm3 of plastic, x", lo[0].round(1), hi[0].round(1), "y", lo[1].round(1), hi[1].round(1), "top", S[:, 4].max())
N = [int(np.ceil((hi[0] - lo[0]) / GX)) + 1, int(np.ceil((hi[1] - lo[1]) / GX)) + 1, int(np.ceil((S[:, 4].max() + .4) / GZ)) + 1]; F = np.full(N, .3, np.float32); Z0 = -.2
for x0, y0, x1, y1, zt, w, h in S:
    r = h / 2 + FUSE; c = max(w / 2 - h / 2, 0); m = w / 2 + .15; a0, a1 = int((min(x0, x1) - m - lo[0]) / GX), int((max(x0, x1) + m - lo[0]) / GX) + 2; b0, b1 = int((min(y0, y1) - m - lo[1]) / GX), int((max(y0, y1) + m - lo[1]) / GX) + 2; zc = zt - h / 2; k0, k1 = max(int((zc - r - .12 - Z0) / GZ), 0), int((zc + r + .12 - Z0) / GZ) + 2
    X = lo[0] + GX * np.arange(a0, a1)[:, None] - x0; Y = lo[1] + GX * np.arange(b0, b1)[None] - y0; dx, dy = x1 - x0, y1 - y0; t = np.clip((X * dx + Y * dy) / (dx * dx + dy * dy), 0, 1); q = np.maximum(np.hypot(X - t * dx, Y - t * dy) - c, 0)[:, :, None]; dz = Z0 + GZ * np.arange(k0, k1) - zc
    V = F[a0:a1, b0:b1, k0:k1]; np.minimum(V, np.hypot(q, dz[None, None, :V.shape[2]]) - r, out=V)
print("grid", N, f"filled {(F < 0).sum() * GX * GX * GZ:.0f} mm3, {time.time()-T:.0f} s"); CUT = float(sys.argv[5]) if len(sys.argv) > 5 else None
if CUT is not None: F[:int(round((CUT - lo[0]) / GX))] = .3
g = openvdb.FloatGrid(.3); g.copyFromArray(F); v, f = g.convertToQuads(0.); v = v * [GX, GX, GZ] + [lo[0], lo[1], Z0]; print(len(f), "quads", f"{time.time()-T:.0f} s"); 
K = 4; A = np.minimum.reduceat(np.minimum.reduceat(np.minimum.reduceat(F, range(0, N[0], K), 0), range(0, N[1], K), 1), range(0, N[2], K), 2) < 0; A = np.pad(A, 2)      # outside faces: air reached from around and above, not through the bottom or the infill
def grow(M): Q = M.copy(); Q[1:] |= M[:-1]; Q[:-1] |= M[1:]; Q[:, 1:] |= M[:, :-1]; Q[:, :-1] |= M[:, 1:]; Q[:, :, 1:] |= M[:, :, :-1]; Q[:, :, :-1] |= M[:, :, 1:]; return Q
W = grow(A); W[:, :, :3] = True; O = np.zeros_like(W); O[0] = O[-1] = O[:, 0] = O[:, -1] = O[:, :, -1] = True; O &= ~W; c = 0
while O.sum() != c: c = O.sum(); O = grow(O) & ~W
O = grow(grow(O)); q = v[f].mean(1); idx = ((q - [lo[0], lo[1], Z0]) / [GX * K, GX * K, GZ * K]).astype(int) + 2; outer = O[tuple(np.clip(idx[:, i], 0, O.shape[i] - 1) for i in range(3))]; print(f"{outer.mean():.0%} of the surface is outside, {time.time()-T:.0f} s")
np.savez(OUT, v=v.astype(np.float32), f=f.astype(np.int32), outer=outer)
