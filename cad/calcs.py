#!/usr/bin/env python3
"""Hand calculations for the aisle adapter, Rev F: loads, the nested nub, the joint and the bolted fork.

These are first-pass beam estimates to size the parts. They are not FEA, and a physical proof
test is still required before anyone sits on it.
Reads the geometry from ../output/model_report.json, writes ../output/calcs.json.
"""
import json
import math
import pathlib

import numpy as np

OUT = pathlib.Path(__file__).resolve().parent.parent / "output"
rep = json.loads((OUT / "model_report.json").read_text())
g = rep["derived"]


def section(od, wall):
    i_d = od - 2 * wall
    area = math.pi / 4 * (od ** 2 - i_d ** 2)
    I = math.pi / 64 * (od ** 4 - i_d ** 4)
    return dict(od=od, wall=wall, id=round(i_d, 4), A=area, I=I, S=I / (od / 2))


def sf(stress_ksi, allow):
    return round(allow / stress_ksi, 2) if stress_ksi > 0.01 else 99.0


def series(*k):
    return 1 / sum(1 / v for v in k)


# ---- Loads -----------------------------------------------------------------
# Rider 180 lb, plus the chair without wheels and the adapter. The example geometry puts 66% on
# the legs; 70% allows for a chair tipped back over a sill.
rider = 180.0
chair_no_wheels = 13.0
all_up = rider + chair_no_wheels + rep["mass_total_lb"]
rear_share = 0.70
V_static = all_up * rear_share / 2          # per wheel, level floor
V_bump = 2.5 * V_static                     # per wheel, dropping off a sill
H_lip = 0.76 * V_static                     # fore/aft at one axle: a 1/4 in lip at walking pace, 3 in wheel
H_hard = 1.52 * V_static                    # fore/aft at one axle: one wheel slams a sill
F_side = 0.60 * V_static                    # lateral at one wheel: the rear skidded sideways

arm = g["z_nub"] - g["z_axle"]              # nub axis to axle
e = g["wheel_offset"]
yb1, yb2 = g["y_bolt1"], g["y_bolt2"]
y_root_face = g["y_root"] - g["slot_w"] / 2
E_steel = 29.7e6
E_alu = 10.0e6

Fy_tube = 63.0       # ksi, SendCutSend's quoted 4130 yield, and close to a TIG weld. Normalized tube is nearer 75
Fy_weld = 40.0       # ksi, shear on the throat of an ER70S-2 weld
FY_88, FY_129 = 92.0, 160.0                    # ksi, class 8.8 and class 12.9 bolt yield

leg = section(g["leg_od"], g["leg_wall"])


# ---- One prong -------------------------------------------------------------
def ring_tine(R, r, half):
    """The part of a ring above a slot with radial walls. half is the slot half-width at the bore."""
    a = math.asin(half / r)
    span = math.pi - 2 * a
    A = span * (R ** 2 - r ** 2) / 2
    zc = 2 * (R ** 3 - r ** 3) / 3 * math.cos(a) / A
    Izz = (R ** 4 - r ** 4) / 4 * (span / 2 + math.sin(2 * a) / 2)
    I = Izz - A * zc ** 2
    z_low = r * math.sin(a)
    return dict(A=A, I=I, zc=zc, top=R, low=z_low, S=I / max(R - zc, zc - z_low))


def beam_k(L, A, I, E=E_steel):
    a, b = E * A / L, E * I / L ** 3
    k = np.zeros((6, 6))
    k[0, 0] = k[3, 3] = a
    k[0, 3] = k[3, 0] = -a
    s = b * np.array([[12, 6 * L, -12, 6 * L], [6 * L, 4 * L * L, -6 * L, 2 * L * L], [-12, -6 * L, 12, -6 * L], [6 * L, 2 * L * L, -6 * L, 4 * L * L]])
    k[np.ix_([1, 2, 4, 5], [1, 2, 4, 5])] = s
    return k


