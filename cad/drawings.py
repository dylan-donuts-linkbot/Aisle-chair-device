#!/usr/bin/env python3
"""To-scale SVG shop drawings of the aisle adapter, generated from the same numbers as the CAD.

Colours are CSS classes so the sheet follows the page theme. Imported by build_viewer.py.
"""
import math

from aisle_adapter import bar_outline, plate_outline


def f(v, p=2):
    return f"{v:.{p}f}"


class Sheet:
    def __init__(self, sid, w, h, title, desc):
        self.sid, self.w, self.h = sid, w, h
        self.body = []
        self.title, self.desc = title, desc

    def raw(self, s):
        self.body.append(s)

    def rect(self, x0, y0, x1, y1, cls="o", rx=0):
        x, y = min(x0, x1), min(y0, y1)
        self.raw(f'<rect x="{x:.2f}" y="{y:.2f}" width="{abs(x1-x0):.2f}" height="{abs(y1-y0):.2f}" rx="{rx}" class="{cls}"/>')

    def line(self, x0, y0, x1, y1, cls="o"):
        self.raw(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" class="{cls}"/>')

    def circle(self, cx, cy, r, cls="o"):
        self.raw(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" class="{cls}"/>')

    def poly(self, pts, cls="o"):
        self.raw('<polygon points="' + " ".join(f"{x:.2f},{y:.2f}" for x, y in pts) + f'" class="{cls}"/>')

    def path(self, d, cls="o"):
        self.raw(f'<path d="{d}" class="{cls}"/>')

    def text(self, x, y, s, cls="tx", anchor="middle", rot=None):
        t = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot is not None else ""
        self.raw(f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" class="{cls}"{t}>{s}</text>')

    def dim_h(self, x0, x1, y, label, y0=None, y1=None, side=-5, at="mid"):
        mid = (x0 + x1) / 2
        if y0 is not None:
            self.line(x0, y0, x0, y + (3 if y > y0 else -3), "ext")
        if y1 is not None:
            self.line(x1, y1, x1, y + (3 if y > y1 else -3), "ext")
        self.raw(f'<line x1="{x0:.2f}" y1="{y:.2f}" x2="{x1:.2f}" y2="{y:.2f}" class="dim" '
                 f'marker-start="url(#a-{self.sid})" marker-end="url(#a-{self.sid})"/>')
        if at == "right":
            self.text(x1 + 7, y + 4, label, "dt", "start")
        else:
            self.text(mid, y + side, label, "dt")

    def dim_v(self, x, y0, y1, label, x0=None, x1=None, side=-6):
        mid = (y0 + y1) / 2
        if x0 is not None:
            self.line(x0, y0, x + (3 if x > x0 else -3), y0, "ext")
        if x1 is not None:
            self.line(x1, y1, x + (3 if x > x1 else -3), y1, "ext")
        self.raw(f'<line x1="{x:.2f}" y1="{y0:.2f}" x2="{x:.2f}" y2="{y1:.2f}" class="dim" '
                 f'marker-start="url(#a-{self.sid})" marker-end="url(#a-{self.sid})"/>')
        self.text(x + side, mid, label, "dt", rot=-90)

    def leader(self, x0, y0, x1, y1, label, anchor="start", cls="lb"):
        self.raw(f'<polyline points="{x0:.2f},{y0:.2f} {x1:.2f},{y1:.2f}" class="ldr"/>')
        self.circle(x0, y0, 1.6, "dot")
        self.text(x1 + (4 if anchor == "start" else -4), y1 + 4, label, cls, anchor)

    def svg(self):
        mk = (f'<defs><marker id="a-{self.sid}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" '
              f'orient="auto-start-reverse"><path d="M0 1 L7 4 L0 7 z" class="ah"/></marker></defs>')
        return (f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{self.title}. {self.desc}">'
                f"<title>{self.title}</title>{mk}" + "".join(self.body) + "</svg>")


def plate_path(d, Y, Z, k):
    p = plate_outline(d)
    r, re = d["boss_r"] * k, d["eye_r"] * k
    at = lambda n: f'{Y(p[n][0]):.2f} {Z(p[n][1]):.2f}'
    return (f'M{at("a")} A{r:.2f} {r:.2f} 0 0 1 {at("b")} L{at("c")} A{re:.2f} {re:.2f} 0 0 1 {at("e")} '
            f'L{at("f")} A{r:.2f} {r:.2f} 0 0 1 {at("g")} Z')


def cradle_path(d, X, Y, k):
    """Cradle outline in plan, with +Y up the sheet."""
    w, h, r = d["leg_od"] / 2, d["boss_r"], d["cradle_r"]
    a, c = d["cradle_lobe_w"] / 2, d["cradle_x"]
    pts = [("M", c, a), ("L", w, a), ("L", w, h - r), ("A", w - r, h), ("L", -w + r, h), ("A", -w, h - r), ("L", -w, a), ("L", -c, a),
           ("L", -c, -a), ("L", -w, -a), ("L", -w, -h + r), ("A", -w + r, -h), ("L", w - r, -h), ("A", w, -h + r), ("L", w, -a), ("L", c, -a)]
    out = ""
    for op, u, v in pts:
        out += f"A{r*k:.2f} {r*k:.2f} 0 0 0 {X(u):.2f} {Y(v):.2f} " if op == "A" else f"{op}{X(u):.2f} {Y(v):.2f} "
    return out + "Z"


def rear_view(d, rep):
    k = 22.0
    W, H = 480, 390
    ox, oy = W / 2, 330
    X = lambda v: ox + v * k
    Z = lambda v: oy - v * k
    s = Sheet("rear", W, H, "Rear view", "Two separate legs seen from behind the chair, each directly behind a frame tube.")
    s.line(X(-10), Z(0), X(10), Z(0), "fl")
    for sg in (-1, 1):
        x = sg * d["x_leg"]
        hw, po = d["leg_od"] / 2, d["plate_half_outer"]
        ww = d["wheel_w"] / 2
        s.rect(X(x - ww), Z(d["wheel_d"]), X(x + ww), Z(0), "w", rx=7)
        s.rect(X(x - hw), Z(d["z_nub"] - 0.24), X(x + hw), Z(d["z_leg_bottom"]), "t")
        low = d["z_axle"] - d["eye_r"]
        s.rect(X(x - po), Z(d["z_plate_top"]), X(x - hw), Z(low), "f")
        s.rect(X(x + hw), Z(d["z_plate_top"]), X(x + po), Z(low), "f")
        s.circle(X(x), Z(d["z_nub"]), d["nub_od"] / 2 * k, "ct2")
        s.circle(X(x), Z(d["z_nub"]), d["nub_id"] / 2 * k, "void")
        s.line(X(x), Z(d["z_top"] + 0.5), X(x), Z(-0.45), "cl")
    s.dim_h(X(-d["x_leg"]), X(d["x_leg"]), Z(d["z_top"]) - 22, f'{f(d["spacing"])} center to center, set by your chair', Z(d["z_top"] + 0.5), Z(d["z_top"] + 0.5))
    s.dim_h(X(-7.625), X(7.625), Z(0) + 28, f'{f(rep["envelope_in"]["width"])} overall, flush with the frame tubes', Z(0) + 2, Z(0) + 2, side=-5)
    s.dim_v(X(9.4), Z(0), Z(d["z_nub"]), f'{f(d["z_nub"])} floor to nub center', X(10), X(7.8), side=14)
    s.text(X(0), Z(7.2), "no cross tubes", "lb")
    s.text(X(0), Z(7.2) + 15, "the slot stops each nub rotating", "lb")
    return s.svg()


def side_view(d, rep):
    k = 22.0
    W, H = 340, 390
    ox, oy = 62, 330
    Y = lambda v: ox + v * k
    Z = lambda v: oy - v * k
    s = Sheet("side", W, H, "Side view", "One leg, chair to the right. Dashed outline is the level chair frame tube, with its two bolts in the nub slot.")
    s.line(Y(-1.9), Z(0), Y(11.5), Z(0), "fl")
    zn, r = d["z_nub"], d["chair_tube_od"] / 2
    s.path(f'M{Y(11.5):.2f} {Z(zn + r):.2f} L{Y(d["y_tube_end"]):.2f} {Z(zn + r):.2f} '
           f'L{Y(d["y_tube_end"]):.2f} {Z(zn - r):.2f} L{Y(11.5):.2f} {Z(zn - r):.2f}', "gh")
    s.text(Y(6.6), Z(zn + r) - 8, "chair frame tube, level", "lb")
    s.line(Y(-1.2), Z(zn), Y(11.5), Z(zn), "cl")

    e, zax = d["wheel_offset"], d["z_axle"]
    s.rect(Y(-d["leg_od"] / 2), Z(zn - 0.2), Y(d["leg_od"] / 2), Z(d["z_leg_bottom"]), "t")
    s.circle(Y(e), Z(zax), d["wheel_r"] * k, "w")
    s.circle(Y(e), Z(zax), 16 / 25.4 * k, "wc")
    s.path(plate_path(d, Y, Z, k), "f")
    s.circle(Y(e), Z(zax), 0.13 * k, "q")
    for h in d["leg_hole_h"]:
        z = d["z_leg_bottom"] + h
        s.circle(Y(0), Z(z), 0.09 * k, "q" if min(abs(z - d["z_fork1"]), abs(z - d["z_fork2"])) < 1e-6 else "void")
    s.rect(Y(-d["cradle_lobe_w"] / 2), Z(d["z_mid"] + d["cradle_t"] / 2), Y(d["cradle_lobe_w"] / 2), Z(d["z_mid"] - d["cradle_t"] / 2), "t")

    ro = d["nub_od"] / 2
    s.rect(Y(d["y_tube_end"]), Z(zn + d["wrap_od"] / 2), Y(d["y_tip"] - 0.05), Z(zn - d["wrap_od"] / 2), "w")
    s.rect(Y(d["y_rear"]), Z(zn + ro), Y(d["y_tip"]), Z(zn - ro), "ct2")
    w = d["slot_half_od"]
    s.rect(Y(d["y_root"]), Z(zn + w), Y(d["y_tip"]), Z(zn - w), "void")
    for yb in (d["y_bolt1"], d["y_bolt2"]):
        s.circle(Y(yb), Z(zn), d["bolt_d"] / 2 * k, "bolt")

    s.dim_h(Y(d["y_rear"]), Y(d["y_tip"]), Z(d["z_top"]) - 22, f'{f(d["nub_total"])} deep', Z(zn + 0.9), Z(zn + 0.9))
    s.dim_h(Y(d["y_tube_end"]), Y(d["y_tip"]), Z(zn - r) + 24, f'{f(d["engagement"])} in tube', Z(zn - r) + 2, Z(zn - r) + 2, at="right")
    s.dim_h(Y(0), Y(e), Z(0) + 28, f'{f(e)} wheel forward of leg', Z(0) + 2, Z(0) + 2, at="right")
    s.text(Y(3.3), Z(8.6), "1.00 x 0.095 4130 leg", "lb", "start")
    s.text(Y(3.3), Z(8.6) + 15, "plumb, nub at 90 deg", "lb", "start")
    s.text(Y(3.3), Z(8.6) + 30, f'{f(d["leg_cut_len"])} long', "lb", "start")
    s.text(Y(3.3), Z(8.6) + 45, "fork bolted on,", "lb", "start")
    s.text(Y(3.3), Z(8.6) + 60, "3 height positions", "lb", "start")
    return s.svg()


def nub_view(d):
    k = 100.0
    W, H = 760, 262
    ox, oy = 96, 122
    Y = lambda v: ox + (v - d["y_rear"]) * k
    Z = lambda v: oy - v * k     # Z measured from the nub axis
    s = Sheet("nub", W, H, "Nub", "Stock tube cut by the laser, with the slot, the tab slots and the stiffener bars inside, in side view, with the end view.")
    r, nb = d["nub_od"] / 2, d["nub_id"] / 2
    w, w_od = d["slot_w"] / 2, d["slot_half_od"]
    fl = (w + 0.075) * r / nb
    tip, root = d["y_tip"], d["y_root"]
    s.line(Y(d["y_rear"]) - 24, Z(0), Y(tip) + 24, Z(0), "cl")
    out = [(d["y_rear"], r), (tip, r), (tip, fl), (tip - 0.14, w_od)]
    path = "M" + " L".join(f"{Y(a):.2f} {Z(b):.2f}" for a, b in out)
    path += f" L{Y(root):.2f} {Z(w_od):.2f} A{w*k:.2f} {w_od*k:.2f} 0 0 0 {Y(root):.2f} {Z(-w_od):.2f} L{Y(tip - 0.14):.2f} {Z(-w_od):.2f}"
    back = [(tip, -fl), (tip, -r), (d["y_rear"], -r)]
    path += " L" + " L".join(f"{Y(a):.2f} {Z(b):.2f}" for a, b in back) + " Z"
    s.path(path, "ct2")
    for sg in (-1, 1):
        s.line(Y(d["y_rear"]), Z(sg * nb), Y(root - w - 0.02), Z(sg * nb), "hid")
        s.line(Y(root), Z(sg * w), Y(tip - 0.14), Z(sg * w), "hid")
        pts = [(Y(a), Z(sg * b)) for a, b in bar_outline(d)]
        s.poly(pts, "hid")
    hl = d["bar_tab_len"] / 2 + 0.005
    for yc in d["bar_tab_y"]:
        for sg in (-1, 1):
            s.rect(Y(yc - hl), Z(sg * r), Y(yc + hl), Z(sg * (r - 0.05)), "void")
    for sg in (-1, 1):
        y0, y1 = sorted((sg * d["tab_y_in"], sg * d["tab_y_out"]))
        s.rect(Y(y0), Z(-r), Y(y1), Z(-r + 0.05), "void")
    for yb in (d["y_bolt1"], d["y_bolt2"]):
        s.circle(Y(yb), Z(0), d["bolt_d"] / 2 * k, "bolt")

    s.leader(Y(tip - 0.5), Z(0.02), Y(tip) + 18, Z(0.30), "chair bolts", "start", "lbt")
    s.leader(Y(d["bar_tab_y"][0] + 0.3), Z(0.28), Y(d["bar_tab_y"][0] + 0.55), 34, "stiffener bar, tabs through the wall", "start")
    s.leader(Y(0.4375), Z(-r), Y(0.1), Z(-r) + 30, "leg tab slots", "end")
    s.dim_h(Y(d["y_rear"]), Y(tip), 16, f'{f(d["nub_total"])} overall', Z(r) - 2, Z(r) - 2)
    y1 = Z(-r) + 30
    s.dim_h(Y(root), Y(d["y_bolt2"]), y1, f(d["bolt_spacing"]), Z(0) + 13, Z(0) + 13)
    s.dim_h(Y(d["y_tube_end"]), Y(tip), y1 + 30, f'{f(d["engagement"])} in the tube', y1 + 4, y1 + 4)
    s.text(Y(d["y_rear"]) + 2, H - 8, f'1.00 x {f(d["nub_wall"],3)} 4130 tube, every cut by the laser. Make 2.', "lb", "start")

    cx, cy = 640, 122
    s.text(cx, 40, "Nub tip, end on", "lb")
    s.circle(cx, cy, r * k, "ct2")
    s.circle(cx, cy, nb * k, "void")
    a = math.asin(w / nb)
    for sg in (-1, 1):
        s.poly([(cx + sg * (nb - 0.02) * math.cos(t) * k, cy - (nb - 0.02) * math.sin(t) * k) for t in (a, -a)]
               + [(cx + sg * (r + 0.03) * math.cos(t) * k, cy - (r + 0.03) * math.sin(t) * k) for t in (-a, a)], "void")
    s.circle(cx, cy, nb * k, "hidc")
    s.text(cx, cy + r * k + 22, f'slot {f(d["slot_w"],3)} at the bore', "dt")
    s.text(cx, cy + r * k + 38, f'{f(2 * w_od,3)} at the surface', "dt")
    return s.svg()


def leg_view(d):
    k = 66.0
    W, H = 760, 198
    ox, oy = 46, 78
    zb = d["z_leg_bottom"]
    U = lambda z: ox + (z - zb) * k     # along the tube, from its bottom end
    V = lambda x: oy - x * k            # across the tube
    s = Sheet("leg", W, H, "Leg", "Leg tube seen from the front, top of the leg at the right, with the cope, two tabs and five fork holes.")
    ro, ri, rn = d["leg_od"] / 2, d["leg_id"] / 2, d["nub_od"] / 2
    zn, ta = d["z_nub"], d["tab_w"] / 2

    def cope(x):
        return zn - math.sqrt(rn ** 2 - (ri / ro * x) ** 2)

    n = 14
    side = [ro - (ro - ta) * i / n for i in range(n + 1)]
    pts = [(U(zb), V(ro))] + [(U(cope(x)), V(x)) for x in side] + [(U(d["z_tab_top"]), V(ta)), (U(d["z_tab_top"]), V(-ta))]
    pts += [(U(cope(x)), V(-x)) for x in reversed(side)] + [(U(zb), V(-ro))]
    s.poly(pts, "t")
    s.line(U(zb) - 18, V(0), U(d["z_tab_top"]) + 16, V(0), "cl")
    for sg in (-1, 1):
        s.line(U(zb), V(sg * ri), U(cope(ri)) - 1, V(sg * ri), "hid")
    for h in d["leg_hole_h"]:
        s.circle(U(zb + h), V(0), d["clear_hole"] / 2 * k, "void")
    h = d["leg_hole_h"]
    y = V(-ro) + 22
    s.dim_h(U(zb), U(zb + h[0]), y, f(h[0]), V(-ro) + 2, V(0) + 7, at="right")
    s.dim_h(U(zb + h[0]), U(zb + h[-1]), y + 26, f'{len(h) - 1} &times; {f(d["leg_hole_pitch"])}', V(0) + 7, V(0) + 7, at="right")
    s.dim_h(U(zb), U(d["z_leg_top"]), 16, f'{f(d["leg_cut_len"])} long', V(ro) - 2, V(ro) - 2)
    s.leader(U(d["z_tab_top"]) - 3, V(0.06), U(d["z_tab_top"]) - 90, V(-0.72), "two tabs, front and back wall", "end")
    s.leader(U(cope(0.4)), V(0.36), U(cope(0.4)) - 66, V(0.72), "cope, cut square to the tube", "end")
    s.text(U(zb) + 2, H - 8, "1.00 x 0.095 4130 tube. Make 2. Drill the five holes through after the laser, 5.2 mm.", "lb", "start")
    return s.svg()


def plate_view(d):
    k = 58.0
    W, H = 440, 372
    ox, oy = 130, 384
    Y = lambda v: ox + v * k
    Z = lambda v: oy - v * k
    s = Sheet("plate", W, H, "Fork plates", "Flat pattern shared by the outer and inner fork plates, with no corners, two screw holes, the axle hole and the cradle window.")
    s.path(plate_path(d, Y, Z, k), "f")
    e, zax, zm = d["wheel_offset"], d["z_axle"], d["z_mid"]
    for y, z in ((0, d["z_fork1"]), (0, d["z_fork2"]), (e, zax)):
        s.circle(Y(y), Z(z), d["screw_d"] / 2 * k, "void")
    w, h = d["cradle_lobe_w"] / 2 + 0.005, d["cradle_t"] / 2 + 0.005
    s.rect(Y(-w), Z(zm + h), Y(w), Z(zm - h), "void")
    r = d["boss_r"]
    zt = d["z_plate_top"]
    s.dim_h(Y(-r), Y(r), Z(zt) - 14, f(2 * r), Z(zt - r), Z(zt - r))
    s.dim_v(Y(-r) - 24, Z(zt), Z(d["z_fork2"]), f(zt - d["z_fork2"]), Y(-r) + 4, Y(0) - 8, side=-20)
    s.dim_v(Y(-r) - 24, Z(d["z_fork2"]), Z(d["z_fork1"]), f(d["fork_pitch"]), None, Y(0) - 8)
    s.dim_h(Y(0), Y(e), Z(zax - d["eye_r"]) + 18, f'{f(e)} axle offset', Z(d["z_fork1"]) + 8, Z(zax - d["eye_r"]) + 2, at="right")
    s.dim_v(Y(1.25), Z(d["z_fork1"]), Z(zax), f(d["z_fork1"] - zax), Y(0) + 8, Y(e) + 8, side=13)
    s.leader(Y(0.3), Z(zm), Y(1.38), Z(zm - 0.95), "window for the cradle", "start")
    tx = Y(r) + 40
    for i, line in enumerate((f'Cut from {f(d["plate_t"],3)} 6061, tumbled.', "2 outer: tapped M5,", f'drawn {f(d["tap_hole"],3)}.', "2 inner: 5.2 mm,", "clearance holes.")):
        s.text(tx, Z(zt) + 8 + 15 * i, line, "lb", "start")
    return s.svg()


def bar_view(d):
    k = 170.0
    W, H = 320, 196
    ox, oy = 26, 126
    Y = lambda v: ox + (v - d["y_bar0"]) * k
    Z = lambda v: oy - (v - d["bar_low"]) * k
    s = Sheet("bar", W, H, "Stiffener bar", "Flat pattern of the stiffener bar with its two tabs, as cut.")
    pts = bar_outline(d, cut=True)
    s.poly([(Y(a), Z(b)) for a, b in pts], "f")
    a, b = d["bar_tab_y"]
    hl = d["bar_tab_len"] / 2
    top = Z(d["bar_tab_cut"])
    s.dim_h(Y(a - hl), Y(a + hl), top - 14, f(d["bar_tab_len"]), top - 2, top - 2)
    s.dim_h(Y(d["y_bar0"]), Y(d["y_bar1"]), oy + 20, f(d["y_bar1"] - d["y_bar0"]), oy + 2, oy + 2)
    s.dim_v(Y(d["y_bar1"]) + 18, top, oy, f(d["bar_tab_cut"] - d["bar_low"]), Y(b + hl) + 2, Y(d["y_bar1"]) + 2, side=14)
    s.text(ox, H - 23, f'Cut 4 from {f(d["bar_t"],3)} 4130.', "lb", "start")
    s.text(ox, H - 8, "File the tabs flush after welding.", "lb", "start")
    return s.svg()


def cradle_view(d):
    k = 120.0
    W, H = 760, 232
    s = Sheet("cradle", W, H, "Cradle", "Looking down through the fork at the cradle, with the flat pattern beside it.")
    cx, cy = 190, 112
    X = lambda v: cx + v * k
    Y = lambda v: cy - v * k
    r, w = d["boss_r"], d["cradle_lobe_w"] / 2
    ro, po = d["leg_od"] / 2, d["plate_half_outer"]
    for sg in (-1, 1):
        for a, b in ((w, r), (-r, -w)):
            s.rect(X(sg * ro), Y(b), X(sg * po), Y(a), "f")
    s.path(cradle_path(d, X, Y, k), "t")
    s.circle(cx, cy, d["cradle_bore"] / 2 * k, "void")
    s.circle(cx, cy, ro * k, "ct2")
    s.circle(cx, cy, d["leg_id"] / 2 * k, "void")
    s.text(cx, 18, "Looking down through the fork", "lb")
    s.leader(X(po - 0.06), Y(0.5), X(po) + 34, Y(0.62), "fork plate", "start")
    s.leader(X(0.58), Y(-0.15), X(po) + 34, Y(-0.3), "cradle lobe, flush", "start")
    s.leader(X(-0.46), Y(0.56), X(-po) - 34, Y(0.62), "flat pad", "end")
    s.leader(X(-0.25), Y(-0.1), X(-po) - 34, Y(-0.4), "leg", "end", "lb")

    cx2 = 590
    X2 = lambda v: cx2 + v * k
    s.text(cx2, 18, "Flat pattern", "lb")
    s.path(cradle_path(d, X2, Y, k), "f")
    s.circle(cx2, cy, d["cradle_bore"] / 2 * k, "void")
    c = d["cradle_x"]
    s.dim_h(X2(-c), X2(c), Y(-r) + 20, f(2 * c), Y(-d["cradle_lobe_w"] / 2) + 2, Y(-d["cradle_lobe_w"] / 2) + 2)
    s.dim_v(X2(c) + 22, Y(r), Y(-r), f(2 * r), X2(0.5) + 2, X2(0.5) + 2, side=14)
    s.dim_v(X2(-c) - 22, Y(d["cradle_lobe_w"] / 2), Y(-d["cradle_lobe_w"] / 2), f(d["cradle_lobe_w"]), X2(-c) - 2, X2(-c) - 2)
    s.text(cx2, cy + 4, f'bore {f(d["cradle_bore"],3)}', "dt")
    s.text(cx2, H - 8, f'Cut 2 from {f(d["cradle_t"],3)} 6061.', "lb")
    return s.svg()


def all_drawings(d, rep):
    return dict(rear=rear_view(d, rep), side=side_view(d, rep), nub=nub_view(d), leg=leg_view(d), plate=plate_view(d), bar=bar_view(d), cradle=cradle_view(d))
