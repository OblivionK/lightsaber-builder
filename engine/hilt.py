r"""Hilt stacking (Jedi Survivor parts, data\parts) and the baked finish.
The pommel is the master pose (its mesh is already in rig space); emitter / switch / grip sit on the rig sockets
(Inquis9Lightsaber_rig_Skeleton, data\hilt_sockets.json; bones from the pommel's reference pose, data\parts\rigs).
UE: quat (x,y,z,w), child_global = parent_global * child_local, FRotator(pitch, yaw, roll) degrees, rig space cm with the blade +z.
Crimson Desert pac space: metres, blade -z:  pac = (x, -y, -z) * 0.01 + (0, 0, off); off puts the grip centre at pac z GRIP_Z
(Kliff's hand region pac z -0.11 .. -0.01, as the v1 sabers).  All parts merge into one mesh with one 2048 atlas (one quadrant per part)."""
import os, json, math
import numpy as np
from PIL import Image

GRIP_Z = -0.06
SLOT_SOCKET = {"emitter": "emitter", "switch": "switch", "grip": "sleeve", "grip2": "sleeve", "pommel": None}
ORDER = ("emitter", "switch", "grip", "grip2", "pommel")     # grip2: optional second grip stacked under the first
# finishes for the material mask zones (R, G, B): (sRGB colour, metallic, roughness); unmasked texels count as zone B
FINISHES = {
    "classic": {"label": "Steel / brass / silver", "R": ((0.22, 0.22, 0.24), 1.0, 0.35), "G": ((0.62, 0.47, 0.22), 1.0, 0.30), "B": ((0.80, 0.80, 0.82), 1.0, 0.25)},
    "chrome": {"label": "Black grip / chrome", "R": ((0.05, 0.05, 0.05), 0.0, 0.60), "G": ((0.86, 0.86, 0.88), 1.0, 0.12), "B": ((0.86, 0.86, 0.88), 1.0, 0.12)},
    "dark": {"label": "Gunmetal / black chrome (dark side)", "R": ((0.10, 0.10, 0.11), 1.0, 0.45), "G": ((0.16, 0.16, 0.17), 1.0, 0.18), "B": ((0.34, 0.34, 0.36), 1.0, 0.30)},
    "gold": {"label": "Dark steel / gold", "R": ((0.18, 0.18, 0.19), 1.0, 0.40), "G": ((0.83, 0.64, 0.25), 1.0, 0.22), "B": ((0.83, 0.64, 0.25), 1.0, 0.22)},
}


# ---------------------------------------------------------------- UE math
def qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])


def qrot(q, v):
    x, y, z, w = q; u = np.array([x, y, z]); v = np.asarray(v, float)
    t = 2 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def rotator(p, y, r):
    d = math.pi / 360; SP, CP = math.sin(p * d), math.cos(p * d); SY, CY = math.sin(y * d), math.cos(y * d); SR, CR = math.sin(r * d), math.cos(r * d)
    return np.array([CR * SP * SY - SR * CP * CY, -CR * SP * CY - SR * CP * SY, CR * CP * SY - SR * SP * CY, CR * CP * CY + SR * SP * SY])


def rig_globals(bones, xf):
    G = []
    for i, (nm, par) in enumerate(bones):
        q = np.array(xf[i][0:4], float); t = np.array(xf[i][4:7], float)
        if par < 0: G.append((q, t))
        else:
            pq, pt = G[par]; G.append((qmul(pq, q), pt + qrot(pq, t)))
    return {b[0]: G[i] for i, b in enumerate(bones)}


# ---------------------------------------------------------------- data
MESH_KEYS = ("P", "N", "F", "UV")