def two_chord(t, bar, load_y):
    """The tube arc and the stiffener bar as two beams joined only at the welded tabs.

    The arc is fixed at the slot root. The bar runs past the root to a tab in the full ring, which
    is what lets it help at the root. Each tab is a rigid link at both ends of its weld.
    Returns peak stress per lb of load, stiffness at the load, and the force through a tab per lb.
    """
    lo, hi, th, tabs, y0, y1 = bar
    Ab, Ib, zb = th * (hi - lo), th * (hi - lo) ** 3 / 12, (hi + lo) / 2
    half = 0.12
    marks = {y_root_face, load_y, y0, y1, g["y_tip"]}
    for y in tabs:
        marks |= {y - half, y + half}
    marks = sorted(round(v, 4) for v in marks)
    ys = []
    for a, b in zip(marks, marks[1:]):
        n = max(1, int((b - a) / 0.05))
        ys += [a + (b - a) * i / n for i in range(n)]
    ys = [round(v, 5) for v in ys + [marks[-1]]]
    ring = [v for v in ys if v >= y_root_face - 1e-6]
    barn = [v for v in ys if y0 - 1e-6 <= v <= y1 + 1e-6]
    nid = {("r", v): i for i, v in enumerate(ring)}
    nid.update({("b", v): len(ring) + i for i, v in enumerate(barn)})
    n = 3 * len(nid)
    K = np.zeros((n, n))

    def add(i, j, ke):
        dof = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
        K[np.ix_(dof, dof)] += ke

    for a, b in zip(ring, ring[1:]):
        add(nid[("r", a)], nid[("r", b)], beam_k(b - a, t["A"], t["I"]))
    for a, b in zip(barn, barn[1:]):
        add(nid[("b", a)], nid[("b", b)], beam_k(b - a, Ab, Ib))
    T = np.zeros((6, 6))
    for q in (0, 3):
        T[q, q + 1], T[q + 1, q], T[q + 2, q + 2] = 1, -1, 1
    link = T.T @ beam_k(t["zc"] - zb, 1e2, 1e1) @ T
    fixed = [0, 1, 2]
    near = lambda seq, v: min(seq, key=lambda u: abs(u - v))
    for y in tabs:
        for yy in (y - half, y + half):
            yy = near(barn, yy)
            i = nid[("b", yy)]
            if yy < y_root_face - 1e-6:
                fixed += [3 * i, 3 * i + 1, 3 * i + 2]
            else:
                add(i, nid[("r", near(ring, yy))], link)
    F = np.zeros(n)
    load_dof = 3 * nid[("r", near(ring, load_y))] + 1
    F[load_dof] = -1.0
    free = [i for i in range(n) if i not in set(fixed)]
    U = np.zeros(n)
    U[free] = np.linalg.solve(K[np.ix_(free, free)], F[free])

    def end_forces(a, b, tag, A, I):
        i, j = nid[(tag, a)], nid[(tag, b)]
        f = beam_k(b - a, A, I) @ np.r_[U[3 * i:3 * i + 3], U[3 * j:3 * j + 3]]
        return f[0], f[2]

    peak, tab_force = 0.0, 0.0
    for a, b in zip(ring, ring[1:]):
        N, M = end_forces(a, b, "r", t["A"], t["I"])
        peak = max(peak, abs(-N / t["A"] + M * (t["top"] - t["zc"]) / t["I"]), abs(-N / t["A"] - M * (t["zc"] - t["low"]) / t["I"]))
    for a, b in zip(barn, barn[1:]):
        N, M = end_forces(a, b, "b", Ab, Ib)
        peak = max(peak, abs(-N / Ab) + abs(M) * (hi - lo) / 2 / Ib)
        tab_force = max(tab_force, abs(N))
    return dict(psi=peak, k=-1 / U[load_dof], tab=tab_force)


Y_end = g["y_tube_end"] + 0.12     # the wrap bears on the bore just inside the tube end
Y_tip = g["y_tip"] - 0.17          # and at the nose


