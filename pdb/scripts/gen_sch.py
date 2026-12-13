"""Generate pdb.kicad_sch (KiCad 7 format) from common.build_parts()."""
import math, re, uuid, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/pdb/kicad/pdb.kicad_sch'
SYMDIR = '/usr/share/kicad/symbols/'
PROJECT = 'pdb'
ROOT_UUID = str(uuid.UUID('a1b2c3d4-0000-4000-8000-000000000001'))


def uid():
    return str(uuid.uuid4())


# ------------------------------------------------------------- sexp helpers
def tokenize(s):
    toks, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c in ' \t\r\n':
            i += 1
        elif c in '()':
            toks.append(c); i += 1
        elif c == '"':
            j = i + 1
            while s[j] != '"':
                j += 2 if s[j] == '\\' else 1
            toks.append(('s', s[i + 1:j])); i = j + 1
        else:
            j = i
            while j < n and s[j] not in ' \t\r\n()':
                j += 1
            toks.append(s[i:j]); i = j
    return toks


def parse(toks):
    pos = 0

    def rd():
        nonlocal pos
        t = toks[pos]
        if t == '(':
            pos += 1
            lst = []
            while toks[pos] != ')':
                lst.append(rd())
            pos += 1
            return lst
        pos += 1
        return t
    return rd()


def extract_symbol(lib, name):
    txt = open(SYMDIR + lib + '.kicad_sym').read()
    m = re.search(r'\n  \(symbol "%s"' % re.escape(name), txt)
    if not m:
        raise KeyError(lib + ':' + name)
    start = m.start() + 1
    depth, i = 0, start
    instr = False
    while True:
        c = txt[i]
        if instr:
            if c == '\\':
                i += 1
            elif c == '"':
                instr = False
        else:
            if c == '"':
                instr = True
            elif c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    break
        i += 1
    block = txt[start:i + 1].lstrip()
    return block


def sym_pins(block):
    tree = parse(tokenize(block))
    pins = {}

    def walk(node):
        if isinstance(node, list) and node and node[0] == 'pin':
            at = [x for x in node if isinstance(x, list) and x[0] == 'at'][0]
            num = [x for x in node if isinstance(x, list) and x[0] == 'number'][0][1][1]
            pins[num] = (float(at[1]), float(at[2]), float(at[3]))
        elif isinstance(node, list):
            for c in node:
                walk(c)
    walk(tree)
    return pins


TPS_TMPL = '''  (symbol "{name}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)
    (property "Reference" "U" (at 0 11.43 0) (effects (font (size 1.27 1.27))))
    (property "Value" "{name}" (at 0 -11.43 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "{fp}" (at 0 -13.97 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "https://www.ti.com/lit/ds/symlink/{ds}.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Description" "{desc}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (symbol "{name}_0_1"
      (rectangle (start -7.62 8.89) (end 7.62 -8.89) (stroke (width 0.254) (type default)) (fill (type background)))
    )
    (symbol "{name}_1_1"
      (pin power_in line (at -10.16 5.08 0) (length 2.54) (name "VIN" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      (pin input line (at -10.16 0 0) (length 2.54) (name "EN" (effects (font (size 1.27 1.27)))) (number "3" (effects (font (size 1.27 1.27)))))
      (pin input line (at -10.16 -5.08 0) (length 2.54) (name "RT/CLK" (effects (font (size 1.27 1.27)))) (number "4" (effects (font (size 1.27 1.27)))))
      (pin passive line (at 10.16 5.08 180) (length 2.54) (name "BOOT" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      (pin passive line (at 10.16 2.54 180) (length 2.54) (name "SW" (effects (font (size 1.27 1.27)))) (number "8" (effects (font (size 1.27 1.27)))))
      (pin passive line (at 10.16 -2.54 180) (length 2.54) (name "COMP" (effects (font (size 1.27 1.27)))) (number "6" (effects (font (size 1.27 1.27)))))
      (pin input line (at 10.16 -5.08 180) (length 2.54) (name "FB" (effects (font (size 1.27 1.27)))) (number "5" (effects (font (size 1.27 1.27)))))
      (pin power_in line (at -2.54 -11.43 90) (length 2.54) (name "GND" (effects (font (size 1.27 1.27)))) (number "7" (effects (font (size 1.27 1.27)))))
      (pin power_in line (at 2.54 -11.43 90) (length 2.54) (name "PAD" (effects (font (size 1.27 1.27)))) (number "9" (effects (font (size 1.27 1.27)))))
    )
  )'''


