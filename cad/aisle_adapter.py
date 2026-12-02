#!/usr/bin/env python3
"""Aisle adapter: parametric CAD model, Rev F.

Two separate legs that plug into the rear of a TiLite rigid chair so the pushrim wheels
can come off and the chair rolls down an airplane aisle on two small fixed wheels.
Every metal part comes from SendCutSend's stock list:
  - 1.00 x 0.095 4130 tube for the legs and nubs, cut on their tube laser
  - 0.250 4130 sheet for the stiffener bars nested inside each nub
  - 0.125 6061 sheet for the fork plates, which bolt on through laser-cut holes
  - 0.187 6061 sheet for the cradle, a ring that hugs the leg and backs the plates
The nub slides over the two bolts across the rear of the frame tube. Tabs in slots locate
the welds: each leg to its nub, and each stiffener bar to its nub.

Coordinates (inches in P, millimetres in the exported geometry):
    X  left/right, +X = the seated user's right
    Y  fore/aft,   +Y = forward, toward the chair
    Z  up,         0  = floor
Each leg stands at X = +/- spacing/2 with its axis at Y = 0.

Run:  python aisle_adapter.py        (writes STEP, STL, DXF and report JSON to ../output)
Edit P below and re-run to change the design. Every other dimension follows.
"""
import json
import math
import pathlib
import sys

import cadquery as cq

IN = 25.4  # mm per inch
OUT = pathlib.Path(__file__).resolve().parent.parent / "output"

P = dict(
    # Layout
    spacing=14.0,            # chair tube centre to chair tube centre; each leg sits behind one tube
    nub_height=12.74,        # floor to nub centre at the middle fork position
    leg_od=1.00,             # SendCutSend stock
    leg_wall=0.095,

    # Chair tube (TiLite mono-tube frame, 1.25" OD)
    chair_tube_od=1.25,
    chair_tube_wall=0.065,   # dealer listing; verify with calipers. 0.045 on the SL frame

    # Bolts across the rear of the chair tube. Scaled from the service manual, so measure these.
    bolt_d=6.0 / IN,         # M6, from the 5 mm Allen and 10 mm wrench the manual calls for
    bolt1_from_end=0.60,     # tube end to first bolt centre
    bolt_spacing=1.00,       # first bolt centre to second bolt centre

    # Slotted nub, laser cut from stock tube
    nub_od=1.00,
    nub_wall=0.095,
    slot_w=0.244,            # at the inside of the wall, where the laser leaves it narrowest
    wrap_clear=0.005,        # tape or heat-shrink on the nose, this far under the measured bore
    standoff=0.10,           # tube end stops this far from the leg, clear of the weld
    tip_land=0.20,           # nub tip past the second bolt
    rear_land=0.125,         # nub past the rear of the leg, room for the rear tab slot

    # Leg tabs: two tabs on the coped leg end drop into slots in the underside of the nub
    tab_w=0.24,              # width across the tube, measured at its outer surface
    tab_clear=0.010,         # total clearance in the slot

    # Stiffener bars nested inside the nub, one above the slot and one below, cut from 0.250 4130
    bar_t=0.25,
    bar_low=0.141,           # clear of the bolts, so the nub walls bear on them, near the tube walls
    bar_top=0.37,            # as high as a 0.25 wide bar fits inside the tube, with clearance
    bar_tab_len=0.30,        # two tabs on each bar come through slots in the nub wall
    bar_tab_top=0.48,        # finished height, just under the tube surface
    bar_tab_cut=0.53,        # as cut. Stands proud and gets filed flush, and keeps the bar over SendCutSend's 0.375 minimum
    bar_tab_offset=0.30,     # tab centres either side of the slot root. Behind it, or the bar does nothing there
    bar_end_offset=0.50,     # bar ends either side of the slot root

    # Fork: two laser-cut 6061 plates bolted through the leg, kicking the axle forward
    wheel_offset=1.00,       # axle forward of the leg axis, puts the wheel under the bolts
    plate_t=0.125,
    eye_r=0.40,              # plate radius around the axle
    tire_clearance=0.20,     # leg bottom to tire, at the lowest fork position
    fork_pitch=1.00,         # spacing of the two fork screws
    leg_holes=5,             # five holes give three height positions
    leg_hole_pitch=0.50,     # half the fork pitch, so the screws use every second hole
    leg_hole_start=0.35,     # lowest leg hole above the leg bottom
    boss_r=0.625,            # plate half-width around the screws, flush with the rear of the nub
    plate_top_over=0.40,     # plate top above the upper screw

    # Cradle: a ring that hugs the leg between the screws and gives the plates a flat face to sit on.
    # Its side lobes pass through windows in the plates, so the screws hold it and the width stays the same.
    cradle_t=0.187,
    cradle_bore=1.012,       # over the leg, with room for paint
    cradle_lobe_w=0.76,      # lobe width, front to back
    cradle_x=0.62,           # lobe end, just under the outer face of the plate
    cradle_r=0.12,           # outer corner radius

    # Hardware
    wheel_d=76.0 / IN,       # inline skate wheel, 76 x 24 mm, 608 bearings
    wheel_w=24.0 / IN,
    axle_d=8.0 / IN,         # 8 mm sleeve around the axle screw
    screw_d=5.0 / IN,        # M5, threaded into the outer plate from the inboard side
    clear_hole=5.2 / IN,     # clearance hole, inner plate and leg. The leg holes are laser cut, then drilled through
    tap_hole=0.170,          # how SendCutSend wants an M5 tapped hole drawn
    screw_head_d=9.5 / IN,
    screw_head_h=2.75 / IN,
)

