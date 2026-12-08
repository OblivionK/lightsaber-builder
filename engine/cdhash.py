"""Crimson Desert name hash: Bob Jenkins lookup3 hashlittle, seed 0xC5EDE (bone names, string keys, mesh paths)."""
import struct

_M = 0xFFFFFFFF


def _rot(v, k): return ((v << k) | (v >> (32 - k))) & _M


def hashlittle(data, initval=0):
    M = _M; length = len(data); a = b = c = (0xDEADBEEF + length + initval) & M; off = 0
    while length > 12:
        a = (a + struct.unpack_from('<I', data, off)[0]) & M; b = (b + struct.unpack_from('<I', data, off + 4)[0]) & M; c = (c + struct.unpack_from('<I', data, off + 8)[0]) & M
        a = (a - c) & M; a ^= _rot(c, 4); c = (c + b) & M
        b = (b - a) & M; b ^= _rot(a, 6); a = (a + c) & M
        c = (c - b) & M; c ^= _rot(b, 8); b = (b + a) & M
        a = (a - c) & M; a ^= _rot(c, 16); c = (c + b) & M
        b = (b - a) & M; b ^= _rot(a, 19); a = (a + c) & M
        c = (c - b) & M; c ^= _rot(b, 4); b = (b + a) & M
        off += 12; length -= 12
    tail = data[off:] + b'\x00' * 12
    if length >= 12: c = (c + struct.unpack_from('<I', tail, 8)[0]) & M
    elif length >= 9: c = (c + (struct.unpack_from('<I', tail, 8)[0] & (M >> (8 * (12 - length))))) & M
    if length >= 8: b = (b + struct.unpack_from('<I', tail, 4)[0]) & M
    elif length >= 5: b = (b + (struct.unpack_from('<I', tail, 4)[0] & (M >> (8 * (8 - length))))) & M
    if length >= 4: a = (a + struct.unpack_from('<I', tail, 0)[0]) & M
    elif length >= 1: a = (a + (struct.unpack_from('<I', tail, 0)[0] & (M >> (8 * (4 - length))))) & M
    elif length == 0: return c
    c ^= b; c = (c - _rot(b, 14)) & M; a ^= c; a = (a - _rot(c, 11)) & M; b ^= a; b = (b - _rot(a, 25)) & M
    c ^= b; c = (c - _rot(b, 16)) & M; a ^= c; a = (a - _rot(c, 4)) & M; b ^= a; b = (b - _rot(a, 14)) & M
    c ^= b; c = (c - _rot(b, 24)) & M
    return c


def H(name): return hashlittle(name.encode(), 0xC5EDE)
