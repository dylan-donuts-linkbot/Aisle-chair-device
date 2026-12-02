# Aisle adapter

Parametric CAD for two separate chromoly legs that let a TiLite rigid wheelchair roll down an airplane
aisle with its pushrim wheels removed. Rev F: every metal part comes from SendCutSend. Each nub is
1.00 x 0.095 4130 tube, stiffened by two flat bars, with a laser-cut slot that slides over the two bolts
across the rear of the frame tube. Tabs in slots locate the welds. Rounded fork plates bolt on over a
cradle that hugs the leg. There are no cross tubes, so the legs pack into a backpack. Margins are worked
at a 180 lb rider.

## Files

| Path | What it is |
|---|---|
| `output/sendcutsend/` | The six upload files, named with material, thickness and quantity. DXFs are in millimetres |
| `output/aisle_adapter_assembly.step` | Both legs, named parts, opens in Fusion, SolidWorks, FreeCAD, Onshape |
| `output/stl/nub_fit_test.stl` | Nub with a grip, to 3D print and try on the chair before ordering anything |
| `output/stl/` | `leg_weldment.stl`, the wheel parts and the cradle, one side |
| `output/aisle_adapter_viewer.html` | Source of the published 3D viewer page |
| `output/model_report.json` | Mass, envelope, clash check and chair fit check read back from the solids |
| `output/calcs.json` | Load cases, joint contact forces, stresses and the nub options |
| `cad/aisle_adapter.py` | The model. All dimensions are in the `P` dictionary at the top |
| `cad/calcs.py` | Hand calculations, with a beam model of one prong and a contact model of the joint |
| `cad/drawings.py` | To-scale SVG drawings |
| `cad/build_viewer.py` | Builds the viewer page from the solids |

## Ordering

Upload the six files in `output/sendcutsend/`. Turn on M5 tapping for all three holes in the outer fork
plates, and tumbling on both plate files. The tube files are modeled the way the tube laser cuts, with every wall perpendicular to the tube
surface. The slot therefore measures 0.244 at the bore and 0.301 at the surface, and needs no filing.
The five leg holes come out pinched at the bore and get drilled through at 5.2 mm afterward. The stiffener
bar tabs are cut 0.05 in proud, which keeps the part over the 0.375 in minimum size for 0.250 chromoly, and
get filed flush after welding.

## Changing the design

Edit `P` in `cad/aisle_adapter.py`, then:

```bash
python3 -m venv .venv
.venv/bin/pip install -r cad/requirements.txt
cd cad
../.venv/bin/python aisle_adapter.py
../.venv/bin/python calcs.py
../.venv/bin/python build_viewer.py
```

The values most likely to change after measuring the chair:

| Parameter | Now | Set it from |
|---|---|---|
| `nub_height` | 12.74 | Floor to tube center, wheels on, minus 0.25. The fork also moves it 0.50 either way |
| `bolt_d` | 0.236 | Bolt diameter, or the spacer around it if there is one. The fit check fails if it outgrows the slot |
| `slot_w` | 0.244 | Slot width at the bore. Keep it about 0.008 over the bolt, so the wrap takes load before the bolts do |
| `bolt1_from_end` | 0.60 | Tube end to first bolt center. Scaled from a drawing |
| `bolt_spacing` | 1.00 | First bolt center to second. Scaled from a drawing |
| `tip_land` | 0.20 | How far the nub runs past the second bolt, limited by clear depth |
| `chair_tube_wall` | 0.065 | Measured bore: wall = (1.25 - bore) / 2. The wrap OD follows |
| `wheel_d` | 76 mm | A larger wheel grows the leg's depth past the nub length |

The stiffener bars follow the slot root, because the rear tab has to stay behind it or the bar stops
helping where the stress peaks.

## Status

Concept, not a certified mobility device. Stresses are hand estimates and a simple beam model, not FEA.
Bolt positions are scaled from TiLite's service manual and have not been measured on the chair. The nose
wrap carries real load, and the margins depend on it being snug. There are no brakes. SendCutSend prices
come from the upload, so the costs on the viewer page are estimates, and tapping 0.125 in 6061 still needs
confirming on their site.
