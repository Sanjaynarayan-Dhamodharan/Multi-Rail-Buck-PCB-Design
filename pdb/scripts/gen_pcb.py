#!/usr/bin/python3
"""Generate pdb.kicad_pcb (2-layer) with pcbnew's Python API (KiCad 7).

Layout strategy
  * bottom layer = solid GND plane, top layer = components + all signal / power tracks
  * five identical "cells" (one per rail) side by side, VIN spine across the top, outputs at the bottom
  * every cell is routed from the actual pad positions, so changing a footprint cannot break connectivity
"""
import sys, os, json, math
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/pdb/kicad/pdb.kicad_pcb'
FPBASE = '/usr/share/kicad/footprints/'
REFS = json.load(open(os.path.join(HERE, 'refs.json')))

mm = pcbnew.FromMM
def V(x, y): return pcbnew.VECTOR2I(mm(x), mm(y))
def tomm(p): return (p.x / 1e6, p.y / 1e6)

BW, BH = 244.0, 76.0          # board size
X0 = lambda rail: 32.0 + 43.0 * (rail - 1)
Y0 = 38.0
SPINE_DY = -16.0
XD = 11.3                     # VIN drop x (relative to IC)

board = pcbnew.BOARD()
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)
ds.SetBoardThickness(mm(1.6))
nets = {}
def net(name):
    if name and name != 'GND' and not name.startswith('/'):
        name = '/' + name   # label-derived nets carry the sheet path, as in the schematic netlist
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]
net('')  # unconnected placeholder is created automatically; harmless

parts = build_parts()
fps = {}

