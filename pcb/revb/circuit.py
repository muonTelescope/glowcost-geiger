"""Rev B Geiger board (CH32X035 with USB-C, everything under the tube): the one source for the schematic, parts list and checks.   python3 circuit.py  checks it and prints cost."""
PARTS, _n = [], {"D": 2, "R": 6}
def add(ref, sym, fp, val, lcsc, conn, g):
    if ref[-1].isalpha(): _n[ref] = _n.get(ref, 0) + 1; ref += str(_n[ref])
    PARTS.append(dict(ref=ref, sym=sym, fp=fp, val=val, lcsc=lcsc, conn={str(k): v for k, v in conn.items()}, group=g)); return ref
bare = lambda ref: ref.startswith(("TP", "JP")) or ref == "J6"
R4, R8, C4, C6, C08 = "Resistor_SMD:R_0402_1005Metric", "Resistor_SMD:R_0805_2012Metric", "Capacitor_SMD:C_0402_1005Metric", "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
RES = {"100R": (R4, "C25076"), "1k": (R4, "C11702"), "5.1k": (R4, "C25905"), "10k": (R4, "C25744"), "100k": (R4, "C25741"), "120k": (R4, "C25750"), "1M": (R8, "C17514"), "10M": (R8, "C2933281")}
CAP = {"100n": (C4, "C1525"), "1u": (C4, "C52923"), "22u": (C6, "C59461"), "10n 1kV": (C08, "C565682")}
def r(v, a, b, g): return add("R", "Device:R", RES[v][0], v, RES[v][1], {1: a, 2: b}, g)
def c(v, a, b, g): return add("C", "Device:C", CAP[v][0], v, CAP[v][1], {1: a, 2: b}, g)
def d(a, k, g): return add("D", "Device:D", "Diode_SMD:D_SOD-323", "BAV21WS", "C7420334", {1: k, 2: a}, g)
def tp(net, g): return add("TP", "Connector:TestPoint", "TestPoint:TestPoint_Pad_D1.5mm", net, "", {1: net}, g)
def chain(v, n, a, b, mid, g):
    N = [a] + [f"{mid}{i}" for i in range(1, n)] + [b]
    for x, y in zip(N, N[1:]): r(v, x, y, g)

g = "mcu"     # I2C1 remap 3: SCL PC19, SDA PC18. These are also SWCLK and SWDIO, so the TC2030 pads debug on the same two lines.
CP = "ABCDEFG"; RL = dict(zip(CP, ("R1", "R2", "R3", "R4", "R5", "R6", "R30")))      # seven light lines drive 7 x 6 = 42 lights. PA5 (7) and PA7 (9), either side of the pulse input, stay unused on purpose, so nothing switches beside it
def walk():      # a ring of 42: every light sits between two lines, each ordered pair once, and each light's cathode line is the next one's anode line, so neighbours share a net
    import random; g = random.Random(1)
    while True:
        adj = {a: g.sample([b for b in CP if b != a], len(CP) - 1) for a in CP}; st, out = ["A"], []
        while st:
            if adj[st[-1]]: st.append(adj[st[-1]].pop())
            else: out.append(st.pop())
        out = out[::-1]
        if len(set(out[4:14])) == len(CP): return list(zip(out, out[1:]))      # all seven lines reach the lights near the controller, so each resistor can sit at its own light
LEDS = walk()
_x = {k: i for i in range(13, 3, -1) for k in [LEDS[i - 1][1]]}      # first joint of each line near the controller, left to right
CP = dict(zip(sorted(_x, key=_x.get), (2, 3, 4, 11, 12, 13, 15)))      # so the pins fan out to their resistors without crossing
add("U1", "revb:CH32X035F8U6", "Package_DFN_QFN:WQFN-20-1EP_3x3mm_P0.4mm_EP1.7x1.7mm", "CH32X035F8U6", "C42442062",
    {1: "3V3", 5: "HV_DRV", 6: "HV_SENSE", 8: "PULSE_IN", 10: "PULSE_MCU", 14: "SDA", 16: "SCL", 17: "USB_DM", 18: "USB_DP", 19: "ADDR0", 20: "ADDR1", 21: "GND", **{v: "LED_" + k for k, v in CP.items()}}, g)
