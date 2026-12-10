r"""Lightsaber Builder engine: recipe json -> one DMM mod zip (Crimson Desert 2.06), the in-game tested test19 recipe.
  py -3 build_saber.py recipe.json [--out DIR] [--ver v1]
recipe: {"name": "Builder Test 1", "number": 9808, "emitter": "Kenobi/Emitter", "switch": "Luke/RSwitch", "grip": "Medieval/RGrip",
         "pommel": "Kenobi/Pommel", "finish": "classic", "blade_rgb": [0.25, 1.0, 0.3], "base_sword": "whitehorn"}
  optional "grip2": a second grip stacked under the first (longer hilt; no grip2 = the 4-part hilt as before)
  number 9800..9899 (the shared matchingtable has one block per number); finish: hilt.FINISHES key; base_sword: whitehorn (13810) | dragon (13811)
Needs only this folder: engine\ (+ bin\texconv.exe) and data\ (parts, templates). No game install, no Blender.
Item: new 1H sword for Kliff, copy of the base sword (+10 refine), Hernand + camp equipment shops, stock 5, slot number-7000, key 1903100000+number.
Model: Damiane's greatsword pac (B_GuardPos / B_SwordPos bones; skin slot 0 = B_Weapon_0001): hilt on slot 0, blade on B_SwordPos_00;
its own animset + 4 clips slide / scale B_SwordPos_00 so the blade extends on draw and retracts on sheathe."""
import sys, os, re, json, zipfile, argparse, hashlib, time
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pac, field, clips, dds, hilt, blade, render
from cdhash import H

ROOT = os.path.dirname(HERE)
DATA = os.path.join(getattr(sys, "_MEIPASS", ROOT), "data")
TPL = os.path.join(DATA, "templates")
SOUNDS = os.path.join(DATA, "sounds")                                       # v1.0.4: CC0 saber sound banks shipped in every saber zip (byte-identical, so sabers mount together)
HAS_SOUNDS = os.path.isdir(os.path.join(SOUNDS, "files"))
BEAMSWORD = 0x2B81FC64                                                      # materialmatchinfo key "BeamSword" (materialmatchinfo.dlc_01: Lumen DLC only, not used)
SABER_MATERIAL = 0xD160D17B                                                 # materialmatchinfo key "flail" (base game, used by nothing else): its sound branch = the saber sounds in data/sounds
OLDTPL = {"whitehorn": 13810, "white horn": 13810, "dragon": 13811}    # old recipes name the two first bases
WFOLDER = "1_pc/1_phm/weapon/1_onehandweapon"
CLASS = {"1h": dict(blade=None, dz=0.0, word="one-handed sword", who="Kliff"),            # blade None = blade.LENGTH (as before)
         "2h": dict(blade=1.10, dz=0.0, word="two-handed sword", who="Kliff and Oongka"),
         "rapier": dict(blade=None, dz=0.0, word="rapier", who="Damiane"),
         "dual": dict(blade=None, dz=0.0, word="one-handed axe", who="Oongka")}         # Oongka's dual axes: one item per hand (buy two)                # dz: move the saber along its axis per class (none needed so far: the hand sits on grip 1 as for Kliff)
DEFAULT_BASE = 13810


def bases():
    """the base sword list (data\bases.json): iid, name, cls (1h / 2h / rapier), who, scabbard, tpl"""
    return json.load(open(os.path.join(DATA, "bases.json")))


def base_info(b):
    """base sword (game item number, or the old names whitehorn / dragon) -> (template dir, base.json with defaults)"""
    b = OLDTPL.get(str(b).strip().lower(), b) if b not in (None, "") else DEFAULT_BASE
    row = {x["iid"]: x for x in bases()}[int(b)]
    old = row["tpl"] in ("whitehorn", "dragon")
    bd = os.path.join(TPL, row["tpl"]) if old else os.path.join(DATA, "bases", row["tpl"])
    bj = json.load(open(os.path.join(bd, "base.json")))
    if old: bj.update(cls="1h", main="cd_phm_01_sword_%d" % bj["ref_num"], folder=WFOLDER, icon="ItemIcon_Prefab_cd_phm_01_sword_%d_r" % bj["ref_num"])
    bj.update(iid=row["iid"], name=row["name"], who=row["who"], scabbard=row["scabbard"], old=old)
    return bd, bj