def tps_symbol(ic):
    ds = 'tps54560' if '560' in ic else 'tps54360'
    cur = '5 A' if '560' in ic else '3.5 A'
    return TPS_TMPL.format(name=ic, fp=FP['U'], ds=ds,
                           desc=f'60V input, {cur} step-down converter with Eco-mode, SO-PowerPAD-8 (DDA)')


def indent_block(block, prefix_name):
    """Rename top-level symbol to lib:name for embedding in lib_symbols."""
    return re.sub(r'^\(symbol "([^"]+)"', lambda m: '(symbol "%s:%s"' % (prefix_name, m.group(1)), block, count=1)


def lib_symbol_text(libid):
    lib, name = libid.split(':')
    if lib == 'pdb':
        blk = tps_symbol(name)
        blk = blk.replace('(symbol "%s" (pin_names' % name, '(symbol "pdb:%s" (pin_names' % name, 1)
        return blk
    blk = extract_symbol(lib, name)
    blk = indent_block(blk, lib)
    return '  ' + blk


# ------------------------------------------------------------- geometry
def rot_pin(px, py, ang):
    a = math.radians(ang)
    return px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)


def fmt(v):
    return ('%.4f' % v).rstrip('0').rstrip('.') if '.' in ('%.4f' % v) else '%.4f' % v


# schematic position (x, y, rot) of each part key inside a rail block
POS = {
    'U': (63.5, 50.8, 0),
    'REN1': (22.86, 27.94, 0), 'REN2': (22.86, 55.88, 0), 'RRT': (38.1, 78.74, 0),
    'CBOOT': (165.1, 22.86, 0), 'L': (152.4, 45.72, 90), 'D': (104.14, 68.58, 270),
    'RFBH': (78.74, 86.36, 0), 'RFBL': (78.74, 104.14, 0),
    'RFBHB': (91.44, 78.74, 0), 'RFBHA': (91.44, 96.52, 0), 'JP': (106.68, 88.9, 0),
    'RC': (50.8, 86.36, 0), 'CC': (50.8, 104.14, 0), 'CF': (66.04, 96.52, 0),
    'J_OUT': (127, 111.76, 0),
}
for j in range(4):
    POS[f'CIN{j}'] = (88.9 + 15.24 * j, 22.86 + (j % 2) * 17.78, 0)
    POS[f'COUT{j}'] = (139.7 + 15.24 * j, 71.12 + (j % 2) * 17.78, 0)
BLOCK_ORIGIN = {1: (12.7, 20.32), 2: (212.09, 20.32), 3: (411.48, 20.32), 4: (12.7, 160.02), 5: (212.09, 160.02)}
BOARD_BLOCK = (411.48, 160.02)

out = []
wires = []
labels = []
symbols = []
texts = []
used_libids = {}
refs_pos = {}


def add_wire(x1, y1, x2, y2):
    wires.append(f'  (wire (pts (xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)})) (stroke (width 0) (type default)) (uuid "{uid()}"))')


def add_label(name, x, y, ang):
    just = 'left bottom' if ang in (0, 90) else 'right bottom'
    labels.append(f'  (label "{name}" (at {fmt(x)} {fmt(y)} {ang}) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify {just})) (uuid "{uid()}"))')


