#!/usr/bin/env python3
"""Writes lights.h: which chip pins light each LED, from pcb/revb/circuit.py."""
import os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/../../pcb/revb"); sys.path.insert(0, "."); sys.dont_write_bytecode = True
import circuit as c
PIN = {2: ("PA", 0), 3: ("PA", 1), 4: ("PA", 2), 11: ("PB", 1), 12: ("PB", 3), 13: ("PB", 11), 15: ("PB", 12)}      # QFN20 pin to port
k = sorted(c.CP); assert set(c.CP.values()) == set(PIN) and len(c.LEDS) == 42 and len(set(c.LEDS)) == 42
o = ["/* Written by lights.py from pcb/revb/circuit.py. Do not edit. */", "static const struct { uint8_t port, pin; } line[7] = {" + ", ".join("{%s, %d}" % PIN[c.CP[x]] for x in k) + "};      /* LED_" + k[0] + " to LED_" + k[-1] + " */"]
o.append("static const uint8_t light[LEDS] = {" + ", ".join("0x%d%d" % (k.index(a), k.index(b)) for a, b in c.LEDS) + "};      /* line driven high, line driven low */")
open("../../firmware/revb/lights.h", "w").write("\n".join(o) + "\n")
import json
x = [p[0] for p in json.load(open("../../cad/revb/leds.json"))]; assert len(x) == 42
open("../../firmware/revb/ledpos.h", "w").write("/* Written by lights.py from cad/revb/leds.json. How far along the board each light sits, 0 to 255 from the USB end. */\nstatic const uint8_t ledx[LEDS] = {" + ", ".join(str(round((v - min(x)) / (max(x) - min(x)) * 255)) for v in x) + "};\n")
