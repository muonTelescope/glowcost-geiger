#!/bin/zsh
# Place, route the low voltage nets with Freerouting on chimera, pour ground, check. About a minute.   ./route.sh [place]
set -eo pipefail; cd ${0:a:h}; export PYTHONWARNINGS=ignore PYTHONDONTWRITEBYTECODE=1 KICAD_CLI=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
PY=${KICAD_PYTHON:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}; T=$(mktemp -d); quiet() { grep -v stdpbase || true }
ssh -o BatchMode=yes chimera 'wsl -- bash -c "mkdir -p ~/geiger; cat > ~/geiger/route.sh"' < router.sh; FR=${FR:-"ssh -o BatchMode=yes chimera wsl -- bash ~/geiger/route.sh"}
python3 make_sch.py; $PY make_pcb.py place 2>&1 | quiet; python3 make_sch.py
if [[ $1 != place ]]; then $PY make_pcb.py dsn $T/s.dsn 2>&1 | quiet; ${=FR} < $T/s.dsn > $T/s.ses; $PY make_pcb.py ses $T/s.ses 2>&1 | quiet | { grep -v Debug || true }; $PY make_pcb.py orphans 2>&1 | quiet; python3 make_sch.py; fi
$KICAD_CLI pcb drc --refill-zones --save-board --schematic-parity --severity-all --format json -o $T/drc.json revb.kicad_pcb | tail -4
python3 - $T/drc.json <<'P'
import json, sys, collections; j = json.load(open(sys.argv[1])); V = j["violations"] + j["schematic_parity"]
print(collections.Counter((v["severity"], v["type"]) for v in V), "unconnected", len(j["unconnected_items"]))
for v in [v for v in V ][:45] + j["unconnected_items"][:15]: print(v["type"], v["description"][:110], [(i["description"][:60], i["pos"]["x"] - 50, i["pos"]["y"] - 50) for i in v["items"]])
P