class Parts:
    def __init__(self, data_dir):
        self.D = data_dir; self.P = os.path.join(data_dir, "parts")
        self.index = {r["id"]: r for r in json.load(open(os.path.join(self.P, "parts.json")))}
        self.sockets = {s["socket"]: s for s in json.load(open(os.path.join(data_dir, "hilt_sockets.json")))}

    def mesh(self, pid):
        b = os.path.join(self.P, pid.replace("/", os.sep))
        if os.path.exists(b + ".mesh"):                                      # plain file: 4 .npy arrays back to back (P, N, F, UV), not a zip
            with open(b + ".mesh", "rb") as f: return {k: np.load(f, allow_pickle=False) for k in MESH_KEYS}
        z = np.load(b + ".npz"); return {k: z[k] for k in z.files}

    def rig(self, style):
        f = os.path.join(self.P, "rigs", style + ".json")
        if not os.path.exists(f): f = os.path.join(self.P, "rigs", "Kenobi.json")
        r = json.load(open(f)); return rig_globals(r["bones"], r["xf"])

    def tex(self, pid, kind):
        r = self.index[pid]; fn = r["textures"].get(kind)
        return Image.open(os.path.join(self.P, r["style"], fn)) if fn else None


def socket_global(parts, rig, name):
    s = parts.sockets[name]; bq, bt = rig[s["bone"]]
    lq = rotator(*(s["rot"] or (0, 0, 0))); lt = np.array(s["loc_cm"] or (0, 0, 0), float)
    return qmul(bq, lq), bt + qrot(bq, lt)


# ---------------------------------------------------------------- stack
NONE = ("", "none", None)


def game(parts, pid): return parts.index[pid].get("game", "survivor") if pid not in NONE else None


def slots_of(recipe):
    """the slots that carry a part (the pommel and grip2 may be missing / "none": Fallen Order hilts end with the sleeve)"""
    return [s for s in ORDER if not (s in ("pommel", "grip2") and recipe.get(s) in NONE)]


def rig_style(parts, recipe):
    p = recipe.get("pommel"); return parts.index[p]["style"] if p not in NONE else "Kenobi"


SURVIVOR_GRIP_BOTTOM = -6.5                                                     # rig cm; Survivor pommel tops sit ~3.5 cm above it


FO_SLEEVE_BOTTOM = 0.236                                                        # rig cm: a Fallen Order sleeve hangs 6.764 under the sleeve socket


def last_grip(recipe): return "grip2" if recipe.get("grip2") not in NONE else "grip"


def grip_bottom(parts, pid, z, r):
    """rig cm where the next grip butts on (z: the grip's vertex heights in rig cm, r: their distance from the blade axis, any unit): the end of
    the grip's full-width body; narrow stubs and pointed ends (they go inside a pommel collar) and anything below the nominal end are ignored"""
    zw = float(z[r >= 0.6 * r.max()].min())
    return max(zw, SURVIVOR_GRIP_BOTTOM if game(parts, pid) == "survivor" else FO_SLEEVE_BOTTOM)


def grip2_shift(parts, rig, recipe, z, r):
    """rig cm to move grip 2 down from the sleeve socket so its top sits flush on grip 1's end (z, r: grip 1's vertices, see grip_bottom)"""
    top = float(socket_global(parts, rig, "sleeve")[1][2])
    return grip_bottom(parts, recipe["grip"], z, r) - top


def pommel_shift(parts, recipe, grip_bottom, pommel_top, base=0.0):
    """rig cm to move the pommel along the blade axis.  Survivor grip + Survivor pommel: 0 (their own rig; base = how far grip 2 moved).
    When a Fallen Order part is involved the pommel is butted onto the grip: a Fallen Order sleeve ends at rig z 0.24 (Survivor grips at -6.5,
    inside the pommel collar).  The grip is the lowest one (grip2 when there is one)."""
    g, p = game(parts, recipe[last_grip(recipe)]), game(parts, recipe.get("pommel"))
    if p is None: return 0.0
    if g == "survivor" and p == "survivor": return base
    if p == "survivor": return grip_bottom - SURVIVOR_GRIP_BOTTOM               # as if the grip ended where Survivor grips end (inside the collar)
    return grip_bottom + (3.5 if g == "survivor" else 0.0) - pommel_top          # FO EndCap: 3.5 cm over a Survivor grip end, flush on a FO sleeve


