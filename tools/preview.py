import subprocess, shutil, math
from pathlib import Path
exec(open(Path(__file__).with_name("simulate.py")).read())

set_time(10, 8)
frames = []
hold = lambda s: frames.extend([render()] * round(60 * s))
lua.execute('ScreenStateChangedCB("OFF","ON",0)'); frames += run_anim(); hold(1.2)
set_time(10, 9); frames += run_anim(); hold(1.0)
# time lapse so the camera travel is visible: a full turn of the dial
for k in range(0, 721, 1):
    t = (10 * 60 + 9 + k) % 720
    a = g.anims[1]
    a.exec_cb(None, t * 50); frames.append(render())
hold(0.8)

out = ROOT / "preview_frames"
shutil.rmtree(out, ignore_errors=True); out.mkdir()
for i, f in enumerate(frames):
    f.resize((424, 1040), Image.LANCZOS).save(out / f"{i:05d}.png")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "60", "-i", str(out / "%05d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(ROOT / "ZoomDial preview.mp4")], check=True)
shutil.rmtree(out)

sheet = Image.new("RGB", (212 * 4 + 60, 544), (60, 60, 60))
for i, (h, m) in enumerate([(12, 0), (1, 30), (3, 0), (7, 45)]):
    g.anims[1].exec_cb(None, (h % 12) * 3000 + m * 50)
    sheet.paste(render(), (12 + i * 224, 12))
sheet.save(ROOT / "stills.png")
g.anims[1].exec_cb(None, 10 * 3000 + 8 * 50)
render().save(ROOT / "preview.png")
