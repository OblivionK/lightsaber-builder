r"""Lightsaber Builder - pick Jedi Survivor / Jedi Fallen Order hilt parts (they mix), a finish and a blade colour, build a Crimson Desert 2.06 shop mod (DMM zip).
  GUI:  LightsaberBuilder.exe            (or py -3 app\lightsaber_builder.py)
  CLI:  LightsaberBuilder.exe --recipe recipe.json [--out DIR] [--no-register]
        recipe keys: name, number (optional: next free), emitter, switch, grip, grip2 (optional second grip under the first), pommel ("none" = no pommel),
        grip_flip / grip2_flip (optional, true = grip end over end), grip_rot / grip2_rot (optional, degrees about the hilt axis),
        female_kliff (optional, 1H / 2H: Kliff on Damiane's body - the saber uses her side of the files and matchingtable_phw.xml),
        saber_sounds (optional, default true: lightsaber sounds - material "flail" + the CC0 sound banks in every zip; false = normal sword sounds),
        finish, blade_rgb, base_sword (game item number of the base sword, e.g. 13810; old recipes: whitehorn / dragon)
  Screenshot: LightsaberBuilder.exe --screenshot FILE [--game survivor|fallen_order] [--select recipe.json]
Item numbers 9808-9899 come from %APPDATA%/Lightsaber Builder/registry.json (dev: app/registry.json) (one entry per built saber; delete an entry to free its number).
Every saber from this app ships the same matchingtable_phm.xml (Damiane's rapier sabers: the same matchingtable_phw.xml), so any number of them can be enabled together."""
import sys, os, json, re, threading, time, traceback, argparse, zipfile, shutil

FROZEN = getattr(sys, "frozen", False)
HERE = os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
RES = getattr(sys, "_MEIPASS", os.path.dirname(HERE))                         # engine + data (dev: Builder\)
if not FROZEN: sys.path.insert(0, os.path.join(RES, "engine"))
import build_saber, hilt, livepreview

DATA = os.path.join(RES, "data")
OLD_REG = os.path.join(HERE, "registry.json")                                  # old place next to the exe (wiped by exe rebuilds)
REG = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Lightsaber Builder", "registry.json") if FROZEN else OLD_REG
APP_VERSION = "1.0.4"                                                          # shown in the title bar, bottom bar, --version and the exe file properties
NUMS = range(9808, 9900)
FIN = [(k, v["label"]) for k, v in hilt.FINISHES.items()]
BLADES = [("Blue", (0.20, 0.45, 1.00)), ("Green", (0.20, 1.00, 0.25)), ("Red", (1.00, 0.10, 0.08)), ("Purple", (0.62, 0.20, 1.00)),
          ("Yellow", (1.00, 0.85, 0.15)), ("White", (0.92, 0.95, 1.00)), ("Orange", (1.00, 0.45, 0.08))]
CLASSES = [("1h", "One-handed (Kliff, Oongka dual wield)"), ("2h", "Two-handed (Kliff, Oongka)"), ("rapier", "Rapier (Damiane)")]
CLASS_NAMES = dict(CLASSES, dual="Dual axes (Oongka)")   # dual: hidden 2026-12-08 (one item did not fill both hands in game); old recipes still load
CLASS_DEFAULT = {"1h": 13810, "2h": 15901, "rapier": 200901, "dual": 210029}
SLOTS = [("emitter", "Emitter"), ("switch", "Switch"), ("grip", "Grip"), ("grip2", "Grip 2 (optional: stacks under Grip 1 for a longer hilt, your hand stays on Grip 1)"), ("pommel", "Pommel")]
GAMES = [("all", "All"), ("survivor", "Jedi Survivor"), ("fallen_order", "Jedi Fallen Order")]
GAME_LABEL = {"survivor": "Jedi Survivor", "fallen_order": "Fallen Order"}
DONE_NOTE = ("Every saber from this app shares the same animation table, so any number of them can be enabled together. "
             "Don't use it with other mods that change matchingtable_phm.xml (Damiane's rapier sabers: matchingtable_phw.xml).")


# ---------------------------------------------------------------- registry
def reg_migrate():
    """One-time move: copy the old registry next to the exe into %APPDATA%/Lightsaber Builder (the old file is left as it is)."""
    if REG != OLD_REG and not os.path.exists(REG) and os.path.exists(OLD_REG):
        try:
            os.makedirs(os.path.dirname(REG), exist_ok=True); shutil.copy2(OLD_REG, REG)
        except Exception: pass


def reg_load():
    reg_migrate()
    try: return json.load(open(REG, encoding="utf-8"))
    except Exception: return {"sabers": []}


def reg_save(r):
    os.makedirs(os.path.dirname(REG), exist_ok=True); json.dump(r, open(REG, "w", encoding="utf-8"), indent=1)