GRIP_ORIENT = ("grip", "grip2")                                                  # slots that can be flipped / rotated (Dakota 2026-12-09)


def orient(recipe, slot):
    """(flip, degrees) for a grip slot from the recipe keys <slot>_flip / <slot>_rot; old recipes -> (False, 0)"""
    if slot not in GRIP_ORIENT: return False, 0.0
    return bool(recipe.get(slot + "_flip")), float(recipe.get(slot + "_rot") or 0) % 360


def apply_orient(flip, deg, *arrs, pos=0):
    """turn a part about the hilt axis (x = y = 0, z along the hilt): flip = end over end (180 deg about x through the part's own z middle, so
    it keeps its z extent and stays flush with its neighbours), deg = spin about z.  arrs: positions first (index pos), then direction arrays.
    A rotation, not a mirror: face winding stays as it is."""
    out = [a.copy() for a in arrs]
    if flip:
        P = out[pos]; c = (P[:, 2].min() + P[:, 2].max()) / 2
        for i, a in enumerate(out):
            a[:, 1] = -a[:, 1]; a[:, 2] = (2 * c - a[:, 2]) if i == pos else -a[:, 2]
    if deg:
        t = np.radians(deg); cs, sn = np.cos(t), np.sin(t)
        for a in out:
            x, y = a[:, 0].copy(), a[:, 1].copy(); a[:, 0] = cs * x - sn * y; a[:, 1] = sn * x + cs * y
    return out


def stack(parts, recipe):
    """recipe: {emitter, switch, grip, pommel: part ids (pommel may be "none")} -> list of pieces in pac space + info"""
    order = slots_of(recipe)
    for s in order: assert recipe[s] in parts.index, "unknown part %s: %s" % (s, recipe[s])
    rig = parts.rig(rig_style(parts, recipe))
    pieces = []
    for slot in order:
        pid = recipe[slot]; m = parts.mesh(pid); P, N = m["P"].astype(float), m["N"].astype(float)
        sk = SLOT_SOCKET[slot]
        if sk:
            q, t = socket_global(parts, rig, sk); P = qrot(q, P) + t; N = qrot(q, N)
        fl, dg = orient(recipe, slot)
        if fl or dg: P, N = apply_orient(fl, dg, P, N)
        pieces.append(dict(slot=slot, id=pid, P=P, N=N, F=m["F"].astype(np.int64), UV=m["UV"].astype(float)))
    d2 = 0.0
    if "grip2" in order:
        g1 = [p for p in pieces if p["slot"] == "grip"][0]; g2 = [p for p in pieces if p["slot"] == "grip2"][0]
        d2 = grip2_shift(parts, rig, recipe, g1["P"][:, 2], np.hypot(g1["P"][:, 0], g1["P"][:, 1])); g2["P"] = g2["P"] + [0, 0, d2]
    if "pommel" in order:
        gp = [p for p in pieces if p["slot"] == last_grip(recipe)][0]; pp = [p for p in pieces if p["slot"] == "pommel"][0]
        dz = pommel_shift(parts, recipe, float(gp["P"][:, 2].min()), float(pp["P"][:, 2].max()), base=d2)
        if dz: pp["P"] = pp["P"] + [0, 0, dz]
    g = [p for p in pieces if p["slot"] == "grip"][0]["P"]; gc = (g[:, 2].min() + g[:, 2].max()) / 2
    off = GRIP_Z + gc * 0.01
    for p in pieces:
        P, N = p["P"], p["N"]
        p["P"] = np.c_[P[:, 0], -P[:, 1], -P[:, 2]] * 0.01 + [0, 0, off]
        p["N"] = np.c_[N[:, 0], -N[:, 1], -N[:, 2]]
        p["F"] = p["F"][:, [0, 2, 1]]                                   # mirror (y) flips the winding back to outward faces
        p["pac_z"] = (float(p["P"][:, 2].min()), float(p["P"][:, 2].max()))
    em = [p for p in pieces if p["slot"] == "emitter"][0]["P"]
    # blade base: the top of the emitter's middle (prongs / shrouds on the rim reach further, the blade comes out of the middle)
    r = np.hypot(em[:, 0], em[:, 1]); inner = em[r < max(0.016, 0.5 * r.max())]
    top = (inner if len(inner) else em)[:, 2].min()
    ep = [p for p in pieces if p["slot"] == "emitter"][0]
    info = dict(offset=off, emitter_top=float(top), blade_fit=blade_fit(ep["P"], ep["F"], float(top)), pac_z=(float(min(p["pac_z"][0] for p in pieces)), float(max(p["pac_z"][1] for p in pieces))),
                grip_z=[p for p in pieces if p["slot"] == "grip"][0]["pac_z"], radius=float(max(np.hypot(p["P"][:, 0], p["P"][:, 1]).max() for p in pieces)),
                emitter_radius=float(r.max()))
    return pieces, info


