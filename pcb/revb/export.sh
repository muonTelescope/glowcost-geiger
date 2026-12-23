#!/bin/zsh
# Gerbers, parts list and placement file for JLCPCB -> production/
set -e; cd ${0:a:h}; export PYTHONDONTWRITEBYTECODE=1 PYTHONWARNINGS=ignore KICAD_CLI=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}; [[ -f jlc_pads.json ]] || python3 jlc_pads.py
${KICAD_PYTHON:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3} export.py 2>&1 | { grep -v stdpbase || true }
