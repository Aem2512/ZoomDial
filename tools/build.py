#!/usr/bin/env python3
"""Draw the images, write the EasyFace project and optionally compile it.

Project layout and metadata patch follow ljbatwh/number-park-watchface and
sf-yuzifu/Monika (GPL-3.0). This project is GPL-3.0 too.
"""
import argparse, math, shutil, struct, subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
NAME, TITLE = "zoomdial", "Zoom Dial"
FACE_ID = "167612120001"
HAND_COLOR = (255, 138, 61)      # change for another hand colour
NUMBER_SIZE = 60
SS = 4                            # supersampling for smooth edges
LINE_W, LINE_LEN, DOT = 12, 38, 10
AOD_NUMBER, AOD_MARK = (140, 140, 140), (130, 130, 130)
AOD_RING = 2                      # outline width of the hollow marks

def stroke(length, width, color, deg=0, box_w=None):
    """A round-capped line, rotated clockwise by deg, on a tight canvas."""
    w = (box_w or width + 2) * SS
    im = Image.new("RGBA", (w, length * SS), (0, 0, 0, 0))
    x0 = (w - width * SS) // 2
    ImageDraw.Draw(im).rounded_rectangle(
        [x0, 0, x0 + width * SS - 1, length * SS - 1], radius=width * SS // 2, fill=color + (255,))
    if deg:
        im = im.rotate(-deg, Image.BICUBIC, expand=True)
        im = im.crop(im.getbbox())
    return im.resize((max(1, round(im.width / SS)), max(1, round(im.height / SS))), Image.LANCZOS)

def mark(width, length, color, deg=0, ring=0):
    """A round-capped line (a dot when length == width); ring > 0 makes it hollow."""
    pad = 2 * SS
    w, h = width * SS, length * SS
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), color + (0,))
    ImageDraw.Draw(im).rounded_rectangle(
        [pad, pad, pad + w - 1, pad + h - 1], radius=w // 2, fill=None if ring else color + (255,),
        outline=color + (255,) if ring else None, width=ring * SS)
    if deg:
        im = im.rotate(-deg, Image.BICUBIC, expand=True)
    im = im.crop(im.getbbox())
    return im.resize((max(1, round(im.width / SS)), max(1, round(im.height / SS))), Image.LANCZOS)

def tick(i, color, ring=0):
    hour = i % 3 == 0
    return mark(LINE_W if hour else DOT, LINE_LEN if hour else DOT, color, i * 10, ring)

def number(text, color="white"):
    font = ImageFont.truetype(str(ROOT / "tools/font.woff"), NUMBER_SIZE * SS)
    box = font.getbbox(text)
    im = Image.new("RGBA", (box[2] - box[0] + 8, box[3] - box[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - box[0], 4 - box[1]), text, font=font, fill=color)
    return im.resize((round(im.width / SS), round(im.height / SS)), Image.LANCZOS)

def assets(out):
    sizes = {}
    def save(key, im):
        im.save(out / f"{key}.png")
        sizes[key] = im.size
    for i in range(36):
        save(f"t{i}", tick(i, (255, 255, 255)))
    for n in range(1, 13):
        save(f"n{n}", number(str(n)))
    save("hand", stroke(640, 4, HAND_COLOR, box_w=8))
    return sizes

def aod_view(hour):
    """The dial resting on a full hour: same geometry as CFG in src/main.lua, no hand."""
    frame = Image.new("RGBA", (212, 520), (0, 0, 0, 255))
    cam = math.radians(hour * 30)
    ox, oy = 106 - 225 * math.sin(cam), 260 + 225 * math.cos(cam)   # dial centre
    def put(im, r, deg):
        a = math.radians(deg)
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        layer.paste(im, (round(ox + r * math.sin(a) - im.width / 2), round(oy - r * math.cos(a) - im.height / 2)))
        frame.alpha_composite(layer)
    for i in range(36):
        put(tick(i, AOD_MARK, AOD_RING), 251, i * 10)
    for n in range(1, 13):
        put(number(str(n), AOD_NUMBER), 190, n * 30)
    return frame.convert("RGB")

def aod_project(out):
    images = out / "AOD/images"
    images.mkdir(parents=True)
    (out / "AOD/output").mkdir()
    for h in range(12):
        aod_view(h).save(images / f"h{h}.png")
    preview = aod_view(10)
    preview.save(images / "preview.png")
    preview.save(out / "AOD/preview.png")
    face = ET.Element("FaceProject", DeviceType="466")
    screen = ET.SubElement(face, "Screen", Title=TITLE + " AOD", Bitmap="preview.png")
    # one picture for each value of source 0811, the hour from 0 to 23
    ET.SubElement(screen, "Widget", Shape="31", Name="hour", X="0", Y="0", Width="212", Height="520",
                  Alpha="255", Visible_Src="0", Index_Src="0811", DefaultIndex="10",
                  BitmapList="|".join(f"({h}):h{h % 12}.png" for h in range(24)))
    ET.ElementTree(face).write(out / f"AOD/{NAME}.fprj", encoding="utf-16", xml_declaration=True)

def project(out):
    app = out / "app/_lua" / NAME
    app.mkdir(parents=True)
    (out / "images").mkdir()
    (out / "output").mkdir()
    sizes = assets(app)
    table = "local require_sizes = {" + ",".join(
        f'["{k}"]={{{w},{h}}}' for k, (w, h) in sizes.items()) + "}\n"
    (app / f"{NAME}.lua").write_text(table + (ROOT / "src/main.lua").read_text(), encoding="utf-8")
    shutil.copyfile(ROOT / "preview.png", out / "preview.png")
    shutil.copyfile(ROOT / "preview.png", out / "images/preview.png")
    face = ET.Element("FaceProject", DeviceType="466")
    screen = ET.SubElement(face, "Screen", Title=TITLE, Bitmap="preview.png")
    ET.SubElement(screen, "Widget", Shape="34", Name=f"app__lua%2F{NAME}%2F{NAME}.lua",
                  X="0", Y="0", Width="212", Height="520", Alpha="0", Visible_Src="0")
    fprj = out / f"{NAME}.fprj"
    ET.ElementTree(face).write(fprj, encoding="utf-16", xml_declaration=True)
    aod_project(out)
    return fprj

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", type=Path, help="EasyFace Compiler.exe")
    ap.add_argument("--runner", default="", help="e.g. mono, on Linux")
    ap.add_argument("--version", type=int, default=1)
    args = ap.parse_args()
    out = ROOT / "build"
    shutil.rmtree(out, ignore_errors=True)
    fprj = project(out)
    if not args.compiler:
        return print(fprj)
    staging = out / "compiled"
    staging.mkdir()
    face = staging / f"{NAME}.face"
    cmd = ([args.runner] if args.runner else []) + [str(args.compiler.resolve()), "-b", str(fprj), str(staging), face.name, "252661004"]
    subprocess.run(cmd, check=True)
    data = bytearray(face.read_bytes())
    if data[:4] != b"\x5a\xa5\x34\x12":
        raise SystemExit("unexpected package header")
    faces = struct.unpack_from("<H", data, 0x1C)[0]
    print(f"::notice::package {len(data)} bytes, face records {faces}")
    if faces < 2:
        raise SystemExit("the AOD screen is missing from the package")
    data[40:58] = FACE_ID.encode().ljust(18, b"\0")
    struct.pack_into("<I", data, 4, args.version)
    (ROOT / "dist").mkdir(exist_ok=True)
    for ext in ("face", "bin"):
        (ROOT / "dist" / f"ZoomDial.{ext}").write_bytes(data)

if __name__ == "__main__":
    main()
