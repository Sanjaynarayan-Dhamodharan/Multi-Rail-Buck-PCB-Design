# Multi-Rail Power Distribution Board (48 V Buck PDB)
SMD = Surface Mount Device

This is my Round 2 Electronics task: a power distribution board that takes a **48 V** input and makes **five separate DC-DC buck outputs** from it. The whole thing is designed in KiCad (schematic + 2-layer PCB), and every IC and passive is **SMD**. The only through-hole parts are the screw terminals and mounting holes.

| Rail | Output | Max load |
|---|---|---|
| 1 |    28 V |     5 A |
| 2 |    12 V |     4 A |
| 3 |    22.2 V |   0.82 A |
| 4 |    5 V |      1 A |
| 5 |    5 V |      2.5 A |

Board size is 244 x 76 mm.

---

## What's in this repo

- `kicad/pdb.kicad_pro`, `pdb.kicad_sch`, `pdb.kicad_pcb` are the KiCad project, schematic and PCB.
- `kicad/pdb.kicad_sym` and `sym-lib-table` hold my symbols for the TPS54560 and TPS54360, because KiCad doesn't ship them.
- `kicad/pdb-erc.rpt` and `pdb-drc.rpt` are the ERC and DRC reports.
- `BOM.csv` is the bill of materials.
- `docs/` has the schematic PDF, the screenshots and the 3D renders.
- `scripts/` has the Python I used to calculate values and generate the files.

---

## 1. How I picked the ICs

**Buck Converter**: I chose the buck converter as every input is less than 48V. This region is where buck converters perform well. For example, if I took a linear regulator for this task, it would have a lot of heat loss, causing the maxium output to fall.

*I used TI's **TPS54560** for **5 A** and **TPS54360** for **3 A**: (Step Down DC/DC buck converter) (Uses Schottky Diodes)

| Chip | Input max | Output current | Used for |

| TPS54560 | 60 V | 5 A | Rail 1 (28 V / **5 A**) and Rail 2 (12 V / **4 A**) |
| TPS54360 | 60 V | 3.5 A | Rail 3 (**0.82 A**), Rail 4 (**1 A**) and Rail 5 (**2.5 A**) |

Reasons why I chose these chips:
1. **60V Input**: The fact that the maximum input these chips can handle is 60 V helps since out maximum bus yields 48V. This gives me that guarantee that the voltage wont spike and cause any issues to the system. 
2. **Same pinout**: Both of these chips have the same pin outs so I dont have to worry about getting the wiring mixed up. It's like the same procedure for each of the rails so it makes it less complicated.
3. **Use of Schottky Diode** Schottky diodes are relative inexpensive compared to clunky relay modules and such and they have very high switching speed, which would be useful in this use case.

---

## 2. Feedback resistor calculations

The chip regulates its FB pin to 0.8 V. A two-resistor divider from the output sets the voltage:

**Vout = 0.8 V x (1 + RHS / RLS)** High side and Low side resistance of the voltage divider 

I fixed the low-side resistor RLS at **10 kΩ** on every rail 

--> **RHS = RLS x (Vout - 0.8) / 0.8**

As an example, let us look at Rail 1:

RLS = 10k, Vout = 28.... so RHS = 10k * (28-0.8)/0.8 = 340 k.

Following this, we get:
Rail 2: 140k
Rail 3: 290k
Rail 4: 267k
Rail 5: 52k


## 4. Schematic

The same circuit repeats for each rail, only the values change. The PDF with everything is in `docs/pdb_schematic.pdf`.

Idk how to add photos here, so for each of them, go to the docs folder and then you'll see sch..... from there. Or just open the pdb_schematics pdf and that one has the whole thing.

**Rail 1: 28 V / 5 A**
[Rail 1](docs/sch_rail1.png)

**Rail 2: 12 V / 4 A**
[Rail 2](docs/sch_rail2.png)

**Rail 3: 22.2 V or 24 V / 0.82 A**
[Rail 3](docs/sch_rail3.png)

**Rail 4: 5 V / 1 A**
[Rail 4](docs/sch_rail4.png)

**Rail 5: 5 V / 2.5 A**
[Rail 5](docs/sch_rail5.png)

**Board level (VIN input and overall)**
[Board level](docs/sch_board.png)

---

## 5. PCB layout

Same here, go to these images for it.

![PCB top](docs/pcb_top.png)

Close-up of rails 1 and 2:

![Close-up](docs/pcb_cell_closeup.png)

3D renders:

![3D top](docs/3d_top.png)
![3D perspective](docs/3d_persp.png)

(The 3D view shows the component models only, without copper or silkscreen.)

---

## 6. ERC and DRC

Both checks pass with **zero errors**, and the PCB has no unconnected nets. I also checked the schematic against the PCB, and every pad matches (229 of 229). The reports are in `kicad/pdb-erc.rpt` and `pdb-drc.rpt`.

ERC report (Sat Dec 12 00:54:13 2026, Encoding UTF8)

***** Sheet /

 ** ERC messages: 0  Errors 0  Warnings 0

and 

** Drc report for /home/claude/pdb/kicad/pdb.kicad_pcb **
** Created on 2026-12-12 00:54:15 **

** Found 0 DRC violations **

** Found 0 unconnected pads **

** Found 0 Footprint errors **

** End of Report **


---