RESERVED = {9890: "Base picker test 1H", 9891: "Base picker test 2H", 9892: "Base picker test rapier", 9893: "Dual Axe Saber Test", 9894: "Oongka 2H Saber Test", 9895: "Damiane 2H Test",
            9896: "Blade Stays Rapier Test", 9897: "Blade Stays 1H Test", 9898: "Blade Stays 2H Test", 9899: "Oongka Heavy Test",
            9880: "Grip Flip Test", 9881: "Female Kliff 1H Test", 9882: "Female Kliff 2H Test", 9883: "Normal 1H Compat Test", 9884: "Normal 2H Compat Test", 9885: "Diag F Blend Small 1H", 9886: "Diag G Size Only 1H"}  # built outside the app


def zip_numbers(folder):
    """Item numbers of saber zips already in a folder (top folder 'SA98xx Name/'), so a new saber never reuses one."""
    used = set()
    try: names = [f for f in os.listdir(folder) if f.lower().endswith(".zip")]
    except Exception: return used
    for f in names:
        try:
            with zipfile.ZipFile(os.path.join(folder, f)) as z:
                for n in z.namelist()[:5]:
                    m = re.match(r"SA(98\d\d) ", n)
                    if m: used.add(int(m.group(1))); break
        except Exception: pass
    return used


def next_free(r, out_dir=None):
    used = {s["number"] for s in r["sabers"]} | set(RESERVED) | (zip_numbers(out_dir) if out_dir else set())
    for n in NUMS:
        if n not in used: return n
    return None


def safe_name(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s).strip().strip(".")
    return s[:60]


def say(*a):
    if sys.stdout: print(*a)


def do_build(recipe, out_dir, register=True, log=say):
    r = reg_load(); recipe = dict(recipe)
    recipe["name"] = safe_name(recipe.get("name", "")) or "My Lightsaber"
    if not recipe.get("number"):
        n = next_free(r, out_dir)
        if n is None: raise RuntimeError("All 92 item numbers (9808-9899) are in use. Delete an entry from the list of built sabers to free a number.")
        recipe["number"] = n
    res = build_saber.build(recipe, out_dir, recipe.get("ver", "v1"), log=log)
    res.pop("_meshes", None); res.pop("_icon", None)
    if register:
        r["sabers"] = [s for s in r["sabers"] if s["number"] != recipe["number"]]
        r["sabers"].append(dict(number=recipe["number"], name=recipe["name"], zip=os.path.abspath(res["zip"]), built=time.strftime("%Y-%m-%d %H:%M"),
                                recipe={k: recipe[k] for k in ("emitter", "switch", "grip", "grip2", "pommel", "finish", "blade_rgb", "base_sword",
                                                                 "grip_flip", "grip_rot", "grip2_flip", "grip2_rot", "female_kliff", "saber_sounds") if k in recipe}))
        r["sabers"].sort(key=lambda s: s["number"]); reg_save(r)
    return res


def default_out():
    d = os.path.join(os.path.expanduser("~"), "Documents")
    return os.path.join(d if os.path.isdir(d) else os.path.expanduser("~"), "Lightsaber Builder")


# ---------------------------------------------------------------- GUI
PV = {"w": 560, "h": 800}                          # preview size; made smaller on open when the screen is short (laptops, 150 % display scaling)
SCREEN = {"work": None, "scale": None}            # test overrides (--workarea WxH, --scale): fake a small / scaled screen for the offscreen checks


def dpi_aware():
    """sharp text on 125 / 150 % display scaling instead of Windows stretching a blurry 100 % window (sizes are then real screen pixels)"""
    import ctypes
    try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try: ctypes.windll.user32.SetProcessDPIAware()
        except Exception: pass


def work_area(root):
    """(x, y, w, h) of the desktop minus the taskbar on the window's monitor"""
    if SCREEN["work"]: return (0, 0) + tuple(SCREEN["work"])
    try:
        import ctypes
        from ctypes import wintypes
        class MI(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        u = ctypes.windll.user32; u.MonitorFromWindow.restype = ctypes.c_void_p
        m = u.MonitorFromWindow(wintypes.HWND(int(root.wm_frame(), 16)), 2); mi = MI(); mi.cbSize = ctypes.sizeof(MI)
        if u.GetMonitorInfoW(ctypes.c_void_p(m), ctypes.byref(mi)):
            r = mi.rcWork; return r.left, r.top, r.right - r.left, r.bottom - r.top
    except Exception: pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 48


OFFSCREEN = {"on": False}


def grab_window(root, fn):
    """picture of the app window itself (PrintWindow), so it can sit off screen and nothing else on the desktop is captured"""
    import ctypes
    from ctypes import wintypes
    from PIL import Image
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    hwnd = int(root.wm_frame(), 16); r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r)); w, h = r.right - r.left, r.bottom - r.top
    wdc = u.GetWindowDC(hwnd); mdc = g.CreateCompatibleDC(wdc); bmp = g.CreateCompatibleBitmap(wdc, w, h); g.SelectObject(mdc, bmp)
    u.PrintWindow(hwnd, mdc, 2)
    class BIH(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                    ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                    ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]
    bi = BIH(ctypes.sizeof(BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0); buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB").save(fn)
    g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, wdc)