def blade_length(recipe, cls="1h"):
    v = recipe.get("blade_length") or CLASS[cls]["blade"]
    return float(v) if v else blade.LENGTH
STOCK = 5
AUTHOR = "Owl-Anders"


def tex_block(t, num, tag, keys):
    for k in keys: t = t.replace("character/texture/sa9806_lsa_%s.dds" % k, "character/texture/sa%04d_%s_%s.dds" % (num, tag, k))
    assert "sa9806" not in t
    return t


# ---------------------------------------------------------------- female Kliff (Kliff on Damiane's body + animations, e.g. Khione95's
# Character Creator - Female / Character Swap): the saber lives on Damiane's side (2_phw, cd_phw_01_sword_N = the rapier naming, so the
# shared matchingtable_phw.xml already has its block), length-preserving renames as in 126ddd's tested recipe (Nexus 2026-12-09):
# 1_pc/1_phm -> 1_pc/2_phw, 01_phm -> 02_phw, cd_phm_0X_sword_N -> cd_phw_0X_sword_N, Kliff's 1H sockets -> cd_phw_01_sword_0002_l /
# _0002_r_in; the item icon keeps its cd_phm name (renamed, the hotbar icon vanished).  Animset: all three move lists, blade on by default.
# Sockets are NOT renamed (v2, 2026-12-09): Damiane has no cd_phw_02_sword_0015_in / cd_phw_01_sword_0002_r_in socket files, and the female 2H
# v1 test showed a scabbard on her back; Kliff's own socket files work on her body (his vanilla swords do).
SOCKET = re.compile(rb"character/descriptors/socketbonedata/[A-Za-z0-9_/]+\.sockets\.xml")
FEMALE_MAX_BYTES = 520 * 1024                     # animsets over ~550 KB stopped working in game (2026-12-09)


def _female_bytes(b, num):
    keep = SOCKET.findall(b); b = SOCKET.sub(b"@@SOCKET@@", b)
    # only this saber's own names: game names like cd_phm_02_sword_0015_in in the scabbard pac_xml must stay, or its NoRender no longer
    # matches the pac's submeshes and the scabbard shows (female 2H v2, 2026-12-09)
    b = re.sub(rb"(?<!Prefab_)cd_phm_(0[12]_sword_%d)" % num, rb"cd_phw_\1", b)
    b = b.replace(b"1_pc/1_phm/", b"1_pc/2_phw/").replace(b"1_pc/01_phm/", b"1_pc/02_phw/")
    for k in keep: b = b.replace(b"@@SOCKET@@", k, 1)
    return b


def female_animset(num):
    """all three move lists (1H + 2H + rapier, first one wins), clips of cd_phw_01_sword_<num>, default on; draw / sheathe rows first, then the
    put-away (off) rows, then on, so the list stays under FEMALE_MAX_BYTES"""
    fn = lambda k: "1_PC/2_PHW/Weapon/1_OneHandWeapon/cd_phw_01_sword_%d_%s.paa" % (num, k)
    rows, seen = {"extend": [], "retract": [], "off": [], "on": []}, set()
    for k in ("1h", "2h", "rapier"):
        for nm, kind in re.findall(r'<AnimationInfo Name="([^"]+)" FileName="[^"]*_(on|off|extend|retract)\.paa"/>', open(os.path.join(TPL, "animset_%s.xml" % k), encoding="utf-8-sig").read()):
            if nm.lower() in seen: continue
            seen.add(nm.lower()); rows[kind].append('\t<AnimationInfo Name="%s" FileName="%s"/>' % (nm, fn(kind)))
    head = ('﻿<!-- Lightsaber (female Kliff): blade slides out on draw, in on sheathe. Default = on; off while put away. -->\r\n'
            '<AnimationSet Suffix="_AT_LSaber9460_00.paa" DefaultAnimation="%s">\r\n' % fn("on"))
    out, size = [], len(head.encode()) + 40
    for l in rows["extend"] + rows["retract"] + rows["off"] + rows["on"]:          # "on" repeats the default: dropped first
        if size + len(l) + 2 > FEMALE_MAX_BYTES: break
        out.append(l); size += len(l) + 2
    return (head + "\r\n".join(out) + "\r\n</AnimationSet>\r\n").encode("utf-8"), len(out), sum(len(v) for v in rows.values())


