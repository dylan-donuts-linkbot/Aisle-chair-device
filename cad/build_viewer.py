#!/usr/bin/env python3
"""Build the interactive viewer page from the CAD solids, drawings and calculations.

Meshes are tessellated from the same solids as the STEP file, so the viewer cannot drift from it.
Writes ../output/aisle_adapter_viewer.html.
"""
import base64
import json
import pathlib
import struct
import sys

import cadquery as cq

from aisle_adapter import IN, OUT, V, build, chair_context, report
from drawings import all_drawings

HERE = pathlib.Path(__file__).resolve().parent


def box(xmin, xmax, ymin, ymax, zmin, zmax):
    return cq.Solid.makeBox((xmax - xmin) * IN, (ymax - ymin) * IN, (zmax - zmin) * IN, V(xmin, ymin, zmin))


def tess(shape, tol=0.04, ang=0.22):
    verts, tris = shape.tessellate(tol, ang)
    flat = [c / IN for v in verts for c in (v.x, v.y, v.z)]
    idx = [i for t in tris for i in t]
    pos = struct.pack(f"<{len(flat)}f", *flat)
    if len(verts) < 65536:
        ind = struct.pack(f"<{len(idx)}H", *idx)
        wide = False
    else:
        ind = struct.pack(f"<{len(idx)}I", *idx)
        wide = True
    return dict(p=base64.b64encode(pos).decode(), i=base64.b64encode(ind).decode(), w=wide, t=len(tris))


