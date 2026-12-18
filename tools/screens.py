#!/usr/bin/env python3
"""README screenshots (docs/*.png): each face run through tools/simulate.py
(the real main.lua on a mock LVGL) at a few times, in band-shaped frames.

Run after tools/build.py; needs lupa. One process per face (simulate loads one face).
  python tools/screens.py
"""
import os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
# file: (build, [(hour, minute) or "aod:<hour>"], date for the prayer faces)
SHOTS = {
    "zoomdial.png": ("face", [(10, 10), (14, 35), "aod:10"]),
    "zoomvakit.png": ("vakit", [(5, 50), (8, 50), (10, 0), (12, 30), (16, 55), (19, 50), (20, 40)]),
    "zoomnamaz.png": ("namaz", [(6, 40), (8, 45), (12, 55), (17, 15)]),
}

def render(name, build, times):
    import simulate as S
    from PIL import Image, ImageDraw
    frames = []
    for t in times:
        if isinstance(t, str):
            spec = __import__("importlib.util").util.spec_from_file_location("zd", ROOT / "tools/build.py")
            zd = __import__("importlib.util").util.module_from_spec(spec)
            spec.loader.exec_module(zd)
            frames.append(zd.aod_view(int(t.split(":")[1])))
            continue
        S.set_time(*t)
        for i in (2, 1):                      # settle, then the glide, to the end
            a = S.g.anims[i]
            if a.fresh:
                a.fresh = False
                a.exec_cb(None, a.end_value)
        frames.append(S.render())
    pad, gap, radius = 28, 28, 34
    W, H = 212, 520
    sheet = Image.new("RGB", (pad * 2 + len(frames) * W + (len(frames) - 1) * gap, pad * 2 + H), (14, 16, 20))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=radius, fill=255)
    for i, f in enumerate(frames):
        x = pad + i * (W + gap)
        ImageDraw.Draw(sheet).rounded_rectangle([x - 4, pad - 4, x + W + 3, pad + H + 3], radius=radius + 4, fill=(38, 43, 50))
        sheet.paste(f.convert("RGB"), (x, pad), mask)
    DOCS.mkdir(exist_ok=True)
    sheet.save(DOCS / name, optimize=True)
    print(DOCS / name)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        name = sys.argv[1]
        build, times = SHOTS[name]
        render(name, build, times)
    else:
        for name, (build, _) in SHOTS.items():
            # a saved hand colour from an earlier run would change the pictures
            (ROOT / "build" / build / "app/lua/hand.cfg").unlink(missing_ok=True)
            subprocess.run([sys.executable, "-X", "utf8", __file__, name], check=True,
                           cwd=ROOT / "tools", env=dict(os.environ, ZD_BUILD=build))