def female_kliff(F, targets, num):
    G = {}
    for k, v in F.items():
        if k.endswith("matchingtable_phm.xml"): continue
        if k.endswith(".animset.xml"): continue
        k2 = k if k.startswith("0012/") else _female_bytes(k.encode(), num).decode()
        G[k2] = v if k.startswith("0012/") or k.endswith(".dds") or k.endswith(".pac") else _female_bytes(v, num)
    ft = os.path.join(TPL, "animset_female.xml")                          # the in-game tested list (female v3, 2026-12-09), made by female_animset(9806)
    assert os.path.exists(ft), "data\templates\animset_female.xml missing"   # never fall back silently: the v1.0.2 lists have no put-away rows
    ax = open(ft, "rb").read().replace(b"cd_phw_01_sword_9806_", b"cd_phw_01_sword_%d_" % num)
    G["0009/character/descriptors/animationset/1_pc/2_phw/weapon/1_onehandweapon/cd_phw_01_sword_%d.animset.xml" % num] = ax
    G["0009/character/descriptors/animationset/matchingtable_phw.xml"] = open(os.path.join(TPL, "matchingtable_phw.xml"), "rb").read()
    targets = field.restring(targets, lambda t: _female_bytes(t.encode(), num).decode())
    return G, targets, "matchingtable_phw.xml"