def prong(R, r, half, bar=None, inner=None):
    """Peak stress per lb and stiffness for a load at bolt 2 and at the nose, one prong."""
    t = ring_tine(R, r, half)
    if bar:
        at2, att = two_chord(t, bar, yb2), two_chord(t, bar, Y_tip)
        return dict(s2=at2["psi"], st=att["psi"], k2=at2["k"], kt=att["k"], tab=max(at2["tab"], att["tab"]), S=t["S"])
    I, S = t["I"], t["S"]
    if inner:
        # A loose tube inside bends with the outer one and takes its share, but nothing ties the two together
        ti = ring_tine(*inner[:3])
        share = E_steel * I / (E_steel * I + inner[3] * ti["I"])
        S, I = S / share, I / share
    L2, Lt = yb2 - y_root_face, Y_tip - y_root_face
    return dict(s2=L2 / S, st=Lt / S, k2=3 * E_steel * I / L2 ** 3, kt=3 * E_steel * I / Lt ** 3, tab=0.0, S=S)


bar_spec = (g["bar_low"], g["bar_top"], g["bar_t"], tuple(g["bar_tab_y"]), g["y_bar0"], g["y_bar1"])
half_slot = g["slot_w"] / 2
R_nub, r_nub = g["nub_od"] / 2, g["nub_id"] / 2
modeled = prong(R_nub, r_nub, half_slot, bar_spec)


# ---- The joint --------------------------------------------------------------
# Rigid nub on springs, each with a gap: the wrap against the bore near the tube end and at the nose,
# and the slot faces against the two bolts. A strike levers the nub, and which contacts carry it
# depends on the gaps. Nose against the bore loads one prong, bolt 2 in the slot loads the other.
k_wrap = 100e3      # lb/in: a thin, confined layer of tape or heat-shrink over about 0.4 in of the nose
k_bolt = 220e3      # lb/in: M6 bending between its two lands, plus contact
wrap_gap = g["wrap_clear"] / 2
slot_gap = (g["slot_w"] - g["bolt_d"]) / 2


def joint(V, M, p=modeled, gw=wrap_gap, c=slot_gap, fy=Fy_tube, H=0.0):
    """Contact forces for a wheel load V at the axle and a sill moment M, for the worse sign of M."""
    best = None
    for sign in (1, -1):
        cs = []
        for side in (1, -1):
            cs += [(Y_end, side, gw, k_wrap, "end"), (Y_tip, side, gw, series(k_wrap, p["kt"]), "tip"),
                   (yb1, side, c, k_bolt, "b1"), (yb2, side, c, series(k_bolt, p["k2"]), "b2")]

        def energy(w, th):
            out = 1e-3 * (w * w + th * th) / 2 + V * (w + th * e) - sign * M * th
            for y, s, gap, k, _ in cs:
                out += k * max(0.0, s * (w + th * y) - gap) ** 2 / 2
            return out

        w = th = 0.0
        for _ in range(400):
            g0, g1, a, b, d = V + 1e-3 * w, V * e - sign * M + 1e-3 * th, 1e-3, 0.0, 1e-3
            for y, s, gap, k, _n in cs:
                pen = s * (w + th * y) - gap
                if pen > 0:
                    g0 += k * pen * s
                    g1 += k * pen * s * y
                    a += k
                    b += k * y
                    d += k * y * y
            if abs(g0) + abs(g1) < 1e-6:
                break
            det = a * d - b * b
            dw, dt = -(g0 * d - b * g1) / det, -(a * g1 - b * g0) / det
            step, e0 = 1.0, energy(w, th)
            while step > 1e-9 and energy(w + step * dw, th + step * dt) > e0:
                step /= 2
            w += step * dw
            th += step * dt
        F = {}
        for y, s, gap, k, n in cs:
            F[n] = max(F.get(n, 0.0), k * max(0.0, s * (w + th * y) - gap))
        ksi = max(F["tip"] * p["st"], F["b2"] * p["s2"]) / 1000
        row = dict(bolt1_lb=round(math.hypot(F["b1"], H)), bolt2_lb=round(F["b2"]), bore_end_lb=round(F["end"]), bore_tip_lb=round(F["tip"]),
                   prong_ksi=round(ksi, 1), prong_sf=sf(ksi, fy), normal_lb=sum(F.values()))
        if best is None or ksi > best["prong_ksi"]:
            best = row
    return best