def place_symbol(part, x, y, rot, label_fn):
    libid = part['sym']
    if libid not in used_libids:
        used_libids[libid] = lib_symbol_text(libid)
    blk = used_libids[libid]
    pins = sym_pins(blk)
    ref, val, fpn = part['ref'], part['value'], part['fp']
    props = []
    # reference/value text placed beside the symbol
    props.append(f'    (property "Reference" "{ref}" (at {fmt(x + 3.81)} {fmt(y - 1.27)} 0) (effects (font (size 1.27 1.27)) (justify left)))')
    props.append(f'    (property "Value" "{val}" (at {fmt(x + 3.81)} {fmt(y + 1.27)} 0) (effects (font (size 1.27 1.27)) (justify left)))')
    props.append(f'    (property "Footprint" "{fpn}" (at {fmt(x)} {fmt(y)} 0) (effects (font (size 1.27 1.27)) hide))')
    props.append(f'    (property "Datasheet" "~" (at {fmt(x)} {fmt(y)} 0) (effects (font (size 1.27 1.27)) hide))')
    pin_lines = ''.join(f'    (pin "{n}" (uuid "{uid()}"))\n' for n in pins)
    su = str(uuid.uuid5(uuid.NAMESPACE_DNS, 'pdb-' + ref))
    part['uuid'] = su
    symbols.append(
        f'  (symbol (lib_id "{libid}") (at {fmt(x)} {fmt(y)} {rot}) (unit 1) (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)\n'
        f'    (uuid "{su}")\n' + '\n'.join(props) + '\n' + pin_lines +
        f'    (instances (project "{PROJECT}" (path "/{ROOT_UUID}" (reference "{ref}") (unit 1))))\n  )')
    # connect each pin with a stub + label
    for num, net in part['nets'].items():
        px, py, pa = pins[num]
        rx, ry = rot_pin(px, py, rot)
        sx, sy = x + rx, y - ry                     # pin connection point (screen coords)
        # outward direction = opposite of pin angle (pin points toward body)
        ox, oy = rot_pin(math.cos(math.radians(pa + 180)), math.sin(math.radians(pa + 180)), rot)
        dx, dy = round(ox), round(-oy)             # screen direction
        L = 2.54
        ex, ey = sx + dx * L, sy + dy * L
        if net == 'GND':
            place_gnd(ex, ey, sx, sy)
        else:
            add_wire(sx, sy, ex, ey)
            ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[(dx, dy)]
            add_label(net, ex, ey, ang)


