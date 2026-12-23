#!/bin/bash
# ./tracks.sh > tracks.json : Cs-137 gammas, 1.2 MeV betas and 4 GeV muons across the bare tube, on chimera, with every step of the counted events kept.
# tracks.json: per kind, the energy left in the gas for every count, where the ionising particle was born, and a few whole events for the renders (chosen only by where along the tube they fell).
cd "$(dirname "$0")"; T=$(tar czf - sbm20.py geiger.cc CMakeLists.txt | base64 | tr -d '\n')
{ echo "W=~/geiger_tracks; mkdir -p \$W && cd \$W && echo $T | base64 -d | tar xzf -"; cat <<'R'
export PATH=~/muon3/mamba/envs/g4/bin:$PATH; export CONDA_PREFIX=~/muon3/mamba/envs/g4; for f in $CONDA_PREFIX/etc/conda/activate.d/*geant4*.sh; do . $f; done; export GEANT4_DATA_DIR=${GEANT4_DATA_DIR:-$CONDA_PREFIX/share/Geant4/data}
{ cmake -S . -B b -DCMAKE_BUILD_TYPE=Release && cmake --build b -j6; } > build.log 2>&1 || { tail -40 build.log >&2; exit 1; }
python3 sbm20.py gdml t.gdml > /dev/null
for i in 1 2 3 4; do ./b/geiger t.gdml gamma 0.6617 500000 $i g$i.txt > g$i.log 2>&1 & done; ./b/geiger t.gdml e- 1.2 8000 5 b1.txt > b.log 2>&1 & ./b/geiger t.gdml mu- 4000 8000 6 m1.txt > m.log 2>&1 & wait; grep -h RESULT *.log >&2
python3 - <<'P'
import json
out = {}
for k, F in (("gamma", ["g1", "g2", "g3", "g4"]), ("beta", ["b1"]), ("muon", ["m1"])):
    ev = []
    for f in F:
        for l in open(f + ".txt"):
            q = l.split()
            if q[0] == "E": ev.append((int(q[1]), q[2], []))
            else: ev[-1][2].append([int(q[0]), q[1], *[round(float(x), 2) for x in q[2:8]], float(q[8])])
    born = {}
    for e in ev: born[e[1]] = born.get(e[1], 0) + 1
    mid = lambda e: next((s[4] for s in e[2] if s[8] > 0), 99)       # where along the tube the gas was first ionised
    def inside(e):      # steps that start within 45 mm, the last one cut short there
        o = []
        for s in e[2]:
            a, b = s[2:5], s[5:8]
            if max(map(abs, a)) > 45: continue
            f = min([1] + [(45 - abs(u)) / abs(v - u) for u, v in zip(a, b) if abs(v) > 45 and v != u]); o.append(s[:5] + [round(u + (v - u) * f, 2) for u, v in zip(a, b)] + s[8:])
        return o
    out[k] = dict(ev=[e[0] for e in ev], born=born, events=[dict(z=round(mid(e), 1), eV=e[0], steps=inside(e)) for e in ev if abs(mid(e)) < 32 and len(e[2]) < 400][:60])
print(json.dumps(out))
P
R
} | ssh -o BatchMode=yes chimera 'wsl -- bash -s' | tr -d '\000\r'