cases = dict(rolling=joint(V_static, 0.0), drop=joint(V_bump, 0.0), lip=joint(V_static, H_lip * arm, H=H_lip), strike=joint(V_static, H_hard * arm, H=H_hard))
loose = dict(lip=joint(V_static, H_lip * arm, gw=0.05, H=H_lip), strike=joint(V_static, H_hard * arm, gw=0.05, H=H_hard))

bolt_root_S = math.pi * (4.9 / 25.4) ** 3 / 32
x_land = math.sqrt(r_nub ** 2 - half_slot ** 2)     # the laser leaves the slot narrowest at the bore, so that edge touches
land_arm = g["chair_tube_id"] / 2 - x_land


def bolt_bend(F):
    ksi = F / 2 * land_arm / bolt_root_S / 1000
    return dict(load_lb=round(F), ksi=round(ksi, 1), sf_88=sf(ksi, FY_88), sf_129=sf(ksi, FY_129))


def wall_bearing(load, wall=g["chair_tube_wall"]):
    return load / (2 * wall * g["bolt_d"]) / 1000


def max_bolt(c):
    return max(c["bolt1_lb"], c["bolt2_lb"])


bolts = {k: bolt_bend(max_bolt(v)) for k, v in cases.items()}
bolts["land_arm_in"] = round(land_arm, 3)
bolts_loose = {k: bolt_bend(max_bolt(v)) for k, v in loose.items()}
wall = {k: dict(ksi=round(wall_bearing(max_bolt(v)), 1), sf=sf(wall_bearing(max_bolt(v)), 157.0)) for k, v in cases.items()}

# Side skid: with no cross tube each leg carries its own roll through the slot faces, on both bolts
M_roll = F_side * g["z_nub"]
land_force = M_roll / (4 * x_land)
side = dict(roll_inlb=round(M_roll), land_lb=round(land_force), bolt=bolt_bend(2 * land_force))


# ---- Legs ---------------------------------------------------------------------
def leg_stress(M):
    return M / leg["S"] / 1000


M_leg = dict(rolling=V_static * e, drop=V_bump * e, lip=V_static * e + H_lip * arm, strike=V_static * e + H_hard * arm)
legs = {k: dict(ksi=round(leg_stress(v), 1), sf=sf(leg_stress(v), Fy_tube)) for k, v in M_leg.items()}
legs["side_skid"] = dict(ksi=round(leg_stress(M_roll), 1), sf=sf(leg_stress(M_roll), Fy_tube))

# Nub-to-leg weld: a ring of fillet at the leg, carrying the same moment as the top of the leg
throat = 0.7 * g["leg_wall"]
S_weld = math.pi * (g["leg_od"] / 2) ** 2 * throat
weld = {k: dict(ksi=round(v / S_weld / 1000, 1), sf=sf(v / S_weld / 1000, Fy_weld)) for k, v in M_leg.items()}

# Stiffener tabs: the force through one tab, against a fill weld round its 1.1 in edge
tab_lb = modeled["tab"] * max(cases["strike"]["bore_tip_lb"], cases["strike"]["bolt2_lb"])
tab_weld_lb = 1000 * Fy_weld * (2 * (g["bar_tab_len"] + g["bar_t"])) * 0.07
tabs = dict(load_lb=round(tab_lb), capacity_lb=round(tab_weld_lb), sf=round(tab_weld_lb / tab_lb, 1))


