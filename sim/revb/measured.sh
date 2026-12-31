#!/bin/zsh
# Draws the measured charts in docs/images/revb on chimera.
set -eo pipefail; cd ${0:a:h}; O=../../docs/images/revb
{ echo 'D=$(mktemp -d); cd $D; base64 -d <<X | tar xzf -'; COPYFILE_DISABLE=1 tar --no-xattrs -czf - measured measured.py | base64; echo X; echo 'mkdir o; ~/muon3/mamba/envs/spice/bin/python measured.py o >&2 && tar czf - o | base64; rm -r "$D"'; } | ssh -o BatchMode=yes chimera 'wsl -- bash -s' | tr -d '\000\r' | base64 -d | tar xzf - --strip-components 1 -C $O