c("1u", "3V3", "GND", g); c("100n", "3V3", "GND", g)
add("JP1", "Jumper:SolderJumper_2_Open", "Jumper:SolderJumper-2_P1.3mm_Open_TrianglePad1.0x1.5mm", "ADDR +1", "", {1: "ADDR0", 2: "GND"}, g)
add("JP2", "Jumper:SolderJumper_2_Open", "Jumper:SolderJumper-2_P1.3mm_Open_TrianglePad1.0x1.5mm", "ADDR +2", "", {1: "ADDR1", 2: "GND"}, g)
for k in CP: add(RL[k], "Device:R", RES["100R"][0], "100R", RES["100R"][1], {1: "LED_" + k, 2: "CP_" + k}, g)
for i, (a, k) in enumerate(LEDS): add(f"LED{i + 1}", "Device:LED", "LED_SMD:LED_0603_1608Metric", "RED", "C2286", {1: "CP_" + k, 2: "CP_" + a}, g)      # charlieplexed; two red drops in series exceed 3.3 V, so no ghosts
add("JP3", "Jumper:SolderJumper_2_Open", "Jumper:SolderJumper-2_P1.3mm_Open_TrianglePad1.0x1.5mm", "USB BOOT", "", {1: "USB_DP", 2: "BOOT_R"}, g); add("R29", "Device:R", *RES["1k"][:1], "1k", RES["1k"][1], {1: "3V3", 2: "BOOT_R"}, g)      # bridge it while plugging in USB to load firmware
r("1k", "PULSE_MCU", "PULSE_OUT", g); tp("PULSE_OUT", g); tp("GND", g); tp("SDA", g); tp("SCL", g); tp("3V3", g)
for ref in ("J1", "J2"): add(ref, "Connector_Generic_MountingPin:Conn_01x04_MountingPin", "Connector_JST:JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical", "I2C", "C160390", {1: "GND", 2: "3V3_MUON", 3: "SDA", 4: "SCL", "MP": "GND"}, "power")      # wired straight through, so boards chain
g = "power"   # USB feeds 3V3 through U2; Q2 cuts the I2C supply off while USB is present and D10 keeps it out of the USB port, so neither supply feeds the other
add("J3", "Connector:USB_C_Receptacle_USB2.0_16P", "revb:USB_C_16P_ShouHan", "USB-C", "C2765186",
    {**{p: "VBUS" for p in ("A4", "A9", "B4", "B9")}, **{p: "GND" for p in ("A1", "A12", "B1", "B12", "SH")}, "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM"}, g)
for ref, v, a, b in (("R26", "5.1k", "CC1", "GND"), ("R27", "5.1k", "CC2", "GND"), ("R28", "10k", "VBUS", "GND")): add(ref, "Device:R", RES[v][0], v, RES[v][1], {1: a, 2: b}, g)
add("D10", "Device:D_Schottky", "Diode_SMD:D_SOD-323", "B5819WS", "C7420331", {1: "LDO_IN", 2: "VBUS"}, g)
add("U2", "Regulator_Linear:XC6206PxxxMR", "Package_TO_SOT_SMD:SOT-23-3", "XC6206P332MR", "C5446", {1: "GND", 2: "3V3", 3: "LDO_IN"}, g)
for ref, n in (("C11", "LDO_IN"), ("C12", "3V3")): add(ref, "Device:C", CAP["1u"][0], "1u", CAP["1u"][1], {1: n, 2: "GND"}, g)
add("Q2", "Transistor_FET:AO3401A", "Package_TO_SOT_SMD:SOT-23", "AO3401A", "C15127", {1: "VBUS", 2: "3V3", 3: "3V3_MUON"}, g)
add("J6", "Connector_Generic:Conn_01x06", "Connector:Tag-Connect_TC2030-IDC-NL_2x03_P1.27mm_Vertical", "TC2030-NL", "", {1: "3V3", 2: "SDA", 4: "SCL", 5: "GND", 6: "PULSE_OUT"}, "mcu")      # programming, no part fitted. 3V3, SWDIO, SWCLK and GND sit where a Tag-Connect SWD cable has them
for i in range(4): add(f"H{i + 1}", "Mechanical:MountingHole_Pad", "revb:SMTSO-M3", "M3 nut", "C2915633", {1: "GND"}, "power")      # the case screws into these from above

