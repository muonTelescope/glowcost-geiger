#!/bin/zsh
# Builds tube, cradle, board, clips and every part body in SolidCraft, checks that nothing overlaps, saves the design, cover and base files and pictures' inputs. Run ./slice.sh case-print and ./slice.sh case-print-magnets afterwards: they put the slicer settings back into the print files.
set -eo pipefail; cd ${0:a:h}; T=$(mktemp -d); python3 ../../sim/tube/sbm20.py cad $T/t.json > /dev/null; python3 cradle.py cradle $T/c.json; python3 cradle.py base $T/b.json; python3 cradle.py parts $T/p.json
python3 - $T <<'P'
import json, sys; T = sys.argv[1]; json.dump({"commands": sum((json.load(open(f"{T}/{n}.json"))["commands"] for n in "tbcp"), []) + [{"command": "inspect.interference", "params": {}}]}, open(T + "/all.json", "w"))
P
solidcraft-cli run $T/all.json --save $T/g.sc --results --json-out $T/r.json --quiet; solidcraft-cli run $T/c.json --out $T/cradle.step --out $T/cradle.3mf --json-out $T/m.json --quiet; solidcraft-cli run $T/b.json --out $T/base.step --out $T/base.stl --quiet > /dev/null; python3 cradle.py print $T/p2.json; solidcraft-cli run $T/p2.json --out $T/case-print.3mf --quiet > /dev/null; cp $T/case-print.3mf .; python3 pause.py case-print.3mf case-print-magnets.3mf; cp $T/g.sc geiger-revb.sc; cp $T/cradle.step $T/cradle.3mf $T/base.step $T/base.stl .
python3 - $T <<'P'
import json, sys, re; r = json.load(open(sys.argv[1] + "/r.json"))[-1]; print("pairs checked", r["checked"], "not checked", r["pairs_not_checked"], "interferences", [(i["a"], i["b"], round(i["volume_mm3"], 3)) for i in r["interferences"]]); V = [float(q) for q in re.findall(r'"volume_mm3": ([\d.]+)', open(sys.argv[1] + "/m.json").read())]; print("volumes mm3", V[:3])
P
