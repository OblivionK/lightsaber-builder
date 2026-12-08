r"""Weapon-bone clips (.paa) for the sliding blade, same as the in-game tested test19 sabers: B_SwordPos_00 is scaled to 0.001 and
moved +slide z so the blade collapses onto the emitter (slide = blade base z - bone bind z, per saber).
paa layout: template header (data\templates\paa_template.paa, a vanilla Damiane clip) + main pac path + tracks."""
import struct
from cdhash import H


def paa(tpl, pac_path, dur, tracks):
    """tracks: [(bone, scale_keys[(f,(x,y,z))], rot_keys[(f,(x,y,z,w))], pos_keys[(f,(x,y,z))])] -> .paa bytes"""
    i = tpl.find(b"character/"); pre = tpl[:i - 1]
    body = b""; keyb = 0
    for bone, S, Rk, Pk in tracks:
        t = struct.pack("<IH", H(bone), len(S)) + b"".join(struct.pack("<H3e", f, *v) for f, v in S)
        t += struct.pack("<H", len(Rk)) + b"".join(struct.pack("<H4e", f, *v) for f, v in Rk)
        t += struct.pack("<H", len(Pk)) + b"".join(struct.pack("<H3e", f, *v) for f, v in Pk)
        body += t; keyb += len(t) - 10
    p = pac_path.encode()
    return pre + bytes([len(p)]) + p + struct.pack("<fII", dur, len(tracks), keyb) + body


def clips(tpl, pac_path, slide, ext=(45, 53), ret=(0, 8), bone="B_SwordPos_00"):
    """-> {'on','off','extend','retract': bytes}; blade grows over draw frames ext, shrinks over sheathe frames ret (30 fps; 45-53 / 0-8 = the in-game tested test19 timing)"""
    E0, E1 = ext; R0, R1 = ret
    on, off = (0.0, 0.0, 0.0), (0.0, 0.0, slide)
    s1, s0 = (1.0, 1.0, 1.0), (0.001, 0.001, 0.001)

    def grow(f0, f1, a, b, n=6):                           # scale z a->b, base kept on the emitter (pos z = slide*(1-s))
        S, P = [], []
        for i in range(n + 1):
            f = int(round(f0 + (f1 - f0) * i / n)); sz = max(a + (b - a) * i / n, 0.001)
            S.append((f, (1.0, 1.0, sz))); P.append((f, (0.0, 0.0, slide * (1 - sz))))
        return S, P
    eS, eP = grow(E0, E1, 0.0, 1.0); rS, rP = grow(R0, R1, 1.0, 0.0)
    pre = [(0, s0)] if E0 > 1 else []; prp = [(0, off)] if E0 > 1 else []
    if E0 > 1: pre.append((E0 - 1, s0)); prp.append((E0 - 1, off))
    return {"on": paa(tpl, pac_path, 1.0, [(bone, [(0, s1)], [], [(0, on)])]),
            "off": paa(tpl, pac_path, 1.0, [(bone, [(0, s0)], [], [(0, off)])]),
            "extend": paa(tpl, pac_path, 4.0, [(bone, pre + eS, [], prp + eP)]),
            "retract": paa(tpl, pac_path, 4.0, [(bone, rS + [(R1 + 1, s0)], [], rP + [(R1 + 1, off)])])}