def build(recipe, out_dir, ver="v1", log=print):
    t0 = time.time()
    name = recipe["name"].strip(); num = int(recipe["number"]); assert 9800 <= num <= 9899, "number must be 9800..9899"
    bd, bj = base_info(recipe.get("base_sword")); base = bj["base"]; cls = bj["cls"]; C = CLASS[cls]; wf = bj["folder"]
    R = bj["ref_num"]; rgb = [float(v) for v in recipe.get("blade_rgb", (0.25, 0.55, 1.0))]; finish = recipe.get("finish", "classic")
    newpac = bj["main"].replace(str(R), str(num)); refpac = bj["main"].encode()
    pac_path = "character/model/%s/%s.pac" % (wf, newpac)
    blen = blade_length(recipe, cls)
    lay = json.load(open(os.path.join(TPL, "damiane_pac.json")))
    # ---- hilt + blade geometry
    parts = hilt.Parts(DATA)
    pieces, hinfo = hilt.stack(parts, recipe)
    col, mg, nrm = hilt.atlas(parts, pieces, finish); H_ = hilt.merge(pieces)
    tip_z = hinfo["emitter_top"] + 0.004 - blen                               # visible blade: the length above the emitter top, as v1
    base_z, rings = hinfo["blade_fit"]                                        # blade starts deep inside the emitter (hilt.blade_fit)
    B_ = blade.blade(base_z, base_z - tip_z, inner=rings)
    if C["dz"]:                                                               # class fit: move the whole saber along its axis (pac +z = toward the pommel)
        H_ = dict(H_, P=H_["P"] + (0, 0, C["dz"])); B_ = dict(B_, P=B_["P"] + (0, 0, C["dz"])); base_z += C["dz"]; tip_z += C["dz"]
        hinfo = dict(hinfo, pac_z=[v + C["dz"] for v in hinfo["pac_z"]], grip_z=[v + C["dz"] for v in hinfo["grip_z"]], emitter_top=hinfo["emitter_top"] + C["dz"])
    slide = base_z - lay["bone_z"]["B_SwordPos_00"]
    nb = lay["nb"]
    def W(n, i): w = np.zeros((n, nb)); w[:, i] = 1; return w
    geo = {lay["hilt_sub"]: dict(P=H_["P"], N=H_["N"], U=H_["U"], F=H_["F"], W=W(len(H_["P"]), lay["table"]["hilt"])),
           lay["blade_sub"]: dict(P=B_["P"], N=B_["N"], U=B_["U"], F=B_["F"], W=W(len(B_["P"]), lay["table"]["blade"]))}
    F = {}
    F["0009/character/model/%s/%s.pac" % (wf, newpac)] = pac.build(open(os.path.join(TPL, "damiane.pac"), "rb").read(), lay, geo)
    # ---- materials / pac_xml
    hb = tex_block(open(os.path.join(TPL, "materials", "hilt.xml"), encoding="utf-8").read(), num, "lsh", ("ma", "n", "mg", "disp"))
    bb = tex_block(open(os.path.join(TPL, "materials", "blade.xml"), encoding="utf-8").read(), num, "lsb", ("ma", "n", "mg", "disp", "emi"))
    bb, c1 = re.subn(r'(_name="_emissiveColor" _value=")[^"]*"', lambda q: q.group(1) + blade.hex_rgb(rgb) + '"', bb)
    bb, c2 = re.subn(r'(_name="_emissiveIntensity" _value=")[^"]*"', lambda q: q.group(1) + "%.6f" % float(recipe.get("glow", 8.0)) + '"', bb); assert c1 == c2 == 1
    if bj["old"]: x = open(os.path.join(bd, "main.pac_xml"), encoding="utf-8").read()
    else:                                                                     # base sword's own equip data (2H: carried on the back) + the saber materials
        x = open(os.path.join(TPL, "whitehorn", "main.pac_xml"), encoding="utf-8").read()
        x = open(os.path.join(bd, "main_head.xml"), encoding="utf-8").read() + x[x.find("<ModelPropertyList>"):]
    x = x.replace("{HILT_MATERIAL}", hb).replace("{BLADE_MATERIAL}", bb)
    assert refpac.decode() not in x and "sa%d" % R not in x, "template number left in main pac_xml"
    F["0009/character/modelproperty/%s/%s.pac_xml" % (wf, newpac)] = ("﻿" + x).encode()
    # ---- copied template files (prefabs, hkx, sheath pac + xml): names carry the item number (same length)
    for rel in bj["files"]:
        b = open(os.path.join(bd, "files", rel.replace("/", os.sep)), "rb").read()
        if bj["old"]: b = b.replace(refpac, newpac.encode())
        else: b = re.sub(rb"(cd_ph[mw]_0[12]_(?:sword|axe)_)%d" % R, lambda q: q.group(1) + str(num).encode(), b)   # main + scabbard pac names, axe socket file
        assert refpac not in b and not re.search(rb"cd_ph[mw]_0[12]_(?:sword|axe)_%d" % R, b), ("template number left", rel)
        F[rel.replace(str(R), str(num))] = b
    # ---- textures
    for k, img, fmt in (("ma", np.dstack([col, np.full(col.shape[:2], 255, np.uint8)]), "BC3_UNORM"), ("mg", mg, "BC3_UNORM"), ("n", nrm, "BC5_UNORM"),
                        ("disp", np.zeros((256, 256), np.uint8), "BC4_UNORM")):
        F["0009/character/texture/sa%04d_lsh_%s.dds" % (num, k)] = dds.encode(img, fmt)
    bt = blade.textures(rgb)
    for k, fmt in (("ma", "BC3_UNORM"), ("mg", "BC3_UNORM"), ("n", "BC5_UNORM"), ("emi", "BC1_UNORM")):
        F["0009/character/texture/sa%04d_lsb_%s.dds" % (num, k)] = dds.encode(bt[k], fmt)
    F["0009/character/texture/sa%04d_lsb_disp.dds" % num] = dds.encode(np.zeros((256, 256), np.uint8), "BC4_UNORM")
    # ---- clips, animset, matchingtable
    tpl = open(os.path.join(TPL, "paa_template.paa"), "rb").read()
    tk = {"ext": tuple(recipe["blade_ext"])} if recipe.get("blade_ext") else {}     # test override of the draw timing (frames, 30 fps)
    for k, v in clips.clips(tpl, pac_path, slide, **tk).items():
        F["0009/character/motion/%s/%s_%s.paa" % (wf, newpac, k)] = v
    if bj["old"]:                               # White Horn: its tested list + the shared drawn-weapon moves (= animset_1h.xml); Dragon: default on, as tested
        ax = open(os.path.join(os.environ.get("LSB_ANIMSETS") or TPL, "animset_1h.xml") if bj["base"] == "whitehorn" else os.path.join(bd, "animset.xml"), "rb").read().replace(refpac, newpac.encode())
    else:                                       # tools\make_animsets.py (1H = the tested White Horn list + shared drawn-weapon moves, v1.0.2)
        ax = open(os.path.join(os.environ.get("LSB_ANIMSETS") or TPL, "animset_%s.xml" % cls), "rb").read()   # LSB_ANIMSETS: test lists
        ax = re.sub(rb"cd_ph[mw]_01_sword_9806", newpac.encode(), ax)
    assert newpac.encode() in ax and b"9806" not in ax
    F["0009/character/descriptors/animationset/%s/%s.animset.xml" % (wf, newpac)] = ax
    if ('FileName="1_PC/%s_off.paa"' % newpac).encode() in ax:              # glide / dodge lists (2026-12-10): off rows use a short path to fit 520 KB
        F["0009/character/motion/1_pc/%s_off.paa" % newpac] = F["0009/character/motion/%s/%s_off.paa" % (wf, newpac)]
    mtab = "matchingtable_phw.xml" if cls == "rapier" else "matchingtable_phm.xml"    # Damiane has her own table
    F["0009/character/descriptors/animationset/" + mtab] = open(os.path.join(TPL, mtab), "rb").read()
    # ---- icon (software render) + item icon xml
    hm = dict(P=H_["P"], N=H_["N"], F=H_["F"], U=H_["U"], tex=col)
    bm = dict(P=B_["P"], N=B_["N"], F=B_["F"], emissive=rgb)
    V = render.diag_view((0, 0, -1), (0, -1, 0) if recipe.get("icon_flip") else (1, 0, 0))
    ic, _ = render.supersample([hm, bm], V, 256, 256, ss=3, margin=0.04)
    icon_name = bj["icon"].replace(str(R), str(num))
    F["0012/ui/texture/icon/%s.dds" % icon_name] = dds.icon(ic)
    F["0012/ui/xml/texture/cd_item_icon.xml"] = ('﻿<Texture Name="%s" Filename="UI/texture/icon/%s.dds" Type="Image" GetRect="0,0,256,256"/>\n' % (icon_name, icon_name)).encode()
    # ---- field.json, modinfo, item name
    targets = field.renumber(json.load(open(os.path.join(bd, "field_targets.json"))), R, bj["ref_title"], num, name, STOCK)
    assert field.leftovers(targets, R, num) == 0, "template number left in field targets"
    female = bool(recipe.get("female_kliff")) and cls in ("1h", "2h")
    if female:                                                                # Kliff on Damiane's body (female Kliff mods): her side of the files
        F, targets, mtab = female_kliff(F, targets, num)
    pom = recipe["pommel"].split("/")[0] + " pommel" if recipe.get("pommel") not in hilt.NONE else "no pommel"
    parts_txt = (name, recipe["emitter"].split("/")[0], recipe["switch"].split("/")[0], recipe["grip"].split("/")[0] + ("" if recipe.get("grip2") in hilt.NONE else " + " + recipe["grip2"].split("/")[0]), pom,
                 finish if isinstance(finish, str) else "custom")
    if bj["old"]:
        desc = ("%s: a lightsaber made with the Lightsaber Builder (%s emitter, %s switch, %s grip, %s; %s finish). A new one-handed sword for Kliff "
                "(copies the %s): hilt only on the hip, the blade extends when drawn and retracts when sheathed. Works in either hand and dual wielded. "
                "Sold at the equipment shop in Hernand and the camp equipment shop (stock %d). Refines to +10. Nothing in the game is replaced "
                "(every Builder saber ships the same matchingtable_phm.xml). For game 2.07 (DMM 5.6.0 or newer)."
                % (parts_txt + (bj["label"], STOCK)))
    else:
        desc = ("%s: a lightsaber made with the Lightsaber Builder (%s emitter, %s switch, %s grip, %s; %s finish). A new %s for %s (copies the %s, game item %d: "
                "its moves, stats and refining): only the hilt shows %s, the blade extends when drawn and retracts when sheathed. "
                "Sold at the equipment shop in Hernand and the camp equipment shop (stock %d). Refines to +10. Nothing in the game is replaced "
                "(every Builder saber ships the same %s). For game 2.07 (DMM 5.6.0 or newer)."
                % (parts_txt + (C["word"], C["who"], bj["name"], bj["iid"], "on the back" if cls == "2h" else "on the hip", STOCK, mtab)))
        if cls == "dual": desc = desc.replace(" Sold at", " Buy two to dual wield (one in each hand). Sold at")
    if female: desc = desc.replace("(every Builder saber ships the same", "Female Kliff version: for mods that put Kliff on Damiane's body and moves "
                                    "(the saber uses Damiane's animation table; every Builder rapier and female Kliff saber ships the same")                               .replace(" for Kliff (", " for female Kliff (").replace(" for Kliff and Oongka (", " for female Kliff (")
    if recipe.get("saber_sounds", HAS_SOUNDS):                              # v1.0.4: material "flail" (base game, unused): the shipped sound banks
        for t in targets:                                                     # point its branch at the saber sounds; normal swords keep their sounds
            if t["file"] != "iteminfo.pabgb": continue                       # (no Lumen DLC needed)
            cl = [i for i in t["intents"] if i["op"] == "clone_record"][0]
            ent = [p["new"] for p in cl["patches"] if p["path"] == "string_key"][0]
            for fld in ("material_key", "material_match_info"): t["intents"].append(dict(op="set", key=cl["new_key"], entry=ent, field=fld, new=SABER_MATERIAL))
        desc += " Lightsaber sounds: ignite, hum, swings and retract (CC0 sounds, see the CREDITS file); normal swords keep their own sounds."
        if HAS_SOUNDS:                                                        # personal build: the same sound banks in every saber zip, so several sabers mount together
            for dp, _, fs in os.walk(os.path.join(SOUNDS, "files")):
                for fn in fs:
                    fp = os.path.join(dp, fn); F[os.path.relpath(fp, os.path.join(SOUNDS, "files")).replace("\\", "/")] = open(fp, "rb").read()
    info = dict(title=name + " (shop)", version="1.0.0-" + ver, author=recipe.get("author", AUTHOR), description=recipe.get("description") or desc)
    langs = sorted(t["file"][len("localizationstring_"):-len(".paloc")] for t in targets if t["file"].startswith("localizationstring_"))
    root = "SA%d %s" % (num, name); zp = os.path.join(out_dir, "%s (shop)_%s (2.07).zip" % (name, ver)); os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in F.items(): z.writestr(root + "/files/" + k, v)
        if recipe.get("saber_sounds", HAS_SOUNDS) and os.path.isfile(os.path.join(SOUNDS, "CREDITS.txt")): z.write(os.path.join(SOUNDS, "CREDITS.txt"), root + "/Saber Sounds CREDITS.txt")
        z.writestr(root + "/%s (shop).field.json" % name, json.dumps(dict(modinfo=info, format=3, format_minor=1, targets=targets), indent=1))
        z.writestr(root + "/modinfo.json", json.dumps(dict(info, files_dir="files"), indent=2))
        z.writestr(root + "/%s - Item Name.json" % name, json.dumps(dict(item_key=1903100000 + num, name=name, languages=langs,
                   note="The in-game name is set inside the (shop).field.json; this file is for reference."), indent=2))
    res = dict(zip=zp, name=name, number=num, key=1903100000 + num, slot=num - 7000, base=base, base_sword=dict(iid=bj["iid"], name=bj["name"], cls=cls, who=C["who"]), female_kliff=female, finish=finish, blade_rgb=rgb, slide=round(slide, 4),
               blade_base_z=round(base_z, 4), hilt=dict(pac_z=[round(v, 4) for v in hinfo["pac_z"]], grip_z=[round(v, 4) for v in hinfo["grip_z"]],
               length_cm=round((hinfo["pac_z"][1] - hinfo["pac_z"][0]) * 100, 1), radius_cm=round(hinfo["radius"] * 100, 2),
               tris=int(len(H_["F"])), verts=int(len(H_["P"])), uv_tiles={p["id"]: p["tiles"] for p in pieces}),
               blade=dict(length=blen, mesh_length=round(base_z - tip_z, 4), sunk_cm=round((base_z - hinfo["emitter_top"] - 0.004) * 100, 2), verts=int(len(B_["P"]))), files=len(F),
               matchingtable=mtab, matchingtable_md5=hashlib.md5(F["0009/character/descriptors/animationset/" + mtab]).hexdigest(),
               size_kb=os.path.getsize(zp) // 1024, seconds=round(time.time() - t0, 1))
    res["_meshes"] = (hm, bm); res["_icon"] = ic
    log("built %s: %d files, %d KB, %.1fs" % (zp, len(F), res["size_kb"], res["seconds"]))
    return res


def check_image(res, fn):
    """close-up check sheet: hilt both sides with Kliff's hand band, the full saber, the icon"""
    hm, bm = res["_meshes"]; W, Hh = 560, 900
    tiles = []
    for side, title in (((1, 0, 0), "hilt, side A"), ((-1, 0, 0), "hilt, side B")):
        V = render.view((0, 0, -1), side)
        img, inf = render.supersample([hm], V, W, Hh, ss=2, margin=0.08)
        im = Image.new("RGBA", (W, Hh), (52, 54, 60, 255)); im.alpha_composite(Image.fromarray(img)); d = ImageDraw.Draw(im)
        bands = ((-0.11, "hand -0.11"), (-0.01, "hand -0.01"))
        if res.get("base_sword", {}).get("cls") == "2h": bands += ((0.10, "2nd hand ~ +0.10 (estimate)"),)
        for z, lab in bands:
            y = render.to_screen(inf, W, Hh, [(0, 0, z)])[0, 1]; d.line([(0, y), (W, y)], fill=(255, 200, 60, 255), width=2); d.text((6, y - 14), lab, fill=(255, 200, 60, 255))
        y = render.to_screen(inf, W, Hh, [(0, 0, res["blade_base_z"])])[0, 1]; d.line([(0, y), (W, y)], fill=(90, 255, 120, 255), width=1); d.text((6, y - 14), "blade base", fill=(90, 255, 120, 255))
        d.text((8, 8), title, fill=(255, 255, 255, 255)); tiles.append(im)
    V = render.view((0, 0, -1), (1, 0, 0))
    img, _ = render.supersample([hm, bm], V, 300, Hh, ss=2, margin=0.03)
    im = Image.new("RGBA", (300, Hh), (20, 20, 24, 255)); im.alpha_composite(Image.fromarray(img)); ImageDraw.Draw(im).text((8, 8), "extended", fill=(255, 255, 255, 255)); tiles.append(im)
    zc = res["blade_base_z"]; cu = Image.new("RGBA", (300, Hh), (20, 20, 24, 255)); dc = ImageDraw.Draw(cu)
    for k, (side, y0) in enumerate((((1, 0, 0), 30), ((0.0, 1.0, 0.0), 470))):
        V = render.view((0, 0, -1), side)
        img, _ = render.supersample([hm, bm], V, 300, 420, ss=2, center=(0, 0, zc - 0.01), scale=300 / 0.09, glow=False)
        cu.alpha_composite(Image.fromarray(img), (0, y0))
    dc.text((8, 8), "emitter / blade join (side A, front)", fill=(255, 255, 255, 255)); tiles.append(cu)
    ic = Image.fromarray(res["_icon"]); col = Image.new("RGBA", (300, Hh), (36, 36, 40, 255)); d = ImageDraw.Draw(col)
    for i in range(0, 300, 16):
        for j in range(300, 572, 16):
            if (i // 16 + j // 16) % 2: d.rectangle([i, j, i + 15, j + 15], fill=(80, 80, 86, 255))
    col.alpha_composite(ic.resize((256, 256)), (22, 40)); col.alpha_composite(ic.resize((256, 256)), (22, 308))
    d.text((8, 8), "icon 256 (dark / checker)", fill=(255, 255, 255, 255))
    h = res["hilt"]
    for k, line in enumerate(["%s  item %d" % (res["name"], res["number"]), "base %s (%s), finish %s" % (res.get("base_sword", {}).get("name", res["base"]), res.get("base_sword", {}).get("cls", "1h"), res["finish"]),
                              "hilt %.1f cm, r %.2f cm" % (h["length_cm"], h["radius_cm"]), "hilt pac z %.3f..%.3f" % tuple(h["pac_z"]),
                              "grip pac z %.3f..%.3f" % tuple(h["grip_z"]), "blade base %.3f, slide %.3f" % (res["blade_base_z"], res["slide"]),
                              "%d tris hilt" % h["tris"]]):
        d.text((8, 600 + 18 * k), line, fill=(230, 230, 230, 255))
    tiles.append(col)
    sheet = Image.new("RGB", (sum(t.width for t in tiles), Hh)); x = 0
    for t in tiles: sheet.paste(t.convert("RGB"), (x, 0)); x += t.width
    sheet.save(fn); return fn


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("recipe"); ap.add_argument("--out", default=os.path.join(ROOT, "out")); ap.add_argument("--ver", default="v1")
    a = ap.parse_args()
    r = build(json.load(open(a.recipe)), a.out, a.ver)
    ck = check_image(r, os.path.join(a.out, "%s_%s_check.png" % (r["name"], a.ver)))
    r.pop("_meshes"); r.pop("_icon"); r["check_image"] = ck
    json.dump(r, open(os.path.join(a.out, "%s_%s_build.json" % (r["name"], a.ver)), "w"), indent=1)
    print(json.dumps(r, indent=1))