def gui(screenshot=None, demo=None, game=None, select=None):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, colorchooser
    from PIL import Image, ImageTk
    cat = json.load(open(os.path.join(DATA, "catalog.json")))
    cat["grip2"] = [dict(id="none", style="", name="None", set_name=None, thumb="thumbs/none.png", game="any")] + list(cat["grip"])
    parts = hilt.Parts(DATA); lv = livepreview.Live(parts)
    dpi_aware()
    root = tk.Tk(); root.title("Lightsaber Builder v" + APP_VERSION); root.configure(bg="#1e1f24"); root.geometry("+6+6")
    if SCREEN["scale"]: root.tk.call("tk", "scaling", SCREEN["scale"] * 96 / 72.0)   # test: fonts as on a scaled screen
    if OFFSCREEN["on"]: root.attributes("-alpha", 0.0)                       # invisible (fully transparent) while PrintWindow grabs it
    try: root.iconbitmap(os.path.join(DATA, "app.ico"))
    except Exception: pass
    st = ttk.Style(root); st.theme_use("clam")
    for w in ("TFrame", "TLabelframe", "TLabel", "TRadiobutton", "TCheckbutton"):
        st.configure(w, background="#1e1f24", foreground="#e6e6e6")
    st.map("TRadiobutton", background=[("active", "#2a2c33")]); st.map("TCheckbutton", background=[("active", "#2a2c33")])
    st.configure("TLabelframe.Label", background="#1e1f24", foreground="#ffd35a", font=("Segoe UI", 10, "bold"))
    st.configure("TButton", padding=3); st.configure("Build.TButton", font=("Segoe UI", 12, "bold"), padding=8)
    v_ori = {}                                                          # grip slot -> (flip BooleanVar, rotate degrees StringVar)
    sel = {"emitter": "Kenobi/Emitter", "switch": "Kenobi/RSwitch", "grip": "Kenobi/RGrip", "grip2": "none", "pommel": "Kenobi/Pommel"}
    v_fin = tk.StringVar(value="classic"); v_name = tk.StringVar(value="My Lightsaber")
    v_blade = tk.BooleanVar(value=True); v_zoom = tk.BooleanVar(value=True); v_out = tk.StringVar(value=default_out())
    v_status = tk.StringVar(value=""); v_info = tk.StringVar(value=""); v_game = tk.StringVar(value=game or "all")
    rgb = [list(BLADES[0][1])]; imgs = []
    view = {"yaw": 0.0, "tilt": 0.0, "hover": None, "drag": None, "sharp": None, "hov_job": None}
    # left column = part rows + options in a scrolling area, the Build Mod bar pinned under it (always visible)
    lwrap = ttk.Frame(root); lwrap.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=6)
    root.rowconfigure(0, weight=1); root.columnconfigure(0, weight=1)
    bf = ttk.Frame(lwrap); bf.pack(side="bottom", fill="x", pady=(4, 0))
    lsb = ttk.Scrollbar(lwrap, orient="vertical"); lcv = tk.Canvas(lwrap, bg="#1e1f24", highlightthickness=0, yscrollcommand=lsb.set)
    lsb.configure(command=lcv.yview); lcv.pack(side="left", fill="both", expand=True)
    left = ttk.Frame(lcv); lcv.create_window((0, 0), window=left, anchor="nw")
    def left_fit(ev=None):
        lcv.configure(scrollregion=(0, 0, left.winfo_reqwidth(), left.winfo_reqheight()))
        if left.winfo_reqheight() > lcv.winfo_height() + 1:
            if not lsb.winfo_ismapped(): lsb.pack(side="right", fill="y", before=lcv)
        elif lsb.winfo_ismapped(): lsb.pack_forget(); lcv.yview_moveto(0)
    left.bind("<Configure>", left_fit); lcv.bind("<Configure>", left_fit)
    right = ttk.Frame(root); right.grid(row=0, column=1, sticky="nsew", padx=(4, 8), pady=6)
    # ---------- preview (main element)
    pvl = tk.Label(right, bg="#18191e", bd=0, cursor="fleur"); pvl.pack()
    ctl = ttk.Frame(right); ctl.pack(fill="x", pady=(4, 0))
    ttk.Checkbutton(ctl, text="Blade on", variable=v_blade, command=lambda: redraw()).pack(side="left")
    ttk.Checkbutton(ctl, text="Zoom on hilt", variable=v_zoom, command=lambda: redraw()).pack(side="left", padx=10)
    ttk.Button(ctl, text="Reset view", command=lambda: (view.update(yaw=0.0, tilt=0.0), redraw())).pack(side="left")
    ttk.Label(ctl, textvariable=v_info, foreground="#9a9aa4").pack(side="right")
    ttk.Label(right, text="Live preview: drag to turn the saber, hover a part to try it on.", foreground="#9ad1ff").pack(anchor="w")

    def recipe():
        b = BYID[sel["base"]]
        r = dict(name=v_name.get(), emitter=sel["emitter"], switch=sel["switch"], grip=sel["grip"], pommel=sel["pommel"],
                 finish=v_fin.get(), blade_rgb=rgb[0], base_sword=b["iid"])
        if sel["grip2"] not in hilt.NONE: r["grip2"] = sel["grip2"]           # no second grip: the recipe stays as before
        for k, (vf, vr) in v_ori.items():                               # only when used: unflipped / 0 deg recipes stay as before
            if k == "grip2" and "grip2" not in r: continue
            if vf.get(): r[k + "_flip"] = True
            if int(vr.get() or 0): r[k + "_rot"] = int(vr.get())
        if v_fem.get() and b["cls"] in ("1h", "2h"): r["female_kliff"] = True     # only when ticked: other recipes stay as before
        if b["cls"] != "1h": r["blade_length"] = build_saber.blade_length(r, b["cls"])   # 2H: longer blade (preview + build)
        return r

    def redraw(quality=1):
        try:
            im, info = lv.draw(recipe(), PV["w"], PV["h"], yaw=view["yaw"], tilt=view["tilt"], zoom=v_zoom.get(), blade_on=v_blade.get(),
                               quality=quality, hover=view["hover"])
        except Exception as e:
            v_status.set("preview error: %s" % e); return
        tkim = ImageTk.PhotoImage(im); pvl.configure(image=tkim); pvl.image = tkim
        v_info.set("hilt %.1f cm" % info["hilt_cm"])
        if view["sharp"]: root.after_cancel(view["sharp"]); view["sharp"] = None
        if quality < 2: view["sharp"] = root.after(350, lambda: (view.update(sharp=None), redraw(2)))     # sharper render once things settle

    def press(ev): view["drag"] = (ev.x, ev.y, view["yaw"], view["tilt"])
    def motion(ev):
        if not view["drag"]: return
        x0, y0, yw, tl = view["drag"]
        view["yaw"] = yw + (ev.x - x0) * 0.012; view["tilt"] = max(-1.2, min(1.2, tl + (ev.y - y0) * 0.008)); redraw(0)
    def release(ev): view["drag"] = None; redraw(2)
    pvl.bind("<ButtonPress-1>", press); pvl.bind("<B1-Motion>", motion); pvl.bind("<ButtonRelease-1>", release)
    # ---------- base sword (class + game sword whose moves / stats / refining the saber copies)
    BASES = build_saber.bases(); BYID = {b["iid"]: b for b in BASES}; sel["base"] = build_saber.DEFAULT_BASE
    v_cls = tk.StringVar(value="1h"); v_bsel = tk.StringVar(); v_bnote = tk.StringVar(); auto_g2 = {"on": False}
    st.configure("TCombobox", fieldbackground="#2a2c33", background="#2a2c33", foreground="#e6e6e6", arrowcolor="#e6e6e6")
    st.map("TCombobox", fieldbackground=[("readonly", "#2a2c33")], foreground=[("readonly", "#e6e6e6")])
    root.option_add("*TCombobox*Listbox.background", "#2a2c33"); root.option_add("*TCombobox*Listbox.foreground", "#e6e6e6")
    root.option_add("*TCombobox*Listbox.selectBackground", "#ffd35a"); root.option_add("*TCombobox*Listbox.selectForeground", "black")
    bfr = ttk.LabelFrame(right, text="Base sword (the saber copies its moves, stats and refining)"); bfr.pack(fill="x", pady=(8, 0))
    crow = ttk.Frame(bfr); crow.pack(fill="x", padx=4)
    brow = ttk.Frame(bfr); brow.pack(fill="x", padx=4, pady=3)
    bcb = ttk.Combobox(brow, textvariable=v_bsel, state="readonly", width=40, font=("Segoe UI", 10)); bcb.pack(side="left")
    v_fem = tk.BooleanVar(value=False)                                  # female Kliff version (Kliff on Damiane's body + moves), 1H / 2H only
    fem_cb = ttk.Checkbutton(brow, text="Female Kliff version", variable=v_fem, command=lambda: set_base(sel["base"], draw=False)); fem_cb.pack(side="left", padx=(10, 0))
    ttk.Label(bfr, textvariable=v_bnote, foreground="#9a9aa4", wraplength=540, justify="left").pack(anchor="w", padx=4, pady=(0, 3))
    NOTE = {"1h": "Kliff, and Oongka when he dual wields. Hilt on the hip; the blade extends when drawn. Works in either hand and dual wielded.",
            "2h": "Kliff and Oongka. Hilt carried on the back, held with both hands, so Grip 2 is added for the second hand (you can change it). Blade 1.10 m.",
            "rapier": "For Damiane: hilt on her hip. Uses her own animation table (matchingtable_phw.xml).",
            "dual": "Old test type (hidden): copies a one-handed axe for Oongka."}
    NOTE_FEMALE = ("Female Kliff version: only for mods that put Kliff on Damiane's body and moves (e.g. a female Kliff character mod). "
                   "Uses Damiane's animation table (matchingtable_phw.xml), like the rapier sabers.")

    def set_base(iid, draw=True):
        b = BYID[int(build_saber.OLDTPL.get(str(iid).lower(), iid))]; old = BYID[sel["base"]]["cls"]; sel["base"] = b["iid"]; v_cls.set(b["cls"])
        lst = [x for x in BASES if x["cls"] == b["cls"]]; bcb.configure(values=[x["name"] for x in lst]); v_bsel.set(b["name"]); bcb._ids = [x["iid"] for x in lst]
        fem_cb.state(["!disabled"] if b["cls"] in ("1h", "2h") else ["disabled"])
        fem = v_fem.get() and b["cls"] in ("1h", "2h")
        v_bnote.set("%s, game item %d. %s" % (CLASS_NAMES[b["cls"]], b["iid"], NOTE_FEMALE if fem else NOTE[b["cls"]]))
        if names.get("grip2"):
            if b["cls"] == "2h" and old != "2h" and sel["grip2"] in hilt.NONE:          # second hand needs a second grip
                auto_g2["on"] = True; pick("grip2", sel["grip"], draw=False)
            elif b["cls"] != "2h" and old == "2h" and auto_g2["on"] and sel["grip2"] == sel["grip"]:
                auto_g2["on"] = False; pick("grip2", "none", draw=False)
        if draw: redraw()
    for k, lab in CLASSES:
        ttk.Radiobutton(crow, text=lab, value=k, variable=v_cls, command=lambda k=k: set_base(CLASS_DEFAULT[k])).pack(side="left", padx=(0, 10))
    bcb.bind("<<ComboboxSelected>>", lambda ev: set_base(bcb._ids[bcb.current()]))
    # ---------- part pickers
    btns = {}; names = {}; canv = {}; frames = {}
    gf = ttk.Frame(left); gf.pack(fill="x", pady=(0, 2))
    ttk.Label(gf, text="Parts from:", foreground="#ffd35a", font=("Segoe UI", 10, "bold")).pack(side="left")
    for k, lab in GAMES: ttk.Radiobutton(gf, text=lab, value=k, variable=v_game, command=lambda: apply_filter()).pack(side="left", padx=6)
    ttk.Label(gf, text="(blue frame = Fallen Order)", foreground="#9a9aa4").pack(side="left", padx=6)

    def apply_filter():
        g = v_game.get()
        for slot, _ in SLOTS:
            for e in cat[slot]: btns[slot][e["id"]].pack_forget()
            for e in cat[slot]:
                if g == "all" or e.get("game", "survivor") in (g, "any") or e["id"] == sel[slot]: btns[slot][e["id"]].pack(side="left", padx=2)
            frames[slot].update_idletasks(); canv[slot].configure(scrollregion=canv[slot].bbox("all")); canv[slot].xview_moveto(0)

    def pick(slot, pid, draw=True):
        sel[slot] = pid; view["hover"] = None
        for p, b in btns[slot].items(): b.configure(bg="#ffd35a" if p == pid else "#2a2c33")
        e0 = [e for e in cat[slot] if e["id"] == pid][0]; gl = GAME_LABEL.get(e0.get("game"))
        names[slot].set("%s: %s%s" % (dict(SLOTS)[slot].split(" (")[0], e0["name"], "  (%s)" % gl if gl else ""))
        ids = [e["id"] for e in cat[slot] if btns[slot][e["id"]].winfo_manager()] or [pid]
        if pid in ids: canv[slot].xview_moveto(max(0, (ids.index(pid) - 3) / len(ids)))
        if draw: redraw()

    def hover_on(slot, pid, tip):
        v_status.set(tip)
        if view["hov_job"]: root.after_cancel(view["hov_job"])
        def go():
            view["hov_job"] = None
            if sel[slot] != pid: view["hover"] = (slot, pid); redraw()
        view["hov_job"] = root.after(90, go)

    def hover_off():
        v_status.set("")
        if view["hov_job"]: root.after_cancel(view["hov_job"]); view["hov_job"] = None
        if view["hover"]: view["hover"] = None; redraw()

    for slot, label in SLOTS:
        lf = ttk.LabelFrame(left, text=label); lf.pack(fill="x", pady=2)
        names[slot] = tk.StringVar(); hd = ttk.Frame(lf); hd.pack(fill="x"); ttk.Label(hd, textvariable=names[slot]).pack(side="left", padx=4)
        if slot in hilt.GRIP_ORIENT:                                    # grip flip (end over end) + spin about the hilt axis, 15 deg steps
            v_ori[slot] = (tk.BooleanVar(value=False), tk.StringVar(value="0"))
            sp = tk.Spinbox(hd, values=[str(d) for d in range(0, 360, 15)], textvariable=v_ori[slot][1], width=4, wrap=True, state="readonly",
                            command=lambda: redraw(), readonlybackground="#2a2c33", fg="#e6e6e6", buttonbackground="#2a2c33")
            sp.pack(side="right", padx=(0, 4)); ttk.Label(hd, text="Rotate").pack(side="right", padx=(10, 3))
            ttk.Checkbutton(hd, text="Flip", variable=v_ori[slot][0], command=lambda: redraw()).pack(side="right")
        cv = tk.Canvas(lf, height=70, width=640, bg="#1e1f24", highlightthickness=0); sb = ttk.Scrollbar(lf, orient="horizontal", command=cv.xview)
        cv.configure(xscrollcommand=sb.set); cv.pack(fill="x"); sb.pack(fill="x"); canv[slot] = cv
        fr = tk.Frame(cv, bg="#1e1f24"); cv.create_window((0, 0), window=fr, anchor="nw"); btns[slot] = {}; frames[slot] = fr
        for e in cat[slot]:
            im = ImageTk.PhotoImage(Image.open(os.path.join(DATA, e["thumb"])).resize((64, 64))); imgs.append(im)
            b = tk.Button(fr, image=im, bg="#2a2c33", activebackground="#ffd35a", bd=0, padx=3, pady=3, command=lambda s=slot, p=e["id"]: pick(s, p))
            b.pack(side="left", padx=2); btns[slot][e["id"]] = b
            tip = e["name"] if e["name"] == e["style"] or not e["style"] else "%s (%s)" % (e["name"], e["style"])
            if GAME_LABEL.get(e.get("game")): tip += "  - " + GAME_LABEL[e["game"]]
            b.bind("<Enter>", lambda ev, s=slot, p=e["id"], t=tip: hover_on(s, p, t)); b.bind("<Leave>", lambda ev: hover_off())
        fr.update_idletasks(); cv.configure(scrollregion=cv.bbox("all"))
        cv._row = True
    ttk.Label(left, textvariable=v_status, foreground="#9ad1ff").pack(anchor="w")
    opt = ttk.Frame(left); opt.pack(fill="x", pady=2)
    f1 = ttk.LabelFrame(opt, text="Finish"); f1.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
    for k, lab in FIN: ttk.Radiobutton(f1, text=lab, value=k, variable=v_fin, command=lambda: redraw()).pack(anchor="w")
    f2 = ttk.LabelFrame(opt, text="Blade colour"); f2.grid(row=0, column=1, sticky="nsew", padx=4)
    sw = tk.Label(f2, width=4, bg="#3373ff")
    def set_rgb(c, draw=True):
        rgb[0] = list(c); sw.configure(bg="#%02x%02x%02x" % tuple(int(v * 255) for v in c))
        if draw: redraw()
    g = ttk.Frame(f2); g.pack()
    for i, (n, c) in enumerate(BLADES):
        tk.Button(g, text=n, width=7, bg="#%02x%02x%02x" % tuple(int(v * 200) for v in c), fg="black" if sum(c) > 1.6 else "white",
                  command=lambda c=c: set_rgb(c)).grid(row=i // 4, column=i % 4, padx=1, pady=1)
    def custom():
        r = colorchooser.askcolor(color=sw.cget("bg"), title="Blade colour")
        if r and r[0]: set_rgb([v / 255 for v in r[0]])
    cr = ttk.Frame(f2); cr.pack(fill="x", pady=2); ttk.Button(cr, text="Custom colour...", command=custom).pack(side="left"); sw.pack(in_=cr, side="left", padx=6, fill="y")
    nf = ttk.LabelFrame(left, text="Saber name (shown in game)"); nf.pack(fill="x", pady=2)
    ttk.Entry(nf, textvariable=v_name, font=("Segoe UI", 11)).pack(fill="x", padx=4, pady=3)
    of = ttk.LabelFrame(left, text="Output folder"); of.pack(fill="x", pady=2)
    ttk.Entry(of, textvariable=v_out).pack(side="left", fill="x", expand=True, padx=4, pady=3)
    ttk.Button(of, text="Browse...", command=lambda: v_out.set(filedialog.askdirectory(initialdir=v_out.get()) or v_out.get())).pack(side="left", padx=4)
    bbtn = ttk.Button(bf, text="Build Mod", style="Build.TButton"); bbtn.pack(side="left")
    v_next = tk.StringVar(); ttk.Label(bf, textvariable=v_next).pack(side="left", padx=10)
    tk.Label(bf, text="v" + APP_VERSION, fg="#8a8f98", bg="#1e1f24").pack(side="left", padx=6)

    # ---------- registry dialog
    def reg_text():
        n = next_free(reg_load(), v_out.get()); v_next.set("Next item number: %d" % n if n else "All 92 item numbers (9808-9899) are used")
    def reg_dialog():
        d = tk.Toplevel(root); d.title("Built sabers (item numbers)"); d.configure(bg="#1e1f24"); d.transient(root)
        lb = tk.Listbox(d, width=60, height=14, bg="#2a2c33", fg="#e6e6e6", selectbackground="#ffd35a", selectforeground="black"); lb.pack(fill="both", expand=True, padx=6, pady=6)
        def fill():
            lb.delete(0, "end")
            for s in reg_load()["sabers"]: lb.insert("end", "%d  %s   (%s)" % (s["number"], s["name"], s.get("built", "")))
        def dele():
            i = lb.curselection()
            if not i: return
            r = reg_load(); s = r["sabers"][i[0]]
            if messagebox.askyesno("Free this number?", "Remove %d '%s' from the list?\n\nIts number becomes free for the next saber. Uninstall that saber's mod first, "
                                   "or the new saber with the same number will clash with it. The zip file itself is not deleted." % (s["number"], s["name"]), parent=d):
                r["sabers"].pop(i[0]); reg_save(r); fill(); reg_text()
        ttk.Button(d, text="Delete entry (free its number)", command=dele).pack(side="left", padx=6, pady=6)
        ttk.Button(d, text="Close", command=d.destroy).pack(side="right", padx=6, pady=6); fill()
    ttk.Button(bf, text="Built sabers...", command=reg_dialog).pack(side="right")
    state = {"busy": False}

    def build_click():
        if state["busy"]: return
        if next_free(reg_load(), v_out.get()) is None:
            messagebox.showwarning("No free item number", "All 92 item numbers (9808-9899) are in use.\nOpen 'Built sabers...' and delete an entry to free one."); return
        state["busy"] = True; bbtn.state(["disabled"]); v_status.set("Building the mod...")
        rc = recipe(); out = v_out.get()
        def work():
            try:
                os.makedirs(out, exist_ok=True); res = do_build(rc, out)
                root.after(0, lambda: done(res))
            except Exception as e:
                tb = traceback.format_exc(); root.after(0, lambda: fail(e, tb))
        threading.Thread(target=work, daemon=True).start()
    def done(res):
        state["busy"] = False; bbtn.state(["!disabled"]); v_status.set("Built %s (item %d)" % (res["name"], res["number"])); reg_text()
        bs = res.get("base_sword", {})
        messagebox.showinfo("Saber built", "%s, item %d\n%s for %s, copies the %s\n\n%s\n\n%s" % (res["name"], res["number"], CLASS_NAMES[bs.get("cls", "1h")].split(" (")[0],
                            bs.get("who", "Kliff"), bs.get("name", ""), res["zip"], DONE_NOTE))
    def fail(e, tb):
        state["busy"] = False; bbtn.state(["!disabled"]); v_status.set("Build failed"); messagebox.showerror("Build failed", "%s\n\n%s" % (e, tb[-1500:]))
    bbtn.configure(command=build_click)

    if select:
        for slot, _ in SLOTS:
            if select.get(slot): sel[slot] = select[slot]
        if select.get("finish"): v_fin.set(select["finish"])
        if select.get("blade_rgb"): rgb[0] = list(select["blade_rgb"])
        if select.get("name"): v_name.set(select["name"])
        v_fem.set(bool(select.get("female_kliff")))
        for k, (vf, vr) in v_ori.items(): vf.set(bool(select.get(k + "_flip"))); vr.set(str(int(select.get(k + "_rot") or 0) % 360 // 15 * 15))
    apply_filter()
    for slot, _ in SLOTS: pick(slot, sel[slot], draw=False)
    set_base((select or {}).get("base_sword") or build_saber.DEFAULT_BASE, draw=False)
    if select and select.get("blade_rgb"): set_rgb(select["blade_rgb"], draw=False)
    v_out.trace_add("write", lambda *a: reg_text()); reg_text()

    def wheel(ev):
        w, inleft = ev.widget, False
        while w is not None:
            if getattr(w, "_row", False): w.xview_scroll(-1 if ev.delta > 0 else 1, "units"); return
            if w is lcv: inleft = True; break
            w = getattr(w, "master", None)
        if inleft and lsb.winfo_ismapped(): lcv.yview_scroll(-1 if ev.delta > 0 else 1, "units")
    root.bind_all("<MouseWheel>", wheel)

    def fit_screen():
        """size the window to the screen's work area: smaller preview first, then the left column scrolls"""
        root.update_idletasks()
        wx, wy, ww, wh = work_area(root)
        sc = float(root.tk.call("tk", "scaling")) * 72 / 96.0                    # 1.0 at 100 %, 1.5 at 150 %
        chrome_h, chrome_w = int(40 * sc), int(16 * sc)                          # title bar + borders
        avail_h, avail_w = wh - chrome_h, ww - chrome_w
        extra_h = right.winfo_reqheight() - pvl.winfo_reqheight() + 12           # everything in the right column but the picture
        h = max(300, min(800, avail_h - extra_h)); PV.update(h=h, w=int(h * 0.7))
        lw = left.winfo_reqwidth() + 2
        if lw + PV["w"] + int(40 * sc) > avail_w:                                 # narrow screen: preview gives way first
            PV["w"] = max(260, avail_w - lw - int(40 * sc)); PV["h"] = min(PV["h"], int(PV["w"] / 0.7))
        redraw()                                                                  # picture at the new size
        lcv.configure(width=lw, height=min(left.winfo_reqheight(), max(200, avail_h - bf.winfo_reqheight() - 16)))
        root.update_idletasks()
        W = min(root.winfo_reqwidth(), avail_w); H = min(root.winfo_reqheight(), avail_h)
        root.geometry("%dx%d+%d+%d" % (W, H, wx + max(0, (avail_w - W) // 2), wy))
        root.minsize(min(W, int(640 * sc)), min(H, int(420 * sc)))
        left_fit()
    fit_screen()

    def warm():                                                 # fill the part cache in the background so every pick is instant
        for slot, _ in SLOTS:
            for e in cat[slot]:
                if e["id"] == "none": continue
                try: lv.sample(e["id"])
                except Exception: pass
    threading.Thread(target=warm, daemon=True).start()

    def grab(fn):
        root.update()
        if OFFSCREEN["on"]: return grab_window(root, fn)
        from PIL import ImageGrab
        x, y = root.winfo_rootx(), root.winfo_rooty(); w, h = root.winfo_width(), root.winfo_height()
        ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True).save(fn)
    if screenshot:
        root.after(1500, lambda: (grab(screenshot), root.destroy()))
    if demo:                                                    # --demo DIR: scripted picks through the real UI, a window grab after each step
        os.makedirs(demo, exist_ok=True); steps = []
        def at(fn): steps.append(fn)
        at(lambda: None)
        at(lambda: pick("emitter", "Medieval/Emitter"))
        at(lambda: (view.update(hover=("switch", "Luke/RSwitch")), redraw(2)))
        at(lambda: (view.update(hover=None), pick("switch", "Luke/RSwitch"), pick("grip", "Medieval/RGrip")))
        at(lambda: (v_fin.set("gold"), set_rgb(BLADES[2][1]), redraw(2)))
        at(lambda: (view.update(yaw=0.9, tilt=0.35), redraw(2)))
        at(lambda: (v_zoom.set(False), view.update(yaw=0.0, tilt=0.0), set_rgb(BLADES[1][1]), redraw(2)))
        times = []
        def run(i=0):
            if i >= len(steps): json.dump(times, open(os.path.join(demo, "timings.json"), "w")); root.destroy(); return
            t = time.time(); steps[i](); root.update(); times.append(round(time.time() - t, 3))
            root.after(600, lambda: (grab(os.path.join(demo, "step_%d.png" % i)), run(i + 1)))
        root.after(1200, run)
    root.mainloop()


def main():
    ap = argparse.ArgumentParser(description="Lightsaber Builder v" + APP_VERSION); ap.add_argument("--version", action="version", version="Lightsaber Builder v" + APP_VERSION); ap.add_argument("--recipe"); ap.add_argument("--out"); ap.add_argument("--no-register", action="store_true")
    ap.add_argument("--screenshot"); ap.add_argument("--demo"); ap.add_argument("--game"); ap.add_argument("--select")
    ap.add_argument("--offscreen", action="store_true", help="with --screenshot / --demo: invisible window, grabbed with PrintWindow")
    ap.add_argument("--workarea", help=argparse.SUPPRESS); ap.add_argument("--scale", type=float, help=argparse.SUPPRESS)   # dev checks: fake screen size / scaling
    a = ap.parse_args(); OFFSCREEN["on"] = a.offscreen
    if a.workarea: SCREEN["work"] = tuple(int(v) for v in a.workarea.lower().split("x"))
    if a.scale: SCREEN["scale"] = a.scale
    if a.recipe:
        rc = json.load(open(a.recipe, encoding="utf-8")); out = a.out or default_out(); os.makedirs(out, exist_ok=True)
        res = do_build(rc, out, register=not a.no_register)
        json.dump(res, open(os.path.join(out, "%s_build.json" % res["name"]), "w"), indent=1); say(json.dumps(res, indent=1)); return
    gui(a.screenshot, a.demo, a.game, json.load(open(a.select, encoding="utf-8")) if a.select else None)


if __name__ == "__main__":
    main()