def load_fp(fpid):
    lib, name = fpid.split(':')
    fp = pcbnew.FootprintLoad(FPBASE + lib + '.pretty', name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp

def put(p, x, y, rot=0):
    fp = load_fp(p['fp'])
    fp.SetReference(p['ref'])
    fp.SetValue(p['value'])
    fp.SetPosition(V(x, y))
    if rot:
        fp.SetOrientationDegrees(rot)
    for pad in fp.Pads():
        num = pad.GetNumber()
        if num in p['nets']:
            pad.SetNet(net(p['nets'][num]))
    if p['ref'] in REFS:
        fp.SetPath(pcbnew.KIID_PATH('/' + REFS[p['ref']]))
    # text cosmetics: small reference on silk, value on fab
    r = fp.Reference(); r.SetTextSize(V(0.8, 0.8)); r.SetTextThickness(mm(0.12))
    name = p['fp'].split(':')[1]
    if name.startswith(('R_0603', 'C_0603', 'SolderJumper')):
        r.SetLayer(pcbnew.F_Fab)
    elif name.startswith('C_1210'):
        r.SetTextAngleDegrees(0)
        r.SetPosition(V(x, y - 4.8 if p['key'].startswith('CIN') else y + 4.6))
    elif name.startswith('MountingHole'):
        r.SetVisible(False)
    v = fp.Value(); v.SetLayer(pcbnew.F_Fab); v.SetTextSize(V(0.8, 0.8)); v.SetTextThickness(mm(0.1)); v.SetVisible(False)
    board.Add(fp)
    fps[p['ref']] = fp
    p['fpobj'] = fp
    return fp

def pad(ref, num, idx=0):
    pads = [q for q in fps[ref].Pads() if q.GetNumber() == str(num)]
    return tomm(pads[idx].GetPosition())

def put_vertical(p, x, y, top):
    """Place a 2-pad part vertically with pad number `top` on the upper side."""
    for rot in (90, 270):
        fp = put(p, x, y, rot)
        if pad(p['ref'], top)[1] < pad(p['ref'], 3 - top)[1]:
            return fp
        board.Remove(fp); del fps[p['ref']]
    raise RuntimeError('orientation')

def trk(netname, pts, w, layer=pcbnew.F_Cu):
    for a, b in zip(pts[:-1], pts[1:]):
        if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(mm(w)); t.SetLayer(layer)
        t.SetNet(net(netname))
        board.Add(t)

def via(x, y, netname='GND', dia=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(V(x, y)); v.SetWidth(mm(dia)); v.SetDrill(mm(drill))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(net(netname))
    board.Add(v)

def gnd_drop(src, dst_via, w=0.5):
    trk('GND', [src, dst_via], w)
    via(*dst_via)

def silk(text, x, y, size=1.5, layer=pcbnew.F_SilkS, bold=False, justify=None):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text); t.SetPosition(V(x, y)); t.SetLayer(layer)
    t.SetTextSize(V(size, size)); t.SetTextThickness(mm(size * (0.18 if bold else 0.15)))
    if justify == 'left':
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(t)

P = {(p['rail'], p['key']): p for p in parts}

# ------------------------------------------------------------------ per-rail cells
for rail in range(1, 6):
    c = CFG[rail]; cx, cy = X0(rail), Y0
    n = str(rail); vo = c['vout']
    wp, wv = c['wp'], c['wv']
    A = lambda dx, dy: (cx + dx, cy + dy)
    g = lambda key: P[(rail, key)]

    # ---- IC (rotated so pin row 1-4 is on top: RT EN VIN BOOT left->right)
    u = g('U')
    for rot in (90, 270):
        fp = put(u, cx, cy, rot)
        if pad(u['ref'], 1)[0] > cx and pad(u['ref'], 1)[1] < cy:
            break
        board.Remove(fp); del fps[u['ref']]
    P1, P2, P3, P4, P5, P6, P7, P8 = [pad(u['ref'], k) for k in range(1, 9)]

    # ---- input capacitors (GND pad on top, VIN pad towards IC) and VIN bus
    cin_x = [-2.9, 4.1, 7.8, -6.6][:c['n_cin']]
    for j, dx in enumerate(cin_x):
        fpc = put_vertical(g(f'CIN{j}'), cx + dx, cy - 7.3, top=2)   # pad2 = GND on top
        gpos = pad(g(f'CIN{j}')['ref'], 2)
        for s in (-0.8, 0.8):
            gnd_drop((gpos[0] + s, gpos[1]), (gpos[0] + s, cy - 10.4), 0.5)
    vin_y = cy - 7.3 + 1.475
    bus_left = cx - 9.0
    trk('VIN', [(cx + XD, cy + SPINE_DY), (cx + XD, vin_y), (bus_left, vin_y)], wp)
    trk('VIN', [(P2[0], vin_y), P2], 0.8)

    # ---- bootstrap cap, switch node
    cb = g('CBOOT'); put_vertical(cb, cx + 5.0, cy, top=1)
    CB1, CB2 = pad(cb['ref'], 1), pad(cb['ref'], 2)
    trk(f'BOOT{n}', [P1, (P1[0], cy - 3.9), (CB1[0], cy - 3.9), CB1], 0.3)

    L = g('L'); lfp = put(L, 0, 0)  # temporary to read pad geometry
    half = abs(pad(L['ref'], 1)[0] - pad(L['ref'], 2)[0]) / 2
    board.Remove(lfp); del fps[L['ref']]
    XL = cx + 13.5; XV = XL + 2 * half
    put(L, XL + half, cy + 6.0, 0)
    L1, L2 = pad(L['ref'], 1), pad(L['ref'], 2)
    wsw = 2.0 if wp >= 2.0 else 1.2
    trk(f'SW{n}', [P8, (P8[0], cy + 4.0), (cx + 3.8, cy + 4.0)], 0.8)
    trk(f'SW{n}', [(cx + 3.8, cy + 4.0), (cx + 3.8, cy + 6.0)], 1.2)
    trk(f'SW{n}', [(cx + 3.8, cy + 6.0), L1], wsw)
    trk(f'SW{n}', [CB2, (CB2[0], cy + 6.0)], 0.4)
    # GND pin 7 -> exposed pad
    trk('GND', [P7, (P7[0], cy + 1.2)], 0.4)

    # ---- catch diode, cathode up
    d = g('D'); put_vertical(d, cx + 6.5, cy + 10.5, top=1)
    DK, DA = pad(d['ref'], 1), pad(d['ref'], 2)
    trk(f'SW{n}', [(DK[0], cy + 6.0), DK], 1.2)
    for s in (-2.6, 2.6):
        gnd_drop(DA, (DA[0] + s, DA[1]), 0.8)

    # ---- UVLO divider + RT
    r1, r2, rt = g('REN1'), g('REN2'), g('RRT')
    put_vertical(r1, cx - 9.0, cy - 3.2, top=1)
    put_vertical(r2, cx - 9.0, cy + 0.0, top=1)
    put_vertical(rt, cx - 4.6, cy - 1.5, top=1)
    R1a, R1b = pad(r1['ref'], 1), pad(r1['ref'], 2)
    R2a, R2b = pad(r2['ref'], 1), pad(r2['ref'], 2)
    RTa, RTb = pad(rt['ref'], 1), pad(rt['ref'], 2)
    trk('VIN', [(R1a[0], vin_y), R1a], 0.4)
    trk(f'EN{n}', [R1b, R2a], 0.25)
    trk(f'EN{n}', [P3, (P3[0], cy - 4.2), (cx - 6.0, cy - 4.2), (cx - 6.0, R2a[1]), R2a], 0.25)
    gnd_drop(R2b, (R2b[0], R2b[1] + 1.5), 0.4)
    trk(f'RT{n}', [P4, (P4[0], cy - 3.7), (RTa[0], cy - 3.7), RTa], 0.25)
    gnd_drop(RTb, (RTb[0], RTb[1] + 1.5), 0.4)

    # ---- feedback divider
    if rail == 3:
        hb, ha, jp = g('RFBHB'), g('RFBHA'), g('JP')
        put_vertical(hb, cx - 6.0, cy + 5.7, top=1)
        put_vertical(ha, cx - 6.0, cy + 9.0, top=1)
        put_vertical(jp, cx - 3.9, cy + 5.7, top=1)
        HBa, HBb = pad(hb['ref'], 1), pad(hb['ref'], 2)
        HAa, HAb = pad(ha['ref'], 1), pad(ha['ref'], 2)
        J1p, J2p = pad(jp['ref'], 1), pad(jp['ref'], 2)
        trk('FBM3', [HBb, HAa], 0.25)
        trk(vo, [HBa, (J1p[0], HBa[1]), J1p], 0.25)
        trk('FBM3', [HBb, (J2p[0], HBb[1]), J2p], 0.25)
        top_h, bot_h = HBa, HAb
    else:
        hh = g('RFBH'); put_vertical(hh, cx - 6.0, cy + 9.0, top=1)
        top_h, bot_h = pad(hh['ref'], 1), pad(hh['ref'], 2)
    lo = g('RFBL'); put_vertical(lo, cx - 6.0, cy + 12.5, top=1)
    LOa, LOb = pad(lo['ref'], 1), pad(lo['ref'], 2)
    trk(f'FB{n}', [bot_h, LOa], 0.25)
    trk(f'FB{n}', [P5, (P5[0], cy + 10.75), (LOa[0], cy + 10.75)], 0.25)
    gnd_drop(LOb, (LOb[0], LOb[1] + 1.5), 0.4)

    # ---- compensation
    rc, cc, cf = g('RC'), g('CC'), g('CF')
    put_vertical(rc, cx - 0.635, cy + 8.0, top=1)
    put_vertical(cc, cx - 0.635, cy + 11.5, top=1)
    put_vertical(cf, cx + 1.2, cy + 8.0, top=1)
    RCa, RCb = pad(rc['ref'], 1), pad(rc['ref'], 2)
    CCa, CCb = pad(cc['ref'], 1), pad(cc['ref'], 2)
    CFa, CFb = pad(cf['ref'], 1), pad(cf['ref'], 2)
    trk(f'COMP{n}', [P6, (P6[0], cy + 5.5), RCa], 0.25)
    trk(f'COMP{n}', [(P6[0], cy + 5.5), (CFa[0], cy + 5.5), CFa], 0.25)
    trk(f'COMPM{n}', [RCb, CCa], 0.25)
    gnd_drop(CCb, (CCb[0], CCb[1] + 1.5), 0.3)
    gnd_drop(CFb, (CFb[0], CFb[1] + 1.5), 0.3)

    # ---- output stage
    bus_y = cy + 17.5
    xcs = [XV - 3.7 * (j + 1) for j in range(c['n_cout'])]
    trk(vo, [L2, (XV, bus_y), (xcs[-1], bus_y)], wv)
    for j, xc in enumerate(xcs):
        co = g(f'COUT{j}'); put_vertical(co, xc, bus_y + 1.475, top=1)
        gp = pad(co['ref'], 2)
        for s in (-0.8, 0.8):
            gnd_drop((gp[0] + s, gp[1]), (gp[0] + s, gp[1] + 1.55), 0.5)
    jo = g('J_OUT'); put(jo, XV, cy + 29.0, 0)
    J1o, J2o = pad(jo['ref'], 1), pad(jo['ref'], 2)
    trk(vo, [(XV, bus_y), J1o], wv)
    # sense line from the far output cap back to the feedback divider
    sx = cx - 8.2
    trk(vo, [(xcs[-1], bus_y), (sx, bus_y), (sx, top_h[1]), top_h], 0.25)
    silk(c['label'], XV + 2.54, cy + 36.4, 1.5, bold=True)

# ------------------------------------------------------------------ board-level parts
jv = P[(0, 'J_VIN')]; put(jv, 12.0, 12.0, 0)
JV1, JV2 = pad(jv['ref'], 1), pad(jv['ref'], 2)
spine_y = Y0 + SPINE_DY
trk('VIN', [JV1, (JV1[0], spine_y), (X0(5) + XD, spine_y)], 3.0)
for k, bx in enumerate((34.0, 54.0)):
    cb_ = P[(0, f'CBULK{k + 1}')]; put(cb_, bx, 12.0, 0)
    a, b = pad(cb_['ref'], 1), pad(cb_['ref'], 2)
    trk('VIN', [a, (a[0], spine_y)], 2.0)
    for s in (-1.0, 1.0):
        gnd_drop((b[0] + s, b[1]), (b[0] + s, b[1] + 3.2), 0.6)
for k, (hx, hy) in enumerate(((4.0, 4.0), (BW - 4.0, 4.0), (4.0, BH - 4.0), (BW - 4.0, BH - 4.0))):
    put(P[(0, f'H{k}')], hx, hy, 0)

# ------------------------------------------------------------------ outline, zone, text
def edge(a, b):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
    s.SetStart(V(*a)); s.SetEnd(V(*b)); board.Add(s)
corners = [(0, 0), (BW, 0), (BW, BH), (0, BH)]
for a, b in zip(corners, corners[1:] + corners[:1]):
    edge(a, b)

zone = pcbnew.ZONE(board)
zone.SetLayer(pcbnew.B_Cu); zone.SetNet(net('GND'))
zone.SetMinThickness(mm(0.25)); zone.SetLocalClearance(mm(0.3))
zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
zone.SetIsFilled(False)
ol = zone.Outline(); ol.NewOutline()
for (x, y) in [(0.5, 0.5), (BW - 0.5, 0.5), (BW - 0.5, BH - 0.5), (0.5, BH - 0.5)]:
    ol.Append(mm(x), mm(y))
board.Add(zone)

silk('48V MULTI-RAIL BUCK PDB  rev A', BW / 2, 5.5, 2.4, bold=True)
silk('VIN 48V IN', 14.5, 19.0, 1.2)
silk('GND = bottom copper plane (solid), 2 oz Cu recommended', BW / 2, 11.0, 1.2)
silk('R3: bridge JP1 = 22.2V, open = 24V', X0(3) - 9.0, 18.0, 1.2, justify='left')

pcbnew.SaveBoard(OUT, board)
# fill in a second pass on a board that was loaded from disk (filling a fresh in-memory board crashes in KiCad 7)
board = pcbnew.LoadBoard(OUT)
filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())
pcbnew.SaveBoard(OUT, board)
print('saved', OUT, 'footprints', len(fps), 'tracks', len(board.GetTracks()))
