r"""Small software renderer (numpy, no Blender / GPU): orthographic z-buffer raster with textures, two lights and a blade glow.
Used for the item icon and the build check images."""
import numpy as np
from PIL import Image, ImageFilter

L1 = np.array([-0.45, 0.65, 0.62]); L1 /= np.linalg.norm(L1)
L2 = np.array([0.7, -0.2, 0.5]); L2 /= np.linalg.norm(L2)


def view(axis_up, side_right):
    """rows ex, ey, ez: screen right, screen up, toward the viewer"""
    ey = np.asarray(axis_up, float); ey /= np.linalg.norm(ey); ex = np.asarray(side_right, float); ex -= ey * (ex @ ey); ex /= np.linalg.norm(ex)
    return np.array([ex, ey, np.cross(ex, ey)])


def diag_view(axis, side):
    """tip direction `axis` to the top right at 45 degrees, `side` to the bottom right"""
    a = np.asarray(axis, float); s = np.asarray(side, float); ex = (a + s) / np.sqrt(2); ey = (a - s) / np.sqrt(2)
    return np.array([ex, ey, np.cross(ex, ey)])


def render(meshes, V, W, H, center=None, scale=None, margin=0.06, glow=True):
    """meshes: [dict(P, N, F, U, tex=(h,w,3) uint8 or None, color=(r,g,b), emissive=rgb or None)]
    -> RGBA uint8 (W, H) with transparent background; scale = px per metre (auto-fit when None)"""
    allp = np.concatenate([m["P"] for m in meshes]) @ V.T
    lo, hi = allp.min(0), allp.max(0)
    if scale is None: scale = min(W * (1 - 2 * margin) / max(hi[0] - lo[0], 1e-6), H * (1 - 2 * margin) / max(hi[1] - lo[1], 1e-6))
    c = (lo + hi) / 2 if center is None else np.asarray(center, float) @ V.T
    zb = np.full((H, W), -np.inf); col = np.zeros((H, W, 3)); emi = np.zeros((H, W, 3))
    for m in meshes:
        S = m["P"] @ V.T; X = (S[:, 0] - c[0]) * scale + W / 2; Y = H / 2 - (S[:, 1] - c[1]) * scale; Z = S[:, 2]
        Nv = m["N"] @ V.T; F = m["F"]; U = m.get("U"); tex = m.get("tex")
        if tex is not None: th, tw = tex.shape[:2]; texf = tex[..., :3].astype(float) / 255
        base = np.array(m.get("color", (0.6, 0.6, 0.6)), float); em = m.get("emissive")
        for a, b, d in F:
            xs = (X[a], X[b], X[d]); ys = (Y[a], Y[b], Y[d])
            x0, x1 = int(max(np.floor(min(xs)), 0)), int(min(np.ceil(max(xs)), W - 1)); y0, y1 = int(max(np.floor(min(ys)), 0)), int(min(np.ceil(max(ys)), H - 1))
            if x1 < x0 or y1 < y0: continue
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-12: continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
            w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
            w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den; w2 = 1 - w0 - w1
            ins = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not ins.any(): continue
            z = w0 * Z[a] + w1 * Z[b] + w2 * Z[d]
            sub = zb[y0:y1 + 1, x0:x1 + 1]; upd = ins & (z > sub)
            if not upd.any(): continue
            sub[upd] = z[upd]
            n = w0[upd, None] * Nv[a] + w1[upd, None] * Nv[b] + w2[upd, None] * Nv[d]; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
            if n[:, 2].mean() < 0: n = -n                              # two-sided
            if em is not None:
                face = np.clip(n[:, 2], 0, 1)[:, None]
                cc = np.clip(np.array(em) * (1 - face ** 2) + np.ones(3) * face ** 2, 0, 1)
                col[y0:y1 + 1, x0:x1 + 1][upd] = cc; emi[y0:y1 + 1, x0:x1 + 1][upd] = em
                continue
            if tex is not None:
                uu = w0[upd] * U[a, 0] + w1[upd] * U[b, 0] + w2[upd] * U[d, 0]; vv = w0[upd] * U[a, 1] + w1[upd] * U[b, 1] + w2[upd] * U[d, 1]
                t = texf[np.floor(np.mod(vv, 1.0) * th).astype(int) % th, np.floor(np.mod(uu, 1.0) * tw).astype(int) % tw]          # UVs wrap (tiled parts)
            else: t = np.tile(base, (upd.sum(), 1))
            dif = 0.22 + 0.62 * np.clip(n @ L1, 0, 1) + 0.25 * np.clip(n @ L2, 0, 1)
            hv = L1 + np.array([0, 0, 1.0]); hv /= np.linalg.norm(hv); spec = 0.45 * np.clip(n @ hv, 0, 1) ** 40
            col[y0:y1 + 1, x0:x1 + 1][upd] = np.clip(t * dif[:, None] + spec[:, None], 0, 1)
            emi[y0:y1 + 1, x0:x1 + 1][upd] = 0
    alpha = np.isfinite(zb).astype(float)
    if glow and emi.any():
        r = max(2, int(min(W, H) * 0.02))
        gl = np.clip(np.asarray(Image.fromarray((emi * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), float) / 255 * 1.6, 0, 1)
        pm = 1 - (1 - col * alpha[..., None]) * (1 - gl)               # premultiplied, screen blend
        a2 = np.maximum(alpha, gl.max(2)); col = pm / np.maximum(a2, 1e-3)[..., None]; alpha = a2
    out = np.dstack([np.clip(col, 0, 1) * 255, alpha * 255]).astype(np.uint8)
    return out, dict(scale=scale, center=c, V=V)


def to_screen(info, W, H, pts):
    S = np.asarray(pts, float) @ info["V"].T; c = info["center"]; s = info["scale"]
    return np.c_[(S[:, 0] - c[0]) * s + W / 2, H / 2 - (S[:, 1] - c[1]) * s]


def supersample(meshes, V, W, H, ss=2, **kw):
    img, info = render(meshes, V, W * ss, H * ss, **kw)
    im = Image.fromarray(img, "RGBA").resize((W, H), Image.LANCZOS)
    info = dict(info, scale=info["scale"] / ss)
    return np.asarray(im), info
