#!/bin/zsh
# Redraws the charts in docs/images/revb on chimera from the saved results.
set -eo pipefail; cd ${0:a:h}; T=$(mktemp -d); cp plots.py waves.json sweep.csv flat.json stress.json loop.csv ../tube/results.txt ../tube/tracks.json fields.npz ../../cad/revb/light/{box,unsanded}_light.json $T; O=../../docs/images/revb; mkdir -p $O
{ echo 'D=$(mktemp -d); cd $D; base64 -d <<X | tar xzf -'; COPYFILE_DISABLE=1 tar --no-xattrs -czf - -C $T . | base64; echo X; echo 'mkdir o; ~/muon3/mamba/envs/spice/bin/python plots.py o >&2 && tar czf - o | base64; rm -r "$D"'; } | ssh -o BatchMode=yes chimera 'wsl -- bash -s' | tr -d '\000\r' | base64 -d | tar xzf - --strip-components 1 -C $O
