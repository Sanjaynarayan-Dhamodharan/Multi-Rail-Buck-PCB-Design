import os
os.environ.setdefault('KICAD7_FOOTPRINT_DIR','/usr/share/kicad/footprints')
os.environ.setdefault('KICAD7_SYMBOL_DIR','/usr/share/kicad/symbols')
os.environ.setdefault('KICAD7_3DMODEL_DIR','/usr/share/kicad/3dmodels')
#!/usr/bin/python3
import pcbnew, sys
path = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/pdb/kicad/pdb.kicad_pcb'
out = sys.argv[2] if len(sys.argv) > 2 else '/home/claude/pdb/kicad/pdb-drc.rpt'
b = pcbnew.LoadBoard(path)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
ok = pcbnew.WriteDRCReport(b, out, pcbnew.EDA_UNITS_MILLIMETRES, True)
print('drc ran', ok)
