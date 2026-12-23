#!/bin/zsh
# Redraws the copper, silkscreen and schematic pictures in docs/images/revb.
set -eo pipefail; cd ${0:a:h}; K=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}; I=../../docs/images/revb; T=$(mktemp -d)
one() { $K pcb export pdf --mode-single --layers $2 ${=5} --drill-shape-opt 2 --theme "KiCad Default" -o $T/$1.pdf revb.kicad_pcb > /dev/null; magick -density 430 $T/$1.pdf -background white -flatten -trim +repage -resize $3x -bordercolor white -border $4 +repage $I/$1.png; }
one copper-F F.Cu,F.Mask,Edge.Cuts 1960 20 & one copper-B B.Cu,B.Mask,Edge.Cuts 1960 20 & one silk-top F.Silkscreen,F.Mask,Edge.Cuts 2200 0 & one silk-bottom B.Silkscreen,B.Mask,Edge.Cuts 2200 0 --mirror &
magick -density 200 revb-schematic.pdf -background white -flatten -trim -bordercolor white -border 20 +repage $I/schematic.png & wait