# density lb/in^3, display colour (r, g, b)
MATERIALS = {
    "chromoly": dict(name="4130 tube and bar", rho=0.284, rgb=(0.30, 0.32, 0.35)),
    "alu": dict(name="6061 fork plates", rho=0.098, rgb=(0.78, 0.80, 0.82)),
    "wrap": dict(name="Tape or heat-shrink wrap", rho=0.035, rgb=(0.10, 0.11, 0.12)),
    "steel": dict(name="Steel hardware", rho=0.283, rgb=(0.72, 0.73, 0.75)),
    "plastic": dict(name="Nylon plug", rho=0.041, rgb=(0.12, 0.13, 0.14)),
    "urethane_tire": dict(name="Urethane 85A wheel", rho=0.043, rgb=(0.13, 0.15, 0.17)),
    "nylon": dict(name="Nylon wheel core", rho=0.041, rgb=(0.30, 0.32, 0.34)),
}


def V(x, y, z):
    return cq.Vector(x * IN, y * IN, z * IN)


def cyl(p0, p1, d):
    """Solid cylinder of diameter d (inches) between two points."""
    axis = p1 - p0
    return cq.Solid.makeCylinder(d * IN / 2, axis.Length, p0, axis.normalized())


def tube(p0, p1, od, wall):
    return cyl(p0, p1, od).cut(cyl(p0, p1, od - 2 * wall))