g = "hv"      # sim/revb: 3-level boost multiplier. Drive is AC coupled, so a stuck pin gives one pulse, not a burnt inductor.
add("F1", "Device:Polyfuse", "Fuse:Fuse_1206_3216Metric", "nSMD010", "C70065", {1: "3V3", 2: "HV_VIN"}, g); c("22u", "HV_VIN", "GND", g)
add("L1", "Device:L", "revb:L_3225", "1mH", "C223235", {1: "HV_VIN", 2: "HV_SW"}, g)
c("100n", "HV_DRV", "HV_DC", g); r("1k", "HV_DC", "HV_B", g); d("GND", "HV_B", g); r("5.1k", "HV_B", "GND", g)
add("Q1", "Transistor_BJT:MMBTA42", "Package_TO_SOT_SMD:SOT-23", "MMBTA42", "C20069138", {1: "HV_B", 2: "GND", 3: "HV_SW"}, g)
d("HV_SW", "HV_S1", g); c("10n 1kV", "HV_S1", "GND", g)
c("10n 1kV", "HV_P2", "HV_SW", g); d("HV_S1", "HV_P2", g); d("HV_P2", "HV_S2", g); c("10n 1kV", "HV_S2", "HV_S1", g)
c("10n 1kV", "HV_P3", "HV_P2", g); d("HV_S2", "HV_P3", g); d("HV_P3", "HV", g); c("10n 1kV", "HV", "HV_S2", g)
add("D", "Device:D_Zener", "Diode_SMD:D_SMA", "SMAJ400A", "C46527740", {1: "HV", 2: "GND"}, g)

g = "tube"    # sense 1.196 V at 400 V. The second 40M chain discharges the output if the first one opens.
chain("10M", 4, "HV", "HV_SENSE", "HV_M", g); r("120k", "HV_SENSE", "GND", g); c("100n", "HV_SENSE", "GND", g)
chain("10M", 4, "HV", "GND", "HV_B4_", g)
chain("1M", 5, "HV", "HV_ANODE", "HV_A", g)
for ref, net, v in (("J4", "HV_ANODE", "TUBE +"), ("J5", "CATHODE", "TUBE -")): add(ref, "Connector:Conn_01x01_Pin", "revb:LS-601", v, "C182321", {1: net}, g)
r("100k", "CATHODE", "GND", g); r("100k", "CATHODE", "PULSE_IN", g)

if __name__ == "__main__":
    import json, os, collections
    nets = collections.defaultdict(list)
    for p in PARTS:
        for k, n in p["conn"].items(): nets[n].append(p["ref"] + "." + k)
    one = {n: x for n, x in nets.items() if len(x) < 2}; assert not one, one
    rf = [p["ref"] for p in PARTS]; assert len(rf) == len(set(rf))
    ln = collections.Counter(p["lcsc"] for p in PARTS if p["lcsc"]); name = {p["lcsc"]: p["val"] for p in PARTS}
    S = json.load(open(os.path.dirname(os.path.abspath(__file__)) + "/jlc.json"))
    def price(k, q): t = {int(a): b for a, b in S[k]["price"].items()}; return t[max(x for x in t if x <= max(q, 1))]
    ext = [k for k in ln if S[k]["cls"] == "ext" and k not in ("C2915633", "C182321")]      # no fee for the hand-soldered clips; JLCPCB fits the nuts only on its Standard line, so solder them yourself
    print(f"{sum(ln.values())} placed parts, {len(ln)} different, {len(ext)} with a loading fee: " + ", ".join(name[k] for k in ext))
    for b in (5, 10, 100):
        m = sum(price(k, n * b) * n for k, n in ln.items()); print(f"{b} boards: parts ${m:.2f} a board, loading ${3.09 * len(ext) / b:.2f} a board (at $3.09 a type)")
    short = [name[k] for k, n in ln.items() if S[k]["stock"] < n * 100]; print("short for 100:", short or "none")
