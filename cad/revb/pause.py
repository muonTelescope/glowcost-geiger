"""Adds the pause for the magnets to the print file: python3 pause.py case-print.3mf case-print-magnets.3mf. PrusaSlicer reads it as a pause marker in its layer slider."""
import sys, zipfile
a, b = sys.argv[1:]; Z = 4.0      # the first layer over the 3.8 mm deep pockets
with zipfile.ZipFile(a) as i, zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as o:
    for n in i.namelist(): o.writestr(n, i.read(n))
    o.writestr("Metadata/Prusa_Slicer_custom_gcode_per_print_z.xml", f'<?xml version="1.0" encoding="utf-8"?>\n<custom_gcodes_per_print_z>\n<code print_z="{Z}" type="1" extruder="1" color="" extra="Insert 8 magnets 5x3 mm" gcode="M601"/>\n<mode value="SingleExtruder"/>\n</custom_gcodes_per_print_z>\n')