# ---- Bolted fork --------------------------------------------------------------
# Two screws in double shear through both plates and the leg. Moment about the screw group is
# carried as a couple, with the direct load shared. The screws sit on the bending neutral axis of the leg.
z_mid = (g["z_fork1"] + g["z_fork2"]) / 2
pitch = g["fork_pitch"]
d_screw = g["screw_d"]
A_shear = 14.2 / 25.4 ** 2                    # M5 tensile stress area, threads in the shear plane
Fsy_88, Fsy_129 = 53.0, 93.0                  # ksi, shear yield
Fbry_alu, Fbry_tube = 56.0, 94.0              # ksi, bearing yield, 6061-T6 at e/D of 2, and 4130


def fork_load(V, H):
    M = V * e + H * (z_mid - g["z_axle"])
    return math.hypot(M / pitch + H / 2, V / 2)


def fork(V, H):
    F = fork_load(V, H)
    shear = F / 2 / A_shear / 1000
    plate = F / (2 * g["plate_t"] * d_screw) / 1000
    tube_b = F / (2 * g["leg_wall"] * d_screw) / 1000
    return dict(load_lb=round(F), shear_ksi=round(shear, 1), sf_88=sf(shear, Fsy_88), sf_129=sf(shear, Fsy_129),
                plate_ksi=round(plate, 1), plate_sf=sf(plate, Fbry_alu), tube_ksi=round(tube_b, 1), tube_sf=sf(tube_b, Fbry_tube))


forks = dict(rolling=fork(V_static, 0.0), drop=fork(V_bump, 0.0), lip=fork(V_static, H_lip), strike=fork(V_static, H_hard))

# Plate bending, the section at the lower screw, one of two plates
plate_b = g["leg_od"]
S_plate = g["plate_t"] / (6 * plate_b) * (plate_b ** 3 - d_screw ** 3)
M_plate = H_hard / 2 * (g["z_fork1"] - g["z_axle"]) + V_static / 2 * e
plate_bend = dict(ksi=round(M_plate / S_plate / 1000, 1), sf=sf(M_plate / S_plate / 1000, 40.0))

# The same plate at the cradle window. The moment there is half of that at the lower screw
b_win, w_win = 2 * g["boss_r"], g["cradle_lobe_w"] + 0.01
S_win = g["plate_t"] * (b_win ** 3 - w_win ** 3) / 12 / (b_win / 2)
plate_bend["window_ksi"] = round(M_plate / 2 / S_win / 1000, 1)
plate_bend["window_sf"] = sf(M_plate / 2 / S_win / 1000, 40.0)

# Clamp: the plates squeeze the tube, and four threads hold in the aluminum
torque_nm = 2.0
preload_lb = torque_nm / (0.2 * 0.005) / 4.448
strip_lb = math.pi * 4.134 * g["plate_t"] * 25.4 * 0.58 * 40e3 / 25.4 ** 2 * 0.75
clamp = dict(torque_nm=torque_nm, torque_inlb=round(torque_nm * 8.85), preload_lb=round(preload_lb), strip_lb=round(strip_lb), sf=round(strip_lb / preload_lb, 1))


# ---- Nub options, all on the same loads --------------------------------------------
rho_steel = 0.284
L_nub = g["nub_total"]


def nub_option(name, note, each, p, fy=Fy_tube):
    row = dict(name=name, note=note, each_lb=each, S=round(p["S"], 4))
    for key, (V, M) in dict(rolling=(V_static, 0.0), drop=(V_bump, 0.0), lip=(V_static, H_lip * arm), strike=(V_static, H_hard * arm)).items():
        row[key] = joint(V, M, p, fy=fy)["prong_sf"]
    return row


nub_mass = rep["mass_by_part"]["nub_R"]
bar_mass = rep["mass_by_part"]["bart_R"]


def tube_lb(R, r):
    return math.pi * (R * R - r * r) * L_nub * rho_steel


