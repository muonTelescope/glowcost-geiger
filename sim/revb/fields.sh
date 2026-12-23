#!/bin/zsh
# Runs fields.py on chimera: fields.npz for the charts, maglines.json for the render, fields.txt with the numbers.
set -eo pipefail; cd ${0:a:h}; T=$(mktemp -d); cp fields.py ../../pcb/revb/bodies.json $T
{ echo 'D=$(mktemp -d); cd $D; base64 -d <<X | tar xzf - 2>/dev/null'; COPYFILE_DISABLE=1 tar --no-xattrs -czf - -C $T . | base64; echo X; echo '~/muon3/mamba/envs/spice/bin/python fields.py 4.2 && tar czf - fields.npz fields.txt maglines.json | base64; rm -r "$D"'; } | ssh -o BatchMode=yes chimera 'wsl -- bash -s' | tr -d '\000\r' | base64 -d | tar xzf - -C $T
mv $T/maglines.json ../../cad/revb/; mv $T/fields.npz $T/fields.txt .
