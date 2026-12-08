r"""Convert data\parts\**\*.npz (numpy zip) to plain .mesh files (P, N, F, UV saved back to back with np.save),
so the release has no zip files inside it. The .npz files are moved to the folder given as argument (backup).
  py -3 tools\npz_to_mesh.py <backup folder>"""
import os, sys, glob, shutil
import numpy as np
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(B, "data", "parts"); BK = sys.argv[1]
KEYS = ("P", "N", "F", "UV"); n = 0
for f in sorted(glob.glob(os.path.join(P, "**", "*.npz"), recursive=True)):
    z = np.load(f, allow_pickle=False); assert sorted(z.files) == sorted(KEYS), f
    m = f[:-4] + ".mesh"
    with open(m, "wb") as o:
        for k in KEYS: np.save(o, z[k], allow_pickle=False)
    with open(m, "rb") as i: back = {k: np.load(i, allow_pickle=False) for k in KEYS}
    assert all(np.array_equal(back[k], z[k]) and back[k].dtype == z[k].dtype for k in KEYS), f
    z.close(); d = os.path.join(BK, os.path.relpath(f, P)); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.move(f, d); n += 1
print(n, "parts converted")