nub_options = [
    nub_option("1.00 &times; 0.095 tube with two 0.250 bars, modeled", "SendCutSend. Eight small tab welds.", round(nub_mass + 2 * bar_mass, 2), modeled),
    nub_option("1.00 &times; 0.095 tube, nothing inside", "SendCutSend. No tab welds, a lot less margin.", round(nub_mass, 2), prong(R_nub, r_nub, half_slot)),
    nub_option("With a 0.75 &times; 0.125 6061 tube inside", "SendCutSend. Too soft and loose to add much.", round(nub_mass + tube_lb(0.375, 0.25) * 0.098 / 0.284, 2),
               prong(R_nub, r_nub, half_slot, inner=(0.375, 0.25, 0.141, E_alu))),
    nub_option("1.00 &times; 0.188 single tube, Rev D", "Not at SendCutSend. You saw the slot.", round(tube_lb(0.5, 0.312), 2), prong(0.5, 0.312, 0.121)),
]

# ---- Retention and stance --------------------------------------------------------
mu = 0.2
rolling_force = 0.08 * V_static               # lb, hard small wheel on carpet, generous
friction = mu * cases["rolling"]["normal_lb"]
retention = dict(friction_each_lb=round(friction), rolling_force_lb=round(rolling_force), ratio=round(friction / rolling_force, 1),
                 jam_ratio=round(mu * cases["lip"]["normal_lb"] / H_lip, 1))

cg_height = 22.0                  # assumed, seated user plus chair
track_new = 2 * g["x_leg"]
track_old = 23.0
caster_track = 12.0
wheel_y = -5.2 - g["y_tube_end"] + e
wheelbase_new = 15.4 - wheel_y


def tip_angle(track, wheelbase, cg_y):
    x1, y1, x2, y2 = track / 2, 0.0, caster_track / 2, wheelbase
    dist = abs((y2 - y1) * (0 - x1) - (x2 - x1) * (cg_y - y1)) / math.hypot(y2 - y1, x2 - x1)
    return round(math.degrees(math.atan(dist / cg_height)), 1)


stance = dict(track_in=round(track_new, 2), wheelbase_in=round(wheelbase_new, 1), rear_share_geometry=round((15.4 - 2.0) / wheelbase_new, 2),
              tip_deg_adapter=tip_angle(track_new, wheelbase_new, 2.0 - wheel_y), tip_deg_normal=tip_angle(track_old, 15.4, 2.0))

for c in list(cases.values()) + list(loose.values()):
    c.pop("normal_lb")

result = dict(
    loads=dict(rider_lb=rider, all_up_lb=round(all_up), rear_share=rear_share, V_static=round(V_static), V_bump=round(V_bump), H_lip=round(H_lip), H_hard=round(H_hard),
               F_side=round(F_side), nub_to_axle_in=round(arm, 2), M_lip_inlb=round(H_lip * arm), M_hard_inlb=round(H_hard * arm)),
    sections=dict(leg={k: round(v, 4) for k, v in leg.items()}, prong={k: round(v, 5) for k, v in modeled.items()}),
    chair_tube_id=dict(od=g["chair_tube_od"], id_std=round(1.25 - 2 * 0.065, 3), id_sl=round(1.25 - 2 * 0.045, 3)),
    joint=cases, joint_loose=loose, bolts=bolts, bolts_loose=bolts_loose, tube_wall_bearing=wall, side_skid=side, legs=legs, leg_weld=weld, bar_tabs=tabs,
    fork=forks, plate_bend=plate_bend, clamp=clamp, retention=retention, stance=stance, nub_options=nub_options,
)
(OUT / "calcs.json").write_text(json.dumps(result, indent=1))
print(json.dumps({k: result[k] for k in ("loads", "sections", "joint", "joint_loose", "bolts", "bolts_loose", "tube_wall_bearing", "side_skid", "legs", "leg_weld", "bar_tabs",
                                         "fork", "plate_bend", "clamp", "retention", "stance")}, indent=0))
for r in nub_options:
    print(f'{r["name"]:58s} {r["each_lb"]:.2f} lb  S {r["S"]:.4f} | {r["rolling"]:6.1f} {r["drop"]:6.1f} {r["lip"]:6.2f} {r["strike"]:6.2f}')
