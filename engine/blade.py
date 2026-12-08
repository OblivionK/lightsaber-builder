r"""Our own lathe blade (pac space, blade -z): base on the emitter top, glow from the emissive material (v1 method:
SkinnedMeshEmissive_Ver2, white emissive mask, _emissiveColor = blade colour)."""
import numpy as np

RADIUS = 0.0135           # v1 Obi-Wan blade max radius 0.0137
LENGTH = 0.93             # v1 Obi-Wan blade length


def lathe(profile, n):
    """profile [(d, r)] base->tip (d = distance from the base) -> P (base at 0, tip toward -z), N, F, UV (u around, v along)"""
    P, UV = [], []; L = len(profile)
    a = np.linspace(0, 2 * np.pi, n + 1)
    for k, (d, r) in enumerate(profile):
        r = max(r, 1e-4)
        P.append(np.c_[r * np.cos(a), r * np.sin(a), np.full(n + 1, -d)]); P[-1][-1] = P[-1][0]
        UV.append(np.c_[np.linspace(0, 1, n + 1), np.full(n + 1, 0.02 + 0.96 * k / (L - 1))])
    P = np.concatenate(P); UV = np.concatenate(UV); F = []
    for k in range(L - 1):
        for i in range(n):
            a0, b0 = k * (n + 1) + i, k * (n + 1) + i + 1; c0, d0 = a0 + n + 1, b0 + n + 1
            F += [(a0, b0, d0), (a0, d0, c0)]
    F = np.array(F)
    N = np.zeros_like(P); fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    for j in range(3): np.add.at(N, F[:, j], fn)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    out = np.sum(N[:, :2] * P[:, :2], 1).mean()
    if out < 0: F = F[:, ::-1].copy(); N = -N                     # faces outward
    return P, N, F, UV


def blade(base_z, length=LENGTH, radius=RADIUS, n=24, inner=None):
    """inner: [(z, r)] base first = the part buried in the emitter (hilt.blade_fit), its radius per height; the rest is the v1 blade"""
    L = length
    if inner and len(inner) > 1:
        dz = [base_z - z for z, _ in inner]; d0 = dz[-1]
        prof = [(0.0, inner[0][1] * 0.85)] + [(d, r) for d, (_, r) in zip(dz[1:], inner[1:])]
        prof += [(d0 + 0.004, radius), (d0 + 0.03, radius)] + [(d, radius) for d in np.linspace(d0 + 0.08, L - 0.06, 10)]
    else:
        prof = [(0.0, radius * 0.85), (0.004, radius), (0.03, radius)] + [(d, radius) for d in np.linspace(0.08, L - 0.06, 10)]
    prof += [(L - 0.025, radius * 0.92), (L - 0.010, radius * 0.6), (L - 0.003, radius * 0.3), (L, 0.0)]
    P, N, F, UV = lathe(prof, n); P[:, 2] += base_z
    return dict(P=P, N=N, F=F, U=UV)


def textures(rgb, S=256):
    """blade texture set: pale core tinted with the blade colour, white emissive mask"""
    c = np.array(rgb, float); core = 0.55 + 0.45 * c
    ma = np.dstack([np.full((S, S), int(v * 255 + .5), np.uint8) for v in core] + [np.full((S, S), 255, np.uint8)])
    full = np.full((S, S), 255, np.uint8)
    mg = np.dstack([full, np.full((S, S), 80, np.uint8), np.zeros((S, S), np.uint8), full])
    n = np.dstack([np.full((S, S), 128, np.uint8)] * 2)
    emi = np.dstack([full] * 3)
    return dict(ma=ma, mg=mg, n=n, emi=emi)


def hex_rgb(rgb): return "#%02X%02X%02XFF" % tuple(int(np.clip(v, 0, 1) * 255 + .5) for v in rgb)
