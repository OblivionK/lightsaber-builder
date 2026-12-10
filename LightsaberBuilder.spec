# -*- mode: python ; coding: utf-8 -*-
# Build: py -3 -m PyInstaller --noconfirm LightsaberBuilder.spec   (run in this folder; see BUILD.md)
import os
B = SPECPATH.replace(os.sep, '/') + '/'


a = Analysis(
    [B + 'app/lightsaber_builder.py'],
    pathex=[B + 'engine'],
    binaries=[],
    datas=[(B + 'data/parts', 'data/parts'), (B + 'data/thumbs', 'data/thumbs'), (B + 'data/catalog.json', 'data'), (B + 'data/hilt_sockets.json', 'data'), (B + 'data/app.ico', 'data'), (B + 'engine/bin/texconv.exe', 'bin'), (B + 'data/templates/dragon', 'data/templates/dragon'), (B + 'data/templates/materials', 'data/templates/materials'), (B + 'data/templates/whitehorn', 'data/templates/whitehorn'), (B + 'data/templates/damiane.pac', 'data/templates'), (B + 'data/templates/damiane_pac.json', 'data/templates'), (B + 'data/templates/matchingtable_phm.xml', 'data/templates'), (B + 'data/templates/paa_template.paa', 'data/templates'), (B + 'data/bases', 'data/bases'), (B + 'data/bases.json', 'data'), (B + 'data/templates/animset_1h.xml', 'data/templates'), (B + 'data/templates/animset_2h.xml', 'data/templates'), (B + 'data/templates/animset_rapier.xml', 'data/templates'), (B + 'data/templates/matchingtable_phw.xml', 'data/templates'), (B + 'data/templates/animset_female.xml', 'data/templates'), (B + 'data/sounds', 'data/sounds')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['scipy', 'matplotlib'],
    noarchive=False,
    optimize=0,
)
# OpenCV's video (ffmpeg) DLL is never used (only image functions are), leave it out
a.binaries = [b for b in a.binaries if 'opencv_videoio_ffmpeg' not in b[0].lower()]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='LightsaberBuilder',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[B + 'data/app.ico'],
    version=B + 'version_info.txt',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='LightsaberBuilder',
)
