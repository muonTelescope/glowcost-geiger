"""Stores the slicer settings of a sliced file in its 3MF and centres the parts on the bed, so PrusaSlicer opens it ready to print: python3 project.py case-print.gcode case-print.3mf"""
import os, re, sys, zipfile
g, m = sys.argv[1:]; N = "Metadata/Slic3r_PE.config"; t = open(g, errors="replace").read(); c = re.search(r"; prusaslicer_config = begin\n(.*?); prusaslicer_config = end", t, re.S).group(1)
c = "".join(l + "\n" for l in c.splitlines() if not re.match(r"; (print_?host|printhost|physical_printer|post_process)", l))      # nothing about the computer or printer it came from
with zipfile.ZipFile(m) as i, zipfile.ZipFile(m + ".new", "w", zipfile.ZIP_DEFLATED) as o:
    for n in i.namelist():
        d = i.read(n)
        if n == "3D/3dmodel.model": d = re.sub(rb'<item objectid="(\d+)"[^>]*/>', rb'<item objectid="\1" transform="1 0 0 0 1 0 0 0 1 125 88.86 0"/>', d)      # both parts centred on the 250 x 220 mm bed
        if n != N: o.writestr(n, d)
    o.writestr(N, c)
os.replace(m + ".new", m); print(m, "settings stored:", len(c.splitlines()))
