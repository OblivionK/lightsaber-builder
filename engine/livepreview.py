r"""Live preview for the app (no build engine): a vectorised numpy triangle rasteriser with a per-pixel z-buffer and deferred shading.
v3 (replaces the v2 point-cloud splats, which were grainy: random point gaps let the background / back faces show through, and each
point took one unfiltered texel). Now: real triangles, smooth interpolated normals + the parts' normal maps, mip-mapped bilinear
(trilinear) texture sampling, finish applied per pixel from the filtered material-mask weights, 2x supersampled sharp render.
Placement is the same as the build (hilt.stack sockets, grip centre pac z -0.06, blade base on the emitter's middle top)."""
import math
from collections import OrderedDict
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter
import hilt, blade

BG = (24, 25, 30)
L1 = np.array([-0.45, 0.55, 0.70]); L1 /= np.linalg.norm(L1)
L2 = np.array([0.75, -0.25, 0.45]); L2 /= np.linalg.norm(L2)
HV = L1 + np.array([0, 0, 1.0]); HV /= np.linalg.norm(HV)
TEX = 1024                      # texture base size (mip levels below it)
NRM_STRENGTH = 0.8
TEX_CACHE = 24                  # parts whose texture pyramids stay in memory


def _pyramid(a):
    lv = [a]
    while lv[-1].shape[0] > 8: lv.append(cv2.resize(lv[-1], (lv[-1].shape[1] // 2, lv[-1].shape[0] // 2), interpolation=cv2.INTER_AREA))
    return lv


def _p2(n):
    return 1 << int(np.ceil(np.log2(max(int(n), 1))))


def _remap(img, mx, my):
    """bilinear sample img at float pixel coords (any count; cv2 maps limited to 32k rows, so fold into 1024-wide rows), wrap"""
    n = len(mx); m = -(-n // 1024) * 1024
    fx = np.zeros(m, np.float32); fy = np.zeros(m, np.float32); fx[:n] = mx; fy[:n] = my
    r = cv2.remap(img, fx.reshape(-1, 1024), fy.reshape(-1, 1024), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return r.reshape(m, -1)[:n]


def raster(X, Y, Z, F, w, h):
    """X, Y screen px (pixel centres at i+.5), Z larger = nearer. -> tri id buffer (h*w, -1 = empty), barycentrics b1, b2 (h*w)"""
    xs, ys, zs = X[F], Y[F], Z[F]
    x0 = np.maximum(np.ceil(xs.min(1) - 0.5), 0).astype(np.int64); x1 = np.minimum(np.floor(xs.max(1) - 0.5), w - 1).astype(np.int64)
    y0 = np.maximum(np.ceil(ys.min(1) - 0.5), 0).astype(np.int64); y1 = np.minimum(np.floor(ys.max(1) - 0.5), h - 1).astype(np.int64)
    den = (ys[:, 1] - ys[:, 2]) * (xs[:, 0] - xs[:, 2]) + (xs[:, 2] - xs[:, 1]) * (ys[:, 0] - ys[:, 2])
    ok = (x1 >= x0) & (y1 >= y0) & (np.abs(den) > 1e-9)
    tid = np.nonzero(ok)[0]
    if not len(tid): return np.full(w * h, -1, np.int64), None, None
    bw = x1[tid] - x0[tid] + 1; bh = y1[tid] - y0[tid] + 1
    kx = np.array([_p2(v) for v in range(1, int(bw.max()) + 1)])[bw - 1]; ky = np.array([_p2(v) for v in range(1, int(bh.max()) + 1)])[bh - 1]
    key = kx * 100000 + ky
    PIX, ZZ, TT, B1, B2 = [], [], [], [], []
    for k in np.unique(key):
        t = tid[key == k]; sx, sy = int(k // 100000), int(k % 100000)
        gx = (np.arange(sx * sy) % sx)[None, :] + x0[t][:, None]; gy = (np.arange(sx * sy) // sx)[None, :] + y0[t][:, None]
        m = (gx <= x1[t][:, None]) & (gy <= y1[t][:, None])
        px = gx + 0.5; py = gy + 0.5
        X0, X1, X2 = xs[t, 0][:, None], xs[t, 1][:, None], xs[t, 2][:, None]; Y0, Y1, Y2 = ys[t, 0][:, None], ys[t, 1][:, None], ys[t, 2][:, None]
        d = den[t][:, None]
        w0 = ((Y1 - Y2) * (px - X2) + (X2 - X1) * (py - Y2)) / d
        w1 = ((Y2 - Y0) * (px - X2) + (X0 - X2) * (py - Y2)) / d
        w2 = 1 - w0 - w1
        m &= (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7)
        r, c = np.nonzero(m)
        if not len(r): continue
        tt = t[r]; a0, a1, a2 = w0[r, c], w1[r, c], w2[r, c]
        PIX.append(gy[r, c] * w + gx[r, c]); ZZ.append(a0 * zs[tt, 0] + a1 * zs[tt, 1] + a2 * zs[tt, 2]); TT.append(tt); B1.append(a1); B2.append(a2)
    if not PIX: return np.full(w * h, -1, np.int64), None, None
    pix = np.concatenate(PIX); z = np.concatenate(ZZ); tt = np.concatenate(TT); b1 = np.concatenate(B1); b2 = np.concatenate(B2)
    o = np.argsort(z, kind="stable")                                     # far first: the nearest fragment is written last and wins
    tb = np.full(w * h, -1, np.int64); tb[pix[o]] = tt[o]
    bb1 = np.zeros(w * h, np.float32); bb2 = np.zeros(w * h, np.float32); bb1[pix[o]] = b1[o]; bb2[pix[o]] = b2[o]
    return tb, bb1, bb2


class Live:
    def __init__(self, parts):
        self.parts = parts; self.meshes = {}; self.texs = OrderedDict(); self.rigs = {}; self.cache = {}; self._asm = None

    # ---- per part data (rig space), cached
    def sample(self, pid):
        """mesh + smooth tangent frame (cheap; the background warm-up calls this for every part)"""
        m = self.meshes.get(pid)
        if m is not None: return m
        r = self.parts.mesh(pid); P, N, F, UV = r["P"].astype(np.float64), r["N"].astype(np.float64), r["F"].astype(np.int64), r["UV"].astype(np.float64)
        d1 = P[F[:, 1]] - P[F[:, 0]]; d2 = P[F[:, 2]] - P[F[:, 0]]; u1 = UV[F[:, 1]] - UV[F[:, 0]]; u2 = UV[F[:, 2]] - UV[F[:, 0]]
        det = u1[:, 0] * u2[:, 1] - u2[:, 0] * u1[:, 1]; inv = np.where(np.abs(det) > 1e-12, 1 / np.where(det == 0, 1, det), 0)[:, None]
        Tf = (d1 * u2[:, 1:2] - d2 * u1[:, 1:2]) * inv; Bf = (d2 * u1[:, 0:1] - d1 * u2[:, 0:1]) * inv
        T = np.zeros_like(P); B = np.zeros_like(P)
        for i in range(3): np.add.at(T, F[:, i], Tf); np.add.at(B, F[:, i], Bf)
        m = dict(P=P, N=N, F=F, UV=UV, T=T, B=B, uvarea=0.5 * np.abs(det))
        self.meshes[pid] = m; return m

    def textures(self, pid):
        """mip pyramids: A = (mask weight R, G, B, painted-detail factor) uint8, Nm = normal map XY uint8"""
        t = self.texs.get(pid)
        if t is not None: self.texs.move_to_end(pid); return t
        C = self.parts.tex(pid, "colour"); Mk = self.parts.tex(pid, "mask"); Nm = self.parts.tex(pid, "normal")
        C = np.asarray(C.convert("RGB").resize((TEX, TEX), Image.BILINEAR), np.float32) / 255 if C else np.full((TEX, TEX, 3), .5, np.float32)
        Mk = np.asarray(Mk.convert("RGB").resize((TEX, TEX), Image.BILINEAR), np.float32) / 255 if Mk else np.zeros((TEX, TEX, 3), np.float32)
        lum = C.mean(2); fac = 0.55 + 0.45 * np.clip(lum / max(float(lum.mean()), 1e-3) * 0.5, 0, 1.4)       # same detail factor as the build
        w = Mk / np.maximum(Mk.sum(2, keepdims=True), 1e-3); w[Mk.sum(2) < 0.2] = (0, 0, 1)
        A = np.dstack([w, fac / 1.2]).clip(0, 1); A = (A * 255 + .5).astype(np.uint8)
        nm = np.asarray(Nm.convert("RGB").resize((TEX, TEX), Image.BILINEAR))[..., :2].copy() if Nm else np.full((TEX, TEX, 2), 128, np.uint8)
        t = dict(A=_pyramid(A), N=_pyramid(nm)); self.texs[pid] = t
        while len(self.texs) > TEX_CACHE: self.texs.popitem(last=False)
        return t

    # ---- the assembled saber (pac space, metres)
    def placed(self, pid, slot, style, ori=(False, 0.0)):
        k = (pid, slot, style, ori); v = self.cache.get(k)
        if v is not None: return v
        pr = self.parts; rig = self.rigs.get(style) or self.rigs.setdefault(style, pr.rig(style))
        m = self.sample(pid); P, N, T, B = m["P"], m["N"], m["T"], m["B"]
        sk = hilt.SLOT_SOCKET[slot]
        if sk:
            q, t = hilt.socket_global(pr, rig, sk); P = hilt.qrot(q, P) + t; N = hilt.qrot(q, N); T = hilt.qrot(q, T); B = hilt.qrot(q, B)
        fl = lambda a: np.c_[a[:, 0], -a[:, 1], -a[:, 2]]
        P = fl(P) * 0.01; N, T, B = fl(N), fl(T), fl(B)
        if ori[0] or ori[1]: P, N, T, B = hilt.apply_orient(ori[0], -ori[1], P, N, T, B)   # grip flip / spin, same as the build (pac space = rig turned 180 about x, so the spin sign flips)
        r = np.hypot(P[:, 0], P[:, 1]); inner = P[r < max(0.016, 0.5 * r.max())]
        v = dict(P=P, N=N, T=T, B=B, F=m["F"][:, [0, 2, 1]], UV=m["UV"], uvarea=m["uvarea"],
                 z=(float(P[:, 2].min()), float(P[:, 2].max())), top=float((inner if len(inner) else P)[:, 2].min()))
        self.cache[k] = v; return v

    def assemble(self, recipe):
        style = hilt.rig_style(self.parts, recipe); order = hilt.slots_of(recipe)
        key = tuple(recipe.get(s) for s in hilt.ORDER) + tuple(hilt.orient(recipe, s) for s in hilt.GRIP_ORIENT)
        if self._asm and self._asm[0] == key: return self._asm[1]
        pl = [self.placed(recipe[s], s, style, hilt.orient(recipe, s)) for s in order]
        mv = lambda i, d: dict(pl[i], P=pl[i]["P"] - [0, 0, d * 0.01], z=(pl[i]["z"][0] - d * 0.01, pl[i]["z"][1] - d * 0.01))   # rig cm up
        d2 = 0.0
        if "grip2" in order:                                            # pac z = -rig z / 100
            rig = self.rigs.get(style) or self.rigs.setdefault(style, self.parts.rig(style))
            G1 = pl[order.index("grip")]["P"]; d2 = hilt.grip2_shift(self.parts, rig, recipe, -G1[:, 2] * 100, np.hypot(G1[:, 0], G1[:, 1])); gi2 = order.index("grip2"); pl[gi2] = mv(gi2, d2)
        if "pommel" in order:
            gi, pi = order.index(hilt.last_grip(recipe)), order.index("pommel"); gz, pz = pl[gi]["z"], pl[pi]["z"]
            dz = hilt.pommel_shift(self.parts, recipe, -gz[1] * 100, -pz[0] * 100, base=d2)
            if dz:
                p = dict(pl[pi]); p["P"] = p["P"] - [0, 0, dz * 0.01]; p["z"] = (p["z"][0] - dz * 0.01, p["z"][1] - dz * 0.01); pl[pi] = p
        g = pl[order.index("grip")]["z"]; off = hilt.GRIP_Z - (g[0] + g[1]) / 2
        vo = np.cumsum([0] + [len(p["P"]) for p in pl])
        P = np.concatenate([p["P"] for p in pl]); P[:, 2] += off
        cat = lambda k: np.concatenate([p[k] for p in pl])
        F = np.concatenate([p["F"] + vo[i] for i, p in enumerate(pl)])
        part = np.concatenate([np.full(len(p["F"]), i) for i, p in enumerate(pl)])
        z0 = min(p["z"][0] for p in pl) + off; z1 = max(p["z"][1] for p in pl) + off
        res = dict(P=P, N=cat("N"), T=cat("T"), B=cat("B"), UV=cat("UV"), F=F, part=part, uvarea=cat("uvarea"), ids=[recipe[s] for s in order]), \
            dict(pac_z=(z0, z1), top_z=pl[0]["top"] + off + 0.004, fit=hilt.blade_fit(pl[0]["P"] + [0, 0, off], pl[0]["F"], pl[0]["top"] + off))
        res[1]["base_z"] = res[1]["fit"][0]
        self._asm = (key, res); return res

    # ---- draw
    def draw(self, recipe, W, H, yaw=0.0, tilt=0.0, zoom=True, blade_on=True, quality=1, hover=None):
        """quality 0 = fast (half res, while dragging), 1 = normal, 2 = sharp (1.5x supersampled, area-filtered down)"""
        rc = dict(recipe)
        if hover: rc[hover[0]] = hover[1]
        g, info = self.assemble(rc)
        ss = {0: 0.5, 1: 1.0, 2: 1.5}[quality]; w, h = max(int(W * ss), 8), max(int(H * ss), 8)
        cy, sy = math.cos(yaw), math.sin(yaw); Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1.0]])
        V0 = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])                         # screen x = pac x, screen up = blade (-z), toward viewer = +y
        ct, st = math.cos(tilt), math.sin(tilt); Rx = np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]])
        M = Rx @ V0 @ Rz
        z0, z1 = info["pac_z"]; bz = info["base_z"]; bl = float(rc.get("blade_length", blade.LENGTH)) + bz - info["top_z"]   # same blade as the build
        if zoom: zc, span = (z0 + z1) / 2 - 0.02, (z1 - z0) + 0.06
        else: zc, span = ((z1 + (bz - bl if blade_on else z0)) / 2), (z1 - (bz - bl if blade_on else z0)) + 0.04
        scale = h * 0.94 / span; c = M @ np.array([0, 0, zc])
        img = np.empty((h, w, 3), np.float32); img[:] = np.array(BG, np.float32) / 255
        rgb = [float(v) for v in rc.get("blade_rgb", (0.25, 0.55, 1.0))]
        bm = ba = None
        if blade_on:                                                    # blade: projected capsule, white core + colour rim + soft two-level glow (cv2)
            sp = lambda z: (lambda v: ((v[0] - c[0]) * scale + w / 2, h / 2 - (v[1] - c[1]) * scale))(M @ np.array([0, 0, z]))
            tz = info["top_z"]; pa, pb = sp(tz), sp(bz - bl)
            rr = blade.RADIUS * scale; colf = tuple(float(v) for v in rgb)
            q = 4; gw, gh = max(w // q, 4), max(h // q, 4); gl = np.zeros((gh, gw, 3), np.float32)
            P1 = (int(pa[0] / q * 16), int(pa[1] / q * 16)); P2 = (int(pb[0] / q * 16), int(pb[1] / q * 16))
            cv2.line(gl, P1, P2, colf, max(int(rr * 4.4 / q), 1), cv2.LINE_AA, 4)          # glow from the part above the emitter top only
            glow = cv2.GaussianBlur(gl, (0, 0), max(rr * 2.5 / q, 0.8)) + 0.45 * cv2.GaussianBlur(gl, (0, 0), max(rr * 7 / q, 1.5))
            glow = cv2.resize(glow, (w, h), interpolation=cv2.INTER_LINEAR)
            bm = np.zeros((h, w, 3), np.float32); core = tuple(0.75 + 0.25 * v for v in rgb)
            segs = [(z, info["fit"][1][k + 1][0], r) for k, (z, r) in enumerate(info["fit"][1][:-1])] + [(info["fit"][1][-1][0], bz - bl, blade.RADIUS)]
            for za, zb, r in segs:                                      # the buried part as wide as the build mesh (hilt.blade_fit)
                A1 = tuple(int(v * 16) for v in sp(za)); B1 = tuple(int(v * 16) for v in sp(zb)); rp = r * scale
                cv2.line(bm, A1, B1, colf, max(int(rp * 2), 2), cv2.LINE_AA, 4)
            for za, zb, r in segs:
                A1 = tuple(int(v * 16) for v in sp(za)); B1 = tuple(int(v * 16) for v in sp(zb)); rp = r * scale
                cv2.line(bm, A1, B1, core, max(int(rp * 1.1), 1), cv2.LINE_AA, 4)
            ba = np.clip(bm.max(2, keepdims=True) * 3, 0, 1)
            img = 1 - (1 - img) * (1 - np.clip(glow * 1.3, 0, 1)); img = img * (1 - ba) + bm * ba
            bax = (M @ np.array([0, 0, bz]), M @ np.array([0, 0, bz - bl]))                      # blade axis in view space (depth test below)
        # hilt triangles
        S = g["P"] @ M.T
        X = ((S[:, 0] - c[0]) * scale + w / 2); Y = (h / 2 - (S[:, 1] - c[1]) * scale); Z = S[:, 2]
        F = g["F"]
        tb, b1, b2 = raster(X, Y, Z, F, w, h)
        cov = np.nonzero(tb >= 0)[0]
        if len(cov):
            t = tb[cov]; f = F[t]; c1 = b1[cov][:, None]; c2 = b2[cov][:, None]; c0 = 1 - c1 - c2
            it = lambda A: c0 * A[f[:, 0]] + c1 * A[f[:, 1]] + c2 * A[f[:, 2]]
            M32 = M.astype(np.float32)
            Nv = it(g["N"]) @ M32.T; Nv /= np.linalg.norm(Nv, axis=1, keepdims=True) + 1e-9
            Tv = it(g["T"]) @ M32.T; Bv = it(g["B"]) @ M32.T; uv = it(g["UV"])
            Tv -= Nv * (Tv * Nv).sum(1, keepdims=True); Tv /= np.linalg.norm(Tv, axis=1, keepdims=True) + 1e-12
            Bv -= Nv * (Bv * Nv).sum(1, keepdims=True); Bv /= np.linalg.norm(Bv, axis=1, keepdims=True) + 1e-12
            # texture level per triangle: texels per screen pixel
            xs, ys = X[F[t]], Y[F[t]]
            sa = 0.5 * np.abs((xs[:, 1] - xs[:, 0]) * (ys[:, 2] - ys[:, 0]) - (xs[:, 2] - xs[:, 0]) * (ys[:, 1] - ys[:, 0]))
            lod = 0.5 * np.log2(np.maximum(g["uvarea"][t] * TEX * TEX, 1e-9) / np.maximum(sa, 1e-6))
            pidx = g["part"][t]
            A = np.zeros((len(cov), 4), np.float32); NM = np.zeros((len(cov), 2), np.float32)
            for pi, pid in enumerate(g["ids"]):
                sel = np.nonzero(pidx == pi)[0]
                if not len(sel): continue
                tx = self.textures(pid); nl = len(tx["A"])
                l = np.clip(lod[sel], 0, nl - 1); lf = np.floor(l).astype(int); fr = (l - lf).astype(np.float32)[:, None]
                u = np.mod(uv[sel, 0], 1.0); v = np.mod(uv[sel, 1], 1.0)
                for L in np.unique(lf):
                    s2 = np.nonzero(lf == L)[0]
                    for LL, wt in ((L, 1 - fr[s2]), (min(L + 1, nl - 1), fr[s2])):
                        n = tx["A"][LL].shape[0]
                        mx = u[s2] * n - 0.5; my = v[s2] * n - 0.5
                        a = _remap(tx["A"][LL], mx, my).astype(np.float32) / 255
                        nn = _remap(tx["N"][LL], mx, my).astype(np.float32) / 255
                        A[sel[s2]] += a * wt; NM[sel[s2]] += nn * wt
            # normal map (tangent space XY, Z rebuilt)
            nx = (NM[:, 0:1] * 2 - 1) * NRM_STRENGTH; ny = (NM[:, 1:2] * 2 - 1) * NRM_STRENGTH; nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
            n = Tv * nx + Bv * ny + Nv * nz; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
            n[n[:, 2] < 0] *= -1                                         # two-sided
            fin = rc.get("finish", "classic"); Fd = hilt.FINISHES[fin] if isinstance(fin, str) else fin
            wz = A[:, :3]; wz = wz / np.maximum(wz.sum(1, keepdims=True), 1e-3)
            col = sum(wz[:, i:i + 1] * np.array(Fd[z][0], np.float32) for i, z in enumerate("RGB")) * (A[:, 3:4] * 1.2)
            rough = sum(wz[:, i] * Fd[z][2] for i, z in enumerate("RGB")); met = sum(wz[:, i] * Fd[z][1] for i, z in enumerate("RGB"))
            alb = np.clip(col, 0, 1) ** (1 / 2.2)
            sh = (0.20 + 0.62 * np.clip(n @ L1, 0, 1) + 0.25 * np.clip(n @ L2, 0, 1))[:, None]
            gloss = 8 + 56 * (1 - rough)
            spec = ((1 - rough) * (0.35 + 0.4 * met) * 0.8 * np.clip(n @ HV, 0, 1) ** gloss)[:, None]
            tint = alb * met[:, None] + (1 - met[:, None])                # metals tint their highlight
            # studio reflection (two soft boxes + a sky gradient) so metal cylinders get their bands; rougher = wider, dimmer
            Rx = 2 * n[:, 2] * n[:, 0]; Ry = 2 * n[:, 2] * n[:, 1]; wd = 0.2 + 0.45 * rough
            env = (0.10 + 0.95 * np.exp(-((Rx - 0.45) / wd) ** 2) + 0.45 * np.exp(-((Rx + 0.75) / (wd * 0.8)) ** 2) + 0.25 * np.clip(Ry, 0, 1)) * (1 - 0.45 * rough)
            mm = (met * 0.75)[:, None]
            out = np.clip(alb * (sh * (1 - mm) + env[:, None] * mm * 1.05) + spec * tint, 0, 1)
            if bm is not None:                                          # hilt behind the blade (back walls of open emitters): the blade stays in front
                zf = (c0[:, 0] * Z[f[:, 0]] + c1[:, 0] * Z[f[:, 1]] + c2[:, 0] * Z[f[:, 2]])
                p0, p1 = bax
                ys0 = h / 2 - (p0[1] - c[1]) * scale; ys1 = h / 2 - (p1[1] - c[1]) * scale
                tt = np.clip(((cov // w + 0.5) - ys0) / (ys1 - ys0 if abs(ys1 - ys0) > 1e-6 else 1e-6), 0, 1)
                zax = p0[2] + (p1[2] - p0[2]) * tt
                behind = zf < zax - blade.RADIUS * 0.5
                ab = ba.reshape(-1, 1)[cov] * behind[:, None]
                out = out * (1 - ab) + bm.reshape(-1, 3)[cov] * ab
            flat = img.reshape(-1, 3); flat[cov] = out
        im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
        if ss > 1: im = Image.fromarray(cv2.resize(np.asarray(im), (W, H), interpolation=cv2.INTER_AREA))
        elif ss < 1: im = im.resize((W, H), Image.BILINEAR)
        sy_ = lambda z: (h / 2 - ((M @ np.array([0, 0, z]))[1] - c[1]) * scale) * H / h          # pac z on the blade axis -> image y
        return im, dict(info, hilt_cm=(info["pac_z"][1] - info["pac_z"][0]) * 100, screen_y=sy_)
