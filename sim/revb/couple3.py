"""Do the charlieplexed lights beside the tube upset the pulse input?  Worst line: its share of the row nearest the tube, 3.3 V edges, against the supply's switching (couple2.py)."""
from couple2 import P, per_mm
from pulse import run
from multiprocessing import Pool
# (side offset mm, width mm, height mm): the near row (8.3 mm away) and the far row (12.3 mm)
if __name__ == "__main__":
    with Pool(8) as p: hv = sum(c * q[4] for q, c in zip(P, p.map(per_mm, [q[1:4] for q in P]))); near, far = p.map(per_mm, [(-8.3, .8, .45), (12.3, .8, .45)])
    ends = 12 * 3.4                              # a line touches 12 of the 84 LED ends, each with up to 3.4 mm of copper
    led = near * ends * 17 / 34 + far * ends * 17 / 34; allnear = near * ends
    print(f"supply {hv:.4f} pF, one light line {led:.4f} pF, if every end were in the near row {allnear:.4f} pF")
    print(f"charge per edge: supply at 140 V {hv*140:.2f}, light line at 3.3 V {led*3.3:.3f}, worst {allnear*3.3:.3f} (pF V)")
