"""Measure the 400 V supply of a real board over USB. HIGH VOLTAGE: no tube, bare board on something that does not conduct, hands off.
python3 bench.py FOLDER rates|curves|hold [--dry]     needs the diagnostic firmware (make diag) for rates and curves.
All 42 lights flash for 10 s first. The supply is switched off at the end, on Ctrl-C and on any error. All voltages are the board's own reading."""
import csv, glob, os, signal, sys, time, tty
OUT, WHAT, DRY = sys.argv[1], sys.argv[2], "--dry" in sys.argv; os.makedirs(OUT, exist_ok=True)
P = glob.glob("/dev/cu.usbmodem*") or sys.exit("no board"); F = os.open(P[0], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK); tty.setraw(F); B = b""
def ask(c, t=.5):
    global B; os.write(F, c.encode() + b"\r"); e = time.time() + t
    while time.time() < e:
        try: B += os.read(F, 4096)
        except BlockingIOError: time.sleep(.0005)
        while b"\n" in B:
            l, B = B.split(b"\n", 1)
            if not l.startswith(b"s="): return l.decode().strip()
    raise SystemExit("no answer to " + c)
def must(c):
    r = ask(c)
    if r != "ok": raise SystemExit(f"{c}: {r}")
def snap():
    b = bytes.fromhex(ask("r 0 32").replace(" ", "")); g = lambda a, n: int.from_bytes(b[a:a + n], "little")
    return dict(t=time.time(), hv=g(10, 2) / 10, on=g(12, 2) / 48, vdd=g(18, 2), count=g(4, 4), status=b[2], fault=b[30])
def off():
    for _ in range(5):
        try:
            if ask("hv 0") == "ok": return
        except SystemExit: pass
def period(p):
    r = ask(f"t {p:x}").split()
    if len(r) != 8 or int(r[3], 16) != p - 1: raise SystemExit("needs the diagnostic firmware")
def target(v): d = round(v * 10); must(f"w 0x0e {d & 255} {d >> 8}")
def watch(v, secs, X):
    """Log for secs. Returns why it stopped early, or ''."""
    e = time.time() + (secs if not DRY else .1)
    while time.time() < e:
        s = snap(); X.append(s)
        if s["hv"] > v + 30: return "over"
        if s["fault"] or s["status"] & 2: return f"fault {s['fault']}"
        time.sleep(.004)
    return ""
def mean(X, k): return sum(x[k] for x in X) / len(X)
def save(name, head, rows): csv.writer(open(f"{OUT}/{name}.csv", "w")).writerows([head, *rows]); print(f"{OUT}/{name}.csv: {len(rows)} rows")
def bail(*_): raise KeyboardInterrupt
for s in (signal.SIGTERM, signal.SIGHUP): signal.signal(s, bail)
KHZ = lambda p: round(48000 / p, 2)
def rates():
    R = []
    for p in (2400, 2160, 1920, 1760, 1600, 1480, 1370, 1280, 1200, 1080, 960):
        X = []; period(p); target(400); go(); w = watch(400, 4, X); off(); cap = min(20, p * .6 / 48)
        if w == "over": raise SystemExit("over target")
        Y = [x for x in X if x["on"] >= 20 - .05 and not x["fault"]][-25:] or X[-25:]; R.append((KHZ(p), round(cap, 1), round(mean(Y, "hv"), 1), min(y["hv"] for y in Y), max(y["hv"] for y in Y), "reached" if not w else w)); print(*R[-1], flush=True); time.sleep(.15)
    save("rates", ["kHz", "on_limit_us", "hv_mean", "hv_min", "hv_max", "end"], R)
def curves():
    R = []
    for p in (2400, 1920, 1600, 1200):
        period(p); cap = min(20, p * .6 / 48); first = True
        for v in range(300, 401, 10):
            X = []; target(v)
            if first: go()
            w = watch(v, 2.0 if first else .8, X); first = False
            if w == "over": raise SystemExit("over target")
            Y = [x for x in X if x["t"] > X[-1]["t"] - .4]
            if w or mean(Y, "on") >= cap - .1 or mean(Y, "hv") < v - 3: break
            R.append((KHZ(p), v, round(mean(Y, "hv"), 1), round(mean(Y, "on"), 2), round(mean(Y, "vdd")))); print(*R[-1], flush=True)
        off(); time.sleep(.15)
    save("curves", ["kHz", "target", "hv", "on_us", "rail_mv"], R)
def hold():
    v = int(os.environ.get("VOLTS", 360)); X = []; target(v); marks = []
    if len((ask("t 640") or "").split()) != 8: print("normal firmware, its own switching rate")      # 640 hex: 30 kHz, whatever an earlier run left
    t0 = time.time(); go()
    for name, secs, led in (("dark", 32, "all 0"), ("lights", 12, "all 255"), ("dark again", 3, "all 0")):
        must(led); marks.append((round(time.time() - t0, 2), name)); w = watch(v, secs, X)
        if w: print("stopped:", w); break
    off(); toff = time.time(); marks.append((round(toff - t0, 2), "off")); e = toff + 4
    while time.time() < e: X.append(snap())
    save("hold", ["s", "hv", "on_us", "rail_mv", "count", "status", "fault"], [(round(x["t"] - t0, 4), x["hv"], round(x["on"], 2), x["vdd"], x["count"], x["status"], x["fault"]) for x in X]); save("hold_marks", ["s", "what"], marks)
    for (a, n), (b, _) in zip(marks, marks[1:]):
        Y = [x for x in X if max(a, 3) + .5 < x["t"] - t0 < b]
        if Y: print(n, "mean", round(mean(Y, "hv"), 1), "from", min(y["hv"] for y in Y), "to", max(y["hv"] for y in Y), "on", round(mean(Y, "on"), 1), "rail", round(mean(Y, "vdd")), "counts", Y[-1]["count"])
    for q in (200, 60, 10): print(f"below {q} V", next((round(x["t"] - toff, 2) for x in X if x["t"] > toff and x["hv"] < q), None), "s after off")
def go():
    if not DRY: must("hv 1")
try:
    off(); must("clear"); target(300)
    for i in range(20 if not DRY else 2): must("all 255" if i % 2 == 0 else "all 0"); time.sleep(.5)
    must("all 0"); globals()[WHAT]()
finally:
    off(); time.sleep(1.5); s = snap(); target(400); must("all 0"); print("OFF: supply bit", s["status"] & 1, "reads", s["hv"], "V")
