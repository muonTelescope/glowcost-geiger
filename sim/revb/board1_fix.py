"""Ways to 400 V for a board with 70 ohm in series with the inductor (board1.py). Output current in uA; both chains need 20, one chain 10. python3 board1_fix.py"""
from board1 import *
G = [(400, 20, 20), (400, 30, 20), (400, 30, 24), (400, 36, 20), (400, 40, 18), (380, 30, 20), (360, 30, 20)]
S = "70 ohm in series"
V = {"70 ohm": ({}, 3.25), "70 ohm, 3.0 V rail": ({}, 3.0), "50 ohm": (dict(dcr=50), 3.25), "50 ohm, 3.0 V rail": (dict(dcr=50), 3.0), "30 ohm, 3.0 V rail": (dict(dcr=30), 3.0), "70 ohm, base R 330": (dict(rb=330), 3.25), "18 ohm, base R 330": (dict(rb=330, dcr=18), 3.25)}
if __name__ == "__main__":
    print(" " * 22 + " ".join(f"{h}V{f}k{t:g}".rjust(10) for h, f, t in G))
    with Pool(8) as P: r = P.starmap(one, [((S, p), *V[v]) for v in V for p in G], chunksize=1)
    for i, v in enumerate(V): print(f"{v:22s}" + " ".join(f"{x:10.1f}" for x in r[i * len(G):(i + 1) * len(G)]))
