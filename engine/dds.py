r"""DDS textures through the bundled texconv.exe (engine\bin, DirectXTex, MIT licence): RGBA uint8 array -> BCn DDS bytes with mips
(legacy DX9 header, which the game wants). Icons: BC3 256x256 with one mip (header patched like the in-game tested items)."""
import os, sys, struct, subprocess, tempfile, shutil
import numpy as np
from PIL import Image

BIN = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "bin")
TEXCONV = os.path.join(BIN, "texconv.exe")


def encode(img, fmt, mips=True):
    """img: (H, W[, C]) uint8; fmt: BC1_UNORM / BC3_UNORM / BC4_UNORM / BC5_UNORM -> dds bytes"""
    d = tempfile.mkdtemp(prefix="lsb_")
    try:
        img = np.asarray(img, np.uint8)
        if img.ndim == 3 and img.shape[2] == 2: img = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])   # RG (normal) -> RGB tga
        src = os.path.join(d, "t.tga"); Image.fromarray(np.ascontiguousarray(img)).save(src)
        flags = 0x08000000 if os.name == "nt" else 0                         # CREATE_NO_WINDOW
        r = subprocess.run([TEXCONV, "-nologo", "-y", "-f", fmt, "-m", "0" if mips else "1", "-bc", "u", "-o", d, src],
                           capture_output=True, text=True, creationflags=flags)
        if r.returncode: raise RuntimeError("texconv failed: " + r.stdout + r.stderr)
        b = open(os.path.join(d, "t.dds"), "rb").read()
        assert b[:4] == b"DDS " and b[84:88] != b"DX10", b[84:88]
        return b
    finally:
        shutil.rmtree(d, ignore_errors=True)


def icon(rgba256):
    """256x256 RGBA -> BC3 dds, top mip only, header: mip count 1, no MIPMAPCOUNT flag, caps TEXTURE"""
    b = encode(rgba256, "BC3_UNORM")
    hd = bytearray(b[:128]); struct.pack_into("<I", hd, 28, 1); struct.pack_into("<I", hd, 8, struct.unpack_from("<I", hd, 8)[0] & ~0x20000)
    struct.pack_into("<I", hd, 108, 0x1000)
    return bytes(hd) + b[128:128 + 65536]
