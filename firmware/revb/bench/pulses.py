"""Log every tube pulse to a CSV file: time, time since the one before, length and, for most, the shape.   python3 pulses.py FILE.csv SECONDS [--check]
Does not touch the 400 V supply. --check makes the board send itself a test pulse five times a second (needs the supply off)."""
import csv, glob, os, re, sys, time, tty
NAME, SECS, CHECK = sys.argv[1], float(sys.argv[2]), "--check" in sys.argv
P = glob.glob("/dev/cu.usbmodem*") or glob.glob("/dev/ttyACM*") or sys.exit("no board"); F = os.open(P[0], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK); tty.setraw(F)
say = lambda c: os.write(F, c.encode() + b"\r"); buf, shape, rows, t0, nxt = b"", {}, [], time.time(), 0
say("stream 1")
try:
    while time.time() < t0 + SECS:
        if CHECK and time.time() > nxt: nxt = time.time() + .2; say("check")
        try: buf += os.read(F, 4096)
        except BlockingIOError: time.sleep(.002)
        *lines, buf = buf.split(b"\n")
        for l in lines:
            l = l.decode(errors="replace").strip()
            if m := re.fullmatch(r"w=(\d+) lag=(\d+) took=\d+ ([0-9a-f]{96})", l): shape = {int(m[1]): (int(m[2]) / 4, m[3])}
            elif m := re.fullmatch(r"p=(\d+) gap=(\d+) width=([\d.]+)", l): rows.append([*map(float, m.groups()), *shape.get(int(m[1]), ("", ""))])
finally: say("stream 0")
with open(NAME, "w", newline="") as f: w = csv.writer(f); w.writerow(["ms", "gap_us", "width_us", "shape_starts_us", "shape_hex_1.42us_steps_3.3V_is_ff"]); w.writerows(rows)
W = sorted(r[2] for r in rows); print(len(rows), "pulses,", sum(r[4] != "" for r in rows), "with a shape", *(["; length", W[0], "to", W[-1], "us, middle", W[len(W) // 2]] if W else []))