def main():
    parts, d = build()
    rep = report(parts, d)
    calcs = json.loads((OUT / "calcs.json").read_text())

    # Split each leg so its run can stretch with the nub height slider
    z_split = d["z_nub"] - 1.2
    d["z_split"] = z_split
    for tag in "LR":
        leg = parts.pop(f"leg_{tag}")
        lo = leg["shape"].intersect(box(-12, 12, -3, 3, 0, z_split))
        hi = leg["shape"].intersect(box(-12, 12, -3, 3, z_split, 24))
        parts[f"leglow_{tag}"] = dict(shape=lo, material=leg["material"], group="frame")
        parts[f"legup_{tag}"] = dict(shape=hi, material=leg["material"], group="frame")

    def role(n):
        base = n.split("_")[0]
        if base == "leglow":
            return "legLow"
        return "upper" if base in ("legup", "nub", "wrap", "bart", "barb") else "fixed"

    def explode(n):
        s = 1 if n.endswith("_R") else -1
        base = n.split("_")[0]
        return {
            "nub": [0, 0, 1.5], "wrap": [0, 3.4, 1.5], "bart": [0, -2.6, 2.1], "barb": [0, -2.6, 0.9],
            "plateo": [s * 1.1, 0, 0], "platei": [-s * 1.1, 0, 0], "cradle": [0, 0, -0.8], "plug": [0, -1.8, -0.6],
            "tire": [0, 0, -1.7], "core": [0, 0, -1.7], "bearings": [0, 0, -1.7], "axle": [0, 0, -1.7], "screws": [s * 1.7, 0, -1.7],
        }.get(base, [0, 0, 0])

    out_parts = []
    tris = 0
    for n, p in parts.items():
        m = tess(p["shape"])
        tris += m["t"]
        out_parts.append(dict(n=n, m=p["material"], role=role(n), ex=explode(n), p=m["p"], i=m["i"], w=m["w"]))

    # True capped section through the stiffener bars, so the bars, tabs and both bolts show
    xc = d["x_leg"] + 0.05
    cut_box = box(xc, 12, -6, 12, 0, 20)
    stub, bolts = chair_context(d, 1)
    sect_src = {n: parts[n] for n in ("legup_R", "leglow_R", "nub_R", "wrap_R", "bart_R", "barb_R")}
    sect_src["chairstub_R"] = dict(shape=stub, material="chair")
    for i, b in enumerate(bolts):
        sect_src[f"bolt{i}_R"] = dict(shape=b, material="bolt")
    out_sect = []
    for n, p in sect_src.items():
        m = tess(p["shape"].cut(cut_box))
        tris += m["t"]
        out_sect.append(dict(n=n, m=p["material"], role=role(n) if n in parts else "upper", ex=[0, 0, 0], p=m["p"], i=m["i"], w=m["w"]))

    keep = ("spacing", "leg_od", "wheel_r", "wheel_d", "wheel_w", "wheel_offset", "z_axle", "z_leg_bottom", "z_nub", "z_top", "z_split",
            "x_leg", "y_rear", "y_leg_front", "y_tube_end", "y_tip", "y_bolt1", "y_bolt2", "engagement", "nub_total", "nub_od",
            "chair_tube_id", "bolt_d", "plate_half_outer", "z_mid")
    data = dict(parts=out_parts, sect=out_sect, d={k: round(d[k], 4) for k in keep},
                env=rep["envelope_in"], leg=rep["one_leg_in"], mass=rep["mass_total_lb"], cut_x=round(xc, 3))

    dr = all_drawings(d, rep)
    tmpl = (HERE / "viewer_template.html").read_text()

    j, b, l, fk = calcs["joint"], calcs["bolts"], calcs["legs"], calcs["fork"]
    w = calcs["tube_wall_bearing"]
    wl = calcs["leg_weld"]
    jl, bl = calcs["joint_loose"], calcs["bolts_loose"]
    one = rep["one_leg_in"]
    mp = rep["mass_by_part"]

    def group(*names):
        return sum(v for k, v in mp.items() if k.split("_")[0] in names)

    def num(v):
        return "99+" if v >= 99 else f'{v:.0f}' if v >= 10 else f'{v:.1f}' if v >= 1.25 else f'{v:.2f}'

    def cell(v):
        cls = "ok" if v >= 1.25 else "watch" if v >= 1.0 else "bad"
        return f'<td><span class="pill {cls}">{num(v)}</span></td>'

    def row(name, vals):
        return f"<tr><td>{name}</td>" + "".join(cell(v) for v in vals) + "</tr>"

    order = ("rolling", "drop", "lip", "strike")
    strength_rows = "".join([
        row("Nub prongs, tube and bar", [j[k]["prong_sf"] for k in order]),
        row("Chair bolts, class 12.9", [b[k]["sf_129"] for k in order]),
        row("Chair bolts, class 8.8", [b[k]["sf_88"] for k in order]),
        row("Your frame tube at the bolt holes", [w[k]["sf"] for k in order]),
        row("Leg, 1.00 &times; 0.095", [l[k]["sf"] for k in order]),
        row("Nub-to-leg weld", [wl[k]["sf"] for k in order]),
        row("Fork screws, M5 class 8.8", [fk[k]["sf_88"] for k in order]),
        row("Fork plates at the screw holes, 6061", [fk[k]["plate_sf"] for k in order]),
    ])
    nub_rows = "".join(
        f'<tr><td>{"<b>" + o["name"] + "</b>" if i == 0 else o["name"]}</td><td class="n">{o["each_lb"]:.2f} lb</td>'
        + "".join(cell(o[k]) for k in order) + f'<td>{o["note"]}</td></tr>' for i, o in enumerate(calcs["nub_options"]))

    opts = calcs["nub_options"]
    tokens = {
        "BORE": f'{calcs["chair_tube_id"]["id_std"]:.3f}', "BORE_SL": f'{calcs["chair_tube_id"]["id_sl"]:.3f}',
        "MASS": f'{rep["mass_total_lb"]:.2f}', "LEG_LB": f'{rep["mass_one_leg_lb"]:.2f}',
        "W": f'{rep["envelope_in"]["width"]:.2f}', "LW": f'{one["width"]:.2f}', "LD": f'{one["depth"]:.2f}', "LH": f'{one["height"]:.2f}',
        "PACKW": f'{2 * one["width"]:.2f}', "ENG": f'{d["engagement"]:.2f}', "ZNUB": f'{d["z_nub"]:.2f}', "NUBTOT": f'{d["nub_total"]:.2f}',
        "SLOT": f'{d["slot_w"]:.3f}', "SLOTOD": f'{2 * d["slot_half_od"]:.3f}', "LEGCUT": f'{d["leg_cut_len"]:.2f}', "TRACK": f'{d["spacing"]:.2f}',
        "WRAPOD": f'{d["wrap_od"]:.3f}', "RIDER": f'{calcs["loads"]["rider_lb"]:.0f}', "PITCH": f'{d["fork_pitch"]:.2f}', "HOLEP": f'{d["leg_hole_pitch"]:.2f}', "HOLES": {4: "four", 5: "five", 6: "six"}.get(d["leg_holes"], str(d["leg_holes"])),
        "ALLUP": str(calcs["loads"]["all_up_lb"]), "VSTATIC": str(calcs["loads"]["V_static"]), "VBUMP": str(calcs["loads"]["V_bump"]),
        "HLIP": str(calcs["loads"]["H_lip"]), "HHARD": str(calcs["loads"]["H_hard"]), "FSIDE": str(calcs["loads"]["F_side"]),
        "SIDE88": f'{calcs["side_skid"]["bolt"]["sf_88"]:.1f}', "SIDE129": f'{calcs["side_skid"]["bolt"]["sf_129"]:.1f}',
        "STRENGTH_ROWS": strength_rows, "NUB_ROWS": nub_rows, "T_L": f'{j["lip"]["prong_sf"]:.1f}', "T_D": f'{j["drop"]["prong_sf"]:.0f}',
        "T_X": f'{j["strike"]["prong_sf"]:.2f}', "T_LB": f'{opts[1]["lip"]:.1f}', "T_LR": f'{opts[3]["lip"]:.1f}', "NUB_EACH": f'{opts[0]["each_lb"]:.2f}', "NUB_RD": f'{opts[3]["each_lb"]:.2f}',
        "LOOSE_P": f'{jl["lip"]["prong_sf"]:.2f}', "LOOSE_B88": f'{bl["lip"]["sf_88"]:.1f}', "LOOSE_B129": f'{bl["lip"]["sf_129"]:.1f}',
        "LOOSE_XP": f'{jl["strike"]["prong_sf"]:.2f}', "LOOSE_X88": f'{bl["strike"]["sf_88"]:.2f}', "LOOSE_X129": f'{bl["strike"]["sf_129"]:.1f}',
        "BOLT_LIP": str(b["lip"]["load_lb"]), "BOLT_LOOSE": str(bl["lip"]["load_lb"]),
        "FORK_LB": str(fk["strike"]["load_lb"]), "FORK_SF": f'{fk["strike"]["sf_88"]:.1f}', "FORK_SF129": f'{fk["strike"]["sf_129"]:.1f}', "TORQUE": f'{calcs["clamp"]["torque_nm"]:.0f}', "TORQUE_IN": str(calcs["clamp"]["torque_inlb"]),
        "PLATE_BEND": f'{calcs["plate_bend"]["sf"]:.1f}', "TAB_SF": f'{calcs["bar_tabs"]["sf"]:.1f}',
        "FRIC": str(calcs["retention"]["friction_each_lb"]), "ROLLF": str(calcs["retention"]["rolling_force_lb"]),
        "TILT_NEW": f'{calcs["stance"]["tip_deg_adapter"]:.0f}', "TILT_OLD": f'{calcs["stance"]["tip_deg_normal"]:.0f}',
        "M_LEG": f'{group("leg", "leglow", "legup"):.2f}', "M_NUB": f'{mp["nub_L"] + mp["nub_R"]:.2f}', "M_BAR": f'{group("bart", "barb"):.2f}',
        "M_PLATE": f'{group("plateo", "platei", "cradle"):.2f}', "M_WHEEL": f'{group("tire", "core", "bearings", "axle", "screws", "plug", "wrap"):.2f}',
    }
    html = tmpl
    for k, v in tokens.items():
        html = html.replace("{{" + k + "}}", str(v))
    for k in ("rear", "side", "nub", "leg", "plate", "bar", "cradle"):
        html = html.replace(f"<!--DRAW_{k.upper()}-->", dr[k])
    html = html.replace("/*__MESH_JSON__*/", json.dumps(data, separators=(",", ":")))
    import re
    stray = re.findall(r"\{\{[A-Z0-9_]+\}\}", html)
    assert not stray, stray

    dest = OUT / "aisle_adapter_viewer.html"
    dest.write_text(html)
    print(f"{dest}  {dest.stat().st_size/1e6:.2f} MB  {tris:,} triangles")

    if len(sys.argv) > 1:
        # Local test copy with the document skeleton the artifact host would add
        test = pathlib.Path(sys.argv[1])
        test.write_text('<!doctype html><html><head><meta charset="utf-8">'
                        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
                        "<style>body{margin:0;font:14px system-ui}[hidden]{display:none!important}</style></head><body>"
                        + html + "</body></html>")


if __name__ == "__main__":
    main()
