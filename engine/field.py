r"""field.json targets for a new saber item, renumbered from a template build (data\templates\<base>\field_targets.json).
Item number N (4 digits): item key 1903100000+N, shop slot S = N-7000, drop sets 1904<S>xx, refine (multichange) 1904<S-1000>xx,
name key 881088101910<N>; string keys / mesh paths are re-hashed (cdhash.H). The template's title is swapped for the new name."""
import copy, json, re
from cdhash import H


def _strings(x, out):
    if isinstance(x, dict):
        for v in x.values(): _strings(v, out)
    elif isinstance(x, list):
        for v in x: _strings(v, out)
    elif isinstance(x, str): out.add(x)
    return out


def renumber(targets, ref_num, ref_title, num, title, stock=None):
    assert 1000 <= num <= 9999 and 1000 <= ref_num <= 9999
    R, N = str(ref_num), str(num); RS, NS = str(ref_num - 7000), str(num - 7000); RM, NM = str(ref_num - 8000), str(num - 8000)
    hmap = {}
    for s in _strings(targets, set()):
        if R in s: hmap[H(s)] = H(s.replace(R, N))
    pre = [("190310" + R, "190310" + N), ("881088101910" + R, "881088101910" + N), ("1904" + RS, "1904" + NS), ("1904" + RM, "1904" + NM)]

    def fix_int(v):
        if v in hmap: return hmap[v]
        if v == ref_num - 7000: return num - 7000
        s = str(v)
        for a, b in pre:
            if s.startswith(a): return int(b + s[len(a):])
        return v

    def fix_str(s):
        if s == ref_title: return title
        if s.startswith("8810881019") and s.isdigit(): return str(fix_int(int(s)))
        return s.replace(R, N)

    def walk(x, key=None):
        if isinstance(x, dict): return {k: walk(v, k) for k, v in x.items()}
        if isinstance(x, list): return [walk(v, key) for v in x]
        if isinstance(x, bool) or x is None: return x
        if isinstance(x, int): return fix_int(x)
        if isinstance(x, str): return fix_str(x)
        return x
    out = walk(copy.deepcopy(targets))
    if stock is not None:
        for t in out:
            if t["file"] != "storeinfo.pabgb": continue
            for i in t["intents"]:
                if i["op"] == "array_append": i["value"]["raw_c"] = stock
    return out


def restring(targets, fix):
    """apply fix(str) -> str to every string in the targets; ints that are the hash of a changed string become the hash of the new one"""
    smap = {x: fix(x) for x in _strings(targets, set())}; smap = {a: b for a, b in smap.items() if a != b}
    hmap = {H(a): H(b) for a, b in smap.items()}
    def walk(x):
        if isinstance(x, dict): return {k: walk(v) for k, v in x.items()}
        if isinstance(x, list): return [walk(v) for v in x]
        if isinstance(x, bool) or x is None: return x
        if isinstance(x, int): return hmap.get(x, x)
        if isinstance(x, str): return smap.get(x, x)
        return x
    return walk(copy.deepcopy(targets))


def leftovers(targets, ref_num, num=None):
    """strings / ints that still carry the template number (should be none).
    With num: keys already renumbered (1903 10<num>.., 1904<num-7000>.., 1904<num-8000>..) are skipped first, because their
    index tail can spell the template number by chance (num 9894: 1904 1894 11 -> '...9411...')."""
    s = json.dumps(targets)
    if num:
        N = str(num)
        for p in ("881088101910" + N, "190310" + N, "1904" + str(num - 7000), "1904" + str(num - 8000)):
            s = re.sub(r"(?<!\d)%s\d*" % p, "#", s)
    return s.count(str(ref_num))
