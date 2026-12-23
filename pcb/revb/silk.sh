#!/bin/zsh
# Reprint the silkscreen on the routed board and run every check. Routing is left alone.
set -eo pipefail; cd ${0:a:h}; export PYTHONWARNINGS=ignore PYTHONDONTWRITEBYTECODE=1; export KICAD_CLI=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
${KICAD_PYTHON:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3} make_pcb.py silk 2>&1 | { grep -v stdpbase || true }
T=$(mktemp -d); $KICAD_CLI pcb drc --schematic-parity --severity-all --format json -o $T/drc.json revb.kicad_pcb | tail -3
python3 -c 'import json,sys,collections as c; j=json.load(open(sys.argv[1])); V=j["violations"]+j["schematic_parity"]; print(c.Counter((v["severity"],v["type"]) for v in V),"unconnected",len(j["unconnected_items"])); [print(v["type"],[(i["description"][:50],round(i["pos"]["x"]-109.5,1),round(i["pos"]["y"]-65.7,1)) for i in v["items"]]) for v in V[:25]]' $T/drc.json