# ---------------------------------------------------------------- blade depth
BLADE_RADIUS = 0.0135                     # = blade.RADIUS (pac m)


MIN_INNER = 0.006                         # narrowest buried blade (pac m); where the emitter is slimmer than this + the wall gap, the blade stops


def blade_fit(P, F, top):
    """the blade's buried part inside the emitter (pac, blade -z, deeper = larger z) -> (base z, [(z, radius)] from the base up to the old start).
    The old blade started at the top of the emitter's middle + 4 mm (top + 0.004).  Now it goes down inside the emitter to the switch joint,
    as wide as the emitter allows at each height: radius = min(blade radius, outer wall inner reach - 1.5 mm), where the outer wall at a height
    is the triangle spanning it that lies farthest from the axis (rims, walls, prongs).  Heights with no wall yet at the top (prongs above a
    recessed start) keep the full radius; where the emitter gets slimmer than MIN_INNER + 1.5 mm the blade stops (no poking through)."""
    z0 = top + 0.004; zb = float(P[:, 2].max()) - 0.006            # stop 6 mm above the switch joint (no glint through the seam)
    if zb <= z0: return z0, [(z0, BLADE_RADIUS)]
    T = P[F]; tz0, tz1 = T[..., 2].min(1), T[..., 2].max(1); rmin = np.hypot(T[..., 0], T[..., 1]).min(1)
    rings = []; seen = False
    for z in np.arange(z0, zb + 1e-9, 0.001):
        c = (tz0 <= z) & (tz1 >= z)
        if not c.any():
            if seen: break
            rings.append((float(z), BLADE_RADIUS)); continue
        r = min(BLADE_RADIUS, float(rmin[c].max()) - 0.0015)
        if r < MIN_INNER: break
        seen = True; rings.append((float(z), r))
    if len(rings) < 2: return z0, [(z0, BLADE_RADIUS)]
    z = np.array([a for a, _ in rings]); r = np.array([b for _, b in rings])
    r = np.array([r[max(0, k - 2):k + 3].min() for k in range(len(r))])          # no thin spots slipping between samples
    rings = list(zip(z[::-1].tolist(), r[::-1].tolist()))                             # base first
    return rings[0][0], rings


def blade_base(P, F, top): return blade_fit(P, F, top)[0]


# ---------------------------------------------------------------- textures
ATLAS = 2048; Q = ATLAS // 2; PAD = 12


def _tile(img, nx, ny):
    a = np.asarray(img); return np.tile(a, (ny, nx) + (1,) * (a.ndim - 2))


