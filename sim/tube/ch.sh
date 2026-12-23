#!/bin/bash
# ./ch.sh jobs.txt   builds on chimera (WSL) and runs one job per line: gdml-arguments ; particle energy events
cd "$(dirname "$0")"; T=$(tar czf - sbm20.py geiger.cc CMakeLists.txt | base64 | tr -d '\n'); J=$(base64 < "$1" | tr -d '\n')
{ echo "W=~/geiger_tube; mkdir -p \$W && cd \$W && echo $T | base64 -d | tar xzf - && echo $J | base64 -d > jobs.txt"; cat <<'R'
export PATH=~/muon3/mamba/envs/g4/bin:$PATH; export CONDA_PREFIX=~/muon3/mamba/envs/g4; for f in $CONDA_PREFIX/etc/conda/activate.d/*geant4*.sh; do . $f; done; export GEANT4_DATA_DIR=${GEANT4_DATA_DIR:-$CONDA_PREFIX/share/Geant4/data}
{ cmake -S . -B b -DCMAKE_BUILD_TYPE=Release && cmake --build b -j8; } > build.log 2>&1 || { tail -40 build.log; exit 1; }
i=0; while IFS=';' read g p; do i=$((i+1)); python3 sbm20.py gdml t$i.gdml $g; echo "./b/geiger t$i.gdml $p $i 2>&1 | grep -E 'RESULT|issued by|not found' | sed 's|t$i.gdml|[$g]|'"; done < jobs.txt | xargs -P 8 -d '\n' -I{} bash -c '{}'
R
} | ssh -o BatchMode=yes chimera 'wsl -- bash -s' | tr -d '\000\r'