def block(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox((x1 - x0) * IN, (y1 - y0) * IN, (z1 - z0) * IN, V(x0, y0, z0))


def sector(cu, cv, ang, half, r=0.9):
    """Triangle from a tube axis out past its wall: the (u, v) outline of a cut whose faces are radial."""
    return [(cu * IN, cv * IN)] + [((cu + r * math.cos(a)) * IN, (cv + r * math.sin(a)) * IN) for a in (ang - half, ang + half)]


def nub_cut(x, z, ang, half, y0, y1):
    """Laser slot in a tube lying along Y. ang is measured from +X toward +Z."""
    return (cq.Workplane("XZ", origin=(0, y0 * IN, 0)).polyline(sector(x, z, ang, half)).close()
            .extrude(-(y1 - y0) * IN).val())


def beam_cut(outline, r, sg, frame, p0=0.25, p1=0.75):
    """Solid swept by the beam through one side of a round tube, walls radial.

    outline holds closed loops of (a, b) on a surface of radius r, a across the tube and b along it.
    A loop is a list of points for straight runs or a tuple of points for one smooth curve.
    frame(p, a, b) places a point at distance p from the tube axis.
    """
    def wire(p):
        edges = []
        for chunk in outline:
            pts = [frame(sg * p, p * a / math.sqrt(r * r - a * a), b) for a, b in chunk]
            if isinstance(chunk, tuple):
                edges.append(cq.Edge.makeSpline(pts))
            else:
                edges += [cq.Edge.makeLine(u, v) for u, v in zip(pts, pts[1:])]
        return cq.Wire.assembleEdges(edges)
    return cq.Solid.makeLoft([wire(p0), wire(p1)], True)


def derived(P):
    """Heights and lengths that follow from P."""
    d = dict(P)
    d["wheel_r"] = P["wheel_d"] / 2
    d["leg_id"] = P["leg_od"] - 2 * P["leg_wall"]
    d["nub_id"] = P["nub_od"] - 2 * P["nub_wall"]
    d["chair_tube_id"] = P["chair_tube_od"] - 2 * P["chair_tube_wall"]
    d["wrap_od"] = d["chair_tube_id"] - P["wrap_clear"]
    d["x_leg"] = P["spacing"] / 2

    # Heights. The fork bolts use the middle pair of leg holes at the nominal nub height.
    d["z_axle"] = d["wheel_r"]
    d["z_nub"] = P["nub_height"]
    reach = d["wheel_r"] + P["tire_clearance"]
    d["z_leg_low"] = d["z_axle"] + math.sqrt(reach ** 2 - (P["wheel_offset"] - P["leg_od"] / 2) ** 2)
    d["z_leg_bottom"] = d["z_leg_low"] + P["leg_hole_pitch"]
    d["leg_hole_h"] = [P["leg_hole_start"] + i * P["leg_hole_pitch"] for i in range(P["leg_holes"])]
    d["z_fork1"] = d["z_leg_bottom"] + d["leg_hole_h"][1]
    d["z_fork2"] = d["z_fork1"] + P["fork_pitch"]
    d["z_mid"] = (d["z_fork1"] + d["z_fork2"]) / 2
    d["z_plate_top"] = d["z_fork2"] + P["plate_top_over"]
    d["z_top"] = d["z_nub"] + P["nub_od"] / 2
    d["z_leg_top"] = d["z_nub"] - math.sqrt((P["nub_od"] / 2) ** 2 - (d["leg_id"] / 2) ** 2)
    d["leg_cut_len"] = d["z_leg_top"] - d["z_leg_bottom"]
    d["z_tab_top"] = d["z_nub"] - d["nub_id"] / 2 - 0.005

    # Stations along the nub axis
    d["y_rear"] = -P["leg_od"] / 2 - P["rear_land"]
    d["y_leg_front"] = P["leg_od"] / 2
    d["y_tube_end"] = d["y_leg_front"] + P["standoff"]       # end of the chair tube when seated
    d["y_bolt1"] = d["y_tube_end"] + P["bolt1_from_end"]
    d["y_bolt2"] = d["y_bolt1"] + P["bolt_spacing"]
    d["y_tip"] = d["y_bolt2"] + P["bolt_d"] / 2 + P["tip_land"]
    d["y_root"] = d["y_bolt1"]                               # the slot root is the forward stop
    d["nub_total"] = d["y_tip"] - d["y_rear"]
    d["engagement"] = d["y_tip"] - d["y_tube_end"]
    d["plate_half_outer"] = P["leg_od"] / 2 + P["plate_t"]

    # Tube cuts are perpendicular to the tube surface, so a slot is narrowest at the inside of the wall.
    # Half-angles of each cut, measured about the tube axis, sized at that narrowest place.
    ri = d["nub_id"] / 2
    d["slot_half_od"] = P["nub_od"] / 2 * P["slot_w"] / 2 / ri
    d["a_bar"] = math.asin((P["bar_t"] / 2 + 0.005) / ri)
    d["a_tab_slot"] = math.asin((P["tab_w"] / 2 + P["tab_clear"] / 2) / ri)
    d["a_tab"] = math.asin(P["tab_w"] / P["leg_od"])

    # Slots for the leg tabs: the leg wall runs from its ID to its OD across the tab width
    d["tab_y_in"] = d["leg_id"] / 2 * math.cos(d["a_tab"]) - P["tab_clear"] / 2
    d["tab_y_out"] = P["leg_od"] / 2 + P["tab_clear"] / 2

    d["bar_tab_y"] = [d["y_root"] - P["bar_tab_offset"], d["y_root"] + P["bar_tab_offset"]]
    d["y_bar0"], d["y_bar1"] = d["y_root"] - P["bar_end_offset"], d["y_root"] + P["bar_end_offset"]
    return d


def wheel_at(x, y, z, r_in):
    """Inline wheel of radius r_in centred on (x, y, z), axle along X. Returns tire, core, bearings."""
    hw = 12.0   # mm
    R = r_in * IN
    rad = lambda v: 16 + (v - 16) * (R - 16) / 22.0    # stretches the 76 mm profile to any diameter
    tire = (cq.Workplane("XY").moveTo(-hw, 16).lineTo(-hw, rad(24))
            .spline([(-10.6, rad(30)), (-7, rad(35)), (0, R), (7, rad(35)), (10.6, rad(30)), (hw, rad(24))], includeCurrent=True)
            .lineTo(hw, 16).close().revolve(360, (0, 0, 0), (1, 0, 0)))
    core = (cq.Workplane("XY").moveTo(-hw, 16).lineTo(hw, 16).lineTo(hw, 11).lineTo(4.5, 11)
            .lineTo(4.5, 6).lineTo(-4.5, 6).lineTo(-4.5, 11).lineTo(-hw, 11).close()
            .revolve(360, (0, 0, 0), (1, 0, 0)))
    bear = (cq.Workplane("XY").moveTo(4.5, 4).lineTo(11.5, 4).lineTo(11.5, 11).lineTo(4.5, 11).close()
            .revolve(360, (0, 0, 0), (1, 0, 0)))
    bearing2 = bear.mirror("YZ")
    spacer = (cq.Workplane("XY").moveTo(-4.5, 4).lineTo(4.5, 4).lineTo(4.5, 6).lineTo(-4.5, 6).close()
              .revolve(360, (0, 0, 0), (1, 0, 0)))
    at = cq.Vector(x * IN, y * IN, z * IN)
    return (tire.val().translate(at), core.val().translate(at),
            bear.union(bearing2).union(spacer).val().translate(at))


def slot_cutter(d, s):
    """Bolt slot, open at the tip, with a lead-in. The laser cuts it with radial walls, so it is drawn
    to clear the bolts at the inside of the wall and comes out wider at the outside."""
    x, z = s * d["x_leg"], d["z_nub"]
    w, yr, tip, r = d["slot_w"] / 2, d["y_root"], d["y_tip"], d["nub_id"] / 2
    fl = w + 0.075
    run = [(fl, tip + 0.04), (fl, tip + 0.02), (w, tip - 0.14), (w, yr)]
    arc = tuple((w * math.cos(t), yr - w * math.sin(t)) for t in (math.pi * i / 16 for i in range(17)))
    back = [(-w, yr), (-w, tip - 0.14), (-fl, tip + 0.02), (-fl, tip + 0.04), (fl, tip + 0.04)]

    def frame(px, a, b):
        return V(x + px, b, z + a)

    return [beam_cut([run, arc, back], r, sg, frame) for sg in (-1, 1)]


def nub(d, s):
    """Stock tube with the laser-cut bolt slot, leg tab slots and stiffener tab slots."""
    x, z = s * d["x_leg"], d["z_nub"]
    out = tube(V(x, d["y_rear"], z), V(x, d["y_tip"], z), d["nub_od"], d["nub_wall"])
    for c in slot_cutter(d, s):
        out = out.cut(c)
    for sg in (-1, 1):
        y0, y1 = sorted((sg * d["tab_y_in"], sg * d["tab_y_out"]))
        out = out.cut(nub_cut(x, z, -math.pi / 2, d["a_tab_slot"], y0, y1))
    hl = d["bar_tab_len"] / 2 + 0.005
    for yc in d["bar_tab_y"]:
        for ang in (-math.pi / 2, math.pi / 2):
            out = out.cut(nub_cut(x, z, ang, d["a_bar"], yc - hl, yc + hl))
    return out


def bar_outline(d, cut=False):
    """Stiffener bar as (y, z) points, inches, measured up from the nub axis."""
    lo, hi, tab = d["bar_low"], d["bar_top"], d["bar_tab_cut"] if cut else d["bar_tab_top"]
    a, b = d["bar_tab_y"]
    hl = d["bar_tab_len"] / 2
    return [(d["y_bar0"], lo), (d["y_bar1"], lo), (d["y_bar1"], hi), (b + hl, hi), (b + hl, tab), (b - hl, tab), (b - hl, hi),
            (a + hl, hi), (a + hl, tab), (a - hl, tab), (a - hl, hi), (d["y_bar0"], hi)]


def bar(d, s, sign):
    x, z = s * d["x_leg"], d["z_nub"]
    pts = [(y * IN, (z + sign * h) * IN) for y, h in bar_outline(d)]
    return (cq.Workplane("YZ", origin=((x - d["bar_t"] / 2) * IN, 0, 0)).polyline(pts).close()
            .extrude(d["bar_t"] * IN).val())


def wrap(d, s):
    """Tape or heat-shrink on the nose: fills the gap to the bore and lets the tip share the load."""
    x, z = s * d["x_leg"], d["z_nub"]
    t = tube(V(x, d["y_tube_end"], z), V(x, d["y_tip"] - 0.03, z), d["wrap_od"], (d["wrap_od"] - d["nub_od"]) / 2)
    w = d["slot_half_od"]
    return t.cut(block(x - 0.8, x + 0.8, d["y_root"] - w, d["y_tip"] + 0.2, z - w, z + w))


def leg(d, s, lasered=False):
    """Stock tube, coped to the nub with two tabs left standing, and a row of fork holes.

    The cope is cut square to the tube surface, so it touches the nub along the inside of the wall and
    opens into a weld groove at the outside. lasered=True gives the part as it leaves the laser, with the
    holes pinched at the inside of the wall. lasered=False is after they are drilled through.
    """
    x, zb, zn = s * d["x_leg"], d["z_leg_bottom"], d["z_nub"]
    ro, ri, rn = d["leg_od"] / 2, d["leg_id"] / 2, d["nub_od"] / 2
    t = tube(V(x, 0, zb), V(x, 0, zn + 0.1), d["leg_od"], d["leg_wall"])

    def curve(rho):
        pts = [V(x + rho * math.cos(a), rho * math.sin(a), zn - math.sqrt(rn ** 2 - (ri * math.cos(a)) ** 2))
               for a in (2 * math.pi * i / 48 for i in range(48))]
        return cq.Edge.makeSpline(pts, periodic=True)

    band = cq.Face.makeRuledSurface(curve(0.3), curve(0.7))
    low = min(t.split(band).Solids(), key=lambda o: o.Center().z)

    tab = tube(V(x, 0, zn - 0.6), V(x, 0, d["z_tab_top"]), d["leg_od"], d["leg_wall"])
    for ang in (-math.pi / 2, math.pi / 2):
        wedge = cq.Workplane("XY", origin=(0, 0, (zn - 0.7) * IN)).polyline(sector(x, 0, ang, d["a_tab"])).close().extrude(0.7 * IN).val()
        low = low.fuse(tab.intersect(wedge))

    r = d["clear_hole"] / 2
    for h in d["leg_hole_h"]:
        zc = zb + h
        if lasered:
            loop = tuple((r * math.cos(a), r * math.sin(a)) for a in (2 * math.pi * i / 16 for i in range(17)))

            def frame(px, a, b):
                return V(x + px, a, zc + b)

            for sg in (-1, 1):
                low = low.cut(beam_cut([loop], ro, sg, frame))
        else:
            low = low.cut(cyl(V(x - 0.7, 0, zc), V(x + 0.7, 0, zc), d["clear_hole"]))
    return low.clean()


def tangent(c1, r1, c2, r2, side):
    """Outer tangent to two circles, side=1 in front, -1 behind. Returns the two touch points."""
    dy, dz = c2[0] - c1[0], c2[1] - c1[1]
    D = math.hypot(dy, dz)
    uy, uz = dy / D, dz / D
    q = (r1 - r2) / D
    k = side * math.sqrt(1 - q * q)
    ny, nz = q * uy - k * uz, q * uz + k * uy
    return (c1[0] + r1 * ny, c1[1] + r1 * nz), (c2[0] + r2 * ny, c2[1] + r2 * nz)


def plate_outline(d):
    """Fork plate as (y, z) points, inches. Arcs round the screws and the axle joined by tangent
    lines, so the plate has no corners. It runs a -> b over the top, c -> e round the axle eye,
    f -> g up the rear, then straight back to a."""
    R, re = d["boss_r"], d["eye_r"]
    eye = (d["wheel_offset"], d["z_axle"])
    top = (0.0, d["z_plate_top"] - R)
    low = (0.0, d["z_mid"] - 0.15)            # the rear edge stays straight past the window
    b, c = tangent(top, R, eye, re, 1)
    f, e = tangent(low, R, eye, re, -1)
    ang = (math.atan2(f[1] - low[1], f[0] - low[0]) % (2 * math.pi) + math.pi) / 2
    return dict(a=(-R, top[1]), a_mid=(0.0, top[1] + R), b=b, c=c, c_mid=(eye[0], eye[1] - re), e=e, f=f,
                f_mid=(low[0] + R * math.cos(ang), low[1] + R * math.sin(ang)), g=(-R, low[1]))


def plate_sketch(d, wp):
    p = {k: (v[0] * IN, v[1] * IN) for k, v in plate_outline(d).items()}
    return (wp.moveTo(*p["a"]).threePointArc(p["a_mid"], p["b"]).lineTo(*p["c"]).threePointArc(p["c_mid"], p["e"])
            .lineTo(*p["f"]).threePointArc(p["f_mid"], p["g"]).close())


def plate_holes(d):
    return [(0.0, d["z_fork1"]), (0.0, d["z_fork2"]), (d["wheel_offset"], d["z_axle"])]


def window(d):
    """Half-width and half-height of the plate window that takes a cradle lobe."""
    return d["cradle_lobe_w"] / 2 + 0.005, d["cradle_t"] / 2 + 0.005


def plate(d, x_inner, outward, tapped):
    """One fork plate against the side of the leg. The outer one carries the threads."""
    x0 = x_inner if outward > 0 else x_inner - d["plate_t"]
    solid = plate_sketch(d, cq.Workplane("YZ", origin=(x0 * IN, 0, 0))).extrude(d["plate_t"] * IN).val()
    dia = d["screw_d"] if tapped else d["clear_hole"]
    for y, z in plate_holes(d):
        solid = solid.cut(cyl(V(x0 - 0.1, y, z), V(x0 + d["plate_t"] + 0.1, y, z), dia))
    w, h = window(d)
    return solid.cut(block(x0 - 0.1, x0 + d["plate_t"] + 0.1, -w, w, d["z_mid"] - h, d["z_mid"] + h))


def cradle_sketch(d, wp):
    """Cradle outline: flat sides on the plate faces, side lobes through the plate windows, rounded corners."""
    w, h, r = d["leg_od"] / 2, d["boss_r"], d["cradle_r"]
    a, c = d["cradle_lobe_w"] / 2, d["cradle_x"]
    q = r * (1 - math.sqrt(0.5))
    pt = lambda u, v: (u * IN, v * IN)
    return (wp.moveTo(*pt(c, a)).lineTo(*pt(w, a)).lineTo(*pt(w, h - r)).threePointArc(pt(w - q, h - q), pt(w - r, h))
            .lineTo(*pt(-w + r, h)).threePointArc(pt(-w + q, h - q), pt(-w, h - r)).lineTo(*pt(-w, a)).lineTo(*pt(-c, a))
            .lineTo(*pt(-c, -a)).lineTo(*pt(-w, -a)).lineTo(*pt(-w, -h + r)).threePointArc(pt(-w + q, -h + q), pt(-w + r, -h))
            .lineTo(*pt(w - r, -h)).threePointArc(pt(w - q, -h + q), pt(w, -h + r)).lineTo(*pt(w, -a)).lineTo(*pt(c, -a)).close())


def cradle(d, s):
    """Ring round the leg between the two screws, trapped by the plates."""
    x, t, zm = s * d["x_leg"], d["cradle_t"], d["z_mid"]
    solid = cradle_sketch(d, cq.Workplane("XY", origin=(x * IN, 0, (zm - t / 2) * IN))).extrude(t * IN).val()
    return solid.cut(cyl(V(x, 0, zm - t), V(x, 0, zm + t), d["cradle_bore"]))


def axle(d, s):
    """8 mm sleeve between the plates, carrying the bearings, with thrust shoulders."""
    x, y, z = s * d["x_leg"], d["wheel_offset"], d["z_axle"]
    half = d["leg_od"] / 2
    out = cyl(V(x - half, y, z), V(x + half, y, z), d["axle_d"])
    for a in (-1, 1):
        out = out.fuse(cyl(V(x + a * 12.0 / IN, y, z), V(x + a * half, y, z), 12.0 / IN))
    return out.cut(cyl(V(x - 1, y, z), V(x + 1, y, z), d["clear_hole"])).clean()


def screws(d, s):
    """Three M5 button-head screws, in from the inboard side and threaded into the outer plate."""
    x = s * d["x_leg"]
    po = d["plate_half_outer"]
    out = None
    for y, z in plate_holes(d):
        shank = cyl(V(x - s * po, y, z), V(x + s * po, y, z), d["screw_d"])
        head = cyl(V(x - s * po, y, z), V(x - s * (po + d["screw_head_h"]), y, z), d["screw_head_d"])
        one = shank.fuse(head)
        out = one if out is None else out.fuse(one)
    return out


def build(P=P):
    d = derived(P)
    parts = {}

    def add(name, shape, material, group):
        parts[name] = dict(shape=shape, material=material, group=group)

    for s, tag in ((-1, "L"), (1, "R")):
        x = s * d["x_leg"]
        zb = d["z_leg_bottom"]
        add(f"leg_{tag}", leg(d, s), "chromoly", "frame")
        add(f"nub_{tag}", nub(d, s), "chromoly", "frame")
        add(f"bart_{tag}", bar(d, s, 1), "chromoly", "frame")
        add(f"barb_{tag}", bar(d, s, -1), "chromoly", "frame")
        if d["wrap_od"] > d["nub_od"] + 0.02:
            add(f"wrap_{tag}", wrap(d, s), "wrap", "frame")

        half = d["leg_od"] / 2
        add(f"plateo_{tag}", plate(d, x + s * half, s, True), "alu", "wheel")
        add(f"platei_{tag}", plate(d, x - s * half, -s, False), "alu", "wheel")
        add(f"cradle_{tag}", cradle(d, s), "alu", "wheel")
        add(f"screws_{tag}", screws(d, s), "steel", "wheel")

        plug = cyl(V(x, 0, zb), V(x, 0, zb + 0.25), d["leg_id"] - 0.004).fuse(cyl(V(x, 0, zb - 0.06), V(x, 0, zb), d["leg_od"]))
        add(f"plug_{tag}", plug, "plastic", "wheel")

        tire, core, bearings = wheel_at(x, d["wheel_offset"], d["z_axle"], d["wheel_r"])
        add(f"tire_{tag}", tire, "urethane_tire", "wheel")
        add(f"core_{tag}", core, "nylon", "wheel")
        add(f"bearings_{tag}", bearings, "steel", "wheel")
        add(f"axle_{tag}", axle(d, s), "steel", "wheel")

    return parts, d


def chair_context(d, s=1):
    """Chair tube end and its two bolts, used only to prove the nub fits. Not part of the adapter."""
    x, z = s * d["x_leg"], d["z_nub"]
    tube_stub = tube(V(x, d["y_tube_end"], z), V(x, d["y_tube_end"] + 6, z), d["chair_tube_od"], d["chair_tube_wall"])
    bolts = [cyl(V(x - 0.85, y, z), V(x + 0.85, y, z), d["bolt_d"]) for y in (d["y_bolt1"], d["y_bolt2"])]
    return tube_stub, bolts


def fit_check(parts, d):
    """Interference between each nub assembly and the chair, in cubic inches. All should be zero."""
    out = {}
    for s, tag in ((-1, "L"), (1, "R")):
        stub, bolts = chair_context(d, s)
        for name in (f"nub_{tag}", f"wrap_{tag}", f"bart_{tag}", f"barb_{tag}"):
            if name not in parts:
                continue
            shape = parts[name]["shape"]
            out[f"{name} vs tube"] = round(shape.intersect(stub).Volume() / IN ** 3, 6)
            for i, b in enumerate(bolts):
                out[f"{name} vs bolt{i + 1}"] = round(shape.intersect(b).Volume() / IN ** 3, 6)
    return out


def report(parts, d):
    """Mass, envelope and interference checks read back from the solids."""
    mass = {}
    lines = {}
    for name, p in parts.items():
        vol = p["shape"].Volume() / IN ** 3
        m = vol * MATERIALS[p["material"]]["rho"]
        mass[name] = m
        lines.setdefault(p["material"], 0.0)
        lines[p["material"]] += m

    def box_of(names):
        bb = None
        for n in names:
            b = parts[n]["shape"].BoundingBox()
            cur = [b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax]
            bb = cur if bb is None else [min(bb[0], cur[0]), max(bb[1], cur[1]), min(bb[2], cur[2]), max(bb[3], cur[3]),
                                         min(bb[4], cur[4]), max(bb[5], cur[5])]
        return [v / IN for v in bb]

    bb = box_of(list(parts))
    one = box_of([n for n in parts if n.endswith("_R")])

    clashes = []
    names = list(parts)
    for i, a in enumerate(names):
        sa = parts[a]["shape"]
        ba = sa.BoundingBox()
        for b in names[i + 1:]:
            sb = parts[b]["shape"]
            bb2 = sb.BoundingBox()
            if ba.xmax < bb2.xmin or bb2.xmax < ba.xmin or ba.ymax < bb2.ymin or bb2.ymax < ba.ymin \
                    or ba.zmax < bb2.zmin or bb2.zmax < ba.zmin:
                continue
            try:
                v = sa.intersect(sb).Volume() / IN ** 3
            except Exception:
                v = 0.0
            if v > 1e-4:
                clashes.append((a, b, round(v, 5)))

    fit = fit_check(parts, d)
    return dict(
        mass_by_part={k: round(v, 4) for k, v in mass.items()},
        mass_by_material={MATERIALS[k]["name"]: round(v, 3) for k, v in lines.items()},
        mass_total_lb=round(sum(mass.values()), 2),
        mass_one_leg_lb=round(sum(v for k, v in mass.items() if k.endswith("_R")), 2),
        envelope_in=dict(width=round(bb[1] - bb[0], 3), depth=round(bb[3] - bb[2], 3), height=round(bb[5] - bb[4], 3)),
        one_leg_in=dict(width=round(one[1] - one[0], 3), depth=round(one[3] - one[2], 3), height=round(one[5] - one[4], 3)),
        clashes=clashes,
        chair_fit_interference_in3=fit,
        chair_fit_ok=all(v < 1e-4 for v in fit.values()),
        derived={k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()
                 if isinstance(v, (int, float, list, tuple))},
    )


def export(parts, d):
    OUT.mkdir(exist_ok=True)
    (OUT / "stl").mkdir(exist_ok=True)
    scs = OUT / "sendcutsend"
    scs.mkdir(exist_ok=True)
    assy = cq.Assembly(name="aisle_adapter")
    for name, p in parts.items():
        r, g, b = MATERIALS[p["material"]]["rgb"]
        assy.add(cq.Workplane(obj=p["shape"]), name=name, color=cq.Color(r, g, b))
    assy.save(str(OUT / "aisle_adapter_assembly.step"), exportType="STEP")

    weld = None
    for n in ("leg_R", "nub_R", "bart_R", "barb_R"):
        s = parts[n]["shape"]
        weld = s if weld is None else weld.fuse(s)
    cq.exporters.export(cq.Workplane(obj=weld), str(OUT / "stl" / "leg_weldment.stl"), tolerance=0.05, angularTolerance=0.15)
    for n in ("tire_R", "core_R", "cradle_R"):
        cq.exporters.export(cq.Workplane(obj=parts[n]["shape"]), str(OUT / "stl" / f"{n[:-2]}.stl"), tolerance=0.05, angularTolerance=0.15)

    # Plastic copy of the nub with a grip, to test the slot on the real chair before ordering
    x, z = d["x_leg"], d["z_nub"]
    grip = cyl(V(x, d["y_tube_end"] - 1.2, z), V(x, d["y_tube_end"] - 0.02, z), d["chair_tube_od"]).cut(cyl(V(x, -2, z), V(x, 3, z), d["nub_id"]))
    test = parts["nub_R"]["shape"].fuse(grip)
    if "wrap_R" in parts:
        test = test.fuse(parts["wrap_R"]["shape"])
    cq.exporters.export(cq.Workplane(obj=test), str(OUT / "stl" / "nub_fit_test.stl"), tolerance=0.03, angularTolerance=0.1)

    # SendCutSend tube parts: one part per STEP file, 1:1, tube axis along Y
    xr, zr = d["x_leg"] * IN, d["z_nub"] * IN
    nub_part = parts["nub_R"]["shape"].translate(cq.Vector(-xr, 0, -zr))
    cq.exporters.export(cq.Workplane(obj=nub_part), str(scs / "nub_tube_4130_1x095_qty2.step"))
    leg_part = leg(d, 1, lasered=True).translate(cq.Vector(-xr, 0, -d["z_leg_top"] * IN)).rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 90)
    cq.exporters.export(cq.Workplane(obj=leg_part), str(scs / "leg_tube_4130_1x095_qty2.step"))

    # SendCutSend sheet parts: flat DXF in millimetres
    def flat_dxf(solid, t, name):
        section = cq.Workplane("XY").add(solid).section(t * IN / 2)
        cq.exporters.export(section, str(scs / name))

    w, h = window(d)
    for fname, dia in (("fork_plate_outer_6061_125_tap_M5_qty2.dxf", d["tap_hole"]), ("fork_plate_inner_6061_125_qty2.dxf", d["clear_hole"])):
        flat = plate_sketch(d, cq.Workplane("XY")).extrude(d["plate_t"] * IN).val()
        for y, z in plate_holes(d):
            flat = flat.cut(cyl(V(y, z, -1), V(y, z, 1), dia))
        flat = flat.cut(block(-w, w, d["z_mid"] - h, d["z_mid"] + h, -1, 1))
        flat_dxf(flat, d["plate_t"], fname)
    pts = [(y * IN, h * IN) for y, h in bar_outline(d, cut=True)]
    bar_flat = cq.Workplane("XY").polyline(pts).close().extrude(d["bar_t"] * IN).val()
    flat_dxf(bar_flat, d["bar_t"], "nub_bar_4130_250_qty4.dxf")
    ring = cradle_sketch(d, cq.Workplane("XY")).extrude(d["cradle_t"] * IN).val()
    ring = ring.cut(cyl(V(0, 0, -1), V(0, 0, 1), d["cradle_bore"]))
    flat_dxf(ring, d["cradle_t"], "fork_cradle_6061_187_qty2.dxf")


if __name__ == "__main__":
    parts, d = build()
    rep = report(parts, d)
    if "--no-export" not in sys.argv:
        export(parts, d)
        (OUT / "model_report.json").write_text(json.dumps(rep, indent=2))
    print(json.dumps({k: rep[k] for k in ("mass_total_lb", "mass_one_leg_lb", "mass_by_material", "envelope_in", "one_leg_in",
                                          "clashes", "chair_fit_ok")}, indent=1))
    for k in ("z_axle", "z_leg_low", "z_leg_bottom", "z_fork1", "z_fork2", "z_mid", "z_plate_top", "z_nub", "z_top", "z_leg_top", "z_tab_top", "leg_cut_len",
              "y_rear", "y_tube_end", "y_bolt1", "y_bolt2", "y_tip", "nub_total", "engagement", "tab_y_in", "tab_y_out", "y_bar0", "y_bar1"):
        print(f"{k:16s} {d[k]:.3f}")
