"""Shared design data for the 48 V multi-rail buck PDB.

Everything (schematic, PCB, BOM, README tables) is generated from this one
description so the schematic and the layout cannot drift apart.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
RAILS_CALC = {r['rail']: r for r in json.load(open(os.path.join(HERE, 'rails.json')))}

FP = {
    'U':    'Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias',
    'R':    'Resistor_SMD:R_0603_1608Metric',
    'C0603': 'Capacitor_SMD:C_0603_1608Metric',
    'C1210': 'Capacitor_SMD:C_1210_3225Metric',
    'CBULK': 'Capacitor_SMD:CP_Elec_10x10',
    'L_BIG': 'Inductor_SMD:L_Bourns_SRR1260',
    'L_MID': 'Inductor_SMD:L_Bourns_SRR1260',
    'D_SMC': 'Diode_SMD:D_SMC',
    'D_SMB': 'Diode_SMD:D_SMB',
    'J':    'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal',
    'JP':   'Jumper:SolderJumper-2_P1.3mm_Open_Pad1.0x1.5mm',
    'H':    'MountingHole:MountingHole_3.2mm_M3',
}

# per-rail configuration ------------------------------------------------------
CFG = {
 1: dict(vout='+28V',   ic='TPS54560DDA', n_cin=4, cin='4.7uF 100V X7R', n_cout=4, cout='22uF 50V X7R',
         L='27uH 8A', lfp='L_BIG', dfp='D_SMC', dval='Schottky 100V 5A', wp=2.0, wv=2.0,
         label='28 V / 5 A', rcc='C0603', title='Rail 1: 48 V to 28 V @ 5 A'),
 2: dict(vout='+12V',   ic='TPS54560DDA', n_cin=3, cin='4.7uF 100V X7R', n_cout=3, cout='22uF 25V X7R',
         L='22uH 6.5A', lfp='L_BIG', dfp='D_SMC', dval='Schottky 100V 5A', wp=2.0, wv=2.0,
         label='12 V / 4 A', title='Rail 2: 48 V to 12 V @ 4 A'),
 3: dict(vout='+24V',   ic='TPS54360DDA', n_cin=2, cin='2.2uF 100V X7R', n_cout=2, cout='10uF 50V X7R',
         L='120uH 1.5A', lfp='L_MID', dfp='D_SMB', dval='Schottky 100V 3A', wp=1.2, wv=1.2,
         label='22.2 V or 24 V / 0.82 A', title='Rail 3: 48 V to 22.2 V / 24 V @ 0.82 A'),
 4: dict(vout='+5V_1A', ic='TPS54360DDA', n_cin=2, cin='2.2uF 100V X7R', n_cout=2, cout='22uF 16V X7R',
         L='39uH 1.5A', lfp='L_MID', dfp='D_SMB', dval='Schottky 100V 3A', wp=1.2, wv=1.2,
         label='5 V / 1 A', title='Rail 4: 48 V to 5 V @ 1 A'),
 5: dict(vout='+5V_2A5',ic='TPS54360DDA', n_cin=2, cin='4.7uF 100V X7R', n_cout=3, cout='22uF 16V X7R',
         L='15uH 3.6A', lfp='L_MID', dfp='D_SMB', dval='Schottky 100V 3A', wp=1.2, wv=1.2,
         label='5 V / 2.5 A', title='Rail 5: 48 V to 5 V @ 2.5 A'),
}


def res(v):
    """'93.1k' -> '93.1k' (value text for schematic)."""
    return v


def build_parts():
    """Return list of part dicts (ref order = rail order)."""
    parts = []
    cnt = {}

    def ref(prefix):
        cnt[prefix] = cnt.get(prefix, 0) + 1
        return f'{prefix}{cnt[prefix]}'

    def add(prefix, **kw):
        kw['ref'] = ref(prefix)
        parts.append(kw)
        return kw

    # board-level parts first so J1 = VIN connector
    add('J', rail=0, key='J_VIN', sym='Connector:Screw_Terminal_01x02', value='VIN 48V IN', fp=FP['J'],
        nets={'1': 'VIN', '2': 'GND'})
    for k in (1, 2):
        add('C', rail=0, key=f'CBULK{k}', sym='Device:C_Polarized', value='100uF 100V', fp=FP['CBULK'],
            nets={'1': 'VIN', '2': 'GND'})
    for rail in range(1, 6):
        c = CFG[rail]; d = RAILS_CALC[rail]; n = str(rail); vo = c['vout']
        add('U', rail=rail, key='U', sym='pdb:' + c['ic'], value=c['ic'], fp=FP['U'],
            nets={'1': f'BOOT{n}', '2': 'VIN', '3': f'EN{n}', '4': f'RT{n}', '5': f'FB{n}',
                  '6': f'COMP{n}', '7': 'GND', '8': f'SW{n}', '9': 'GND'})
        add('L', rail=rail, key='L', sym='Device:L', value=c['L'], fp=FP[c['lfp']],
            nets={'1': f'SW{n}', '2': vo})
        add('D', rail=rail, key='D', sym='Device:D_Schottky', value=c['dval'], fp=FP[c['dfp']],
            nets={'1': f'SW{n}', '2': 'GND'})
        add('C', rail=rail, key='CBOOT', sym='Device:C', value='100nF 50V', fp=FP['C0603'],
            nets={'1': f'BOOT{n}', '2': f'SW{n}'})
        for j in range(c['n_cin']):
            add('C', rail=rail, key=f'CIN{j}', sym='Device:C', value=c['cin'], fp=FP['C1210'],
                nets={'1': 'VIN', '2': 'GND'})
        for j in range(c['n_cout']):
            add('C', rail=rail, key=f'COUT{j}', sym='Device:C', value=c['cout'], fp=FP['C1210'],
                nets={'1': vo, '2': 'GND'})
        add('R', rail=rail, key='RRT', sym='Device:R', value=d['RT'], fp=FP['R'],
            nets={'1': f'RT{n}', '2': 'GND'})
        add('R', rail=rail, key='REN1', sym='Device:R', value=d['UVLO_R1'], fp=FP['R'],
            nets={'1': 'VIN', '2': f'EN{n}'})
        add('R', rail=rail, key='REN2', sym='Device:R', value=d['UVLO_R2'], fp=FP['R'],
            nets={'1': f'EN{n}', '2': 'GND'})
        if rail == 3:
            add('R', rail=rail, key='RFBHB', sym='Device:R', value='23.2k', fp=FP['R'],
                nets={'1': vo, '2': 'FBM3'})
            add('R', rail=rail, key='RFBHA', sym='Device:R', value='267k', fp=FP['R'],
                nets={'1': 'FBM3', '2': f'FB{n}'})
            add('JP', rail=rail, key='JP', sym='Jumper:SolderJumper_2_Open', value='Bridge = 22.2V', fp=FP['JP'],
                nets={'1': vo, '2': 'FBM3'})
        else:
            add('R', rail=rail, key='RFBH', sym='Device:R', value=d['RHS'], fp=FP['R'],
                nets={'1': vo, '2': f'FB{n}'})
        add('R', rail=rail, key='RFBL', sym='Device:R', value=d['RLS'], fp=FP['R'],
            nets={'1': f'FB{n}', '2': 'GND'})
        add('R', rail=rail, key='RC', sym='Device:R', value=d['Rc'], fp=FP['R'],
            nets={'1': f'COMP{n}', '2': f'COMPM{n}'})
        add('C', rail=rail, key='CC', sym='Device:C', value=d['Cc'] + ' 50V', fp=FP['C0603'],
            nets={'1': f'COMPM{n}', '2': 'GND'})
        add('C', rail=rail, key='CF', sym='Device:C', value=d['Cf'] + ' C0G', fp=FP['C0603'],
            nets={'1': f'COMP{n}', '2': 'GND'})
        add('J', rail=rail, key='J_OUT', sym='Connector:Screw_Terminal_01x02', value=f"OUT {c['label']}",
            fp=FP['J'], nets={'1': vo, '2': 'GND'})
    for k in range(4):
        add('H', rail=0, key=f'H{k}', sym='Mechanical:MountingHole', value='M3', fp=FP['H'], nets={})
    return parts


if __name__ == '__main__':
    for p in build_parts():
        print(p['ref'], p['rail'], p['key'], p['value'], p['nets'])
