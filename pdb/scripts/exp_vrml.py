import os
os.environ['KICAD7_3DMODEL_DIR']='/usr/share/kicad/3dmodels'; os.environ['KICAD6_3DMODEL_DIR']='/usr/share/kicad/3dmodels'
import pcbnew
b=pcbnew.LoadBoard('/home/claude/pdb/kicad/pdb.kicad_pcb')
print(pcbnew.ExportVRML('/home/claude/pdb/render/pdb.wrl',1.0,True,True,'',0,0))
