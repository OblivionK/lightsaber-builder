r"""Crimson Desert .pac (PAR) writer for a fixed template pac: same output as GodFall\scripts\pacwrite.build, but the template layout
(sections, submesh descriptors) comes from data\templates\<pac>.json instead of CrimsonForge's parser.
geo = {submesh name lower: dict(P, N, U, F, W)} in pac space (metres, blade -z); W = (V, nb) skin weights over the skin table.
Submeshes not in geo become one invisible triangle at the origin (the 'tiny0' variant the in-game tests use)."""
import struct
import numpy as np


def q10(v):
    return np.clip(np.round((v + 1) * 511.5), 0, 1023).astype(np.uint32)


def frames(P, N, U, F):
    """u16 @6 and u32 @16 exactly as vanilla: B = dP/dv orthogonal to N, bit30 = N.z<0, bit31 = mirrored UV."""
    N = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)
    e1, e2 = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]
    d1, d2 = U[F[:, 1]] - U[F[:, 0]], U[F[:, 2]] - U[F[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    ok = np.abs(det) > 1e-12
    dd = np.where(ok, det, 1.0)[:, None]
    T = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / dd
    B = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / dd
    area = np.linalg.norm(np.cross(e1, e2), axis=1, keepdims=True) * ok[:, None]

    def acc(v):
        v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-12) * area
        o = np.zeros_like(P)
        for k in range(3):
            np.add.at(o, F[:, k], v)
        o -= N * (o * N).sum(1, keepdims=True)
        return o
    Ta, Ba = acc(T), acc(B)
    hand = (np.cross(N, Ta) * Ba).sum(1)
    l = np.linalg.norm(Ba, axis=1, keepdims=True)
    alt = np.cross(np.cross(N, [0.0, 1.0, 0.0]), N)
    bad = np.linalg.norm(alt, axis=1) < 1e-4
    alt[bad] = np.cross(np.cross(N[bad], [1.0, 0, 0]), N[bad])
    Bn = np.where(l > 1e-9, Ba / (l + 1e-12), alt)
    Bn /= np.linalg.norm(Bn, axis=1, keepdims=True) + 1e-12
    w32 = q10(Bn[:, 1]) | (q10(N[:, 0]) << 10) | (q10(N[:, 1]) << 20) | ((N[:, 2] < 0).astype(np.uint32) << 30) | ((hand < 0).astype(np.uint32) << 31)
    neg = Bn[:, 2] < 0
    bx = np.where(neg, -Bn[:, 0], Bn[:, 0])
    w16 = np.clip(np.round((bx + 1) * 16383.5), 0, 32767).astype(np.uint32) | (neg.astype(np.uint32) << 15)
    return w16, w32


def skin_tail(W, k=6):
    top = np.argsort(-W, axis=1)[:, :k]
    ww = np.take_along_axis(W, top, 1)
    ww[ww < 1e-3] = 0
    ww /= ww.sum(1, keepdims=True)
    q = np.floor(ww * 255).astype(int)
    q[:, 0] += 255 - q.sum(1)
    top = np.where(q > 0, top, 0)
    return top, q


def vertex_bytes(gm):
    P, N, U, F, W = gm["P"], gm["N"], np.ascontiguousarray(gm["U"]), gm["F"], gm["W"]
    lo = P.min(0)
    ex = np.maximum(P.max(0) - lo, 1e-6)
    qp = np.clip(np.round((P - lo) / ex * 32767), 0, 32767).astype(np.uint16)
    w16, w32 = frames(P, N, U, F)
    out = np.zeros((len(P), 40), np.uint8)
    out[:, 0:6] = qp.view(np.uint8).reshape(-1, 6)
    out[:, 6:8] = w16.astype("<u2").view(np.uint8).reshape(-1, 2)
    out[:, 8:12] = U.astype("<f2").view(np.uint8).reshape(-1, 4)
    out[:, 12:16] = np.frombuffer(b"\x00\x00\x00\x3c", np.uint8)
    out[:, 16:20] = w32.astype("<u4").view(np.uint8).reshape(-1, 4)
    out[:, 36:40] = 255
    t, q = skin_tail(W, min(6, W.shape[1]))
    if t.shape[1] < 6:
        z = np.zeros((len(t), 6 - t.shape[1]), int); t = np.c_[t, z]; q = np.c_[q, z]
    a = (t[:, 0] | t[:, 1] << 10 | t[:, 2] << 20).astype("<u4"); b = (t[:, 3] | t[:, 4] << 10 | t[:, 5] << 20).astype("<u4")
    out[:, 20:24] = a.view(np.uint8).reshape(-1, 4); out[:, 24:28] = b.view(np.uint8).reshape(-1, 4)
    out[:, 28:34] = q.astype(np.uint8)
    return out.tobytes(), lo, ex


def tiny(nb):
    P = np.array([[0.0, 0.0, 0.0], [0.0004, 0.0, 0.0], [0.0, 0.0, 0.0004]]); W = np.zeros((3, nb)); W[:, 0] = 1
    return dict(P=P, N=np.tile([[0.0, 1, 0]], (3, 1)), U=np.zeros((3, 2)), F=np.array([[0, 1, 2]]), W=W)


def _bounds(sec0, rel, lo, ex):
    f = rel + 3
    for i, v in enumerate(tuple(lo) + tuple(ex)): struct.pack_into("<f", sec0, f + (2 + i) * 4, float(v))


def build(orig, layout, geo):
    nb = layout["nb"]; nl = layout["nl"]
    secs = layout["secs"]; s0 = next(s for s in secs if s["index"] == 0)
    sec0 = bytearray(orig[s0["offset"]:s0["offset"] + s0["size"]])
    keep = {s["index"]: orig[s["offset"]:s["offset"] + s["size"]] for s in secs if s["index"] > nl}
    prep, used = [], set()
    for sd in layout["subs"]:
        gm = geo.get(sd["name"].lower())
        if gm is None: gm = tiny(nb)
        else: used.add(sd["name"].lower())
        assert len(gm["P"]) < 65536, (sd["name"], len(gm["P"]))
        vb, lo, ex = vertex_bytes(gm)
        rel = sd["descriptor_offset"] - s0["offset"]; _bounds(sec0, rel, lo, ex)
        vc = rel + 40; ic = vc + sd["stored_lod_count"] * 2
        for l in range(sd["stored_lod_count"]):
            struct.pack_into("<H", sec0, vc + 2 * l, len(gm["P"])); struct.pack_into("<I", sec0, ic + 4 * l, 3 * len(gm["F"]))
        prep.append((vb, np.asarray(gm["F"]).astype("<u2").tobytes(), max(1, min(nl, sd["source_lod_count"] or sd["stored_lod_count"] or nl))))
    assert used == set(geo), ("unknown submesh", set(geo) - used)
    pay, split = {}, {}
    for si in range(1, nl + 1):
        lod = nl - si
        v = b"".join(p[0] for p in prep if lod < p[2]); i = b"".join(p[1] for p in prep if lod < p[2])
        pay[si] = v + i; split[si] = len(v)
    allp = {0: bytes(sec0)}; allp.update(pay); allp.update(keep)
    off, o = {0: 0x50}, 0x50 + len(sec0)
    for s in range(1, 8):
        if s in allp: off[s] = o; o += len(allp[s])
    for l in range(nl):
        struct.pack_into("<I", sec0, 5 + 4 * l, off[nl - l])
        struct.pack_into("<I", sec0, 5 + 4 * nl + 4 * l, off[nl - l] + split[nl - l])
    allp[0] = bytes(sec0)
    hdr = bytearray(orig[:0x50])
    for s in range(8): struct.pack_into("<II", hdr, 0x10 + 8 * s, 0, len(allp[s]) if s in allp else 0)
    return bytes(hdr) + b"".join(allp[s] for s in range(8) if s in allp)
