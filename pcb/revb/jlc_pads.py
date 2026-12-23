"""Reads the pads and pin names of every part in circuit.py from EasyEDA into jlc_pads.json (mm, y down)."""
import json, subprocess, time, circuit as C
def get(lc):
    for t in range(4):
        try: return lc, json.loads(subprocess.run(["curl", "-s", "-m", "15", f"https://easyeda.com/api/products/{lc}/components?version=6.4.19.5"], capture_output=True).stdout)["result"]
        except Exception: time.sleep(45)
    return lc, None
out = json.load(open("jlc_pads.json")) if __import__("os").path.exists("jlc_pads.json") else {}
for lc, r in map(get, sorted({p["lcsc"] for p in C.PARTS if p["lcsc"]} - set(out))):
    if not r: print("missing", lc); continue
    pads = [s.split("~") for s in r["packageDetail"]["dataStr"]["shape"] if s.startswith("PAD")]; pins = {}
    for s in r["dataStr"]["shape"]:
        if s.startswith("P~"): q = s.split("^^"); pins[q[4].split("~")[4]] = q[3].split("~")[4]
    h = r["packageDetail"]["dataStr"]["head"]; ox, oy = float(h["x"]), float(h["y"])      # the part's own origin on EasyEDA's canvas
    out[lc] = dict(pads=[[q[8], round((float(q[2]) - ox) * .254, 3), round((float(q[3]) - oy) * .254, 3)] for q in pads], pins=pins); json.dump(out, open("jlc_pads.json", "w")); time.sleep(6)      # slowly: EasyEDA refuses bursts
print(len(out), "parts")
