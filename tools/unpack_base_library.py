r"""Release step after PyInstaller: unpack dist\LightsaberBuilder\_internal\base_library.zip (Python's own startup modules as .pyc)
into _internal and delete the zip, so the release has no archive inside it. Python finds the same modules there
(_internal is on its import path), so the app runs exactly the same.
  py -3 tools\unpack_base_library.py [dist\LightsaberBuilder]"""
import os, sys, zipfile
d = os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.path.join("dist", "LightsaberBuilder"), "_internal")
z = os.path.join(d, "base_library.zip")
with zipfile.ZipFile(z) as f:
    names = f.namelist(); clash = [n for n in names if os.path.exists(os.path.join(d, n))]
    assert not clash, "would overwrite: %s" % clash[:5]
    f.extractall(d)
os.remove(z); print(len(names), "modules unpacked into", d)