def place_gnd(ex, ey, sx, sy):
    libid = 'power:GND'
    if libid not in used_libids:
        used_libids[libid] = lib_symbol_text(libid)
    # GND symbol pin at (0,0) pointing down; put it at the end of a stub that goes toward the symbol
    add_wire(sx, sy, ex, ey)
    n = len(symbols) + 1
    su = uid()
    symbols.append(
        f'  (symbol (lib_id "power:GND") (at {fmt(ex)} {fmt(ey)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no)\n'
        f'    (uuid "{su}")\n'
        f'    (property "Reference" "#PWR0{n:03d}" (at {fmt(ex)} {fmt(ey + 6.35)} 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'    (property "Value" "GND" (at {fmt(ex)} {fmt(ey + 3.81)} 0) (effects (font (size 1.27 1.27))))\n'
        f'    (property "Footprint" "" (at {fmt(ex)} {fmt(ey)} 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'    (property "Datasheet" "" (at {fmt(ex)} {fmt(ey)} 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'    (pin "1" (uuid "{uid()}"))\n'
        f'    (instances (project "{PROJECT}" (path "/{ROOT_UUID}" (reference "#PWR0{n:03d}") (unit 1))))\n  )')


def place_flag(net, x, y, k):
    libid = 'power:PWR_FLAG'
    if libid not in used_libids:
        used_libids[libid] = lib_symbol_text(libid)
    su = uid()
    symbols.append(
        f'  (symbol (lib_id "power:PWR_FLAG") (at {fmt(x)} {fmt(y)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no)\n'
        f'    (uuid "{su}")\n'
        f'    (property "Reference" "#FLG0{k:02d}" (at {fmt(x)} {fmt(y - 3.81)} 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'    (property "Value" "PWR_FLAG" (at {fmt(x)} {fmt(y - 2.54)} 0) (effects (font (size 1.27 1.27))))\n'
        f'    (property "Footprint" "" (at {fmt(x)} {fmt(y)} 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'    (property "Datasheet" "~" (at {fmt(x)} {fmt(y)} 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'    (pin "1" (uuid "{uid()}"))\n'
        f'    (instances (project "{PROJECT}" (path "/{ROOT_UUID}" (reference "#FLG0{k:02d}") (unit 1))))\n  )')
    add_wire(x, y, x, y + 2.54 if net == 'GND' else y + 2.54)
    if net == 'GND':
        place_gnd(x, y + 5.08, x, y + 2.54)
    else:
        add_label(net, x, y + 2.54, 270 if False else 0)


def add_text(s, x, y, size=1.27, bold=False):
    s = s.replace('"', "'")
    texts.append(f'  (text "{s}" (at {fmt(x)} {fmt(y)} 0) (effects (font (size {size} {size}){" bold" if bold else ""}) (justify left bottom)) (uuid "{uid()}"))')


parts = build_parts()

# ---------------------------------------------------------------- placement
for p in parts:
    rail, key = p['rail'], p['key']
    if rail in BLOCK_ORIGIN and key in POS:
        ox, oy = BLOCK_ORIGIN[rail]
        x, y, r = POS[key]
        place_symbol(p, ox + x, oy + y, r, None)

# board-level block: input connector, bulk caps, mounting holes, power flags
bx, by = BOARD_BLOCK
bp = {p['key']: p for p in parts if p['rail'] == 0}
place_symbol(bp['J_VIN'], bx + 30.48, by + 30.48, 0, None)
place_symbol(bp['CBULK1'], bx + 63.5, by + 30.48, 0, None)
place_symbol(bp['CBULK2'], bx + 88.9, by + 30.48, 0, None)
for k in range(4):
    place_symbol(bp[f'H{k}'], bx + 30.48 + 25.4 * k, by + 76.2, 0, None)
place_flag('VIN', bx + 114.3, by + 25.4, 1)
place_flag('GND', bx + 127, by + 25.4, 2)
add_text('Board-level: 48 V bus input, bulk capacitors, mounting holes', bx, by + 5.08, 2.0, True)
add_text('PWR_FLAGs mark VIN and GND as driven by the input connector', bx + 101.6, by + 12.7)
add_text('Mounting holes (M3)', bx + 30.48, by + 66.04)
add_text('Bulk caps: 2 x 100 uF / 100 V electrolytic across the 48 V bus', bx + 50.8, by + 50.8)

for rail, (ox, oy) in BLOCK_ORIGIN.items():
    c, d = CFG[rail], RAILS_CALC[rail]
    add_text(c['title'], ox, oy + 2.54, 2.5, True)
    vtxt = '24.02 V (JP1 open) / 22.16 V (JP1 bridged)' if rail == 3 else f"{d['vout_actual']} V"
    add_text(f"{c['ic']}  fsw = {d['fsw_kHz']:.0f} kHz  Vout = 0.8 V x (1 + RHS/RLS) = {vtxt}", ox, oy + 7.62)
    add_text('Input caps', ox + 88.9, oy + 12.7)
    add_text('UVLO divider: start ~36 V, stop ~32 V', ox + 5.08, oy + 12.7)
    add_text('Hot loop: VIN caps - IC - D - GND must stay tiny on the PCB', ox + 5.08, oy + 118.0)
    add_text('Feedback divider', ox + 76.2, oy + 71.0)
    add_text('Loop compensation (Rc, Cc, Cf)', ox + 38.1, oy + 71.0)
    add_text('Output caps', ox + 139.7, oy + 58.0)
    if rail == 3:
        add_text('Bridge JP1 -> 22.2 V ; open -> 24 V', ox + 91.44, oy + 70.0)

# ---------------------------------------------------------------- write file
lib_text = '\n'.join(used_libids[k] for k in used_libids)
body = f'''(kicad_sch (version 20230121) (generator eeschema)

  (uuid "{ROOT_UUID}")

  (paper "A2")

  (title_block
    (title "48 V Multi-Rail Buck Power Distribution Board")
    (date "2026-12-12")
    (rev "A")
    (company "Round 2 - Electronics task")
    (comment 1 "5 rails: 28V/5A, 12V/4A, 22.2V|24V/0.82A, 5V/1A, 5V/2.5A")
    (comment 2 "TPS54560 (rails 1,2) and TPS54360 (rails 3,4,5)")
  )

  (lib_symbols
{lib_text}
  )

''' + '\n'.join(wires) + '\n' + '\n'.join(labels) + '\n' + '\n'.join(texts) + '\n' + '\n'.join(symbols) + f'''

  (sheet_instances
    (path "/" (page "1"))
  )
)
'''
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, 'w').write(body)
print('wrote', OUT, len(symbols), 'symbols')

import json as _json
_json.dump({p['ref']: p['uuid'] for p in parts if 'uuid' in p}, open(os.path.join(os.path.dirname(OUT), '..', 'scripts', 'refs.json'), 'w'), indent=0)

# ---------------------------------------------------------- project symbol library
libdir = os.path.dirname(OUT)
syms = '\n'.join(tps_symbol(n) for n in ('TPS54560DDA', 'TPS54360DDA'))
open(os.path.join(libdir, 'pdb.kicad_sym'), 'w').write(
    '(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)\n' + syms + '\n)\n')
open(os.path.join(libdir, 'sym-lib-table'), 'w').write(
    '(sym_lib_table\n  (lib (name "pdb")(type "KiCad")(uri "${KIPRJMOD}/pdb.kicad_sym")(options "")(descr "Project symbols: TPS54x60 (DDA)"))\n)\n')
