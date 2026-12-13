#!/usr/bin/python3
"""Schematic <-> PCB netlist parity check (KiCad 7 CLI has no built-in one)."""
import re, subprocess, pcbnew
subprocess.run(['kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','/tmp/pdb.net','/home/claude/pdb/kicad/pdb.kicad_sch'],check=True,capture_output=True)
sch={}; cur=None
for line in open('/tmp/pdb.net'):
    m=re.match(r'\s*\(net \(code "\d+"\) \(name "([^"]*)"\)',line)
    if m: cur=m.group(1)
    n=re.search(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)',line)
    if n and cur: sch[(n.group(1),n.group(2))]=cur
b=pcbnew.LoadBoard('/home/claude/pdb/kicad/pdb.kicad_pcb')
pcb={(fp.GetReference(),p.GetNumber()):p.GetNetname() for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetname()}
bad=[(k,sch.get(k),v) for k,v in pcb.items() if sch.get(k)!=v]
print('sch pins',len(sch),'pcb pads',len(pcb),'mismatches',len(bad),bad[:5],'sch pins not on pcb',len(set(sch)-set(pcb)))
