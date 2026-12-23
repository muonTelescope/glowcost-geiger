#!/bin/zsh
# Renders on chimera with Blender: ./render.sh OUTDIR [scale] [samples] [views...]. The wall piece takes its views together: gallery,galleryroom,galleryclose. Rebuilds the tube and board models first, and the case from cradle.gcode (slice.sh makes it), bead by bead.
set -eo pipefail; cd ${0:a:h}; OUT=${1:-renders}; SC=${2:-1}; SM=${3:-160}; VIEWS=(${@:4}); (( $#VIEWS )) || VIEWS=(hero tiled open exploded section infill board detail bottom underside glow glowside glowtop glowlevels glowend ionize ionpairs gallery,galleryroom,galleryclose); T=$(mktemp -d); mkdir -p $OUT; K=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
python3 ../../sim/tube/sbm20.py cad $T/t.json > /dev/null; python3 - $T <<'P'
import json, sys; T = sys.argv[1]; t = json.load(open(T + "/t.json"))
t["commands"] += [{"command": "file.export", "params": {"path": f"{T}/t_{n}.stl", "bodies": [n]}} for n in "Shell Gas Anode SealPlus GlassPlus SealMinus GlassMinus CollarPlus CollarMinus CapPlus CapMinus".split()]; json.dump(t, open(T + "/t.json", "w"))
P
solidcraft-cli run $T/t.json --quiet > /dev/null &
$K pcb export glb --user-origin 109.5x65.7mm --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask --cut-vias-in-body --subst-models -f -o $T/board.glb ../../pcb/revb/revb.kicad_pcb > /dev/null 2>&1; wait; cp render.py beads.py cradle.gcode base.gcode leds.json ../../sim/tube/tracks.json $T
ssh -o BatchMode=yes chimera 'if not exist geiger-render mkdir geiger-render'; scp -Cq -o BatchMode=yes $T/{board.glb,leds.json,tracks.json,cradle.gcode,base.gcode,beads.py,render.py,t_*.stl} chimera:geiger-render/
B='"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b --factory-startup --python beads.py --'
NB=1; for v in $VIEWS; do [[ $v == (board|bottom|detail|open|ionize|ionpairs) ]] || NB=; done      # these views show no printed case
[[ -n $NB ]] || { for q in "cradle.gcode beads.npz" "cradle.gcode beads_cut.npz 0.1 0.0667 -12.2" "base.gcode base.npz" "base.gcode base_cut.npz 0.1 0.0667 -12.2"; do ssh -o BatchMode=yes chimera "cd geiger-render && $B $q" | tr -d '\r' | grep -E 'quads|Error' & done; wait; }
one() { ssh -o BatchMode=yes chimera "cd geiger-render && \"C:\\Program Files\\Blender Foundation\\Blender 5.1\\blender.exe\" -b --factory-startup --python render.py -- . . $1 $SC $SM ${FROST:-.55}" | tr -d '\r' | grep -E '^Error:|^Traceback|^wrote|^[A-Za-z]*Error:' | cut -c1-300 || true; for q in ${(s:,:)1}; do scp -Cq -o BatchMode=yes chimera:geiger-render/$q.png $OUT/; done; }
for a b in $VIEWS; do one $a & [[ -n $b ]] && one $b &; wait; done      # two at a time fits the 8 GB card
