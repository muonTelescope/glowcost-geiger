#!/bin/bash
# Regenerates the schematic and checks it: ERC, and the netlist against circuit.py.
set -eo pipefail; cd "$(dirname "$0")"; K=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}; T=$(mktemp -d)
python3 circuit.py; python3 make_sch.py; $K sch erc --severity-all -o $T/erc.rpt revb.kicad_sch; { grep -A3 "^\[" $T/erc.rpt || true; }; $K sch export netlist --format kicadxml -o $T/n.xml revb.kicad_sch >/dev/null && $K sch export pdf -o revb-schematic.pdf revb.kicad_sch >/dev/null
python3 - $T/n.xml <<'P'
import sys, xml.etree.ElementTree as E, circuit as C
got = {(n.get("ref"), n.get("pin")): x.get("name").lstrip("/") for x in E.parse(sys.argv[1]).iter("net") for n in x.iter("node") if not x.get("name").startswith("unconnected")}
want = {(p["ref"], k): n for p in C.PARTS for k, n in p["conn"].items()}
diff = {k: (want.get(k), got.get(k)) for k in set(want) | set(got) if want.get(k) != got.get(k)}
print("netlist:", len(want), "pins,", len(diff), "differ", diff or "")
P