def finish_maps(parts, pid, finish, size=1024):
    """per part: (colour RGB uint8, mg RGBA uint8 [R 255, G rough, B metal, A 255], normal RG) at 1024"""
    F = FINISHES[finish] if isinstance(finish, str) else finish
    C = parts.tex(pid, "colour"); C = (C.convert("RGB").resize((size, size), Image.LANCZOS) if C else Image.new("RGB", (size, size), (128, 128, 128)))
    C = np.asarray(C, float) / 255
    Mk = parts.tex(pid, "mask"); Mk = np.asarray(Mk.convert("RGB").resize((size, size), Image.BILINEAR), float) / 255 if Mk else np.zeros_like(C)
    lum = C.mean(2, keepdims=True)
    w = Mk / np.maximum(Mk.sum(2, keepdims=True), 1e-3); none = Mk.sum(2) < 0.2; w[none] = (0, 0, 1)
    col = sum(w[..., i:i + 1] * np.array(F[z][0]) for i, z in enumerate("RGB"))
    met = sum(w[..., i] * F[z][1] for i, z in enumerate("RGB")); rough = sum(w[..., i] * F[z][2] for i, z in enumerate("RGB"))
    col = col * (0.55 + 0.45 * np.clip(lum / max(float(lum.mean()), 1e-3) * 0.5, 0, 1.4))          # keep the painted detail / AO
    rgb = (np.clip(col, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)
    full = np.full(met.shape, 255, np.uint8)
    mg = np.dstack([full, (np.clip(rough, 0, 1) * 255).astype(np.uint8), (np.clip(met, 0, 1) * 255).astype(np.uint8), full])
    Nm = parts.tex(pid, "normal")
    nrm = np.asarray(Nm.convert("RGB").resize((size, size), Image.BILINEAR))[..., :2] if Nm else np.full((size, size, 2), 128, np.uint8)
    return rgb, mg, nrm


def atlas(parts, pieces, finish):
    """one 2048 texture set for the merged hilt: piece k -> quadrant k (tiled when its UVs leave 0..1); remaps piece UVs"""
    col = np.zeros((ATLAS, ATLAS, 3), np.uint8); mg = np.zeros((ATLAS, ATLAS, 4), np.uint8); nrm = np.full((ATLAS, ATLAS, 2), 128, np.uint8)
    nc = 2 if len(pieces) <= 4 else 3; CW, CH = ATLAS // nc, Q                   # 5-6 pieces (second grip): 3 x 2 cells
    assert len(pieces) <= nc * 2
    for k, p in enumerate(pieces):
        cx, cy = k % nc, k // nc
        U = p["UV"]; u0, v0 = np.floor(U.min(0) + 1e-4); u1, v1 = np.ceil(U.max(0) - 1e-4)
        nx, ny = int(max(u1 - u0, 1)), int(max(v1 - v0, 1))
        maps = finish_maps(parts, p["id"], finish)
        iw, ih = CW - 2 * PAD, CH - 2 * PAD
        for dst, m in zip((col, mg, nrm), maps):
            t = _tile(m, nx, ny)
            t = np.asarray(Image.fromarray(t).resize((iw, ih), Image.LANCZOS))
            t = np.pad(t, ((PAD, PAD), (PAD, PAD)) + ((0, 0),) * (t.ndim - 2), mode="wrap")
            dst[cy * CH:(cy + 1) * CH, cx * CW:(cx + 1) * CW] = t.reshape(CH, CW, -1)
        fu = (U[:, 0] - u0) / nx; fv = (U[:, 1] - v0) / ny
        p["UVA"] = np.c_[(cx * CW + PAD + fu * iw) / ATLAS, (cy * CH + PAD + fv * ih) / ATLAS]
        p["tiles"] = (nx, ny)
    return col, mg, nrm


def merge(pieces):
    P, N, U, F, o = [], [], [], [], 0
    for p in pieces:
        P.append(p["P"]); N.append(p["N"]); U.append(p["UVA"]); F.append(p["F"] + o); o += len(p["P"])
    return dict(P=np.concatenate(P), N=np.concatenate(N), U=np.concatenate(U), F=np.concatenate(F))
