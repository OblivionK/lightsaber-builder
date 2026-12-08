r"""Fast preview for the app: the same stacking as the build (hilt.stack), each part with its own small finish texture
(no atlas), drawn by render.py. Meshes and textures are cached between refreshes."""
import numpy as np
from PIL import Image, ImageDraw
import hilt, blade, render


class Previewer:
    def __init__(self, parts):
        self.parts = parts; self._tex = {}

    def tex(self, pid, finish):
        k = (pid, finish)
        if k not in self._tex: self._tex[k] = hilt.finish_maps(self.parts, pid, finish, size=256)[0]
        return self._tex[k]

    def image(self, recipe, W=520, H=720, blade_on=True, bg=(30, 31, 36)):
        pieces, info = hilt.stack(self.parts, recipe)
        hm = [dict(P=p["P"], N=p["N"], F=p["F"], U=p["UV"], tex=self.tex(p["id"], recipe.get("finish", "classic"))) for p in pieces]
        base_z = info["emitter_top"] + 0.004
        bl = blade.blade(base_z, recipe.get("blade_length", blade.LENGTH), n=16)
        bm = dict(P=bl["P"], N=bl["N"], F=bl["F"], emissive=[float(v) for v in recipe.get("blade_rgb", (0.25, 0.55, 1.0))])
        out = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(out)
        wl = int(W * 0.58)                                           # left: hilt close-up, right: whole saber
        img, _ = render.render(hm + ([bm] if blade_on else []), render.view((0, 0, -1), (1, 0, 0)), wl, H, glow=blade_on,
                               center=(0, 0, (info["pac_z"][0] + info["pac_z"][1]) / 2), scale=H * 0.86 / 0.40)
        out.paste(Image.fromarray(img).convert("RGB"), (0, 0), Image.fromarray(img).getchannel("A"))
        img2, _ = render.render(hm + ([bm] if blade_on else []), render.view((0, 0, -1), (1, 0, 0)), W - wl, H, glow=blade_on, margin=0.03,
                                center=(0, 0, (info["pac_z"][1] + base_z - (recipe.get("blade_length", blade.LENGTH) if blade_on else 0)) / 2) if blade_on else None,
                                scale=None if not blade_on else H * 0.94 / (info["pac_z"][1] - base_z + recipe.get("blade_length", blade.LENGTH)))
        out.paste(Image.fromarray(img2).convert("RGB"), (wl, 0), Image.fromarray(img2).getchannel("A"))
        d.line([(wl, 0), (wl, H)], fill=(60, 62, 70))
        d.text((8, 6), "hilt %.1f cm" % ((info["pac_z"][1] - info["pac_z"][0]) * 100), fill=(220, 220, 220))
        return out, info
