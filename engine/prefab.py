r"""Weapon prefab string edit with size / offset fix-ups (for a different-length model path in a vanilla weapon prefab).
A weapon prefab (e.g. cd_phm_01_axe_0049_r.prefab) holds u32-length-prefixed strings; changing a string's length moves everything after
it, so these fields are fixed (found by comparing the axe and sword prefabs, which differ only in string lengths):
  - the file size field (value == file length)
  - "next" pointers (value == own position + 4)
  - sizes that run to the end of the file (own position + 4 + value == file length)
  - sizes of the trailing block that starts at the MainWeapon_* string's type byte (position + value == file length, start <= edit)
  - the size of the model-path block (8 + string length), right after the path string
replace_strings() is checked by tools\verify_prefab.py: it turns the vanilla sword prefab into the vanilla axe prefab byte for byte
(apart from the 8-byte object id at offset 6) and back."""
import re, struct


def _strings(b):
    """(len_pos, start, end) of every u32-length-prefixed printable string (length 3..400, all bytes printable)"""
    out = []; o = 0
    while o + 4 < len(b):
        L = struct.unpack_from("<I", b, o)[0]
        if 3 <= L <= 400 and o + 4 + L <= len(b) and all(32 <= c < 127 for c in b[o + 4:o + 4 + L]):
            out.append((o, o + 4, o + 4 + L)); o += 4 + L
        else: o += 1
    return out


def _fields(b, strs):
    """u32 positions outside strings (step 1, like the comparison)"""
    inside = bytearray(len(b))
    for lp, s, e in strs: inside[lp:e] = b"\x01" * (e - lp)
    return [o for o in range(0, len(b) - 3) if not any(inside[o:o + 4])]


def replace_string(b, old, new):
    """replace ONE length-prefixed string (exact match) and fix the size / offset fields; returns new bytes"""
    b = bytes(b); strs = _strings(b); hit = [t for t in strs if b[t[1]:t[2]] == old]
    assert len(hit) == 1, ("string not found once", old, len(hit))
    lp, s, e = hit[0]; d = len(new) - len(old); L = len(b)
    if d == 0: return b[:s] + new + b[e:]
    mw = [t for t in strs if b[t[1]:t[2]].startswith(b"MainWeapon_")]
    fields = _fields(b, strs); fix = {}
    for f in fields:
        v = struct.unpack_from("<I", b, f)[0]
        nf = f + (d if f >= e else 0)
        if v == L: fix[f] = L + d                                                   # file size
        elif v == f + 4 and f >= lp: fix[f] = nf + 4                                # next pointer after the edit
        elif v == f + 4 and f < lp: pass                                            # next pointer before the edit: unchanged
        elif f + 4 + v == L and f < lp: fix[f] = v + d                              # size to the end, starting before the edit
        elif mw and f >= e and L - v == mw[0][0] - 1 and mw[0][0] - 1 <= lp: fix[f] = v + d   # trailing block from MainWeapon_*
        elif f == e and v == 8 + (e - s): fix[f] = v + d                            # the model-path block size
    out = bytearray(b[:lp]) + struct.pack("<I", len(new)) + new + b[e:]
    for f, v in fix.items():
        nf = f + (d if f >= e else 0); struct.pack_into("<I", out, nf, v)
    return bytes(out)


def replace_strings(b, pairs):
    for old, new in pairs: b = replace_string(b, old, new)
    return b
