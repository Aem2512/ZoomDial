#!/usr/bin/env python3
"""Build the face chamber: a web page that runs the faces' own main.lua (fengari,
Lua in the browser) on a mock of the band's LVGL, with a clock you can set,
speed up, tap and put to sleep. Output: build/chamber/ (index.html + files).

Run after tools/build.py.
"""
import importlib.util, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/chamber"
FACES = {"dial": ROOT / "build/face/app/lua", "namaz": ROOT / "build/namaz/app/lua",
         "vakit": ROOT / "build/vakit/app/lua"}

def main():
    shutil.rmtree(OUT, ignore_errors=True)
    for name, src in FACES.items():
        shutil.copytree(src, OUT / "faces" / name)
    # the test face's tap clock (1 tap +1 h, 2 taps -1 h) on Zoom Vakit's PNG pictures:
    # browsers can't show .rle, and the pictures are the same
    shutil.copytree(FACES["vakit"], OUT / "faces/vakittest")
    lua = OUT / "faces/vakittest/main.lua"
    code = lua.read_text(encoding="utf-8")
    lua.write_text(code.replace("local require_vakit", "require_layout.test = true\nlocal require_vakit", 1),
                   encoding="utf-8")
    # the AOD as the band shows it: the hollow dial resting on the full hour
    spec = importlib.util.spec_from_file_location("zd_build", ROOT / "tools/build.py")
    zd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(zd)
    (OUT / "aod").mkdir()
    for h in range(12):
        zd.aod_view(h).save(OUT / "aod" / f"a{h}.png", optimize=True)
    shutil.copy(ROOT / "tools/chamber.html", OUT / "index.html")
    print(OUT)

if __name__ == "__main__":
    main()
