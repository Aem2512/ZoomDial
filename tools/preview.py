import subprocess, shutil, math
from pathlib import Path
exec(open(Path(__file__).with_name("simulate.py")).read())

import importlib.util
spec = importlib.util.spec_from_file_location("build", ROOT / "tools/build.py")
build = importlib.util.module_from_spec(spec); spec.loader.exec_module(build)
aod = lambda h: build.aod_view(h % 12)

frames = []
hold = lambda im, s: frames.extend([im] * round(60 * s))
for h, m in ((10, 40), (13, 55), (20, 25)):
    set_time(h, m)
    lua.execute('ScreenStateChangedCB("ON","OFF",0)')
    hold(aod(h), 1.4)
    lua.execute('ScreenStateChangedCB("OFF","ON",0)')
    hold(render(), 0.35); frames += run_anim(); hold(render(), 1.2)

out = ROOT / "preview_frames"
shutil.rmtree(out, ignore_errors=True); out.mkdir()
for i, f in enumerate(frames):
    f.resize((424, 1040), Image.LANCZOS).save(out / f"{i:05d}.png")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "60", "-i", str(out / "%05d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(ROOT / "ZoomDial preview.mp4")], check=True)
shutil.rmtree(out)

sheet = Image.new("RGB", (212 * 4 + 60, 544), (60, 60, 60))
def at(h, m):
    g.anims[1].exec_cb(None, (h % 12) * 3000 + m * 50)
    return render()
for i, im in enumerate([aod(10), at(10, 0), at(10, 40), aod(15)]):
    sheet.paste(im, (12 + i * 224, 12))
sheet.save(ROOT / "stills.png")
at(10, 8).save(ROOT / "preview.png")
