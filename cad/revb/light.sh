#!/bin/zsh
# One case shape through the light study: ./light.sh NAME [LEDS.json] [samples] [seed]      (leds.json is the real board, written by make_pcb.py)
# Shape: WALL (cradle.py), FILL WALLS (slicer), ROUGH SCATTER SAND ABSORB (light.py; SAND=.1 is the case as printed). FAST=1 for quick screening, best with 48 samples; SHAPE=OTHER reuses the sliced case of an earlier run when only the lights or the plastic change.
# Prints evenness and control, writes light/NAME_light.json and .png (front, top, back).
set -eo pipefail; cd ${0:a:h}; N=$1; T=$(mktemp -d); mkdir -p light; cp ${2:-leds.json} $T/$N.json; cp beads.py light.py $T
BL='"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b --factory-startup --python'
if [[ -n $SHAPE ]]; then PREP="copy /y $SHAPE.npz $N.npz >nul"
else
  python3 cradle.py cradle $T/c.json; solidcraft-cli run $T/c.json --out $T/$N.3mf --quiet > /dev/null
  PREP='"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe" --datadir "%APPDATA%\PrusaSlicer" --printer-profile "Prusa CORE One 0.4 nozzle" --print-profile "0.20mm SPEED @COREONE 0.4" --material-profile "Generic PETG @COREONE" --center 125,110 --ensure-on-bed --fill-pattern gyroid --fill-density '"${FILL:-15%} --perimeters ${WALLS:-2}"' --top-solid-layers 4 --bottom-solid-layers 3 --top-solid-min-thickness 0 --bottom-solid-min-thickness 0 --ensure-vertical-shell-thickness enabled --arc-fitting disabled --binary-gcode=0 --gcode-comments=0 --export-gcode -o '"$N.gcode $N.3mf >nul && $BL beads.py -- $N.gcode $N.npz"
fi
ssh -o BatchMode=yes chimera 'if not exist geiger-light mkdir geiger-light'; scp -Cq -o BatchMode=yes $T/$N.* $T/beads.py $T/light.py chimera:geiger-light/
ssh -o BatchMode=yes chimera "cd geiger-light && $PREP && set FAST=${FAST:-0}&& set ROUGH=${ROUGH:-0.4}&& set SCATTER=${SCATTER:-0}&& set SAND=${SAND:-0.55}&& set ABSORB=${ABSORB:-0}&& $BL light.py -- $N $N.json ${3:-512} ${4:-0}" | tr -d '\r' | grep -E '^light|filled|^[A-Za-z]*Error' || true
scp -Cq -o BatchMode=yes "chimera:geiger-light/${N}_light.*" light/
