#!/bin/bash
# ch.sh script.py [args]: run a script of this folder on chimera (WSL), output to stdout
cd "$(dirname "$0")"; { echo 'mkdir -p ~/geiger-revb && cd ~/geiger-revb && base64 -d <<X | tar xzf -'; COPYFILE_DISABLE=1 tar --no-xattrs -czf - *.py | base64; echo X; echo "~/muon3/mamba/envs/spice/bin/python $*"; } | ssh -o BatchMode=yes chimera 'wsl -- bash -s' | tr -d '\000\r'
